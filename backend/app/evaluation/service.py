"""Evaluation service: dataset parsing/validation/versioning, prediction joining, metric
dispatch, live system evaluators, and bundled synthetic sample datasets."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import random
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.evaluation import metrics as M

BENCHMARK_DIR = Path(__file__).resolve().parent / "benchmarks"
CAD_BENCHMARK_DIR = BENCHMARK_DIR / "cad"

TASK_TYPES = ["classification", "multilabel", "regression", "detection", "segmentation",
              "retrieval", "compliance", "llm_answer", "cad_extraction", "rase_extraction"]

LIVE_EVALUATORS = {
    "cad_extraction": "Runs this application's DXF parser on each drawing and compares its output to the ground truth.",
    "compliance_engine": "Runs this application's deterministic rule engine on each case (or on a parsed drawing) and compares to the reference status.",
    "rag_retrieval": "Runs this application's regulatory search on each labelled question and checks which passages come back.",
    "rase_heuristic": "Converts each regulation clause into a RASE rule with the rule-based (non-LLM) baseline extractor.",
    "rase_llm": "Converts each regulation clause into a RASE rule with the configured LLM (needs GROQ_API_KEY or a local OpenAI-compatible server).",
    "llm_judge": "Baseline: asks the LLM to decide PASS / FAIL itself from the measurements and the rule text, to compare with the deterministic engine.",
}

TASK_DEFINITIONS: Dict[str, Dict[str, Any]] = {
    "classification": {
        "title": "Classification",
        "plain": "Each item gets one label. We compare the predicted label with the correct label.",
        "required": ["id", "y_true"], "prediction_fields": ["y_pred"], "optional": ["score", "scores", "split", "jurisdiction"],
        "example": {"id": "S001", "y_true": "non-compliant", "y_pred": "compliant", "score": 0.42},
    },
    "multilabel": {
        "title": "Multi-label classification",
        "plain": "Each item can have several labels at once (for example a room that is both 'habitable' and 'ventilated').",
        "required": ["id", "y_true"], "prediction_fields": ["y_pred"], "optional": ["split"],
        "example": {"id": "R1", "y_true": ["door", "window"], "y_pred": ["door"]},
    },
    "regression": {
        "title": "Numeric measurement (regression)",
        "plain": "Each item is a number, such as a room area. We measure how far the predicted number is from the real one.",
        "required": ["id", "y_true"], "prediction_fields": ["y_pred"], "optional": ["unit", "pred_unit", "group", "split"],
        "example": {"id": "plan_01:Kitchen", "y_true": 12.5, "y_pred": 12.1, "unit": "sqm"},
    },
    "detection": {
        "title": "Object detection",
        "plain": "Boxes drawn around building elements. A predicted box counts as correct when it overlaps the real box enough (IoU).",
        "required": ["image_id", "ground_truth"], "prediction_fields": ["predictions"], "optional": ["split"],
        "example": {"image_id": "sheet_1", "ground_truth": [{"label": "door", "bbox": [0, 0, 1, 2]}],
                    "predictions": [{"label": "door", "bbox": [0.1, 0, 1, 2], "score": 0.9}]},
    },
    "segmentation": {
        "title": "Region segmentation (polygons)",
        "plain": "Outlines of rooms or regions. We measure how much the predicted outline overlaps the real outline.",
        "required": ["id", "gt_polygon"], "prediction_fields": ["pred_polygon"], "optional": ["label", "split"],
        "example": {"id": "r1", "label": "bedroom", "gt_polygon": [[0, 0], [3, 0], [3, 3], [0, 3]],
                    "pred_polygon": [[0, 0], [3, 0], [3, 2.9], [0, 2.9]]},
    },
    "retrieval": {
        "title": "Regulation search (RAG retrieval)",
        "plain": "For each question we know which regulation passages are correct. We check whether search returns them near the top.",
        "required": ["query_id"], "prediction_fields": ["retrieved_ids"],
        "optional": ["relevant_ids", "relevant_clauses", "query", "cited_ids", "latency_ms", "jurisdiction"],
        "example": {"query_id": "Q1", "relevant_ids": ["c12"], "retrieved_ids": ["c3", "c12", "c9"], "latency_ms": 41},
    },
    "compliance": {
        "title": "Compliance decisions (rule engine)",
        "plain": "We compare the engine's PASS / FAIL / NOT DETECTED / NEEDS REVIEW / NOT APPLICABLE decision with an expert's decision. This is agreement, not 'model accuracy'.",
        "required": ["case_id", "rule_code", "expected_status"], "prediction_fields": ["predicted_status"],
        "optional": ["jurisdiction", "parameters", "context", "drawing_file"],
        "example": {"case_id": "C1", "rule_code": "UDCPR-CORR-01", "expected_status": "FAIL", "predicted_status": "FAIL"},
    },
    "llm_answer": {
        "title": "AI answer quality",
        "plain": "Checks AI answers against the retrieved evidence. Automated scores are simple word-overlap checks; human scores come from reviewers.",
        "required": ["id", "answer"], "prediction_fields": [],
        "optional": ["question", "evidence", "claims", "citations", "human_scores"],
        "example": {"id": "A1", "question": "Why did the setback fail?", "answer": "...", "evidence": ["..."],
                    "claims": [{"text": "front setback is 2 m", "supported": True}], "human_scores": {"groundedness": 4}},
    },
    "rase_extraction": {
        "title": "Regulation text to RASE rules",
        "plain": "Each item is one regulation sentence and the correct structured rule. We check how close an automatic converter gets.",
        "required": ["id", "text", "gold_rase"], "prediction_fields": ["pred_rase"], "optional": ["source", "split"],
        "example": {"id": "C1", "text": "The corridor shall not be less than 1.5 m wide.",
                    "gold_rase": {"requirements": [{"id": "R1", "param": "corridor_width_m", "op": ">=", "value": 1.5, "unit": "m"}]}},
    },
    "cad_extraction": {
        "title": "CAD drawing extraction benchmark",
        "plain": "Bundled drawings with known measurements. The app reads each drawing and we compare what it found with the truth.",
        "required": ["id", "drawing_file", "ground_truth"], "prediction_fields": [], "optional": ["rooms", "split"],
        "example": {"id": "plan_00", "drawing_file": "plan_00.dxf", "ground_truth": {"plot_area_sqm": 480}},
    },
}

METRIC_DEFINITIONS: Dict[str, str] = {
    "accuracy": "Out of all items, the share the system labelled correctly. Can look good even when a rare class is always missed.",
    "precision": "When the system says 'yes', how often it is right.",
    "recall": "Out of all real 'yes' items, how many the system found. Same as sensitivity.",
    "sensitivity": "Same as recall: how many real positives were caught.",
    "specificity": "Out of all real 'no' items, how many the system correctly said 'no' to.",
    "f1": "A single score that balances precision and recall (their harmonic mean).",
    "balanced_accuracy": "Average of recall for every class, so rare classes count as much as common ones.",
    "macro_f1": "F1 worked out for each class separately, then averaged equally.",
    "micro_f1": "F1 worked out after adding up every class's hits and misses together.",
    "weighted_f1": "F1 per class, averaged by how many real items each class has.",
    "roc_auc": "How well the scores rank real positives above real negatives (0.5 = guessing, 1.0 = perfect).",
    "pr_auc": "Area under the precision-recall curve (average precision). Useful when positives are rare.",
    "tp": "True positives: real 'yes' items the system said 'yes' to.",
    "tn": "True negatives: real 'no' items the system said 'no' to.",
    "fp": "False positives: real 'no' items the system wrongly said 'yes' to.",
    "fn": "False negatives: real 'yes' items the system missed.",
    "mae": "Mean absolute error: on average, how far off each number is (same unit as the data).",
    "mse": "Mean squared error: like MAE but big mistakes count much more.",
    "rmse": "Root mean squared error: MSE converted back to the data's unit.",
    "r2": "How much of the variation in real values the predictions explain (1.0 = perfect, 0 = no better than the average).",
    "mape": "Mean absolute percentage error. Only computed where the real value is not zero.",
    "mean_iou": "Intersection over Union: overlap area divided by combined area, averaged (1.0 = identical shapes).",
    "mean_dice": "Dice score: twice the overlap divided by the total area of both shapes.",
    "map_50": "Mean average precision with boxes counted as correct at 50% overlap.",
    "map_50_95": "Mean average precision averaged over overlap thresholds from 50% to 95% (stricter).",
    "recall_at_k": "Share of correct passages that appear in the top K search results.",
    "precision_at_k": "Share of the top K search results that are correct passages.",
    "mrr": "Mean reciprocal rank: 1 if the first result is correct, 1/2 if the second is, and so on, averaged.",
    "map": "Mean average precision over all questions: rewards putting every correct passage near the top.",
    "citation_accuracy": "Share of cited passages that are actually relevant.",
    "overall_agreement": "Share of cases where the rule engine's decision matches the reference decision.",
    "false_pass": "Cases the engine marked PASS when the reference says FAIL. The most dangerous error.",
    "false_fail": "Cases the engine marked FAIL when the reference says PASS.",
    "cohens_kappa": "Agreement corrected for chance (1.0 = perfect, 0 = no better than chance).",
    "text_similarity": "Word overlap between the produced rule and the correct rule, with a penalty when the number of clauses differs (as in the base paper).",
    "structural_similarity": "How similar the rule's structure is to the correct one: 1.0 = same tree, lower = more edits needed (as in the base paper).",
    "clause_f1": "Balance of precision and recall over rule clauses (a clause matches when its type, measured quantity and comparison agree).",
    "value_accuracy": "Of the matched clauses, the share whose number (threshold) is also correct.",
    "exact_rule_rate": "Share of rules that are completely correct and could be used as they are.",
    "valid_output_rate": "Share of outputs that are well-formed rules at all.",
}


# ---------------------------------------------------------------------------
# Parsing, validation, versioning
# ---------------------------------------------------------------------------


def _coerce_cell(v: str) -> Any:
    s = v.strip()
    if s == "":
        return None
    if s[0] in "[{":
        try:
            return json.loads(s)
        except json.JSONDecodeError:
            return s
    low = s.lower()
    if low in {"true", "false"}:
        return low == "true"
    try:
        f = float(s)
        return int(f) if f.is_integer() and "." not in s and "e" not in low else f
    except ValueError:
        return s


def parse_records(raw: bytes, filename: str) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Parse CSV or JSON bytes into records. Returns (records, metadata_from_file)."""
    name = (filename or "").lower()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("File must be UTF-8 encoded text (CSV or JSON).") from exc
    meta: Dict[str, Any] = {}
    if name.endswith(".json") or text.lstrip()[:1] in "[{":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON: {exc.msg} (line {exc.lineno}).") from exc
        if isinstance(data, dict):
            meta = {k: v for k, v in data.items() if k != "records"}
            data = data.get("records")
        if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
            raise ValueError("JSON must be a list of records, or an object with a 'records' list.")
        return data, meta
    if name.endswith(".csv") or "," in text.splitlines()[0]:
        reader = csv.DictReader(io.StringIO(text))
        if not reader.fieldnames:
            raise ValueError("CSV has no header row.")
        return [{k.strip(): _coerce_cell(v or "") for k, v in row.items() if k} for row in reader], meta
    raise ValueError("Unsupported file type. Upload a .csv or .json file.")


