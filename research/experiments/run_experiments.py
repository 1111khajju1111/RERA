#!/usr/bin/env python3
"""Reproducible experiments for the RERA Auditor AI paper.

Runs without a database or network: rule specs are built from the seed rule
definitions in the backend, and benchmarks are read from
backend/app/evaluation/benchmarks. LLM baselines run only when an API key is
configured (GROQ_API_KEY, or LLM_PROVIDER=openai_compatible with LLM_BASE_URL);
otherwise they are reported as skipped, never estimated.

    cd backend && python ../research/experiments/run_experiments.py

Writes research/results/results.json and research/results/RESULTS.md.
"""
from __future__ import annotations

import copy
import datetime as dt
import json
import os
import platform
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))
os.environ.setdefault("RATE_LIMIT_ENABLED", "false")

from app.compliance.ap_rules import AP_RULES  # noqa: E402
from app.compliance.engine import evaluate_rule_spec  # noqa: E402
from app.compliance.rase import legacy_to_rase  # noqa: E402
from app.compliance.seed_rules import INITIAL_RULES  # noqa: E402
from app.evaluation import metrics as M  # noqa: E402
from app.rase_extraction.heuristic import extract as heuristic_extract  # noqa: E402
from app.rase_extraction.llm import extract_with_llm, llm_available  # noqa: E402
from app.rase_extraction.metrics import clause_match, rase_extraction_metrics  # noqa: E402
from app.rase_extraction import active_learning as AL  # noqa: E402
from app.evaluation import stats as ST  # noqa: E402

BENCH = BACKEND / "app" / "evaluation" / "benchmarks"
OUT = ROOT / "research" / "results"
HELD_OUT = ROOT / "research" / "labelling_kit" / "data" / "rase_clauses_test.json"
REAL_CASES = ROOT / "research" / "labelling_kit" / "data" / "compliance_real_cases.json"
REAL_DRAWINGS = ROOT / "research" / "labelling_kit" / "data" / "drawings"


def seed_to_spec(d: Dict[str, Any]) -> Dict[str, Any]:
    """Same fields as engine.rule_to_spec, built from a seed dict instead of a DB row."""
    cond = d.get("applicability_conditions") or {}
    return {
        "rule_code": d["rule_code"], "name": d["name"], "category": d.get("category"),
        "jurisdiction": d["jurisdiction"], "rule_type": d.get("rule_type") or ("range" if d["operator"] == "between" else "numeric"),
        "parameter_key": d["parameter_key"], "operator": d["operator"], "threshold_value": d.get("threshold_value"),
        "threshold_max": d.get("threshold_max"), "unit": d.get("unit"), "applicability_conditions": cond,
        "required_parameters": cond.get("required_parameters", []), "version": d.get("version", "1.0"),
        "verification_status": d.get("verification_status", "NEEDS REVIEW"), "source_document": d.get("source_document"),
        "clause_ref": d.get("clause_ref"), "regulation_level": d.get("regulation_level"), "rase": d.get("rase_spec"),
    }


SPECS = {d["rule_code"]: seed_to_spec(d) for d in [*INITIAL_RULES, *AP_RULES]}


def load(name: str) -> List[Dict[str, Any]]:
    data = json.loads((BENCH / name).read_text())
    return data["records"] if isinstance(data, dict) else data


def run_case(r: Dict[str, Any], params: Dict[str, Any] | None = None) -> Dict[str, Any]:
    spec = SPECS[r["rule_code"]]
    return evaluate_rule_spec(spec, params if params is not None else (r.get("parameters") or {}),
                              r.get("context") or {"building_category": "Residential"})


# ---------------------------------------------------------------------------
# E1  Regulation text -> RASE extraction (base paper stage 1)
# ---------------------------------------------------------------------------

