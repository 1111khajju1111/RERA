#!/usr/bin/env python3
"""Turn labelled CSVs into benchmark files and measure agreement between annotators.

    python build_dataset.py clauses  annotator_a.csv [annotator_b.csv]  -> data/rase_clauses_test.json
    python build_dataset.py drawings annotator_a.csv [annotator_b.csv]  -> data/compliance_real_cases.json

With two files, the first annotator's labels become the reference only where both agree;
disagreements are written to data/disagreements_<kind>.csv for adjudication, and agreement
(clause F1 for clauses, Cohen's kappa for statuses) is printed. Nothing is invented: rows that
fail validation are reported and left out.
"""
from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "backend"))
from app.compliance.rase import ALL_OPS, validate_rase  # noqa: E402
from app.rase_extraction.llm import KNOWN_PARAMS  # noqa: E402
from app.rase_extraction.metrics import clause_match  # noqa: E402

KIND_KEY = {"requirement": "requirements", "applicability": "applicability", "selection": "selection", "exception": "exceptions"}
STATUSES = {"PASS", "FAIL", "NOT DETECTED", "NEEDS REVIEW", "NOT APPLICABLE"}


def _num(x: str):
    x = (x or "").strip()
    if x == "":
        return None
    try:
        return float(x)
    except ValueError:
        return x


def read_clauses(path: Path):
    by_id, errors = {}, []
    for i, row in enumerate(csv.DictReader(path.open(encoding="utf-8")), start=2):
        cid = row["clause_id"].strip()
        rec = by_id.setdefault(cid, {"id": cid, "text": row["text"].strip(), "source_document": row["source_document"],
                                     "clause_ref": row["clause_ref"], "page": _num(row.get("page", "")),
                                     "split": "test", "gold_rase": {k: [] for k in KIND_KEY.values()}})
        kind = KIND_KEY.get(row["kind"].strip().lower())
        if not kind:
            errors.append(f"{path.name}:{i} unknown kind '{row['kind']}'")
            continue
        if row["op"].strip() not in ALL_OPS:
            errors.append(f"{path.name}:{i} unknown operator '{row['op']}'")
            continue
        if row["param"].strip() not in KNOWN_PARAMS:
            errors.append(f"{path.name}:{i} parameter '{row['param']}' is not in the vocabulary (add it to KNOWN_PARAMS first)")
        val = row["value"].strip()
        value = [v.strip() for v in val.split("|")] if row["op"].strip() in ("in", "not_in") else _num(val)
        c = {"id": row["rase_id"].strip(), "param": row["param"].strip(), "op": row["op"].strip(), "value": value,
             "unit": row["unit"].strip()}
        if row["value_max"].strip():
            c["value_max"] = _num(row["value_max"])
        rec["gold_rase"][kind].append(c)
    out = []
    for rec in by_id.values():
        errs = validate_rase(rec["gold_rase"])
        if errs:
            errors.append(f"{rec['id']}: {'; '.join(errs)}")
        else:
            out.append(rec)
    return out, errors


def read_drawings(path: Path):
    out, errors = [], []
    for i, row in enumerate(csv.DictReader(path.open(encoding="utf-8")), start=2):
        st = row["expected_status"].strip().upper()
        if st not in STATUSES:
            errors.append(f"{path.name}:{i} status '{row['expected_status']}' is not one of {sorted(STATUSES)}")
            continue
        params = {}
        for k, unit in (("building_height_m", "m"), ("dwelling_unit_area_sqm", "sqm")):
            if row.get(k, "").strip():
                params[k] = {"value": float(row[k]), "unit": unit, "confidence": 1.0, "is_verified": True, "conflict": False}
        out.append({"case_id": row["case_id"].strip(), "drawing_file": row["drawing_file"].strip(), "rule_code": row["rule_code"].strip(),
                    "jurisdiction": f"IN-{row['state_code'].strip()}", "context": {"occupancy_type": row["occupancy_type"].strip()},
                    "supplied_parameters": params, "reference_value": _num(row.get("reference_value", "")),
                    "reference_unit": row.get("reference_unit", "").strip(), "expected_status": st, "split": "test"})
    return out, errors


def kappa(a, b):
    labels = sorted(set(a) | set(b))
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    pe = sum((a.count(l) / n) * (b.count(l) / n) for l in labels)
    return None if pe == 1 else (po - pe) / (1 - pe)


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ("clauses", "drawings"):
        print(__doc__)
        sys.exit(2)
    kind, files = sys.argv[1], [Path(p) for p in sys.argv[2:4]]
    reader = read_clauses if kind == "clauses" else read_drawings
    sets, all_errors = [], []
    for f in files:
        recs, errs = reader(f)
        sets.append(recs)
        all_errors += errs
    for e in all_errors:
        print("SKIPPED:", e)
    key = "id" if kind == "clauses" else "case_id"
    ref = sets[0]
    if len(sets) == 2:
        other = {r[key]: r for r in sets[1]}
        both = [r for r in ref if r[key] in other]
        agreed, disagreements = [], []
        if kind == "clauses":
            tp = fp = fn = 0
            for r in both:
                m = clause_match(r["gold_rase"], other[r[key]]["gold_rase"])
                tp, fp, fn = tp + m["tp"], fp + m["fp"], fn + m["fn"]
                (agreed if m["exact"] else disagreements).append(r)
            p = tp / (tp + fp) if tp + fp else 0
            rc = tp / (tp + fn) if tp + fn else 0
            print(f"Inter-annotator clause F1: {2 * p * rc / (p + rc) if p + rc else 0:.3f} over {len(both)} clauses; "
                  f"{len(agreed)} identical, {len(disagreements)} to adjudicate")
        else:
            a = [r["expected_status"] for r in both]
            b = [other[r[key]]["expected_status"] for r in both]
            k = kappa(a, b)
            print(f"Inter-annotator Cohen's kappa: {k:.3f} over {len(both)} cases" if k is not None else "kappa undefined (one label only)")
            for r in both:
                (agreed if r["expected_status"] == other[r[key]]["expected_status"] else disagreements).append(r)
        with (HERE / "data" / f"disagreements_{kind}.csv").open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow([key, "annotator_a", "annotator_b"])
            for r in disagreements:
                w.writerow([r[key], json.dumps(r.get("gold_rase") or r["expected_status"]),
                            json.dumps(other[r[key]].get("gold_rase") or other[r[key]]["expected_status"])])
        ref = agreed
    name = "rase_clauses_test.json" if kind == "clauses" else "compliance_real_cases.json"
    out = {"name": f"Expert-labelled {kind} (held-out test split)", "task_type": "rase_extraction" if kind == "clauses" else "compliance",
           "synthetic": False, "annotators": [f.name for f in files], "records": ref}
    (HERE / "data" / name).write_text(json.dumps(out, indent=1))
    print(f"Wrote {len(ref)} records to data/{name}")


if __name__ == "__main__":
    main()