def record_id(task: str, r: Dict[str, Any]) -> Optional[str]:
    for k in ("id", "case_id", "query_id", "image_id"):
        if r.get(k) not in (None, ""):
            return str(r[k])
    return None


def checksum(records: Sequence[Dict[str, Any]]) -> str:
    return hashlib.sha256(json.dumps(records, sort_keys=True, default=str).encode()).hexdigest()


def quality_report(task: str, records: List[Dict[str, Any]]) -> Dict[str, Any]:
    spec = TASK_DEFINITIONS[task]
    issues: List[str] = []
    missing: Dict[str, int] = {}
    for f in spec["required"]:
        n = sum(1 for r in records if r.get(f) in (None, "", []))
        if n:
            missing[f] = n
    if missing:
        issues.append(f"Required fields missing in some records: {missing}")
    ids = [record_id(task, r) for r in records]
    dup = [i for i, c in Counter(ids).items() if i is not None and c > 1]
    if dup:
        issues.append(f"{len(dup)} duplicate record ids (first: {dup[:5]}).")
    no_id = sum(1 for i in ids if i is None)
    if no_id:
        issues.append(f"{no_id} records have no id.")

    splits = Counter(str(r.get("split") or "unassigned") for r in records)
    # leakage: identical content (ignoring id/split/prediction fields) appearing in more than one split
    leak_fields = set(spec["prediction_fields"]) | {"id", "case_id", "query_id", "image_id", "split"}
    seen: Dict[str, set] = defaultdict(set)
    for r in records:
        key = json.dumps({k: v for k, v in r.items() if k not in leak_fields}, sort_keys=True, default=str)
        seen[key].add(str(r.get("split") or "unassigned"))
    leaked = sum(1 for s in seen.values() if len(s) > 1 and ({"train", "test"} <= s or {"train", "validation"} <= s))
    if leaked:
        issues.append(f"Possible data leakage: {leaked} identical inputs appear in both training and evaluation splits.")
    # leakage through a shared source item (same drawing / project in train and test)
    gkey = detect_group_key(records)
    group_leaks: List[str] = []
    if gkey:
        gsplits: Dict[str, set] = defaultdict(set)
        for r in records:
            if r.get(gkey) not in (None, ""):
                gsplits[str(r[gkey])].add(str(r.get("split") or "unassigned"))
        group_leaks = sorted(g for g, s in gsplits.items() if "train" in s and ({"test", "validation"} & s))
        if group_leaks:
            issues.append(f"Data leakage: {len(group_leaks)} {gkey} value(s) appear in training and in validation/test "
                          f"(first: {group_leaks[:3]}). Split by {gkey}, not by row.")

    label_dist: Dict[str, int] = {}
    if task in {"classification"}:
        label_dist = dict(Counter(str(r.get("y_true")) for r in records))
        if len(label_dist) == 1:
            issues.append("Only one class is present in the ground truth; most classification metrics will be undefined.")
        if label_dist and min(label_dist.values()) / max(sum(label_dist.values()), 1) < 0.1:
            issues.append("Strong class imbalance: report balanced accuracy and per-class recall, not only accuracy.")
    if task == "compliance":
        label_dist = dict(Counter(str(r.get("expected_status")) for r in records))
    has_predictions = bool(spec["prediction_fields"]) and all(
        any(r.get(f) not in (None, "") for f in spec["prediction_fields"]) for r in records
    ) if records else False
    return {
        "record_count": len(records),
        "split_counts": dict(splits),
        "label_distribution": label_dist,
        "missing_required": missing,
        "duplicate_ids": len(dup),
        "leakage_suspects": leaked,
        "group_key": gkey,
        "group_leakage": len(group_leaks),
        "has_embedded_predictions": has_predictions,
        "issues": issues,
        "ok": not missing and not dup and not leaked and not group_leaks,
    }