def e1_extraction() -> Dict[str, Any]:
    sets = {"development": load("rase_extraction_reference.json")}
    if HELD_OUT.exists():
        sets["held_out_test"] = json.loads(HELD_OUT.read_text())["records"]
    out: Dict[str, Any] = {}
    llm = llm_available()
    for split, records in sets.items():
        for system in ("rule_based", "llm"):
            if system == "llm" and not llm["available"]:
                out[f"{split}/{system}"] = {"skipped": llm["reason"]}
                continue
            rows, t = [], []
            for r in records:
                t0 = time.perf_counter()
                if system == "llm":
                    o = extract_with_llm(r["text"])
                    pred, valid = o["rase"], o["valid"]
                else:
                    pred, valid = heuristic_extract(r["text"])["rase"], True
                t.append((time.perf_counter() - t0) * 1000)
                rows.append({**r, "pred_rase": pred, "valid": valid})
            res = rase_extraction_metrics(rows)
            res["metrics"]["latency_mean_ms"] = round(sum(t) / len(t), 3)
            res["n"] = len(records)
            items = res.get("per_item") or []
            f1 = lambda xs: (2 * sum(x["tp"] for x in xs) / d) if (d := 2 * sum(x["tp"] for x in xs) + sum(x["fp"] + x["fn"] for x in xs)) else None
            res["ci"] = {"clause_f1": ST.bootstrap(items, f1),
                         "structural_similarity": ST.bootstrap(items, lambda xs: sum(x["structural_similarity"] for x in xs) / len(xs))}
            out[f"{split}/{system}"] = res
    return out


# ---------------------------------------------------------------------------
# E2  Rule checking accuracy (base paper stage 2, which it left as future work)
# ---------------------------------------------------------------------------

def e2_checking() -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for label, fname in [("maharashtra_unit", "compliance_unit_cases.json"), ("andhra_pradesh", "compliance_ap_cases.json")]:
        rows, mismatches = [], []
        for r in load(fname):
            if r["rule_code"] not in SPECS:
                continue
            ev = run_case(r)
            rows.append({"case_id": r["case_id"], "rule_code": r["rule_code"], "jurisdiction": r.get("jurisdiction"),
                         "expected_status": r["expected_status"], "predicted_status": ev["status"]})
            if ev["status"] != r["expected_status"]:
                mismatches.append({"case_id": r["case_id"], "expected": r["expected_status"], "got": ev["status"],
                                   "note": r.get("note"), "engine": ev["description"]})
        res = M.compliance_decision_metrics(rows)
        out[label] = {"n": len(rows), "metrics": res["metrics"], "mismatches": mismatches,
                      "status_distribution": dict(Counter(r["expected_status"] for r in rows)),
                      "rates": ST.decision_rates(rows), "confusion_matrix": res["confusion_matrix"]}
    # drawing-based end-to-end cases (DXF parsing + engine)
    try:
        from app.evaluation.service import _params_from_parsed, _parse_drawing
        cache: Dict[str, Any] = {}
        rows = []
        for r in load("compliance_end_to_end_cases.json"):
            if r["rule_code"] not in SPECS:
                continue
            f = r["drawing_file"]
            if f not in cache:
                cache[f] = _params_from_parsed(_parse_drawing(f))
            ev = run_case(r, cache[f])
            rows.append({"case_id": r["case_id"], "rule_code": r["rule_code"], "jurisdiction": r.get("jurisdiction"),
                         "drawing": f, "expected_status": r["expected_status"], "predicted_status": ev["status"],
                         "engine": ev["description"], "note": r.get("note")})
        res = M.compliance_decision_metrics(rows)
        dis = [r for r in rows if r["expected_status"] != r["predicted_status"]]
        out["drawings_end_to_end"] = {"n": len(rows), "drawings": len(cache), "metrics": res["metrics"],
                                      "disagreements": len(dis),
                                      "disagreements_that_are_abstentions": sum(1 for r in dis if r["predicted_status"] in ("NEEDS REVIEW", "NOT DETECTED")),
                                      "rates": ST.decision_rates(rows),
                                      "kappa_ci": ST.bootstrap(rows, lambda rs: M.compliance_decision_metrics(rs)["metrics"]["cohens_kappa"]),
                                      "confusion_matrix": res["confusion_matrix"],
                                      "error_analysis": [{k: r[k] for k in ("case_id", "drawing", "rule_code", "expected_status",
                                                                            "predicted_status", "engine", "note")} for r in dis]}
    except Exception as exc:  # pragma: no cover - reported, not hidden
        out["drawings_end_to_end"] = {"error": str(exc)}
    out["real_plans"] = e2_real_plans()
    out["llm_judge"] = e2_llm_judge()
    return out


