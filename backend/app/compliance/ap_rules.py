"""Andhra Pradesh starter rule pack in RASE form.

Source: The Andhra Pradesh Building Rules, 2017, issued vide G.O.Ms.No.119, Municipal
Administration & Urban Development (H) Department, dated 28-03-2017.

Status: NEEDS REVIEW. The clause values below were transcribed from a secondary
online copy of the 2017 rules (legitquest.com). They have NOT yet been checked
against the official gazette or against later amendments (amendment G.O.s include
G.O.Ms.No.401 of 15-11-2017, G.O.Ms.No.180 of 01-10-2020 and G.O.Ms.No.273 of
19-12-2025, among others). A reviewer must confirm each value and amendment status
before marking a rule VERIFIED.

Deliberately NOT encoded: Rule 57 / Table-17 (setbacks and height by plot size and
road width). Every copy consulted had a garbled table, so the values could not be
transcribed reliably. They must be entered from the official gazette.
"""

from __future__ import annotations

from typing import Any, Dict, List

AP_SOURCE = "Andhra Pradesh Building Rules, 2017 (G.O.Ms.No.119, MA&UD, dt. 28-03-2017)"
AP_NOTE = (
    "Transcribed from a secondary online copy of the AP Building Rules 2017. Not yet checked against the "
    "official gazette or later amendments (e.g. G.O.Ms.No.401/2017, 180/2020, 273/2025)."
)

# Occupancy vocabulary used by applicability clauses (also offered in the UI).
OCCUPANCY_TYPES: List[str] = [
    "Individual residential",
    "Residential apartments",
    "Educational",
    "Commercial",
    "Hotel",
    "Institutional",
    "Assembly",
    "Industrial",
]

NON_HIGH_RISE = {"id": "A-nhr", "param": "building_height_m", "op": "<", "value": 18, "unit": "m",
                 "text": "non-high-rise building (below 18 m, Rule 2: high-rise is 18 m and above)"}


def _rule(code: str, name: str, category: str, clause: str, rase: Dict[str, Any], plain: str,
          rule_type: str = "numeric", severity: str = "High") -> Dict[str, Any]:
    r1 = rase["requirements"][0]
    return {
        "rule_code": code,
        "name": name,
        "category": category,
        "jurisdiction": "IN-AP",
        "building_category": "All",
        "parameter_key": r1["param"],
        "operator": r1["op"],
        "threshold_value": float(r1.get("value") or 1.0) if r1["op"] not in {"is_true", "is_false", "exists"} else 1.0,
        "threshold_max": r1.get("value_max"),
        "unit": r1.get("unit") or "",
        "severity": severity,
        "applicability_conditions": {},
        "source_document": AP_SOURCE,
        "clause_ref": clause,
        "page_number": None,
        "effective_date": "2017-03-28",
        "source_document_version": "G.O.Ms.No.119 as issued (secondary transcription); later amendments not applied",
        "version": "1.0",
        "is_statutory_rera": False,
        "rule_type": rule_type,
        "regulation_level": 3,
        "regulation_category": "State development regulation",
        "state_code": "AP",
        "source_organisation": "Municipal Administration & Urban Development Department, Government of Andhra Pradesh",
        "source_url": None,
        "plain_language": plain,
        "rase_spec": rase,
    }