# Fields that identify one source item (a drawing, a project). Records sharing a value must stay in
# one split, otherwise the same drawing is "seen" in training and "tested" again.
GROUP_KEYS = ("drawing_file", "drawing_id", "group_id", "source_file", "project_id", "plan_id")


def detect_group_key(records: List[Dict[str, Any]]) -> Optional[str]:
    for k in GROUP_KEYS:
        vals = [r.get(k) for r in records if r.get(k) not in (None, "")]
        if vals and len(set(map(str, vals))) < len(vals):
            return k
    return None


def is_held_out_test(records: Sequence[Dict[str, Any]]) -> bool:
    return bool(records) and all(str(r.get("split") or "") == "test" for r in records)


def assign_splits(
    records: List[Dict[str, Any]], *, train: float, validation: float, test: float, seed: int, stratify_by: Optional[str],
    group_by: Optional[str] = "auto",
) -> List[Dict[str, Any]]:
    total = train + validation + test
    if total <= 0:
        raise ValueError("Split ratios must add up to more than zero.")
    train, validation = train / total, validation / total
    rng = random.Random(seed)
    gkey = detect_group_key(records) if group_by == "auto" else (group_by or None)
    if gkey:
        # whole groups (e.g. every case of one drawing) go to the same split
        members: Dict[str, List[int]] = defaultdict(list)
        for i, r in enumerate(records):
            members[str(r.get(gkey) if r.get(gkey) not in (None, "") else f"__row{i}")].append(i)
        gids = sorted(members)
        rng.shuffle(gids)
        n = len(records)
        out = [dict(r) for r in records]
        done = 0
        for g in gids:
            frac = done / n
            name = "train" if frac < train else ("validation" if frac < train + validation else "test")
            for i in members[g]:
                out[i]["split"] = name
                out[i]["split_group"] = f"{gkey}={g}" if not g.startswith("__row") else None
            done += len(members[g])
        return out
    groups: Dict[str, List[int]] = defaultdict(list)
    for i, r in enumerate(records):
        groups[str(r.get(stratify_by)) if stratify_by else "_all"].append(i)
    out = [dict(r) for r in records]
    for idxs in groups.values():
        rng.shuffle(idxs)
        n = len(idxs)
        n_tr = int(round(n * train))
        n_va = int(round(n * validation))
        for j, i in enumerate(idxs):
            out[i]["split"] = "train" if j < n_tr else ("validation" if j < n_tr + n_va else "test")
    return out


