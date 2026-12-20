"""Evaluation metrics computed only from real ground truth and real predictions.

Conventions used everywhere in this module:

* A metric that cannot be computed (no samples, zero denominator, a class that
  never occurs, missing scores, ...) is returned as ``None`` and a human-readable
  reason is added to ``warnings``. The UI renders ``None`` as "Not enough data".
  Nothing is ever replaced with 0 or 1 to make a dashboard look complete.
* Every result carries ``sample_count`` and the exact configuration used
  (positive class, averaging, IoU threshold, K values) so that the number can be
  reproduced from the stored dataset version.
"""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np

from app.core.units import convert as convert_unit

MAX_CURVE_POINTS = 200


def _safe_div(num: float, den: float) -> Optional[float]:
    if den == 0:
        return None
    return float(num) / float(den)


def _round(v: Optional[float], nd: int = 6) -> Optional[float]:
    if v is None:
        return None
    if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
        return None
    return round(float(v), nd)


def _downsample(xs: Sequence[float], ys: Sequence[float], n: int = MAX_CURVE_POINTS) -> List[Dict[str, float]]:
    if len(xs) == 0:
        return []
    idx = np.unique(np.linspace(0, len(xs) - 1, num=min(n, len(xs))).astype(int))
    return [{"x": _round(float(xs[i]), 5), "y": _round(float(ys[i]), 5)} for i in idx]


def _f1(p: Optional[float], r: Optional[float]) -> Optional[float]:
    if p is None or r is None:
        return None
    if p + r == 0:
        return 0.0
    return 2 * p * r / (p + r)


def _label_key(v: Any) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


# ---------------------------------------------------------------------------
# Classification (binary & multiclass) and multilabel
# ---------------------------------------------------------------------------

_POSITIVE_HINTS = ("1", "true", "yes", "positive", "fail", "non-compliant", "noncompliant")


def classification_metrics(
    y_true: Sequence[Any],
    y_pred: Sequence[Any],
    *,
    labels: Optional[Sequence[Any]] = None,
    positive_label: Optional[Any] = None,
    scores: Optional[Sequence[Any]] = None,
) -> Dict[str, Any]:
    """Binary / multiclass metrics from paired labels.

    ``scores`` may be a list of floats (probability of the positive class, binary
    only) or a list of ``{label: probability}`` dicts (multiclass, one-vs-rest).
    """
    warnings: List[str] = []
    if len(y_true) != len(y_pred):
        raise ValueError("y_true and y_pred must have the same length")
    n = len(y_true)
    yt = [_label_key(v) for v in y_true]
    yp = [_label_key(v) for v in y_pred]

    if labels:
        label_list = [_label_key(v) for v in labels]
        unknown = sorted(set(yt + yp) - set(label_list))
        if unknown:
            warnings.append(f"Labels not in the configured label set were found and added: {unknown}")
            label_list += unknown
    else:
        label_list = sorted(set(yt) | set(yp))

    k = len(label_list)
    index = {lab: i for i, lab in enumerate(label_list)}
    cm = np.zeros((k, k), dtype=int)
    for t, p in zip(yt, yp):
        cm[index[t], index[p]] += 1

    is_binary = k == 2
    pos: Optional[str] = None
    if is_binary:
        if positive_label is not None:
            pos = _label_key(positive_label)
            if pos not in index:
                warnings.append(f"Configured positive class '{pos}' does not occur; using '{label_list[-1]}'.")
                pos = None
        if pos is None:
            hinted = [lab for lab in label_list if lab.lower() in _POSITIVE_HINTS]
            pos = hinted[0] if hinted else label_list[-1]
            warnings.append(f"Positive class not configured; '{pos}' was used as the positive class.")
    elif k == 1:
        warnings.append("Only one class occurs in labels and predictions; most metrics are undefined.")

    per_class: Dict[str, Dict[str, Any]] = {}
    total = cm.sum()
    for lab, i in index.items():
        tp = int(cm[i, i])
        fp = int(cm[:, i].sum() - tp)
        fn = int(cm[i, :].sum() - tp)
        tn = int(total - tp - fp - fn)
        precision = _safe_div(tp, tp + fp)
        recall = _safe_div(tp, tp + fn)
        specificity = _safe_div(tn, tn + fp)
        per_class[lab] = {
            "tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "support": int(cm[i, :].sum()),
            "precision": _round(precision),
            "recall": _round(recall),
            "specificity": _round(specificity),
            "f1": _round(_f1(precision, recall)),
        }

    accuracy = _safe_div(int(np.trace(cm)), int(total))

    present = [lab for lab in label_list if per_class[lab]["support"] > 0]
    recalls = [per_class[lab]["recall"] for lab in present if per_class[lab]["recall"] is not None]
    balanced_accuracy = float(np.mean(recalls)) if recalls else None

    f1s = [per_class[lab]["f1"] for lab in label_list]
    defined_f1 = [f for f in f1s if f is not None]
    if len(defined_f1) < len(f1s):
        undefined = [lab for lab in label_list if per_class[lab]["f1"] is None]
        warnings.append(f"F1 is undefined for classes with no true or predicted samples: {undefined}; excluded from macro average.")
    macro_f1 = float(np.mean(defined_f1)) if defined_f1 else None

    tp_sum = sum(per_class[lab]["tp"] for lab in label_list)
    fp_sum = sum(per_class[lab]["fp"] for lab in label_list)
    fn_sum = sum(per_class[lab]["fn"] for lab in label_list)
    micro_p = _safe_div(tp_sum, tp_sum + fp_sum)
    micro_r = _safe_div(tp_sum, tp_sum + fn_sum)
    micro_f1 = _f1(micro_p, micro_r)

    supports = np.array([per_class[lab]["support"] for lab in label_list], dtype=float)
    if supports.sum() > 0:
        weighted_terms = [(per_class[lab]["f1"] or 0.0) * per_class[lab]["support"] for lab in label_list]
        weighted_f1 = float(sum(weighted_terms) / supports.sum())
    else:
        weighted_f1 = None

    metrics: Dict[str, Any] = {
        "accuracy": _round(accuracy),
        "balanced_accuracy": _round(balanced_accuracy),
        "macro_f1": _round(macro_f1),
        "micro_f1": _round(micro_f1),
        "weighted_f1": _round(weighted_f1),
        "macro_precision": _round(_mean_defined(per_class[lab]["precision"] for lab in label_list)),
        "macro_recall": _round(_mean_defined(per_class[lab]["recall"] for lab in label_list)),
    }

    if is_binary and pos is not None:
        pc = per_class[pos]
        metrics.update({
            "tp": pc["tp"], "tn": pc["tn"], "fp": pc["fp"], "fn": pc["fn"],
            "precision": pc["precision"],
            "recall": pc["recall"],
            "sensitivity": pc["recall"],
            "specificity": pc["specificity"],
            "f1": pc["f1"],
        })

    curves: Dict[str, Any] = {}
    if scores is not None and any(s is not None for s in scores):
        auc_metrics, auc_curves, auc_warn = _score_metrics(yt, scores, label_list, pos if is_binary else None)
        metrics.update(auc_metrics)
        curves.update(auc_curves)
        warnings.extend(auc_warn)
    else:
        metrics["roc_auc"] = None
        metrics["pr_auc"] = None
        warnings.append("ROC-AUC and PR-AUC need prediction scores (probabilities); none were provided.")

    return {
        "task": "classification",
        "sample_count": n,
        "config": {
            "labels": label_list,
            "positive_label": pos,
            "averaging": "macro, micro and support-weighted F1 are all reported",
            "mode": "binary" if is_binary else "multiclass",
        },
        "metrics": metrics,
        "per_class": per_class,
        "confusion_matrix": {"labels": label_list, "matrix": cm.tolist()},
        "curves": curves,
        "warnings": warnings,
    }


