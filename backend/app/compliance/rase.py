"""RASE rule evaluation: Requirement, Applicability, Selection, Exception.

This module implements the *second stage* that RASE-based regulation-structuring
work (e.g. Al-Turki et al., IEEE Access 2024, which converts regulation text into
RASE-annotated rules) explicitly leaves as future work: checking RASE-structured
rules against data extracted from a building drawing.

Logical structure (following the RASE methodology):

    applies   = AND(applicability) AND (OR(selection) if any selection) AND NOT OR(exception)
    satisfied = AND(requirements)            (or OR(...) when requirement_logic == "any")
    status    = NOT APPLICABLE              if not applies
              = PASS / FAIL                  from satisfied

Every clause is evaluated with three-valued logic (True / False / None=unknown) so
that missing or untrustworthy data never silently becomes a PASS:

* a requirement whose parameter is missing                -> NOT DETECTED
* a requirement with low confidence / conflict / bad unit -> NEEDS REVIEW
* applicability or selection that cannot be decided       -> NEEDS REVIEW
* an exception that cannot be decided while the rule fails -> NEEDS REVIEW
* a definite failing requirement                          -> FAIL (even if others are unknown)

Each evaluation returns a trace (one entry per clause) so a reviewer can see exactly
why a rule passed, failed or was set aside.

Clause format (OTCVU-like: object, target, comparator, value, unit)::

    {"id": "A1", "param": "dwelling_unit_area_sqm", "op": ">", "value": 50, "unit": "sqm",
     "text": "for dwelling units above 50 sq.m"}

``param`` may refer to the project context with a ``context.`` prefix, e.g.
``{"param": "context.building_category", "op": "in", "value": ["Residential"]}``.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from app.core.units import convert as convert_unit

LOW_CONFIDENCE = 0.55
NUMERIC_OPS = {"<=", ">=", "<", ">", "==", "!=", "between"}
SET_OPS = {"in", "not_in"}
BOOL_OPS = {"is_true", "is_false", "exists"}
ALL_OPS = NUMERIC_OPS | SET_OPS | BOOL_OPS

PARAM_LABELS = {
    "far_fsi": "floor space index (FSI / FAR)",
    "ground_coverage_pct": "ground coverage",
    "front_setback_m": "front setback (open space in front)",
    "rear_setback_m": "rear setback (open space at the back)",
    "side_setback_left_m": "left side setback",
    "side_setback_right_m": "right side setback",
    "building_height_m": "building height",
    "staircase_width_m": "staircase width",
    "corridor_width_m": "corridor width",
    "min_habitable_room_area_sqm": "smallest habitable room area",
    "min_habitable_room_width_m": "smallest habitable room width",
    "parking_spaces": "number of parking spaces",
    "plot_area_sqm": "plot area",
    "road_width_m": "width of the road in front",
    "total_built_up_area_sqm": "total built-up area",
    "dwelling_unit_area_sqm": "dwelling unit area",
    "context.building_category": "building type",
    "context.occupancy_type": "occupancy type",
}


def label(param: str) -> str:
    return PARAM_LABELS.get(param, param.replace("context.", "").replace("_", " "))


def _cmp(val: float, op: str, req: float, req_max: Optional[float]) -> Optional[bool]:
    eps = 1e-9 * max(1.0, abs(req))  # inclusive operators treat the boundary as compliant
    if op == "<=":
        return val <= req + eps
    if op == ">=":
        return val >= req - eps
    if op == "<":
        return val < req - eps
    if op == ">":
        return val > req + eps
    if op == "==":
        return abs(val - req) <= max(eps, 1e-4)
    if op == "!=":
        return abs(val - req) > max(eps, 1e-4)
    if op == "between":
        if req_max is None:
            return None
        lo, hi = min(req, req_max), max(req, req_max)
        return (lo - eps) <= val <= (hi + eps)
    return None


def _truthy(v: Any) -> bool:
    return bool(v) and str(v).strip().lower() not in {"0", "false", "no", "0.0", "none", ""}


def _plain_req(op: str, value: Any, value_max: Any, unit: str) -> str:
    u = f" {unit}" if unit and unit not in {"ratio", "bool"} else ""
    return {
        "<=": f"at most {value}{u}", ">=": f"at least {value}{u}", "<": f"less than {value}{u}",
        ">": f"more than {value}{u}", "==": f"exactly {value}{u}", "!=": f"not {value}{u}",
        "between": f"between {value} and {value_max}{u}", "in": f"one of {value}",
        "not_in": f"none of {value}", "is_true": "provided", "is_false": "not present", "exists": "provided",
    }.get(op, f"{op} {value}{u}")


def eval_clause(
    clause: Dict[str, Any],
    params: Dict[str, Dict[str, Any]],
    context: Dict[str, Any],
    *,
    is_requirement: bool,
) -> Dict[str, Any]:
    """Evaluate one clause. Returns a trace entry with result True/False/None and a status hint."""
    param = str(clause.get("param", ""))
    op = str(clause.get("op", ">="))
    unit = clause.get("unit") or ""
    value = clause.get("value")
    value_max = clause.get("value_max")
    entry: Dict[str, Any] = {
        "id": clause.get("id"), "text": clause.get("text"), "param": param, "op": op,
        "value": value, "value_max": value_max, "unit": unit,
        "measured": None, "measured_unit": None, "result": None, "status_hint": None, "reason": "",
    }
    if op not in ALL_OPS:
        entry.update(status_hint="NEEDS REVIEW", reason=f"Unsupported comparator '{op}'.")
        return entry

    # --- context clauses (building category, occupancy, ...) ---
    if param.startswith("context."):
        key = param.split(".", 1)[1]
        cv = context.get(key)
        entry["measured"] = cv
        if cv in (None, ""):
            entry.update(status_hint="NEEDS REVIEW", reason=f"The {label(param)} is not set for this project.")
            return entry
        vals = value if isinstance(value, list) else [value]
        if op in {"in", "=="}:
            res = str(cv) in [str(x) for x in vals] or "All" in vals
        elif op in {"not_in", "!="}:
            res = str(cv) not in [str(x) for x in vals]
        else:
            entry.update(status_hint="NEEDS REVIEW", reason=f"Comparator '{op}' cannot be used with {label(param)}.")
            return entry
        entry.update(result=res, reason=f"{label(param).capitalize()} is {cv}.")
        return entry

    info = params.get(param)
    if info is None:
        entry.update(
            status_hint="NOT DETECTED" if is_requirement else "NEEDS REVIEW",
            reason=f"The {label(param)} was not found in the drawing or project details.",
        )
        return entry

    raw = info.get("value")
    conf = float(info.get("confidence", 0.0) or 0.0)
    entry["confidence"] = conf
    entry["source"] = info.get("source")

    if op in BOOL_OPS:
        t = _truthy(raw)
        entry["measured"] = t
        res = t if op in {"is_true", "exists"} else (not t)
        entry.update(result=res)
    elif op in SET_OPS:
        vals = value if isinstance(value, list) else [value]
        entry["measured"] = raw
        res = str(raw) in [str(x) for x in vals]
        entry.update(result=res if op == "in" else not res)
    else:
        try:
            raw_f = float(raw)
        except (TypeError, ValueError):
            entry.update(status_hint="NEEDS REVIEW", reason=f"The {label(param)} is not a number ({raw!r}).")
            return entry
        val = convert_unit(raw_f, info.get("unit"), unit) if unit else raw_f
        if val is None:
            entry.update(measured=raw_f, measured_unit=info.get("unit"), status_hint="NEEDS REVIEW",
                         reason=f"Measured in '{info.get('unit')}', rule uses '{unit}': units cannot be converted safely.")
            return entry
        val = round(val, 6)
        entry.update(measured=val, measured_unit=unit or info.get("unit"))
        try:
            req = float(value)
            req_max = float(value_max) if value_max is not None else None
        except (TypeError, ValueError):
            entry.update(status_hint="NEEDS REVIEW", reason="The rule's threshold is not a number.")
            return entry
        res = _cmp(val, op, req, req_max)
        if res is None:
            entry.update(status_hint="NEEDS REVIEW", reason="The rule is missing its upper limit.")
            return entry
        entry.update(result=res, difference=round(val - req, 3))

    # trust checks: a value we cannot trust leaves the clause undecided
    if info.get("conflict"):
        entry.update(result=None, status_hint="NEEDS REVIEW",
                     reason=f"Two sources give different values for the {label(param)}.")
        return entry
    if conf < LOW_CONFIDENCE and not info.get("is_verified"):
        entry.update(result=None, status_hint="NEEDS REVIEW",
                     reason=f"Our reading of the {label(param)} has low confidence ({conf:.2f}).")
        return entry

    shown = entry["measured"]
    entry["reason"] = (
        f"{label(param).capitalize()} is {shown}{(' ' + str(entry['measured_unit'])) if entry.get('measured_unit') and entry['measured_unit'] not in {'bool', 'ratio'} else ''}; "
        f"needs {_plain_req(op, value, value_max, unit)} → {'met' if entry['result'] else 'not met'}."
    )
    return entry


def _any(results: List[Optional[bool]]) -> Optional[bool]:
    if any(r is True for r in results):
        return True
    if any(r is None for r in results):
        return None
    return False


def _all(results: List[Optional[bool]]) -> Optional[bool]:
    if any(r is False for r in results):
        return False
    if any(r is None for r in results):
        return None
    return True


def legacy_to_rase(spec: Dict[str, Any]) -> Dict[str, Any]:
    """Convert a flat (pre-RASE) rule spec to the RASE structure. Behaviour is preserved."""
    cond = spec.get("applicability_conditions") or {}
    if isinstance(cond.get("rase"), dict):
        return cond["rase"]
    applic: List[Dict[str, Any]] = []
    selection: List[Dict[str, Any]] = []
    if cond.get("building_categories"):
        applic.append({"id": "A-cat", "param": "context.building_category", "op": "in",
                       "value": list(cond["building_categories"]),
                       "text": f"applies to {', '.join(cond['building_categories'])} buildings"})
    if cond.get("occupancy_types"):
        applic.append({"id": "A-occ", "param": "context.occupancy_type", "op": "in",
                       "value": list(cond["occupancy_types"]),
                       "text": f"applies to occupancy {', '.join(cond['occupancy_types'])}"})
    for i, c in enumerate(cond.get("all") or [], start=1):
        applic.append({"id": f"A{i}", **c})
    for i, c in enumerate(cond.get("any") or [], start=1):
        selection.append({"id": f"S{i}", **c})
    op = spec.get("operator") or ">="
    rtype = spec.get("rule_type") or "numeric"
    req = {
        "id": "R1", "param": spec["parameter_key"], "op": op if op in ALL_OPS else ">=",
        "value": spec.get("threshold_value"), "value_max": spec.get("threshold_max"),
        "unit": spec.get("unit") or "", "text": spec.get("name"),
    }
    if rtype in {"boolean", "evidence"} and op not in BOOL_OPS:
        req["op"] = "is_true"
    requirements = [req]
    for j, p in enumerate(cond.get("required_parameters") or [], start=2):
        requirements.append({"id": f"R{j}", "param": p, "op": "exists", "text": f"{label(p)} must be supplied"})
    return {"requirements": requirements, "applicability": applic, "selection": selection,
            "exceptions": list(cond.get("exceptions") or []), "requirement_logic": "all"}


def evaluate_rase(
    rase: Dict[str, Any],
    params: Dict[str, Dict[str, Any]],
    context: Dict[str, Any],
    *,
    rule_type: str = "numeric",
) -> Dict[str, Any]:
    """Evaluate a RASE rule. Returns status, primary measurement, explanations and the full trace."""
    trace: List[Dict[str, Any]] = []

    def run(kind: str, clauses: List[Dict[str, Any]], is_req: bool) -> List[Dict[str, Any]]:
        out = []
        for c in clauses or []:
            e = eval_clause(c, params, context, is_requirement=is_req)
            e["kind"] = kind
            trace.append(e)
            out.append(e)
        return out

    A = run("applicability", rase.get("applicability"), False)
    S = run("selection", rase.get("selection"), False)
    E = run("exception", rase.get("exceptions"), False)
    R = run("requirement", rase.get("requirements"), True)

    a_ok = _all([e["result"] for e in A]) if A else True
    s_ok = _any([e["result"] for e in S]) if S else True
    e_hit = _any([e["result"] for e in E]) if E else False

    primary = R[0] if R else {}
    base = {
        "measured_value": primary.get("measured") if isinstance(primary.get("measured"), (int, float)) and not isinstance(primary.get("measured"), bool) else (
            (1.0 if primary.get("measured") else 0.0) if isinstance(primary.get("measured"), bool) else None),
        "difference_value": primary.get("difference"),
        "confidence": min([float(e.get("confidence", 1.0)) for e in R if e.get("confidence") is not None] or [0.0]),
        "trace": trace,
    }

    def done(status: str, desc: str, plain: str, conf: Optional[float] = None) -> Dict[str, Any]:
        return {**base, "status": status, "description": desc, "plain_explanation": plain,
                **({"confidence": conf} if conf is not None else {})}

    # 1. applicability / selection / exception decide whether the rule applies at all
    if a_ok is False:
        why = next(e for e in A if e["result"] is False)
        return done("NOT APPLICABLE", f"Rule not applicable: {why.get('text') or why['reason']} ({why['id']} false).",
                    f"This rule does not apply here: {why.get('text') or why['reason']}", 1.0)
    if s_ok is False:
        return done("NOT APPLICABLE", "Rule not applicable: none of the selection conditions hold.",
                    "This rule does not apply here: none of the situations it covers match this project.", 1.0)
    if e_hit is True:
        why = next(e for e in E if e["result"] is True)
        return done("NOT APPLICABLE", f"Exempt under exception {why['id']}: {why.get('text') or why['reason']}",
                    f"This rule does not apply because of an exception: {why.get('text') or why['reason']}", 1.0)
    if a_ok is None or s_ok is None:
        unknown = next(e for e in A + S if e["result"] is None)
        return done("NEEDS REVIEW", f"Applicability could not be determined: {unknown['reason']}",
                    f"We need the {label(unknown['param'])} to decide whether this rule applies. Please check this manually.", 0.0)

    # 2. requirements
    logic = rase.get("requirement_logic", "all")
    results = [e["result"] for e in R]
    sat = _any(results) if logic == "any" else _all(results)
    detail = " ".join(e["reason"] for e in R if e["reason"])

    if sat is True:
        return done("PASS", f"All requirements satisfied. {detail}".strip(), _plain_sentence(R, True))
    if sat is False:
        if e_hit is None:
            unk = next(e for e in E if e["result"] is None)
            return done("NEEDS REVIEW",
                        f"Requirement not met, but exception {unk['id']} could not be checked: {unk['reason']}",
                        "The requirement is not met, but an exception might apply. A person needs to check the exception.")
        failing = next(e for e in R if e["result"] is False)
        diff = failing.get("difference")
        return done("FAIL", f"Violation: {failing['reason']}" + (f" (delta {diff:+.3f} {failing.get('unit', '')})" if diff is not None else ""),
                    _plain_sentence(R, False))
    # undecided requirements
    hints = [e["status_hint"] for e in R if e["result"] is None]
    status = "NEEDS REVIEW" if "NEEDS REVIEW" in hints else "NOT DETECTED"
    first = next(e for e in R if e["result"] is None)
    if status == "NOT DETECTED":
        if rule_type == "evidence":
            plain = "This is a document requirement. A drawing cannot prove it. Please confirm it manually."
        else:
            plain = f"We could not clearly find the {label(first['param'])} in your drawing. Please check it manually."
        return done(status, f"Required parameter '{first['param']}' could not be reliably extracted or supplied. Cannot classify as PASS.",
                    plain, 0.0)
    return done(status, first["reason"] or "Manual verification required.",
                f"{first['reason']} Please check it." if first["reason"] else "Please check this manually.")


def _plain_sentence(R: List[Dict[str, Any]], passed: bool) -> str:
    parts = []
    for e in R:
        if e.get("result") is None:
            continue
        m = e.get("measured")
        if isinstance(m, bool):
            parts.append(f"The {label(e['param'])} requirement is {'met' if e['result'] else 'not met'}")
        else:
            u = f" {e.get('measured_unit')}" if e.get("measured_unit") and e["measured_unit"] not in {"ratio", "bool"} else ""
            parts.append(f"Your {label(e['param'])} is {m}{u}. The rule needs {_plain_req(e['op'], e['value'], e.get('value_max'), e.get('unit') or '')}")
    end = "This passes." if passed else "This does not pass."
    return (". ".join(parts) + ". " + end) if parts else end


def validate_rase(rase: Any) -> List[str]:
    """Return a list of problems with a RASE spec (empty list = valid)."""
    errs: List[str] = []
    if not isinstance(rase, dict):
        return ["RASE spec must be an object."]
    reqs = rase.get("requirements")
    if not isinstance(reqs, list) or not reqs:
        errs.append("At least one requirement is needed.")
    for kind in ("requirements", "applicability", "selection", "exceptions"):
        for i, c in enumerate(rase.get(kind) or []):
            if not isinstance(c, dict):
                errs.append(f"{kind}[{i}] must be an object.")
                continue
            if not c.get("param"):
                errs.append(f"{kind}[{i}] has no 'param'.")
            if c.get("op") not in ALL_OPS:
                errs.append(f"{kind}[{i}] has unsupported comparator '{c.get('op')}'.")
            if c.get("op") in NUMERIC_OPS:
                try:
                    float(c.get("value"))
                except (TypeError, ValueError):
                    errs.append(f"{kind}[{i}] needs a numeric 'value'.")
            if c.get("op") == "between" and c.get("value_max") is None:
                errs.append(f"{kind}[{i}] uses 'between' without 'value_max'.")
    if rase.get("requirement_logic", "all") not in {"all", "any"}:
        errs.append("requirement_logic must be 'all' or 'any'.")
    return errs