def merge_predictions(task: str, records: List[Dict[str, Any]], preds: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[str]]:
    fields = TASK_DEFINITIONS[task]["prediction_fields"] + ["score", "scores", "pred_unit", "latency_ms", "cited_ids"]
    by_id = {record_id(task, p): p for p in preds if record_id(task, p) is not None}
    merged, warnings, missing = [], [], 0
    for r in records:
        rid = record_id(task, r)
        p = by_id.get(rid)
        m = dict(r)
        if p is None:
            missing += 1
        else:
            for f in fields:
                if f in p:
                    m[f] = p[f]
        merged.append(m)
    extra = len(set(by_id) - {record_id(task, r) for r in records})
    if missing:
        warnings.append(f"{missing} ground-truth records had no matching prediction (matched by id).")
    if extra:
        warnings.append(f"{extra} predictions did not match any ground-truth record and were ignored.")
    return merged, warnings


# ---------------------------------------------------------------------------
# Metric dispatch for uploaded predictions
# ---------------------------------------------------------------------------


def compute_uploaded(task: str, records: List[Dict[str, Any]], config: Dict[str, Any]) -> Dict[str, Any]:
    pf = TASK_DEFINITIONS[task]["prediction_fields"]
    usable = [r for r in records if not pf or any(r.get(f) not in (None, "") for f in pf)]
    dropped = len(records) - len(usable)
    if task == "classification":
        scores = [r.get("scores") if r.get("scores") is not None else r.get("score") for r in usable]
        res = M.classification_metrics([r["y_true"] for r in usable], [r["y_pred"] for r in usable],
                                       labels=config.get("labels"), positive_label=config.get("positive_label"),
                                       scores=scores if any(s is not None for s in scores) else None)
    elif task == "multilabel":
        res = M.multilabel_metrics([r["y_true"] or [] for r in usable], [r["y_pred"] or [] for r in usable])
    elif task == "regression":
        res = M.regression_metrics([r.get("y_true") for r in usable], [r.get("y_pred") for r in usable],
                                   true_units=[r.get("unit") for r in usable],
                                   pred_units=[r.get("pred_unit") or r.get("unit") for r in usable],
                                   target_unit=config.get("unit"), groups=[r.get("group") for r in usable])
    elif task == "detection":
        res = M.detection_metrics(usable, iou_threshold=float(config.get("iou_threshold", 0.5)))
    elif task == "segmentation":
        res = M.segmentation_metrics(records, iou_threshold=float(config.get("iou_threshold", 0.5)))
        dropped = 0
    elif task == "retrieval":
        res = M.retrieval_metrics(usable, ks=tuple(config.get("k_values") or (1, 3, 5, 10)))
    elif task == "compliance":
        res = M.compliance_decision_metrics(usable)
    elif task == "llm_answer":
        res = M.llm_answer_metrics(records)
        dropped = 0
    elif task == "rase_extraction":
        from app.rase_extraction.metrics import rase_extraction_metrics
        res = rase_extraction_metrics(records)
        dropped = 0
    else:
        raise ValueError(f"Task '{task}' needs a live evaluator, not uploaded predictions.")
    if dropped:
        res["warnings"].insert(0, f"{dropped} records had no prediction and were excluded from the metrics.")
    return res