def _mean_defined(values: Iterable[Optional[float]]) -> Optional[float]:
    vals = [v for v in values if v is not None]
    return float(np.mean(vals)) if vals else None


def _score_metrics(
    yt: List[str], scores: Sequence[Any], label_list: List[str], pos: Optional[str]
) -> Tuple[Dict[str, Any], Dict[str, Any], List[str]]:
    from sklearn.metrics import average_precision_score, precision_recall_curve, roc_auc_score, roc_curve

    warnings: List[str] = []
    out: Dict[str, Any] = {"roc_auc": None, "pr_auc": None}
    curves: Dict[str, Any] = {}

    if pos is not None:
        pairs = [(t, s) for t, s in zip(yt, scores) if s is not None and not isinstance(s, dict)]
        dict_pairs = [(t, s.get(pos)) for t, s in zip(yt, scores) if isinstance(s, dict) and s.get(pos) is not None]
        pairs = pairs + dict_pairs
        if len(pairs) < len(yt):
            warnings.append(f"{len(yt) - len(pairs)} samples had no usable score and were excluded from ROC/PR analysis.")
        if not pairs:
            warnings.append("No usable scores for ROC/PR analysis.")
            return out, curves, warnings
        y_bin = np.array([1 if t == pos else 0 for t, _ in pairs])
        s_arr = np.array([float(s) for _, s in pairs])
        if y_bin.min() == y_bin.max():
            warnings.append("ROC-AUC and PR-AUC are undefined because only one class occurs among scored samples.")
            return out, curves, warnings
        out["roc_auc"] = _round(roc_auc_score(y_bin, s_arr))
        out["pr_auc"] = _round(average_precision_score(y_bin, s_arr))
        fpr, tpr, _ = roc_curve(y_bin, s_arr)
        prec, rec, _ = precision_recall_curve(y_bin, s_arr)
        curves["roc"] = _downsample(fpr, tpr)
        curves["pr"] = _downsample(rec[::-1], prec[::-1])
        return out, curves, warnings

    # Multiclass one-vs-rest: needs per-class score dicts
    rows = [(t, s) for t, s in zip(yt, scores) if isinstance(s, dict)]
    if len(rows) < len(yt):
        warnings.append("Multiclass ROC/PR needs a score for every class on every sample; incomplete rows were excluded.")
    rows = [(t, s) for t, s in rows if all(lab in s for lab in label_list)]
    if not rows:
        return out, curves, warnings
    y = np.array([label_list.index(t) for t, _ in rows])
    s = np.array([[float(r[lab]) for lab in label_list] for _, r in rows])
    aucs, aps = [], []
    for i, lab in enumerate(label_list):
        yb = (y == i).astype(int)
        if yb.min() == yb.max():
            warnings.append(f"Class '{lab}' has only one outcome among scored samples; excluded from macro AUC.")
            continue
        aucs.append(roc_auc_score(yb, s[:, i]))
        aps.append(average_precision_score(yb, s[:, i]))
    out["roc_auc"] = _round(float(np.mean(aucs))) if aucs else None
    out["pr_auc"] = _round(float(np.mean(aps))) if aps else None
    out["auc_averaging"] = "macro one-vs-rest"
    return out, curves, warnings