def e2_real_plans() -> Dict[str, Any]:
    """Expert-labelled real drawings, when the labelling kit has produced them."""
    if not REAL_CASES.exists():
        return {"skipped": "no expert-labelled real plans yet (research/labelling_kit)"}
    from app.cad.dxf_parser import parse_dxf_file
    from app.evaluation.service import _params_from_parsed
    cache: Dict[str, Any] = {}
    rows, abs_err = [], []
    for r in json.loads(REAL_CASES.read_text())["records"]:
        if r["rule_code"] not in SPECS:
            continue
        f = Path(r["drawing_file"]).name
        if f not in cache:
            cache[f] = _params_from_parsed(parse_dxf_file(REAL_DRAWINGS / f))
        params = {**cache[f], **(r.get("supplied_parameters") or {})}
        ev = run_case(r, params)
        rows.append({"case_id": r["case_id"], "rule_code": r["rule_code"], "jurisdiction": r.get("jurisdiction"),
                     "expected_status": r["expected_status"], "predicted_status": ev["status"]})
        if isinstance(r.get("reference_value"), (int, float)) and isinstance(ev.get("measured_value"), (int, float)):
            abs_err.append(abs(ev["measured_value"] - r["reference_value"]))
    res = M.compliance_decision_metrics(rows)
    return {"n": len(rows), "drawings": len(cache), "metrics": res["metrics"], "rates": ST.decision_rates(rows),
            "confusion_matrix": res["confusion_matrix"],
            "measurement_mae": round(sum(abs_err) / len(abs_err), 4) if abs_err else None}


def e2_llm_judge() -> Dict[str, Any]:
    status = llm_available()
    if not status["available"] or status["provider"] != "groq":
        return {"skipped": status.get("reason") or "LLM judge uses the Groq provider."}
    from app.services.groq_service import generate_groq_response
    system = ("You are checking a building against ONE rule. Answer with exactly one word: PASS, FAIL, "
              "NOT DETECTED (if a needed value is missing), NEEDS REVIEW (if values are uncertain) or NOT APPLICABLE.")
    rows = []
    for fname in ("compliance_unit_cases.json", "compliance_ap_cases.json"):
        for r in load(fname):
            spec = SPECS.get(r["rule_code"])
            if not spec:
                continue
            prompt = (f"Rule: {spec['name']} ({spec['source_document']} {spec['clause_ref']}). Structured rule: "
                      f"{json.dumps(spec['rase'] or legacy_to_rase(spec))}\nProject context: {json.dumps(r.get('context') or {})}\n"
                      f"Measured values: {json.dumps(r.get('parameters') or {})}")
            raw = (generate_groq_response(system_prompt=system, user_prompt=prompt, temperature=0.0, max_tokens=8).get("content") or "").upper()
            pred = next((s for s in ["NOT APPLICABLE", "NOT DETECTED", "NEEDS REVIEW", "PASS", "FAIL"] if s in raw), "UNPARSEABLE")
            rows.append({"case_id": r["case_id"], "rule_code": r["rule_code"], "jurisdiction": r.get("jurisdiction"),
                         "expected_status": r["expected_status"], "predicted_status": pred})
    res = M.compliance_decision_metrics(rows)
    return {"n": len(rows), "model": status.get("model"), "metrics": res["metrics"],
            "unsafe_pass": sum(1 for r in rows if r["predicted_status"] == "PASS" and r["expected_status"] != "PASS")}


# ---------------------------------------------------------------------------
# E3  Safety, robustness and explainability properties of the RASE engine
# ---------------------------------------------------------------------------

UNIT_SCALE = {"m": [("cm", 100.0), ("mm", 1000.0)], "cm": [("m", 0.01), ("mm", 10.0)]}