# ---------------------------------------------------------------------------
# Live evaluators: predictions are produced now by this application's code
# ---------------------------------------------------------------------------


def _safe_benchmark_path(fname: str) -> Path:
    p = (CAD_BENCHMARK_DIR / Path(str(fname)).name).resolve()
    if p.parent != CAD_BENCHMARK_DIR.resolve() or not p.is_file():
        raise ValueError(f"Drawing '{fname}' is not one of the bundled benchmark drawings.")
    return p


def _parse_drawing(fname: str):
    from app.cad.dxf_parser import parse_dxf_file
    return parse_dxf_file(_safe_benchmark_path(fname))


def _params_from_parsed(parsed) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    for k, v in (parsed.extracted_parameters or {}).items():
        if v.get("value_numeric") is None:
            continue
        out[k] = {"value": float(v["value_numeric"]), "unit": v.get("unit") or "", "confidence": float(v.get("confidence", 0.0)),
                  "is_verified": False, "conflict": False, "source": v.get("source")}
    return out


def live_cad_extraction(records: List[Dict[str, Any]], config: Dict[str, Any]) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    reg_true, reg_pred, reg_group = [], [], []
    seg_records: List[Dict[str, Any]] = []
    det_records: List[Dict[str, Any]] = []
    cls_true, cls_pred = [], []
    preds_out: List[Dict[str, Any]] = []
    warnings: List[str] = []
    missing_params: Counter = Counter()
    failures = 0
    for r in records:
        try:
            parsed = _parse_drawing(r["drawing_file"])
        except Exception as exc:  # parser failure counts against the system, it is not hidden
            failures += 1
            warnings.append(f"{r.get('id')}: drawing could not be parsed ({exc}).")
            continue
        found = {k: v["value_numeric"] for k, v in (parsed.extracted_parameters or {}).items()}
        for key, truth in (r.get("ground_truth") or {}).items():
            reg_group.append(key)
            reg_true.append(truth)
            if key in found:
                reg_pred.append(found[key])
            else:
                reg_pred.append(None)
                missing_params[key] += 1
        p_rooms = [pr for pr in (parsed.rooms or []) if pr.get("polygon_points")]
        from shapely.geometry import Polygon
        for gt in r.get("rooms") or []:
            g = Polygon(gt["polygon"])
            best, best_iou = None, 0.0
            for pr in p_rooms:
                try:
                    q = Polygon([[float(x), float(y)] for x, y in pr["polygon_points"]])
                    iou = g.intersection(q).area / g.union(q).area if g.union(q).area else 0.0
                except Exception:
                    continue
                if iou > best_iou:
                    best, best_iou = pr, iou
            seg_records.append({"id": f"{r['id']}:{gt['label']}", "label": gt["room_type"], "gt_polygon": gt["polygon"],
                                "pred_polygon": [[float(x), float(y)] for x, y in best["polygon_points"]] if best else None})
            cls_true.append(gt["room_type"])
            cls_pred.append(best.get("room_type", "unrecognised") if best and best_iou >= 0.5 else "not_found")
        det_records.append({
            "image_id": r["id"],
            "ground_truth": [{"label": gt["room_type"], "bbox": _bbox(gt["polygon"])} for gt in r.get("rooms") or []],
            "predictions": [{"label": pr.get("room_type", "unclassified"),
                             "bbox": _bbox([[float(x), float(y)] for x, y in pr["polygon_points"]]),
                             "score": float(pr.get("confidence", 0.0))} for pr in p_rooms],
        })
        preds_out.append({"id": r["id"], "units_detected": parsed.units, "is_calibrated": parsed.is_calibrated,
                          "extracted_parameters": {k: round(float(v), 4) for k, v in found.items() if v is not None},
                          "rooms": [{"name": pr.get("name"), "room_type": pr.get("room_type"), "confidence": pr.get("confidence")} for pr in p_rooms],
                          "parser_warnings": list(parsed.warnings or [])})
    if missing_params:
        warnings.append("Parameters the parser did not extract (counted as missing, excluded from error averages): "
                        + ", ".join(f"{k} x{v}" for k, v in sorted(missing_params.items())))
    reg = M.regression_metrics(reg_true, reg_pred, groups=reg_group)
    total_expected = len(reg_true)
    extracted = sum(1 for p in reg_pred if p is not None)
    reg["metrics"]["parameter_extraction_rate"] = M._round(M._safe_div(extracted, total_expected))
    result = {
        "task": "cad_extraction",
        "sample_count": len(records),
        "config": {"drawings": len(records), "room_match": "best IoU polygon; room type counted only if IoU >= 0.5",
                   "parser": "app.cad.dxf_parser.parse_dxf_file"},
        "metrics": {
            "drawings_parsed": len(records) - failures,
            "parse_failures": failures,
            "parameter_extraction_rate": reg["metrics"]["parameter_extraction_rate"],
            "parameter_mae": reg["metrics"]["mae"],
            "parameter_rmse": reg["metrics"]["rmse"],
        },
        "sections": {
            "parameters": reg,
            "room_segmentation": M.segmentation_metrics(seg_records),
            "room_detection": M.detection_metrics(det_records),
            "room_type_classification": M.classification_metrics(cls_true, cls_pred) if cls_true else None,
        },
        "curves": {},
        "warnings": warnings,
    }
    seg = result["sections"]["room_segmentation"]["metrics"]
    result["metrics"]["room_mean_iou"] = seg["mean_iou"]
    result["metrics"]["room_mean_dice"] = seg["mean_dice"]
    det = result["sections"]["room_detection"]["metrics"]
    result["metrics"]["room_map_50"] = det["map_50"]
    if result["sections"]["room_type_classification"]:
        result["metrics"]["room_type_macro_f1"] = result["sections"]["room_type_classification"]["metrics"]["macro_f1"]
    return result, preds_out