def multilabel_metrics(y_true: Sequence[Sequence[Any]], y_pred: Sequence[Sequence[Any]]) -> Dict[str, Any]:
    warnings: List[str] = []
    yt = [set(_label_key(v) for v in (row or [])) for row in y_true]
    yp = [set(_label_key(v) for v in (row or [])) for row in y_pred]
    labels = sorted(set().union(*yt, *yp)) if yt else []
    per_label: Dict[str, Dict[str, Any]] = {}
    tp_s = fp_s = fn_s = 0
    for lab in labels:
        tp = sum(1 for t, p in zip(yt, yp) if lab in t and lab in p)
        fp = sum(1 for t, p in zip(yt, yp) if lab not in t and lab in p)
        fn = sum(1 for t, p in zip(yt, yp) if lab in t and lab not in p)
        tn = len(yt) - tp - fp - fn
        p_ = _safe_div(tp, tp + fp)
        r_ = _safe_div(tp, tp + fn)
        per_label[lab] = {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "support": tp + fn,
                          "precision": _round(p_), "recall": _round(r_), "f1": _round(_f1(p_, r_))}
        tp_s, fp_s, fn_s = tp_s + tp, fp_s + fp, fn_s + fn
    n = len(yt)
    subset_acc = _safe_div(sum(1 for t, p in zip(yt, yp) if t == p), n)
    hamming = _safe_div(sum(len(t ^ p) for t, p in zip(yt, yp)), n * len(labels)) if labels else None
    micro_f1 = _f1(_safe_div(tp_s, tp_s + fp_s), _safe_div(tp_s, tp_s + fn_s))
    supports = sum(v["support"] for v in per_label.values())
    weighted = (
        sum((v["f1"] or 0.0) * v["support"] for v in per_label.values()) / supports if supports else None
    )
    return {
        "task": "multilabel",
        "sample_count": n,
        "config": {"labels": labels, "averaging": "per-label binary relevance"},
        "metrics": {
            "subset_accuracy": _round(subset_acc),
            "hamming_loss": _round(hamming),
            "micro_f1": _round(micro_f1),
            "macro_f1": _round(_mean_defined(v["f1"] for v in per_label.values())),
            "weighted_f1": _round(weighted),
        },
        "per_class": per_label,
        "curves": {},
        "warnings": warnings,
    }


# ---------------------------------------------------------------------------
# Regression (numeric building parameters)
# ---------------------------------------------------------------------------


