"""Metrics for regulation-text -> RASE extraction.

Two metrics follow Al-Turki et al. (IEEE Access 2024, Sec. IV) so results can be
placed next to that work:

* **Text similarity**: word-overlap accuracy |common| / |unique words in both|, multiplied by
  (1 - w * chunk_penalty) with chunk_penalty = log2(|c_x - c_y| + 1) / log2(t + 1), where c are
  clause counts and t the larger count (paper Eq. 1-2; w = 0.5 here).
* **Structural similarity**: exp(-x), where x is the graph edit distance between the two RASE trees
  normalised by the mean node count (the paper also maps a normalised GED through e^-x; it
  additionally used SimGNN, which is not reproduced here).

Because a rule is only useful for checking drawings when its *executable* parts are right,
we add stricter metrics:

* clause-level precision / recall / F1, where a clause matches when kind, parameter and
  comparator agree;
* value accuracy: share of matched clauses whose threshold is also equal (after unit conversion);
* exact-rule rate: share of rules whose full executable content equals the reference.
"""

from __future__ import annotations

import math
import re
from typing import Any, Dict, List, Optional, Tuple

import networkx as nx

from app.core.units import convert as convert_unit

KINDS = ("requirements", "applicability", "selection", "exceptions")


def _clauses(rase: Optional[Dict[str, Any]]) -> List[Tuple[str, Dict[str, Any]]]:
    out: List[Tuple[str, Dict[str, Any]]] = []
    for k in KINDS:
        for c in (rase or {}).get(k) or []:
            if isinstance(c, dict):
                out.append((k, c))
    return out


def _val_key(c: Dict[str, Any]) -> Any:
    v = c.get("value")
    if isinstance(v, list):
        return tuple(sorted(str(x) for x in v))
    try:
        fv = float(v)
    except (TypeError, ValueError):
        return None
    unit = c.get("unit") or ""
    base = {"m": "m", "cm": "m", "mm": "m", "ft": "m", "sqm": "sqm", "sqft": "sqm"}.get(unit, unit)
    conv = convert_unit(fv, unit, base) if base and base != unit else fv
    return round(conv if conv is not None else fv, 4)


def _tokens(rase: Optional[Dict[str, Any]]) -> List[str]:
    toks: List[str] = []
    for k, c in _clauses(rase):
        toks += [k, str(c.get("param", "")), str(c.get("op", "")), str(_val_key(c)), str(c.get("unit", ""))]
        toks += re.findall(r"[a-z0-9.]+", str(c.get("text") or "").lower())
    return toks


def text_similarity(pred: Optional[Dict[str, Any]], gold: Dict[str, Any], w: float = 0.5) -> Dict[str, float]:
    a, b = set(_tokens(pred)), set(_tokens(gold))
    total = len(a | b)
    acc = len(a & b) / total if total else 1.0
    cx, cy = len(_clauses(pred)), len(_clauses(gold))
    t = max(cx, cy)
    penalty = (math.log2(abs(cx - cy) + 1) / math.log2(t + 1)) if t > 0 else 0.0
    return {"accuracy": acc, "adjusted_accuracy": acc * (1 - w * penalty), "chunk_penalty": penalty}


def _graph(rase: Optional[Dict[str, Any]]) -> nx.DiGraph:
    g = nx.DiGraph()
    g.add_node("rule", label="rule")
    for k in KINDS:
        g.add_node(k, label=k)
        g.add_edge("rule", k)
    for i, (k, c) in enumerate(_clauses(rase)):
        cid = f"{k}:{i}"
        g.add_node(cid, label=f"clause:{c.get('param')}")
        g.add_edge(k, cid)
        for attr in ("op", "unit"):
            nid = f"{cid}:{attr}"
            g.add_node(nid, label=f"{attr}:{c.get(attr)}")
            g.add_edge(cid, nid)
        nid = f"{cid}:value"
        g.add_node(nid, label=f"value:{_val_key(c)}")
        g.add_edge(cid, nid)
    return g


def structural_similarity(pred: Optional[Dict[str, Any]], gold: Dict[str, Any], timeout: float = 2.0) -> Dict[str, float]:
    g1, g2 = _graph(pred), _graph(gold)
    ged = nx.graph_edit_distance(
        g1, g2, node_match=lambda a, b: a["label"] == b["label"], timeout=timeout,
        roots=("rule", "rule"),
    )
    if ged is None:  # timeout without any solution: fall back to node-label multiset difference
        l1 = [d["label"] for _, d in g1.nodes(data=True)]
        l2 = [d["label"] for _, d in g2.nodes(data=True)]
        ged = sum(abs(l1.count(x) - l2.count(x)) for x in set(l1) | set(l2))
    norm = ged / ((g1.number_of_nodes() + g2.number_of_nodes()) / 2)
    return {"ged": float(ged), "normalized_ged": norm, "similarity": math.exp(-norm)}