def e3_properties() -> Dict[str, Any]:
    cases = [r for f in ("compliance_unit_cases.json", "compliance_ap_cases.json") for r in load(f) if r["rule_code"] in SPECS]
    passing = [r for r in cases if run_case(r)["status"] == "PASS"]
    checks = {k: {"checked": 0, "violations": []} for k in
              ("determinism", "missing_value_never_passes", "low_confidence_never_passes", "unit_invariance", "trace_complete")}

    for r in cases:
        a, b = run_case(r), run_case(copy.deepcopy(r))
        checks["determinism"]["checked"] += 1
        if (a["status"], a["description"], json.dumps(a["trace"], sort_keys=True, default=str)) != \
           (b["status"], b["description"], json.dumps(b["trace"], sort_keys=True, default=str)):
            checks["determinism"]["violations"].append(r["case_id"])
        # every clause of an applicable rule appears in the trace
        if a["status"] not in ("NOT APPLICABLE",):
            rase = SPECS[r["rule_code"]]["rase"] or legacy_to_rase(SPECS[r["rule_code"]])
            ids = {c.get("id") for k in ("requirements", "applicability", "selection", "exceptions") for c in rase.get(k) or []}
            got = {t.get("id") for t in a["trace"]}
            checks["trace_complete"]["checked"] += 1
            if not ids <= got:
                checks["trace_complete"]["violations"].append({"case": r["case_id"], "missing": sorted(ids - got)})

    for r in passing:
        params = r.get("parameters") or {}
        for key in params:
            p = {k: v for k, v in params.items() if k != key}
            checks["missing_value_never_passes"]["checked"] += 1
            if run_case(r, p)["status"] == "PASS":
                checks["missing_value_never_passes"]["violations"].append({"case": r["case_id"], "dropped": key})
            low = copy.deepcopy(params)
            # an unverified low-confidence reading; human-verified values are trusted by design
            low[key] = {**low[key], "confidence": 0.3, "is_verified": False}
            checks["low_confidence_never_passes"]["checked"] += 1
            if run_case(r, low)["status"] == "PASS":
                checks["low_confidence_never_passes"]["violations"].append({"case": r["case_id"], "param": key})

    for r in cases:
        base = run_case(r)["status"]
        for key, v in (r.get("parameters") or {}).items():
            if not isinstance(v.get("value"), (int, float)) or isinstance(v.get("value"), bool):
                continue
            for unit, factor in UNIT_SCALE.get(v.get("unit"), []):
                p = copy.deepcopy(r["parameters"])
                p[key] = {**v, "value": v["value"] * factor, "unit": unit}
                checks["unit_invariance"]["checked"] += 1
                got = run_case(r, p)["status"]
                if got != base:
                    checks["unit_invariance"]["violations"].append({"case": r["case_id"], "param": key, "unit": unit, "got": got, "base": base})

    # Note on dropped-but-irrelevant values: dropping a parameter that only feeds a FALSE
    # applicability clause cannot make a rule PASS, so every violation listed is a real safety bug.
    return {"cases": len(cases), "passing_cases_perturbed": len(passing), "checks": checks}


# ---------------------------------------------------------------------------
# E4  Progressive active learning (base paper Sec. III-C, adapted without fine-tuning)
# ---------------------------------------------------------------------------

E4_BATCH = 4          # drafts an expert reviews per round
E4_SEEDS = 20         # ties in confidence and the random strategy are averaged over seeds