def regression_metrics(
    y_true: Sequence[Any],
    y_pred: Sequence[Any],
    *,
    true_units: Optional[Sequence[Optional[str]]] = None,
    pred_units: Optional[Sequence[Optional[str]]] = None,
    target_unit: Optional[str] = None,
    groups: Optional[Sequence[Optional[str]]] = None,
) -> Dict[str, Any]:
    warnings: List[str] = []
    pairs: List[Tuple[float, float, Optional[str]]] = []
    skipped_missing = skipped_units = 0
    for i, (t, p) in enumerate(zip(y_true, y_pred)):
        if t is None or p is None or (isinstance(t, str) and t.strip() == "") or (isinstance(p, str) and p.strip() == ""):
            skipped_missing += 1
            continue
        try:
            tv, pv = float(t), float(p)
        except (TypeError, ValueError):
            skipped_missing += 1
            continue
        tu = true_units[i] if true_units else None
        pu = pred_units[i] if pred_units else tu
        unit = target_unit or tu
        if unit:
            tv2 = convert_unit(tv, tu, unit)
            pv2 = convert_unit(pv, pu, unit)
            if tv2 is None or pv2 is None:
                skipped_units += 1
                continue
            tv, pv = tv2, pv2
        pairs.append((tv, pv, groups[i] if groups else None))
    if skipped_missing:
        warnings.append(f"{skipped_missing} samples had a missing or non-numeric value and were excluded.")
    if skipped_units:
        warnings.append(f"{skipped_units} samples had incompatible units and were excluded.")

    n = len(pairs)
    if n == 0:
        return {"task": "regression", "sample_count": 0, "config": {"unit": target_unit},
                "metrics": {"mae": None, "mse": None, "rmse": None, "r2": None, "mape": None, "max_error": None},
                "curves": {}, "warnings": warnings + ["Not enough data to compute regression metrics."]}

    t = np.array([a for a, _, _ in pairs])
    p = np.array([b for _, b, _ in pairs])
    err = p - t
    mae = float(np.mean(np.abs(err)))
    mse = float(np.mean(err ** 2))
    rmse = math.sqrt(mse)
    r2: Optional[float] = None
    if n >= 2:
        ss_tot = float(np.sum((t - t.mean()) ** 2))
        if ss_tot > 0:
            r2 = 1.0 - float(np.sum(err ** 2)) / ss_tot
        else:
            warnings.append("R-squared is undefined because all ground-truth values are identical.")
    else:
        warnings.append("R-squared needs at least 2 samples.")
    nz = t != 0
    mape: Optional[float] = None
    if nz.sum() == 0:
        warnings.append("MAPE is undefined because every ground-truth value is zero.")
    else:
        if (~nz).sum():
            warnings.append(f"MAPE excludes {int((~nz).sum())} samples with a zero ground-truth value.")
        mape = float(np.mean(np.abs(err[nz] / t[nz])) * 100.0)

    per_group: Dict[str, Dict[str, Any]] = {}
    if groups:
        by: Dict[str, List[Tuple[float, float]]] = defaultdict(list)
        for a, b, g in pairs:
            by[str(g)].append((a, b))
        for g, vals in sorted(by.items()):
            e = np.array([b - a for a, b in vals])
            per_group[g] = {"n": len(vals), "mae": _round(float(np.mean(np.abs(e)))),
                            "rmse": _round(math.sqrt(float(np.mean(e ** 2))))}

    scatter = [{"x": _round(a, 4), "y": _round(b, 4)} for a, b, _ in pairs[:500]]
    return {
        "task": "regression",
        "sample_count": n,
        "config": {"unit": target_unit or "as recorded"},
        "metrics": {
            "mae": _round(mae), "mse": _round(mse), "rmse": _round(rmse), "r2": _round(r2),
            "mape": _round(mape), "max_error": _round(float(np.max(np.abs(err)))),
            "mean_bias": _round(float(np.mean(err))),
        },
        "per_class": per_group,
        "curves": {
            "scatter": scatter,
            "residuals": [{"x": _round(a, 4), "y": _round(b - a, 4)} for a, b, _ in pairs[:500]],
        },
        "warnings": warnings,
    }


# ---------------------------------------------------------------------------
# Object detection (bounding boxes) and polygon segmentation
# ---------------------------------------------------------------------------


def box_iou(a: Sequence[float], b: Sequence[float]) -> float:
    ax1, ay1, ax2, ay2 = (float(v) for v in a)
    bx1, by1, bx2, by2 = (float(v) for v in b)
    ax1, ax2 = min(ax1, ax2), max(ax1, ax2)
    ay1, ay2 = min(ay1, ay2), max(ay1, ay2)
    bx1, bx2 = min(bx1, bx2), max(bx1, bx2)
    by1, by2 = min(by1, by2), max(by1, by2)
    iw = max(0.0, min(ax2, bx2) - max(ax1, bx1))
    ih = max(0.0, min(ay2, by2) - max(ay1, by1))
    inter = iw * ih
    union = (ax2 - ax1) * (ay2 - ay1) + (bx2 - bx1) * (by2 - by1) - inter
    return inter / union if union > 0 else 0.0


def _match_image(gts: List[Dict[str, Any]], preds: List[Dict[str, Any]], thr: float, use_scores: bool):
    """Greedy one-to-one matching per class (highest score first). Returns per-pred hit list and matched IoUs."""
    order = sorted(range(len(preds)), key=lambda i: -(float(preds[i].get("score", 0.0)) if use_scores else 0.0))
    used = set()
    hits: List[Tuple[str, float, bool]] = []  # (label, score, is_tp)
    ious: List[float] = []
    for pi in order:
        p = preds[pi]
        lab = _label_key(p.get("label"))
        best, best_j = 0.0, -1
        for j, g in enumerate(gts):
            if j in used or _label_key(g.get("label")) != lab:
                continue
            iou = box_iou(p["bbox"], g["bbox"])
            if iou > best:
                best, best_j = iou, j
        if best_j >= 0 and best >= thr:
            used.add(best_j)
            hits.append((lab, float(p.get("score", 1.0)), True))
            ious.append(best)
        else:
            hits.append((lab, float(p.get("score", 1.0)), False))
    return hits, ious