def clause_match(pred: Optional[Dict[str, Any]], gold: Dict[str, Any]) -> Dict[str, Any]:
    p = [(k, c) for k, c in _clauses(pred)]
    g = [(k, c) for k, c in _clauses(gold)]
    used: set[int] = set()
    tp = value_ok = 0
    per_kind: Dict[str, Dict[str, int]] = {k: {"tp": 0, "fp": 0, "fn": 0} for k in KINDS}
    for k, c in p:
        hit = None
        for j, (gk, gc) in enumerate(g):
            if j in used:
                continue
            if gk == k and gc.get("param") == c.get("param") and gc.get("op") == c.get("op"):
                hit = j
                break
        if hit is None:
            per_kind[k]["fp"] += 1
            continue
        used.add(hit)
        tp += 1
        per_kind[k]["tp"] += 1
        if _val_key(c) == _val_key(g[hit][1]) and (c.get("op") != "between" or _val_key({"value": c.get("value_max"), "unit": c.get("unit")}) == _val_key({"value": g[hit][1].get("value_max"), "unit": g[hit][1].get("unit")})):
            value_ok += 1
    for j, (gk, _) in enumerate(g):
        if j not in used:
            per_kind[gk]["fn"] += 1
    fp = len(p) - tp
    fn = len(g) - tp
    exact = tp == len(g) == len(p) and value_ok == tp
    return {"tp": tp, "fp": fp, "fn": fn, "value_correct": value_ok, "exact": exact, "per_kind": per_kind}


def _prf(tp: int, fp: int, fn: int) -> Dict[str, Optional[float]]:
    p = tp / (tp + fp) if tp + fp else None
    r = tp / (tp + fn) if tp + fn else None
    f = (2 * p * r / (p + r)) if p is not None and r is not None and (p + r) else (0.0 if p == 0 or r == 0 else None)
    return {"precision": p, "recall": r, "f1": f}


def rase_extraction_metrics(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """records: [{"id", "text", "gold_rase", "pred_rase" (may be None), "valid"?}]"""
    rows, warnings = [], []
    tp = fp = fn = vok = exact = valid = 0
    kind_tot = {k: {"tp": 0, "fp": 0, "fn": 0} for k in KINDS}
    ts, tsa, ss = [], [], []
    for r in records:
        gold = r.get("gold_rase")
        if not gold:
            continue
        pred = r.get("pred_rase")
        t = text_similarity(pred, gold)
        s = structural_similarity(pred, gold)
        m = clause_match(pred, gold)
        tp, fp, fn, vok = tp + m["tp"], fp + m["fp"], fn + m["fn"], vok + m["value_correct"]
        exact += int(m["exact"])
        valid += int(bool(pred) and r.get("valid", True))
        for k in KINDS:
            for x in ("tp", "fp", "fn"):
                kind_tot[k][x] += m["per_kind"][k][x]
        ts.append(t["accuracy"]); tsa.append(t["adjusted_accuracy"]); ss.append(s["similarity"])
        rows.append({"id": r.get("id"), "text_similarity": round(t["adjusted_accuracy"], 4),
                     "structural_similarity": round(s["similarity"], 4), "exact": m["exact"],
                     "tp": m["tp"], "fp": m["fp"], "fn": m["fn"], "value_correct": m["value_correct"]})
    n = len(rows)
    if not n:
        warnings.append("Not enough data: no records with a reference RASE annotation.")

    def mean(v: List[float]) -> Optional[float]:
        return round(sum(v) / len(v), 6) if v else None

    prf = _prf(tp, fp, fn)
    return {
        "task": "rase_extraction",
        "sample_count": n,
        "config": {"text_similarity": "word-overlap accuracy with chunk penalty (w=0.5), after Al-Turki et al. 2024",
                   "structural_similarity": "exp(-GED / mean node count) over RASE trees",
                   "clause_match": "kind + parameter + comparator; value accuracy checked separately"},
        "metrics": {
            "text_similarity": mean(tsa),
            "text_similarity_unadjusted": mean(ts),
            "structural_similarity": mean(ss),
            "clause_precision": None if prf["precision"] is None else round(prf["precision"], 6),
            "clause_recall": None if prf["recall"] is None else round(prf["recall"], 6),
            "clause_f1": None if prf["f1"] is None else round(prf["f1"], 6),
            "value_accuracy": round(vok / tp, 6) if tp else None,
            "exact_rule_rate": round(exact / n, 6) if n else None,
            "valid_output_rate": round(valid / n, 6) if n else None,
        },
        "per_class": {k: {**v, **{kk: (None if vv is None else round(vv, 4)) for kk, vv in _prf(**v).items()}} for k, v in kind_tot.items()},
        "per_item": rows,
        "curves": {},
        "warnings": warnings,
    }