def _bbox(poly: Sequence[Sequence[float]]) -> List[float]:
    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    return [min(xs), min(ys), max(xs), max(ys)]


def live_compliance(db: Session, records: List[Dict[str, Any]], config: Dict[str, Any]) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    from app.compliance.engine import evaluate_rule_spec, rule_to_spec
    from app.models.compliance import ComplianceRule

    rule_cache: Dict[str, Any] = {}
    parsed_cache: Dict[str, Dict[str, Dict[str, Any]]] = {}
    scored, preds, warnings = [], [], []
    for r in records:
        code = r.get("rule_code")
        if code not in rule_cache:
            rule = db.scalar(select(ComplianceRule).where(ComplianceRule.rule_code == code))
            rule_cache[code] = rule_to_spec(rule) if rule else None
        spec = rule_cache[code]
        if spec is None:
            warnings.append(f"{r.get('case_id')}: rule '{code}' does not exist in this database; case skipped.")
            continue
        if r.get("drawing_file"):
            fname = r["drawing_file"]
            if fname not in parsed_cache:
                try:
                    parsed_cache[fname] = _params_from_parsed(_parse_drawing(fname))
                except Exception as exc:
                    parsed_cache[fname] = {}
                    warnings.append(f"{fname}: could not be parsed ({exc}).")
            params = parsed_cache[fname]
        else:
            params = r.get("parameters") or {}
        ev = evaluate_rule_spec(spec, params, r.get("context") or {"building_category": "Residential"})
        row = {**{k: r.get(k) for k in ("case_id", "rule_code", "jurisdiction", "expected_status")},
               "predicted_status": ev["status"], "measured_value": ev["measured_value"],
               "rule_verification_status": spec["verification_status"], "rule_version": spec["version"]}
        scored.append(row)
        preds.append({**row, "description": ev["description"]})
    res = M.compliance_decision_metrics(scored)
    unverified = sorted({p["rule_code"] for p in preds if p["rule_verification_status"] != "VERIFIED"})
    if unverified:
        res["warnings"].append(f"Rules evaluated here are not source-verified yet: {unverified}.")
    res["warnings"] = warnings + res["warnings"]
    return res, preds