def _average_precision(tp_flags: List[bool], scores: List[float], n_gt: int) -> Optional[float]:
    if n_gt == 0:
        return None
    if not tp_flags:
        return 0.0
    order = np.argsort(-np.array(scores), kind="stable")
    tp = np.array([tp_flags[i] for i in order], dtype=float)
    fp = 1.0 - tp
    tp_c, fp_c = np.cumsum(tp), np.cumsum(fp)
    recall = tp_c / n_gt
    precision = tp_c / np.maximum(tp_c + fp_c, 1e-12)
    # all-point interpolation (VOC 2010+/COCO style envelope)
    mrec = np.concatenate([[0.0], recall, [1.0]])
    mpre = np.concatenate([[0.0], precision, [0.0]])
    for i in range(len(mpre) - 2, -1, -1):
        mpre[i] = max(mpre[i], mpre[i + 1])
    idx = np.where(mrec[1:] != mrec[:-1])[0]
    return float(np.sum((mrec[idx + 1] - mrec[idx]) * mpre[idx + 1]))


def detection_metrics(records: Sequence[Dict[str, Any]], *, iou_threshold: float = 0.5) -> Dict[str, Any]:
    """records: [{"image_id", "ground_truth": [{"label","bbox":[x1,y1,x2,y2]}], "predictions": [{"label","bbox","score"?}]}]"""
    warnings: List[str] = []
    all_preds = [p for r in records for p in (r.get("predictions") or [])]
    use_scores = bool(all_preds) and all("score" in p and p["score"] is not None for p in all_preds)
    if all_preds and not use_scores:
        warnings.append("Some predictions have no confidence score, so mAP cannot be computed; precision/recall/F1 are still reported.")

    def run(thr: float):
        per_label_hits: Dict[str, List[Tuple[float, bool]]] = defaultdict(list)
        gt_counts: Counter = Counter()
        ious_all: List[float] = []
        for r in records:
            gts = r.get("ground_truth") or []
            preds = r.get("predictions") or []
            for g in gts:
                gt_counts[_label_key(g.get("label"))] += 1
            hits, ious = _match_image(gts, preds, thr, use_scores)
            ious_all.extend(ious)
            for lab, sc, ok in hits:
                per_label_hits[lab].append((sc, ok))
        return per_label_hits, gt_counts, ious_all

    hits50, gt_counts, ious = run(iou_threshold)
    labels = sorted(set(gt_counts) | set(hits50))
    per_class: Dict[str, Dict[str, Any]] = {}
    tp_s = fp_s = fn_s = 0
    aps: List[float] = []
    for lab in labels:
        h = hits50.get(lab, [])
        tp = sum(1 for _, ok in h if ok)
        fp = len(h) - tp
        fn = gt_counts[lab] - tp
        p_ = _safe_div(tp, tp + fp)
        r_ = _safe_div(tp, tp + fn)
        ap = _average_precision([ok for _, ok in h], [s for s, _ in h], gt_counts[lab]) if use_scores else None
        if ap is not None:
            aps.append(ap)
        per_class[lab] = {"tp": tp, "fp": fp, "fn": fn, "support": gt_counts[lab],
                          "precision": _round(p_), "recall": _round(r_), "f1": _round(_f1(p_, r_)),
                          "ap": _round(ap)}
        tp_s, fp_s, fn_s = tp_s + tp, fp_s + fp, fn_s + fn

    precision = _safe_div(tp_s, tp_s + fp_s)
    recall = _safe_div(tp_s, tp_s + fn_s)
    map50 = float(np.mean(aps)) if aps else None

    map_5095: Optional[float] = None
    if use_scores and sum(gt_counts.values()) > 0:
        per_thr = []
        for thr in np.arange(0.5, 0.96, 0.05):
            h, g, _ = run(float(thr))
            ap_t = [_average_precision([ok for _, ok in h.get(lab, [])], [s for s, _ in h.get(lab, [])], g[lab])
                    for lab in g]
            ap_t = [a for a in ap_t if a is not None]
            if ap_t:
                per_thr.append(float(np.mean(ap_t)))
        map_5095 = float(np.mean(per_thr)) if per_thr else None

    if sum(gt_counts.values()) == 0:
        warnings.append("No ground-truth objects were provided; recall and mAP are undefined.")

    return {
        "task": "detection",
        "sample_count": len(records),
        "config": {"iou_threshold": iou_threshold, "matching": "greedy one-to-one per class, highest score first",
                   "map_interpolation": "all-point"},
        "metrics": {
            "precision": _round(precision), "recall": _round(recall), "f1": _round(_f1(precision, recall)),
            "mean_iou_matched": _round(float(np.mean(ious)) if ious else None),
            "map_50": _round(map50), "map_50_95": _round(map_5095),
            "ground_truth_objects": int(sum(gt_counts.values())), "predicted_objects": len(all_preds),
            "tp": tp_s, "fp": fp_s, "fn": fn_s,
        },
        "per_class": per_class,
        "curves": {"iou_histogram": _histogram(ious, 0.0, 1.0, 10)},
        "warnings": warnings,
    }