AP_RULES: List[Dict[str, Any]] = [
    _rule("AP-HAB-01", "Habitable room size (dwelling units up to 50 sq.m)", "Room dimensions", "Rule 4(1)(b), Table-5", {
        "requirements": [
            {"id": "R1", "param": "min_habitable_room_area_sqm", "op": ">=", "value": 7.5, "unit": "sqm", "text": "habitable room area at least 7.5 sq.m"},
            {"id": "R2", "param": "min_habitable_room_width_m", "op": ">=", "value": 2.1, "unit": "m", "text": "habitable room width at least 2.1 m"},
        ],
        "applicability": [
            {"id": "A1", "param": "dwelling_unit_area_sqm", "op": "<=", "value": 50, "unit": "sqm", "text": "dwelling unit of up to 50 sq.m"},
        ],
        "selection": [], "exceptions": [], "requirement_logic": "all",
    }, "In small homes (up to 50 sq.m) every habitable room must be at least 7.5 sq.m and 2.1 m wide."),
    _rule("AP-HAB-02", "Habitable room size (dwelling units above 50 sq.m)", "Room dimensions", "Rule 4(1)(b), Table-5", {
        "requirements": [
            {"id": "R1", "param": "min_habitable_room_area_sqm", "op": ">=", "value": 9.5, "unit": "sqm", "text": "habitable room area at least 9.5 sq.m"},
            {"id": "R2", "param": "min_habitable_room_width_m", "op": ">=", "value": 2.4, "unit": "m", "text": "habitable room width at least 2.4 m"},
        ],
        "applicability": [
            {"id": "A1", "param": "dwelling_unit_area_sqm", "op": ">", "value": 50, "unit": "sqm", "text": "dwelling unit above 50 sq.m"},
        ],
        "selection": [], "exceptions": [], "requirement_logic": "all",
    }, "In homes above 50 sq.m every habitable room must be at least 9.5 sq.m and 2.4 m wide."),
    _rule("AP-STAIR-01", "Minimum staircase width: individual residential", "Staircase", "Rule 6(14), Table-8", {
        "requirements": [{"id": "R1", "param": "staircase_width_m", "op": ">=", "value": 1.0, "unit": "m", "text": "stairway at least 1.00 m wide"}],
        "applicability": [
            {"id": "A1", "param": "context.occupancy_type", "op": "in", "value": ["Individual residential"], "text": "individual residential building"},
            NON_HIGH_RISE,
        ],
        "selection": [], "exceptions": [], "requirement_logic": "all",
    }, "Stairs in an individual house (below 18 m) must be at least 1 m wide.", severity="Critical"),
    _rule("AP-STAIR-02", "Minimum staircase width: other residential (apartments)", "Staircase", "Rule 6(14), Table-8", {
        "requirements": [{"id": "R1", "param": "staircase_width_m", "op": ">=", "value": 1.25, "unit": "m", "text": "stairway at least 1.25 m wide"}],
        "applicability": [{"id": "A1", "param": "context.occupancy_type", "op": "in", "value": ["Residential apartments"], "text": "residential building other than individual residential"}],
        "selection": [], "exceptions": [], "requirement_logic": "all",
    }, "Stairs in apartment buildings must be at least 1.25 m wide.", severity="Critical"),
    _rule("AP-STAIR-03", "Minimum staircase width: educational buildings", "Staircase", "Rule 6(14), Table-8", {
        "requirements": [{"id": "R1", "param": "staircase_width_m", "op": ">=", "value": 1.5, "unit": "m", "text": "stairway at least 1.50 m wide"}],
        "applicability": [{"id": "A1", "param": "context.occupancy_type", "op": "in", "value": ["Educational"], "text": "educational building"}],
        "selection": [], "exceptions": [], "requirement_logic": "all",
    }, "Stairs in schools and colleges must be at least 1.5 m wide.", severity="Critical"),
    _rule("AP-CORR-01", "Minimum corridor width: individual residential", "Corridors", "Rule 6(15), Table-9", {
        "requirements": [{"id": "R1", "param": "corridor_width_m", "op": ">=", "value": 1.0, "unit": "m", "text": "corridor at least 1.00 m wide"}],
        "applicability": [{"id": "A1", "param": "context.occupancy_type", "op": "in", "value": ["Individual residential"], "text": "individual residential building"}],
        "selection": [], "exceptions": [], "requirement_logic": "all",
    }, "Corridors in an individual house must be at least 1 m wide."),
    _rule("AP-CORR-02", "Minimum corridor width: other residential (apartments)", "Corridors", "Rule 6(15), Table-9", {
        "requirements": [{"id": "R1", "param": "corridor_width_m", "op": ">=", "value": 1.25, "unit": "m", "text": "corridor at least 1.25 m wide"}],
        "applicability": [{"id": "A1", "param": "context.occupancy_type", "op": "in", "value": ["Residential apartments"], "text": "residential building other than individual residential"}],
        "selection": [], "exceptions": [], "requirement_logic": "all",
    }, "Corridors in apartment buildings must be at least 1.25 m wide."),
    _rule("AP-CORR-03", "Minimum corridor width: other buildings (including hotels)", "Corridors", "Rule 6(15), Table-9", {
        "requirements": [{"id": "R1", "param": "corridor_width_m", "op": ">=", "value": 1.5, "unit": "m", "text": "corridor at least 1.50 m wide"}],
        "applicability": [],
        "selection": [
            {"id": "S1", "param": "context.occupancy_type", "op": "in", "value": ["Educational", "Commercial", "Hotel", "Institutional", "Assembly", "Industrial"],
             "text": "any non-residential building, including hotels"},
        ],
        "exceptions": [], "requirement_logic": "all",
    }, "Corridors in non-residential buildings, including hotels, must be at least 1.5 m wide."),
    _rule("AP-STAIR-GEOM-01", "Staircase tread and riser", "Staircase", "Rule 2(172)", {
        "requirements": [
            {"id": "R1", "param": "stair_tread_cm", "op": ">=", "value": 25, "unit": "cm", "text": "tread at least 25 cm"},
            {"id": "R2", "param": "stair_riser_cm", "op": "<=", "value": 17.5, "unit": "cm", "text": "riser at most 17.5 cm"},
        ],
        "applicability": [], "selection": [], "exceptions": [], "requirement_logic": "all",
    }, "Each step must be at least 25 cm deep and no more than 17.5 cm high.", severity="Medium"),
    _rule("AP-RWH-01", "Rain water harvesting structures provided", "Water management", "Rule 57(7)(g); Rule 3(14)(h)(ii)", {
        "requirements": [{"id": "R1", "param": "rain_water_harvesting_provided", "op": "is_true", "unit": "bool",
                          "text": "rain water harvesting structures provided within the plot"}],
        "applicability": [NON_HIGH_RISE],
        "selection": [], "exceptions": [], "requirement_logic": "all",
    }, "Non-high-rise buildings must include rain water harvesting structures inside the plot. This is confirmed from the plan "
       "details, not measured from the drawing.", rule_type="evidence", severity="Medium"),
]

AP_REFERENCE_PAGES = [
    {"page_number": None, "text": (
        "Rule 4(1)(b), Table-5 (AP Building Rules 2017): Habitable rooms — for dwelling units up to 50 sq.m, minimum area 7.5 sq.m, "
        "minimum width 2.1 m, minimum height 2.75 m; for dwelling units above 50 sq.m, minimum area 9.5 sq.m, minimum width 2.4 m, "
        "minimum height 2.75 m.")},
    {"page_number": None, "text": (
        "Rule 6(14), Table-8: Minimum width of stairway — individual residential (non-high-rise) 1.00 m; other residential buildings "
        "1.25 m; educational buildings 1.50 m. Rule 2(172): a staircase shall in no case be less than 1 m wide, with treads of at "
        "least 25 cm and a maximum riser of 17.5 cm.")},
    {"page_number": None, "text": (
        "Rule 6(15), Table-9: Minimum width of corridors — individual residential 1.00 m; other residential buildings 1.25 m; other "
        "buildings including hotels 1.50 m. Rule 57(7)(g): rain water harvesting structures shall be provided for non-high-rise "
        "buildings as given in these Rules; Rule 3(14)(h)(ii): rain water harvesting provisions are to be provided within the plot.")},
]