def live_rag(db: Session, records: List[Dict[str, Any]], config: Dict[str, Any]) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    from app.models.compliance import RegulationChunk
    from app.rag.rag_service import search_regulatory_passages

    k_max = max(config.get("k_values") or (1, 3, 5, 10))
    chunks = db.scalars(select(RegulationChunk)).all()
    rows, preds, warnings = [], [], []
    for r in records:
        rel_ids = [str(x) for x in (r.get("relevant_ids") or [])]
        for clause in r.get("relevant_clauses") or []:
            rel_ids += [str(c.id) for c in chunks if clause and clause in (c.content or "")]
        rel_ids = list(dict.fromkeys(rel_ids))
        t0 = time.perf_counter()
        res = search_regulatory_passages(db, query=r.get("query") or "", jurisdiction=r.get("jurisdiction"), top_k=k_max, min_score=0.0)
        latency = (time.perf_counter() - t0) * 1000.0
        retrieved = list(dict.fromkeys(str(x["chunk_id"]) for x in res.get("results", [])))
        rows.append({"query_id": r.get("query_id"), "relevant_ids": rel_ids, "retrieved_ids": retrieved,
                     "latency_ms": latency, "cited_ids": retrieved[:2] if retrieved else None})
        preds.append({"query_id": r.get("query_id"), "query": r.get("query"), "retrieved_ids": retrieved,
                      "relevant_ids": rel_ids, "latency_ms": round(latency, 2), "evidence_found": res.get("evidence_found")})
    out = M.retrieval_metrics(rows, ks=tuple(config.get("k_values") or (1, 3, 5, 10)))
    out["config"]["corpus_chunks"] = len(chunks)
    out["config"]["citation_rule"] = "the top-2 retrieved passages are treated as the passages the assistant would cite"
    small = [k for k in out["config"]["k_values"] if k >= len(chunks)]
    if small:
        warnings.append(f"The indexed corpus has only {len(chunks)} passages, so Recall@K for K in {small} is not informative.")
    out["warnings"] = warnings + out["warnings"]
    return out, preds


# ---------------------------------------------------------------------------
# Bundled synthetic samples
# ---------------------------------------------------------------------------