def segmentation_metrics(records: Sequence[Dict[str, Any]], *, iou_threshold: float = 0.5) -> Dict[str, Any]:
    """Polygon IoU/Dice, e.g. extracted room boundary vs annotated room boundary.

    records: [{"id", "label"?, "gt_polygon": [[x,y],...], "pred_polygon": [[x,y],...] | null}]
    """
    from shapely.geometry import Polygon
    from shapely.validation import make_valid

    warnings: List[str] = []
    ious: List[float] = []
    dices: List[float] = []
    per_label: Dict[str, List[float]] = defaultdict(list)
    missing_pred = invalid = 0
    for r in records:
        gt, pr = r.get("gt_polygon"), r.get("pred_polygon")
        if not gt or len(gt) < 3:
            invalid += 1
            continue
        if not pr or len(pr) < 3:
            missing_pred += 1
            ious.append(0.0)
            dices.append(0.0)
            per_label[_label_key(r.get("label", "region"))].append(0.0)
            continue
        try:
            g = make_valid(Polygon(gt))
            p = make_valid(Polygon(pr))
        except Exception:
            invalid += 1
            continue
        inter = g.intersection(p).area
        union = g.union(p).area
        s = g.area + p.area
        iou = inter / union if union > 0 else 0.0
        dice = 2 * inter / s if s > 0 else 0.0
        ious.append(iou)
        dices.append(dice)
        per_label[_label_key(r.get("label", "region"))].append(iou)
    if missing_pred:
        warnings.append(f"{missing_pred} ground-truth regions had no predicted polygon (counted as IoU 0).")
    if invalid:
        warnings.append(f"{invalid} records had an invalid or missing ground-truth polygon and were excluded.")
    n = len(ious)
    matched = sum(1 for v in ious if v >= iou_threshold)
    return {
        "task": "segmentation",
        "sample_count": n,
        "config": {"iou_threshold": iou_threshold, "geometry": "polygon (Shapely)"},
        "metrics": {
            "mean_iou": _round(float(np.mean(ious)) if n else None),
            "mean_dice": _round(float(np.mean(dices)) if n else None),
            "regions_above_threshold": matched,
            "recall_at_iou": _round(_safe_div(matched, n)),
        },
        "per_class": {lab: {"n": len(v), "mean_iou": _round(float(np.mean(v)))} for lab, v in sorted(per_label.items())},
        "curves": {"iou_histogram": _histogram(ious, 0.0, 1.0, 10)},
        "warnings": warnings + ([] if n else ["Not enough data to compute segmentation metrics."]),
    }


def _histogram(values: Sequence[float], lo: float, hi: float, bins: int) -> List[Dict[str, Any]]:
    if not values:
        return []
    counts, edges = np.histogram(np.array(values), bins=bins, range=(lo, hi))
    return [{"bin": f"{edges[i]:.1f}-{edges[i + 1]:.1f}", "count": int(c)} for i, c in enumerate(counts)]


# ---------------------------------------------------------------------------
# Retrieval (RAG)
# ---------------------------------------------------------------------------


def retrieval_metrics(records: Sequence[Dict[str, Any]], *, ks: Sequence[int] = (1, 3, 5, 10)) -> Dict[str, Any]:
    """records: [{"query_id", "relevant_ids": [...], "retrieved_ids": [...ranked], "latency_ms"?, "cited_ids"?}]"""
    warnings: List[str] = []
    usable = [r for r in records if r.get("relevant_ids")]
    if len(usable) < len(records):
        warnings.append(f"{len(records) - len(usable)} queries had no labelled relevant documents and were excluded.")
    n = len(usable)
    metrics: Dict[str, Any] = {}
    per_query: List[Dict[str, Any]] = []
    rr_list: List[float] = []
    ap_list: List[float] = []
    for k in ks:
        metrics[f"recall_at_{k}"] = None
        metrics[f"precision_at_{k}"] = None
        metrics[f"ndcg_at_{k}"] = None
    if n:
        sums = {k: [0.0, 0.0, 0.0] for k in ks}
        for r in usable:
            rel = set(str(x) for x in r["relevant_ids"])
            ret = list(dict.fromkeys(str(x) for x in (r.get("retrieved_ids") or [])))
            rr = 0.0
            for rank, d in enumerate(ret, start=1):
                if d in rel:
                    rr = 1.0 / rank
                    break
            rr_list.append(rr)
            hits, prec_sum = 0, 0.0
            for rank, d in enumerate(ret, start=1):
                if d in rel:
                    hits += 1
                    prec_sum += hits / rank
            ap_list.append(prec_sum / len(rel))
            for k in ks:
                topk = ret[:k]
                h = sum(1 for d in topk if d in rel)
                sums[k][0] += h / len(rel)
                sums[k][1] += h / k
                dcg = sum(1.0 / math.log2(i + 2) for i, d in enumerate(topk) if d in rel)
                idcg = sum(1.0 / math.log2(i + 2) for i in range(min(len(rel), k)))
                sums[k][2] += dcg / idcg if idcg else 0.0
            per_query.append({"query_id": r.get("query_id"), "reciprocal_rank": _round(rr),
                              "average_precision": _round(ap_list[-1]), "retrieved": ret[:10]})
        for k in ks:
            metrics[f"recall_at_{k}"] = _round(sums[k][0] / n)
            metrics[f"precision_at_{k}"] = _round(sums[k][1] / n)
            metrics[f"ndcg_at_{k}"] = _round(sums[k][2] / n)
    metrics["mrr"] = _round(float(np.mean(rr_list)) if rr_list else None)
    metrics["map"] = _round(float(np.mean(ap_list)) if ap_list else None)

    cited = [r for r in usable if r.get("cited_ids")]
    if cited:
        correct = sum(sum(1 for c in r["cited_ids"] if str(c) in set(map(str, r["relevant_ids"]))) for r in cited)
        total = sum(len(r["cited_ids"]) for r in cited)
        metrics["citation_accuracy"] = _round(_safe_div(correct, total))
    else:
        metrics["citation_accuracy"] = None
        warnings.append("Citation accuracy needs 'cited_ids' for each query; none were provided.")

    lat = [float(r["latency_ms"]) for r in records if r.get("latency_ms") is not None]
    metrics["latency_mean_ms"] = _round(float(np.mean(lat)) if lat else None, 2)
    metrics["latency_p50_ms"] = _round(float(np.percentile(lat, 50)) if lat else None, 2)
    metrics["latency_p95_ms"] = _round(float(np.percentile(lat, 95)) if lat else None, 2)
    if not lat:
        warnings.append("No latency measurements were recorded.")

    return {
        "task": "retrieval",
        "sample_count": n,
        "config": {"k_values": list(ks), "relevance": "binary, from labelled query-document pairs"},
        "metrics": metrics,
        "per_class": {},
        "per_item": per_query,
        "curves": {"recall_at_k": [{"x": k, "y": metrics[f"recall_at_{k}"]} for k in ks],
                   "precision_at_k": [{"x": k, "y": metrics[f"precision_at_{k}"]} for k in ks]},
        "warnings": warnings + ([] if n else ["Not enough data to compute retrieval metrics."]),
    }