def _e4_run(pool: List[Dict[str, Any]], test: List[Dict[str, Any]], strategy: str, seed: int) -> Dict[str, Any]:
    import random

    rng = random.Random(seed)
    remaining = list(pool)
    bank: List[Dict[str, Any]] = []
    curve, corrections = [], []
    lex: Dict[str, Any] = {}
    while True:
        ev = AL.evaluate_learner(test, lex)
        curve.append({"round": len(curve), "reviewed": len(bank), "lexicon": len(lex),
                      "clause_f1": ev["metrics"]["clause_f1"], "exact_rule_rate": ev["metrics"]["exact_rule_rate"],
                      "structural_similarity": ev["metrics"]["structural_similarity"]})
        if not remaining:
            break
        scored = []
        for r in remaining:
            pred = AL.extract_with_lexicon(r["text"], lex)["rase"]
            conf = AL.confidence(r["text"], pred)["score"]
            needs_fix = not clause_match(pred, r["gold_rase"])["exact"]
            scored.append((conf, rng.random(), r, needs_fix))
        if strategy == "paper_high_first":
            scored.sort(key=lambda t: (-t[0], t[1]))
        elif strategy == "uncertainty_first":
            scored.sort(key=lambda t: (t[0], t[1]))
        else:
            scored.sort(key=lambda t: t[1])
        batch = scored[:E4_BATCH]
        corrections.append(sum(1 for b in batch if b[3]))
        for _, _, r, _ in batch:  # the simulated expert returns the reference annotation
            bank.append({"text": r["text"], "rase": r["gold_rase"]})
            remaining.remove(r)
        lex = AL.learn_lexicon(bank)
    return {"curve": curve, "corrections_per_round": corrections}


def e4_active_learning() -> Dict[str, Any]:
    path = BENCH / "rase_phrasing_variants.json"
    if not path.exists():
        return {"skipped": "rase_phrasing_variants.json not found"}
    recs = json.loads(path.read_text())["records"]
    pool = [r for r in recs if r["split"] == "pool"]
    test = [r for r in recs if r["split"] == "test"]
    out: Dict[str, Any] = {"pool": len(pool), "test": len(test), "batch": E4_BATCH, "seeds": E4_SEEDS, "strategies": {}}
    for strategy in ("paper_high_first", "uncertainty_first", "random"):
        runs = [_e4_run(pool, test, strategy, seed) for seed in range(E4_SEEDS)]
        rounds = len(runs[0]["curve"])
        curve = []
        for i in range(rounds):
            pts = [r["curve"][i] for r in runs]
            curve.append({"round": i, "reviewed": pts[0]["reviewed"],
                          **{k: AL.mean([p[k] for p in pts]) for k in ("clause_f1", "exact_rule_rate", "structural_similarity", "lexicon")}})
        f1s = [c["clause_f1"] for c in curve]
        # rounds needed to reach 90 % of the final F1 (lower = learns faster)
        target = 0.9 * f1s[-1]
        reach = next((c["round"] for c in curve if c["clause_f1"] >= target), None)
        corr = [sum(r["corrections_per_round"]) for r in runs]
        out["strategies"][strategy] = {"curve": curve, "area_under_f1_curve": AL.mean(f1s),
                                      "rounds_to_90pct_of_final": reach,
                                      "drafts_needing_correction": AL.mean(corr), "reviewed_total": len(pool)}
    # Does the proxy confidence separate correct from incorrect drafts? (before any learning)
    base = AL.evaluate_learner(pool + test, {})
    full = AL.evaluate_learner(test, AL.learn_lexicon([{"text": r["text"], "rase": r["gold_rase"]} for r in pool]))
    out["confidence_pools_before_learning"] = base["pools"]
    out["confidence_pools_after_learning_test"] = full["pools"]
    errors = []
    lex = AL.learn_lexicon([{"text": r["text"], "rase": r["gold_rase"]} for r in pool])
    for r in test:
        pred = AL.extract_with_lexicon(r["text"], lex)["rase"]
        if not clause_match(pred, r["gold_rase"])["exact"]:
            errors.append({"id": r["id"], "text": r["text"], "conf_pool": AL.confidence(r["text"], pred)["pool"],
                           "predicted_params": [c["param"] for c in pred["requirements"]]})
    out["remaining_errors_after_learning"] = errors
    return out


def dataset_fingerprints() -> Dict[str, Any]:
    """SHA-256 of every input file, so a reader can tell whether a rerun used the same data."""
    import hashlib

    files = sorted(BENCH.glob("*.json")) + [p for p in (HELD_OUT, REAL_CASES) if p.exists()]
    files += sorted((ROOT / "sample-data").glob("**/*.dxf")) + sorted(REAL_DRAWINGS.glob("*.dxf"))
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()[:16] for p in files}