def live_rase(records: List[Dict[str, Any]], config: Dict[str, Any], *, use_llm: bool) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    from app.rase_extraction.heuristic import extract as heuristic_extract
    from app.rase_extraction.llm import extract_with_llm, llm_available
    from app.rase_extraction.metrics import rase_extraction_metrics

    if use_llm and not llm_available()["available"]:
        raise ValueError(llm_available()["reason"] + " The LLM extractor cannot run; nothing was scored.")
    rows, preds = [], []
    latencies: List[float] = []
    for r in records:
        t0 = time.perf_counter()
        if use_llm:
            out = extract_with_llm(r.get("text") or "")
            pred, valid, notes = out["rase"], out["valid"], out["errors"]
        else:
            out = heuristic_extract(r.get("text") or "")
            pred, valid, notes = out["rase"], True, out["unmapped"]
        latencies.append((time.perf_counter() - t0) * 1000.0)
        rows.append({**r, "pred_rase": pred, "valid": valid})
        preds.append({"id": r.get("id"), "text": r.get("text"), "pred_rase": pred, "valid": valid, "notes": notes})
    res = rase_extraction_metrics(rows)
    res["metrics"]["latency_mean_ms"] = round(sum(latencies) / len(latencies), 2) if latencies else None
    splits = {str(r.get("split") or "") for r in records}
    if "development" in splits:
        res["warnings"].append("These records are a DEVELOPMENT split: the rule-based extractor was tuned on them, so its score is optimistic. Use held-out 'test' clauses for reported results.")
    return res, preds


def live_llm_judge(db: Session, records: List[Dict[str, Any]], config: Dict[str, Any]) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """Baseline: the LLM decides compliance itself. Same cases as the compliance evaluator."""
    from app.compliance.engine import rule_to_spec
    from app.models.compliance import ComplianceRule
    from app.rase_extraction.llm import llm_available
    from app.services.groq_service import generate_groq_response

    status = llm_available()
    if not status["available"] or status["provider"] != "groq":
        raise ValueError((status["reason"] or "The LLM judge currently uses the Groq provider.") + " Nothing was scored.")
    system = ("You are checking a building against ONE rule. Answer with exactly one word: PASS, FAIL, "
              "NOT DETECTED (if a needed value is missing), NEEDS REVIEW (if values are uncertain) or NOT APPLICABLE.")
    scored, preds = [], []
    cache: Dict[str, Any] = {}
    for r in records:
        code = r.get("rule_code")
        if code not in cache:
            rule = db.scalar(select(ComplianceRule).where(ComplianceRule.rule_code == code))
            cache[code] = rule_to_spec(rule) if rule else None
        spec = cache[code]
        if spec is None:
            continue
        params = r.get("parameters") or {}
        if r.get("drawing_file") and not params:
            try:
                params = _params_from_parsed(_parse_drawing(r["drawing_file"]))
            except Exception:
                params = {}
        prompt = (f"Rule: {spec['name']} ({spec['source_document']} {spec['clause_ref']}). "
                  f"Structured rule: {json.dumps(spec.get('rase') or {'param': spec['parameter_key'], 'op': spec['operator'], 'value': spec['threshold_value'], 'unit': spec['unit'], 'applicability': spec['applicability_conditions']})}\n"
                  f"Project context: {json.dumps(r.get('context') or {})}\nMeasured values: {json.dumps(params)}")
        res = generate_groq_response(system_prompt=system, user_prompt=prompt, temperature=0.0, max_tokens=8)
        raw = (res.get("content") or "").upper()
        pred = next((s for s in ["NOT APPLICABLE", "NOT DETECTED", "NEEDS REVIEW", "PASS", "FAIL"] if s in raw), "UNPARSEABLE")
        row = {"case_id": r.get("case_id"), "rule_code": code, "jurisdiction": r.get("jurisdiction"),
               "expected_status": r.get("expected_status"), "predicted_status": pred}
        scored.append(row)
        preds.append({**row, "raw": res.get("content")})
    out = M.compliance_decision_metrics(scored)
    out["config"]["system"] = f"LLM-only judge ({status['model']}), temperature 0"
    return out, preds


SAMPLE_FILES = [
    ("cad_extraction_benchmark.json", "cad_extraction"),
    ("compliance_unit_cases.json", "compliance"),
    ("compliance_end_to_end_cases.json", "compliance"),
    ("compliance_ap_cases.json", "compliance"),
    ("rag_retrieval_queries.json", "retrieval"),
    ("classification_example.json", "classification"),
    ("regression_example.csv", "regression"),
    ("rase_extraction_reference.json", "rase_extraction"),
]


def load_sample(fname: str) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    path = BENCHMARK_DIR / fname
    return parse_records(path.read_bytes(), path.name)