# ---------------------------------------------------------------------------
# Deterministic compliance engine evaluation (NOT model accuracy)
# ---------------------------------------------------------------------------

COMPLIANCE_STATUSES = ["PASS", "FAIL", "NOT DETECTED", "NEEDS REVIEW", "NOT APPLICABLE"]


def _norm_status(s: Any) -> str:
    v = str(s or "").strip().upper().replace("_", " ")
    return v


def compliance_decision_metrics(records: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """records: [{"case_id", "rule_code", "jurisdiction", "expected_status", "predicted_status"}]

    ``expected_status`` should come from an expert-reviewed result. These numbers
    describe agreement of a deterministic rule engine with that reference; they are
    deliberately not called "model accuracy".
    """
    warnings: List[str] = []
    rows = [r for r in records if r.get("expected_status") and r.get("predicted_status")]
    if len(rows) < len(records):
        warnings.append(f"{len(records) - len(rows)} cases lacked an expected or predicted status and were excluded.")
    n = len(rows)
    exp = [_norm_status(r["expected_status"]) for r in rows]
    pred = [_norm_status(r["predicted_status"]) for r in rows]
    labels = [s for s in COMPLIANCE_STATUSES if s in set(exp) | set(pred)]
    labels += sorted((set(exp) | set(pred)) - set(labels))
    idx = {s: i for i, s in enumerate(labels)}
    cm = np.zeros((len(labels), len(labels)), dtype=int)
    for e, p in zip(exp, pred):
        cm[idx[e], idx[p]] += 1

    agree = sum(1 for e, p in zip(exp, pred) if e == p)
    false_pass = sum(1 for e, p in zip(exp, pred) if p == "PASS" and e == "FAIL")
    unsafe_pass = sum(1 for e, p in zip(exp, pred) if p == "PASS" and e != "PASS")
    false_fail = sum(1 for e, p in zip(exp, pred) if p == "FAIL" and e == "PASS")
    expected_fail = sum(1 for e in exp if e == "FAIL")
    expected_pass = sum(1 for e in exp if e == "PASS")
    applicability_err = sum(
        1 for e, p in zip(exp, pred) if (e == "NOT APPLICABLE") != (p == "NOT APPLICABLE")
    )
    nd_as_pass = sum(1 for e, p in zip(exp, pred) if e == "NOT DETECTED" and p == "PASS")
    if nd_as_pass:
        warnings.append(f"{nd_as_pass} cases expected NOT DETECTED were predicted PASS. Missing data must never pass.")

    # Cohen's kappa
    kappa: Optional[float] = None
    if n:
        po = agree / n
        pe = sum((cm[i, :].sum() / n) * (cm[:, i].sum() / n) for i in range(len(labels)))
        kappa = (po - pe) / (1 - pe) if pe < 1 else None

    def group_agreement(key: str) -> Dict[str, Dict[str, Any]]:
        g: Dict[str, List[bool]] = defaultdict(list)
        for r, e, p in zip(rows, exp, pred):
            g[str(r.get(key) or "unspecified")].append(e == p)
        return {k: {"n": len(v), "agreement": _round(sum(v) / len(v)),
                    "disagreements": len(v) - sum(v)} for k, v in sorted(g.items())}

    pred_counts = Counter(pred)
    return {
        "task": "compliance",
        "sample_count": n,
        "config": {"reference": "expert-reviewed expected status", "statuses": labels,
                   "false_pass_definition": "predicted PASS where the reference says FAIL",
                   "unsafe_pass_definition": "predicted PASS where the reference is anything other than PASS"},
        "metrics": {
            "overall_agreement": _round(_safe_div(agree, n)),
            "cohens_kappa": _round(kappa),
            "correct_pass": sum(1 for e, p in zip(exp, pred) if e == p == "PASS"),
            "correct_fail": sum(1 for e, p in zip(exp, pred) if e == p == "FAIL"),
            "false_pass": false_pass,
            "false_fail": false_fail,
            "unsafe_pass": unsafe_pass,
            "false_pass_rate": _round(_safe_div(false_pass, expected_fail)),
            "false_fail_rate": _round(_safe_div(false_fail, expected_pass)),
            "not_detected_frequency": _round(_safe_div(pred_counts.get("NOT DETECTED", 0), n)),
            "needs_review_frequency": _round(_safe_div(pred_counts.get("NEEDS REVIEW", 0), n)),
            "not_applicable_frequency": _round(_safe_div(pred_counts.get("NOT APPLICABLE", 0), n)),
            "applicability_errors": applicability_err,
        },
        "per_class": {"by_rule": group_agreement("rule_code"), "by_jurisdiction": group_agreement("jurisdiction")},
        "confusion_matrix": {"labels": labels, "matrix": cm.tolist(), "axes": "rows = expected, columns = predicted"},
        "curves": {},
        "warnings": warnings + ([] if n else ["Not enough data to evaluate compliance decisions."]),
    }


# ---------------------------------------------------------------------------
# LLM answer evaluation (automated proxies kept separate from human review)
# ---------------------------------------------------------------------------

_STOP = set("""a an the of to in on for and or is are was were be by with as at from that this it its
shall must should may can will not no any all each per than then which who whom whose into under over""".split())


def _content_words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+(?:\.[0-9]+)?", (text or "").lower()) if w not in _STOP and len(w) > 2}


def llm_answer_metrics(records: Sequence[Dict[str, Any]], *, support_threshold: float = 0.5) -> Dict[str, Any]:
    """records: [{"id", "question", "answer", "evidence": [str], "claims"?: [{"text","supported"}],
                  "citations"?: [{"id","correct"}], "human_scores"?: {criterion: 1..5}}]"""
    warnings: List[str] = []
    n = len(records)
    grounded_fracs: List[float] = []
    relevance: List[float] = []
    for r in records:
        ev_words = _content_words(" ".join(r.get("evidence") or []))
        sentences = [s for s in re.split(r"(?<=[.!?])\s+", r.get("answer") or "") if s.strip()]
        if ev_words and sentences:
            ok = 0
            for s in sentences:
                w = _content_words(s)
                if w and len(w & ev_words) / len(w) >= support_threshold:
                    ok += 1
            grounded_fracs.append(ok / len(sentences))
        q, a = _content_words(r.get("question") or ""), _content_words(r.get("answer") or "")
        if q and a:
            relevance.append(len(q & a) / len(q))

    claims = [c for r in records for c in (r.get("claims") or []) if "supported" in c]
    cits = [c for r in records for c in (r.get("citations") or []) if "correct" in c]
    human: Dict[str, List[float]] = defaultdict(list)
    for r in records:
        for k, v in (r.get("human_scores") or {}).items():
            try:
                human[k].append(float(v))
            except (TypeError, ValueError):
                continue

    if not grounded_fracs:
        warnings.append("Automated groundedness needs answers with evidence text.")
    if not claims:
        warnings.append("Unsupported-claim rate needs reviewer-labelled claims.")
    if not cits:
        warnings.append("Citation correctness needs reviewer-labelled citations.")
    if not human:
        warnings.append("No human review scores were provided.")

    return {
        "task": "llm_answer",
        "sample_count": n,
        "config": {
            "automated_groundedness": f"share of answer sentences whose content words overlap the retrieved evidence by >= {support_threshold:.0%} (lexical proxy, not a judgement of truth)",
            "automated_relevance": "share of question content words that appear in the answer (lexical proxy)",
            "human_scale": "reviewer scores as provided (typically 1-5)",
        },
        "metrics": {
            "automated": {
                "groundedness_proxy": _round(float(np.mean(grounded_fracs)) if grounded_fracs else None),
                "answer_relevance_proxy": _round(float(np.mean(relevance)) if relevance else None),
            },
            "human_labelled": {
                "unsupported_claim_rate": _round(_safe_div(sum(1 for c in claims if not c["supported"]), len(claims))),
                "citation_correctness": _round(_safe_div(sum(1 for c in cits if c["correct"]), len(cits))),
                "claims_reviewed": len(claims),
                "citations_reviewed": len(cits),
            },
            "human_review_scores": {k: {"mean": _round(float(np.mean(v)), 3), "n": len(v)} for k, v in sorted(human.items())},
        },
        "per_class": {},
        "curves": {},
        "warnings": warnings,
    }