def environment() -> Dict[str, Any]:
    import importlib.metadata as md

    pkgs = {}
    for name in ("fastapi", "sqlalchemy", "ezdxf", "networkx", "scipy", "numpy", "scikit-learn"):
        try:
            pkgs[name] = md.version(name)
        except md.PackageNotFoundError:
            pkgs[name] = None
    return {"python": platform.python_version(), "platform": platform.platform(), "machine": platform.machine(),
            "cpu_count": os.cpu_count(), "packages": pkgs,
            "seeds": {"bootstrap": ST.BOOTSTRAP_SEED, "bootstrap_samples": ST.BOOTSTRAP_SAMPLES, "e4": f"0..{E4_SEEDS - 1}"}}


def git_commit() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, text=True).strip()
    except Exception:
        return "unknown"


def fmt(x: Any) -> str:
    return "—" if x is None else (f"{x:.3f}" if isinstance(x, float) else str(x))


def markdown(res: Dict[str, Any]) -> str:
    L = [f"# Experiment results", "", f"Generated {res['generated_at']} · commit `{res['commit']}` · Python {res['python']}", "",
         "Produced by `research/experiments/run_experiments.py`. Every number below was computed by that script in this run.", ""]
    L += ["## E1 · Regulation text → RASE extraction", "",
          "| Split / system | n | Text sim. | Structural sim. | Clause P | Clause R | Clause F1 | Value acc. | Exact rule |",
          "|---|---|---|---|---|---|---|---|---|"]
    for k, v in res["E1_extraction"].items():
        if "skipped" in v:
            L.append(f"| {k} | — | skipped: {v['skipped']} |||||||")
            continue
        m = v["metrics"]
        L.append(f"| {k} | {v['n']} | {fmt(m.get('text_similarity'))} | {fmt(m.get('structural_similarity'))} | {fmt(m.get('clause_precision'))} | "
                 f"{fmt(m.get('clause_recall'))} | {fmt(m.get('clause_f1'))} | {fmt(m.get('value_accuracy'))} | {fmt(m.get('exact_rule_rate'))} |")
    L += ["", "The development split was used to build the rule-based extractor, so its score is optimistic. "
          "Report the held-out split once expert-labelled clauses exist (see `research/labelling_kit`).", ""]
    L += ["## E2 · Rule checking", "", "| Case set | n | Agreement | Cohen's κ | False PASS | Unsafe PASS | False FAIL |", "|---|---|---|---|---|---|---|"]
    for k, v in res["E2_checking"].items():
        if "skipped" in v or "error" in v:
            L.append(f"| {k} | — | {v.get('skipped') or v.get('error')} | | | | |")
            continue
        m = v["metrics"]
        L.append(f"| {k} | {v['n']} | {fmt(m.get('overall_agreement'))} | {fmt(m.get('cohens_kappa'))} | {m.get('false_pass')} | {m.get('unsafe_pass')} | {m.get('false_fail')} |")
    d = res["E2_checking"].get("drawings_end_to_end", {})
    if d.get("disagreements") is not None:
        L += ["", f"Drawing cases: {d['disagreements']} disagreements, of which {d['disagreements_that_are_abstentions']} are abstentions "
              "(the engine asked for human review instead of deciding). Abstentions cost reviewer time but never let a violation through."]
    mm = {k: v.get("mismatches") for k, v in res["E2_checking"].items() if v.get("mismatches")}
    L += ["", "Mismatches: " + ("none." if not mm else ""), ""]
    for k, items in mm.items():
        for i in items:
            L.append(f"- {k} {i['case_id']}: expected {i['expected']}, got {i['got']} ({i['note']})")
    L += ["", "## Intervals and safety rates (95%)", "",
          "Abstentions (NEEDS REVIEW, NOT DETECTED) are counted separately and never as PASS or FAIL. "
          "Intervals: Wilson for rates, percentile bootstrap for F1 and κ; none is shown below 10 items.", "",
          "| Case set | n | Agreement | False PASS rate | Unsafe PASS rate | False FAIL rate | Abstention rate |", "|---|---|---|---|---|---|---|"]
    for k, v in res["E2_checking"].items():
        rt = v.get("rates")
        if not rt:
            continue
        L.append(f"| {k} | {v['n']} | {ST.fmt_ci(rt['agreement'])} | {ST.fmt_ci(rt['false_pass_rate'])} | {ST.fmt_ci(rt['unsafe_pass_rate'])} | "
                 f"{ST.fmt_ci(rt['false_fail_rate'])} | {ST.fmt_ci(rt['abstention_rate'])} |")
    if d.get("kappa_ci"):
        L.append(f"\nDrawing cases, Cohen's κ: {ST.fmt_ci(d['kappa_ci'], pct=False)}.")
    for k, v in res["E1_extraction"].items():
        ci = (v.get("ci") or {}).get("clause_f1")
        if ci:
            L.append(f"E1 {k}, clause F1: {ST.fmt_ci(ci, pct=False)}.")
    L.append("")
    if d.get("confusion_matrix"):
        cm = d["confusion_matrix"]
        L += ["### Drawing cases: confusion matrix (rows = expected, columns = predicted)", "",
              "| | " + " | ".join(cm["labels"]) + " |", "|---|" + "---|" * len(cm["labels"])]
        for lab, row in zip(cm["labels"], cm["matrix"]):
            L.append(f"| **{lab}** | " + " | ".join(str(x) for x in row) + " |")
        L.append("")
    if d.get("error_analysis"):
        meta = {r["drawing_file"]: r for r in load("cad_extraction_benchmark.json")}
        per = Counter(e["drawing"] for e in d["error_analysis"])
        L += ["### Error analysis: every drawing-case disagreement", "",
              "By drawing: " + "; ".join(f"{f}: {n} (units: {meta.get(f, {}).get('drawing_units', '?')}, labels: "
                                        f"{meta.get(f, {}).get('label_placement', '?')})" for f, n in per.most_common()) + ".", "",
              "| Case | Drawing | Rule | Expected | Predicted | Why (engine) |", "|---|---|---|---|---|---|"]
        for e in d["error_analysis"]:
            why = (e.get("engine") or "").replace("|", "/")
            why = why if len(why) <= 160 else why[:157] + "…"
            L.append(f"| {e['case_id']} | {e['drawing']} | {e['rule_code']} | {e['expected_status']} | {e['predicted_status']} | {why} |")
        L.append("")
    L += ["", "## E3 · Safety, robustness and explainability properties", "", "| Property | Checks | Violations |", "|---|---|---|"]
    for k, v in res["E3_properties"]["checks"].items():
        L.append(f"| {k.replace('_', ' ')} | {v['checked']} | {len(v['violations'])} |")
    e4 = res.get("E4_active_learning") or {}
    L += ["", "## E4 · Progressive active learning (base paper Sec. III-C, without fine-tuning)", ""]
    if "skipped" in e4 or not e4:
        L.append(f"Skipped: {e4.get('skipped', 'not run')}")
    else:
        L += [f"Synthetic phrasing-variant set: {e4['pool']} pool clauses (reviewed by a simulated expert, {e4['batch']} per round) and "
              f"{e4['test']} test clauses never shown to the learner. Averaged over {e4['seeds']} seeds. The rule-based converter learns "
              "new words from each approved rule (no model weights change).", "",
              "| Strategy | F1 before | F1 after all rounds | Mean F1 over rounds | Rounds to 90 % of final | Reviewed drafts that needed correction |",
              "|---|---|---|---|---|---|"]
        names = {"paper_high_first": "Review High-confidence first (base paper)", "uncertainty_first": "Review Low-confidence first (ours)",
                 "random": "Random order"}
        for k, v in e4["strategies"].items():
            c = v["curve"]
            L.append(f"| {names.get(k, k)} | {fmt(c[0]['clause_f1'])} | {fmt(c[-1]['clause_f1'])} | {fmt(v['area_under_f1_curve'])} | "
                     f"{fmt(v['rounds_to_90pct_of_final'])} | {fmt(v['drafts_needing_correction'])} of {v['reviewed_total']} |")
        L += ["", "Clause F1 on the test clauses after each round:", "",
              "| Round | Reviewed | " + " | ".join(names.get(k, k) for k in e4["strategies"]) + " |",
              "|---|---|" + "---|" * len(e4["strategies"])]
        rounds = len(next(iter(e4["strategies"].values()))["curve"])
        for i in range(rounds):
            row = [str(i), str(next(iter(e4["strategies"].values()))["curve"][i]["reviewed"])]
            row += [fmt(v["curve"][i]["clause_f1"]) for v in e4["strategies"].values()]
            L.append("| " + " | ".join(row) + " |")
        b, a = e4["confidence_pools_before_learning"], e4["confidence_pools_after_learning_test"]
        L += ["", "Does the confidence estimate separate good drafts from bad ones? (exact-rule rate inside each pool)", "",
              "| When | High pool (n, exact) | Low pool (n, exact) |", "|---|---|---|",
              f"| Before learning, all clauses | {b['HIGH']['n']}, {fmt(b['HIGH']['exact_rate'])} | {b['LOW']['n']}, {fmt(b['LOW']['exact_rate'])} |",
              f"| After learning, test clauses | {a['HIGH']['n']}, {fmt(a['HIGH']['exact_rate'])} | {a['LOW']['n']}, {fmt(a['LOW']['exact_rate'])} |", ""]
        if e4["remaining_errors_after_learning"]:
            L.append("Errors left after learning from the whole pool:")
            for e in e4["remaining_errors_after_learning"]:
                L.append(f"- {e['id']} ({e['conf_pool']} pool): “{e['text']}” → predicted {e['predicted_params'] or 'nothing'}")
            L.append("")
        L += ["The simulated expert returns the reference annotation, so this measures how fast the converter can learn, "
              "not how accurate a real expert is. Real expert-reviewed clauses are needed before reporting it as a result.", ""]
    env = res.get("environment") or {}
    L += ["", "## Reproducibility", "",
          f"Python {env.get('python')} on {env.get('platform')} ({env.get('cpu_count')} CPUs). Packages: "
          + ", ".join(f"{k} {v}" for k, v in (env.get('packages') or {}).items() if v) + ".",
          f"Seeds: bootstrap {env.get('seeds', {}).get('bootstrap')} ({env.get('seeds', {}).get('bootstrap_samples')} resamples); "
          f"E4 seeds {env.get('seeds', {}).get('e4')}. No step uses the network unless an LLM key is configured.", "",
          "```bash", "cd backend && pip install -r requirements.txt", "python ../research/experiments/run_experiments.py", "```", "",
          "Input files (SHA-256, first 16 hex characters):", ""]
    for f, h in (res.get("datasets") or {}).items():
        L.append(f"- `{f}` `{h}`")
    L += ["", "## Honest limits", "",
          "- Case sets are hand-written from the rule text and synthetic drawings; none come from real approved plans.",
          "- Andhra Pradesh rules are transcribed from a secondary copy of G.O.Ms.No.119 and are marked NEEDS REVIEW; later amendments were not checked.",
          "- LLM baselines are reported only when a key was configured during the run.", ""]
    return "\n".join(L)


def main() -> None:
    res = {"generated_at": dt.datetime.now().isoformat(timespec="seconds"), "commit": git_commit(),
           "python": platform.python_version(), "rules": len(SPECS)}
    res["E1_extraction"] = e1_extraction()
    res["E2_checking"] = e2_checking()
    res["E3_properties"] = e3_properties()
    res["E4_active_learning"] = e4_active_learning()
    res["datasets"] = dataset_fingerprints()
    res["environment"] = environment()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.json").write_text(json.dumps(res, indent=1, default=str))
    (OUT / "RESULTS.md").write_text(markdown(res))
    print(markdown(res))


if __name__ == "__main__":
    main()
