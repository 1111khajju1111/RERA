"""Rule-based (regex + keyword) baseline for regulation text -> RASE.

This is the *non-LLM baseline* for the stage-1 experiment. It is deliberately simple
and transparent so that any gain from an LLM extractor can be measured against it.
It only recognises the parameters listed in PARAM_PATTERNS; everything it cannot
map is reported in ``unmapped`` instead of being guessed.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

# (regex on lower-cased text, parameter, default unit). Order matters: specific first.
PARAM_PATTERNS: List[Tuple[str, str, str]] = [
    (r"\btread", "stair_tread_cm", "cm"),
    (r"\briser\b|(?<!-)\brise\b", "stair_riser_cm", "cm"),
    (r"stair(way|case)?s?\b.*\bwidth|\bwidth\b.*stair", "staircase_width_m", "m"),
    (r"corridor", "corridor_width_m", "m"),
    (r"habitable.*\bwidth|\bwidth\b.*habitable", "min_habitable_room_width_m", "m"),
    (r"habitable.*\barea|\barea\b.*habitable|habitable room", "min_habitable_room_area_sqm", "sqm"),
    (r"front (marginal open space|setback|margin)", "front_setback_m", "m"),
    (r"rear (marginal open space|setback|margin)", "rear_setback_m", "m"),
    (r"side (marginal open space|setback|margin)", "side_setback_left_m", "m"),
    (r"ground coverage|plot coverage", "ground_coverage_pct", "%"),
    (r"\bfsi\b|\bfar\b|floor space index|floor area ratio", "far_fsi", "ratio"),
    (r"parking", "parking_spaces", "spaces"),
    (r"rain ?water harvesting", "rain_water_harvesting_provided", "bool"),
    (r"carpet area", "rera_carpet_area_disclosure_provided", "bool"),
    (r"building height|height of (the )?building", "building_height_m", "m"),
]

COND_PARAMS: List[Tuple[str, str, str]] = [
    (r"dwelling unit", "dwelling_unit_area_sqm", "sqm"),
    (r"road", "road_width_m", "m"),
    (r"height|high", "building_height_m", "m"),
    (r"plot", "plot_area_sqm", "sqm"),
]

UNIT_RE = r"(sq\.?\s?m\.?|sqm|square met(?:er|re)s?|m2|cm|mm|met(?:er|re)s?|m\b|%|percent)"
NUM = r"(\d+(?:\.\d+)?)"

_GAP = r"(?:\s+[a-z.,()/-]+){0,9}?"  # up to 9 words between the cue and the number
REQ_PATTERNS: List[Tuple[str, str]] = [
    (rf"(?:not be less than|not less than|no less than|at least|minimum|min\.)" + _GAP + rf"\s+{NUM}\s*{UNIT_RE}?", ">="),
    (rf"(?:not exceed|shall not be more than|not more than|maximum|max\.|at most)" + _GAP + rf"\s+{NUM}\s*{UNIT_RE}?", "<="),
]

OCCUPANCY_CUES = [
    (r"individual residential", "Individual residential"),
    (r"other residential|apartment", "Residential apartments"),
    (r"educational|school", "Educational"),
    (r"hotel", "Hotel"),
]


def _unit(u: Optional[str], default: str) -> str:
    if not u:
        return default
    u = u.lower().replace(" ", "")
    if u.startswith("sq") or u in {"m2", "squaremeters", "squaremetres"}:
        return "sqm"
    if u in {"%", "percent"}:
        return "%"
    if u.startswith("cm"):
        return "cm"
    if u.startswith("mm"):
        return "mm"
    return "m"


def _param_for(text: str, table: List[Tuple[str, str, str]]) -> Optional[Tuple[str, str]]:
    for rx, p, u in table:
        if re.search(rx, text):
            return p, u
    return None


def _sentences(text: str) -> List[str]:
    parts = re.split(r"(?<=[.;])\s+(?=[A-Z(])", text.strip())
    out: List[str] = []
    for p in parts:
        out.extend(s.strip() for s in re.split(r";\s+", p) if s.strip())
    return out


def extract(text: str, extra_patterns: Optional[List[Tuple[str, str, str]]] = None) -> Dict[str, Any]:
    """Return {'rase': spec, 'unmapped': [...]} for one regulation clause.

    ``extra_patterns`` are learned (regex, parameter, unit) cues from expert-approved rules
    (see active_learning.py). They rank after the built-in patterns, so learning can add
    vocabulary but never overrides a built-in match.
    """
    table = PARAM_PATTERNS + list(extra_patterns or [])
    low_all = text.lower()
    requirements: List[Dict[str, Any]] = []
    applicability: List[Dict[str, Any]] = []
    selection: List[Dict[str, Any]] = []
    exceptions: List[Dict[str, Any]] = []
    unmapped: List[str] = []

    # applicability: thresholds on context quantities ("for dwelling units up to 50 sq.m")
    for m in re.finditer(rf"(dwelling units?|roads?|plots?|buildings?)[^.;]*?(up to|upto|not exceeding|below|less than|above|exceeding|more than|between)\s*{NUM}\s*(?:{UNIT_RE}\s*)?(?:(?:and|to|-)\s*{NUM})?\s*{UNIT_RE}?", low_all):
        subject, word, v1, u1, v2, u = m.groups()
        u = u or u1
        if re.search(r"\bnot( be)?\s*$", low_all[max(0, m.start(2) - 8): m.start(2)]):
            continue  # "not less than" is a requirement, not an applicability condition
        nearest = re.findall(r"dwelling units?|roads?|plots?|buildings?", low_all[m.start(): m.start(2)])
        subject = nearest[-1] if nearest else subject
        tail = low_all[m.end(): m.end() + 15]
        cp = _param_for(subject, COND_PARAMS) or _param_for(tail, COND_PARAMS)
        if not cp and subject.startswith("building") and _unit(u, "m") == "m":
            cp = ("building_height_m", "m")
        if not cp:
            continue
        op = {"up to": "<=", "upto": "<=", "not exceeding": "<=", "below": "<", "less than": "<",
              "above": ">", "exceeding": ">", "more than": ">", "between": "between"}[word]
        clause = {"id": f"A{len(applicability) + 1}", "param": cp[0], "op": op, "value": float(v1),
                  "unit": _unit(u, cp[1]), "text": m.group(0).strip()}
        if op == "between" and v2:
            clause["value_max"] = float(v2)
        applicability.append(clause)
    for rx, occ in OCCUPANCY_CUES:
        if re.search(rx, low_all):
            selection.append({"id": f"S{len(selection) + 1}", "param": "context.occupancy_type", "op": "in",
                              "value": [occ], "text": occ})
    if not selection and re.search(r"residential (plots?|buildings?|common)|\bresidential\b", low_all) and not any(
            a["param"] == "dwelling_unit_area_sqm" for a in applicability):
        applicability.append({"id": f"A{len(applicability) + 1}", "param": "context.building_category", "op": "in",
                              "value": ["Residential"], "text": "residential"})
    if len(selection) == 1:  # a single occupancy cue is an applicability condition, not a selection
        c = selection.pop()
        c["id"] = f"A{len(applicability) + 1}"
        applicability.append(c)

    # exceptions: kept as text, parameter unknown -> flagged for the reviewer
    for m in re.finditer(r"(except|unless|provided that|shall not apply)[^.;]*", low_all):
        unmapped.append(f"Possible exception not encoded: '{m.group(0).strip()}'")

    # requirements: one per numeric constraint, mapped to the parameter named closest before it
    for sent in _sentences(text):
        low = sent.lower()
        pm_bool = _param_for(low, table)
        if pm_bool and pm_bool[1] == "bool" and re.search(r"\b(shall|must)\b", low):
            if re.search(r"\bprovided\b|\bdisclose", low):
                requirements.append({"id": f"R{len(requirements) + 1}", "param": pm_bool[0], "op": "is_true",
                                     "unit": "bool", "text": sent.strip()[:160]})
                continue
        found: List[Tuple[int, int, str, str, Optional[str]]] = []
        for rx, op in REQ_PATTERNS:
            for m in re.finditer(rx, low):
                if any(not (m.end() <= a or m.start() >= b) for a, b, *_ in found):
                    continue
                found.append((m.start(), m.end(), op, m.group(1), m.group(2) if m.lastindex and m.lastindex >= 2 else None))
        found.sort()
        prev_end = 0
        for start, end, op, v, u in found:
            seg = low[prev_end:end]
            pm = _param_for(seg, table) or _param_for(low[:end], table)
            prev_end = end
            if pm is None:
                unmapped.append(f"Number {v} {u or ''} found but no known parameter: '{sent.strip()[:80]}'")
                continue
            if any(isinstance(a.get("value"), (int, float)) and abs(float(v) - float(a["value"])) < 1e-9
                   for a in applicability):
                continue
            requirements.append({"id": f"R{len(requirements) + 1}", "param": pm[0], "op": op, "value": float(v),
                                 "unit": _unit(u, pm[1]), "text": low[start:end].strip()[:160]})
    if not requirements:
        pm = _param_for(low_all, table)
        if pm and pm[1] == "bool" and re.search(r"\b(shall|must)\b", low_all):
            requirements.append({"id": "R1", "param": pm[0], "op": "is_true", "unit": "bool", "text": text.strip()[:160]})
    return {
        "rase": {"requirements": requirements, "applicability": applicability, "selection": selection,
                 "exceptions": exceptions, "requirement_logic": "all"},
        "unmapped": unmapped,
    }
