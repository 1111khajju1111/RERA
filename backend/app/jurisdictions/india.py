"""India jurisdiction registry: all 28 States and 8 Union Territories.

This module is a *location reference*, not a source of building rules.

* Every State and UT is selectable so that drawing analysis can run anywhere in India.
* Whether a place has usable building rules is decided at runtime from the
  regulation and rule tables (see ``app.jurisdictions.coverage``), never from this list.
* City and local-authority names are a convenience list for the selector. They are
  marked ``reference_only`` because municipal boundaries and authority names change
  (for example through restructuring or new notifications). A reviewer must confirm
  the competent authority before any rule is attached to it.
* ``rule_set_keys`` links a State to the rule-set identifiers already used by the
  compliance engine. Only rule sets that exist in this codebase are listed. A State
  with no rule set is still fully supported for drawing analysis; its compliance
  coverage is simply reported as NOT AVAILABLE.

Codes follow ISO 3166-2:IN (including the 2023 updates CG, OD, TS and UK).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

COUNTRY_CODE = "IN"
COUNTRY_NAME = "India"

# Rule-set keys that apply in every State/UT. RERA, 2016 is a Central Act; its
# statutory obligations are documentary (disclosures, registration) and are kept
# separate from physical building-measurement rules.
CENTRAL_RULE_SET_KEYS: List[str] = ["India-RERA-2016"]

REGULATION_LEVELS: Dict[int, str] = {
    1: "Central legislation and national standards",
    2: "State RERA Act rules, regulations and notifications",
    3: "State town planning and development regulations",
    4: "Local municipal / development authority building bye-laws",
    5: "Special planning zones, notifications and amendments",
    6: "Project-specific conditions and applicability",
}

REGULATION_CATEGORIES: List[str] = [
    "RERA statutory obligation",
    "National Building Code provision",
    "State development regulation",
    "Local building bye-law",
    "Fire and life safety",
    "Environmental",
    "Accessibility",
    "Central legislation",
    "State RERA regulation",
    "Development authority regulation",
    "Special planning zone or notified area",
]

# The ten layers of the regulatory hierarchy used by the coverage matrix (brief, Part 2.1),
# mapped to the categories / levels stored on rules and documents.
REGULATORY_HIERARCHY: List[Dict[str, object]] = [
    {"key": "central", "label": "Central government regulations", "categories": ["Central legislation", "RERA statutory obligation"], "levels": [1]},
    {"key": "state_rera", "label": "State RERA regulations", "categories": ["State RERA regulation"], "levels": [2]},
    {"key": "state_building", "label": "State town planning and development regulations", "categories": ["State development regulation"], "levels": [3]},
    {"key": "local_bylaws", "label": "Local municipal building bye-laws", "categories": ["Local building bye-law"], "levels": [4]},
    {"key": "development_authority", "label": "Development authority regulations", "categories": ["Development authority regulation"], "levels": []},
    {"key": "special_zones", "label": "Special planning zones and notified areas", "categories": ["Special planning zone or notified area"], "levels": [5]},
    {"key": "fire", "label": "Fire and safety regulations", "categories": ["Fire and life safety"], "levels": []},
    {"key": "environment", "label": "Environmental regulations", "categories": ["Environmental"], "levels": []},
    {"key": "accessibility", "label": "Accessibility requirements", "categories": ["Accessibility"], "levels": []},
    {"key": "nbc", "label": "Applicable National Building Code provisions", "categories": ["National Building Code provision"], "levels": []},
]


@dataclass(frozen=True)
class City:
    name: str
    local_authorities: List[str] = field(default_factory=list)


@dataclass(frozen=True)
class Jurisdiction:
    code: str
    name: str
    kind: str  # "STATE" or "UT"
    capital: str
    cities: List[City]
    rule_set_keys: List[str] = field(default_factory=list)
    aliases: List[str] = field(default_factory=list)

    @property
    def iso_code(self) -> str:
        return f"{COUNTRY_CODE}-{self.code}"


def _c(name: str, *authorities: str) -> City:
    return City(name=name, local_authorities=list(authorities))


STATES: List[Jurisdiction] = [
    Jurisdiction("AP", "Andhra Pradesh", "STATE", "Amaravati", [
        _c("Visakhapatnam", "Greater Visakhapatnam Municipal Corporation"),
        _c("Vijayawada", "Vijayawada Municipal Corporation"),
        _c("Guntur", "Guntur Municipal Corporation"),
        _c("Tirupati", "Tirupati Municipal Corporation"),
        _c("Amaravati", "Andhra Pradesh Capital Region Development Authority"),
    ]),
    Jurisdiction("AR", "Arunachal Pradesh", "STATE", "Itanagar", [
        _c("Itanagar", "Itanagar Municipal Corporation"),
        _c("Pasighat"),
    ]),
    Jurisdiction("AS", "Assam", "STATE", "Dispur", [
        _c("Guwahati", "Guwahati Municipal Corporation", "Guwahati Metropolitan Development Authority"),
        _c("Silchar"),
        _c("Dibrugarh"),
    ]),
    Jurisdiction("BR", "Bihar", "STATE", "Patna", [
        _c("Patna", "Patna Municipal Corporation"),
        _c("Gaya", "Gaya Municipal Corporation"),
        _c("Muzaffarpur", "Muzaffarpur Municipal Corporation"),
        _c("Bhagalpur", "Bhagalpur Municipal Corporation"),
    ]),
    Jurisdiction("CG", "Chhattisgarh", "STATE", "Raipur", [
        _c("Raipur", "Raipur Municipal Corporation"),
        _c("Bhilai", "Bhilai Municipal Corporation"),
        _c("Bilaspur", "Bilaspur Municipal Corporation"),
    ], aliases=["CT"]),
    Jurisdiction("GA", "Goa", "STATE", "Panaji", [
        _c("Panaji", "Corporation of the City of Panaji"),
        _c("Margao", "Margao Municipal Council"),
        _c("Vasco da Gama", "Mormugao Municipal Council"),
    ]),
    Jurisdiction("GJ", "Gujarat", "STATE", "Gandhinagar", [
        _c("Ahmedabad", "Ahmedabad Municipal Corporation", "Ahmedabad Urban Development Authority"),
        _c("Surat", "Surat Municipal Corporation", "Surat Urban Development Authority"),
        _c("Vadodara", "Vadodara Municipal Corporation"),
        _c("Rajkot", "Rajkot Municipal Corporation"),
        _c("Gandhinagar", "Gandhinagar Municipal Corporation"),
    ]),
    Jurisdiction("HR", "Haryana", "STATE", "Chandigarh", [
        _c("Gurugram", "Municipal Corporation of Gurugram", "Gurugram Metropolitan Development Authority"),
        _c("Faridabad", "Municipal Corporation Faridabad"),
        _c("Panipat"),
        _c("Ambala"),
    ]),
    Jurisdiction("HP", "Himachal Pradesh", "STATE", "Shimla", [
        _c("Shimla", "Municipal Corporation Shimla"),
        _c("Dharamshala", "Municipal Corporation Dharamshala"),
        _c("Mandi"),
    ]),
    Jurisdiction("JH", "Jharkhand", "STATE", "Ranchi", [
        _c("Ranchi", "Ranchi Municipal Corporation"),
        _c("Jamshedpur"),
        _c("Dhanbad", "Dhanbad Municipal Corporation"),
    ]),
    Jurisdiction("KA", "Karnataka", "STATE", "Bengaluru", [
        _c("Bengaluru", "Greater Bengaluru Authority", "Bangalore Development Authority"),
        _c("Mysuru", "Mysuru City Corporation"),
        _c("Mangaluru", "Mangaluru City Corporation"),
        _c("Hubballi-Dharwad", "Hubballi-Dharwad Municipal Corporation"),
        _c("Belagavi", "Belagavi City Corporation"),
    ], rule_set_keys=["Karnataka-KMC"]),
    Jurisdiction("KL", "Kerala", "STATE", "Thiruvananthapuram", [
        _c("Thiruvananthapuram", "Thiruvananthapuram Municipal Corporation"),
        _c("Kochi", "Kochi Municipal Corporation"),
        _c("Kozhikode", "Kozhikode Municipal Corporation"),
        _c("Thrissur", "Thrissur Municipal Corporation"),
    ]),
    Jurisdiction("MP", "Madhya Pradesh", "STATE", "Bhopal", [
        _c("Bhopal", "Bhopal Municipal Corporation"),
        _c("Indore", "Indore Municipal Corporation", "Indore Development Authority"),
        _c("Jabalpur", "Jabalpur Municipal Corporation"),
        _c("Gwalior", "Gwalior Municipal Corporation"),
    ]),
    Jurisdiction("MH", "Maharashtra", "STATE", "Mumbai", [
        _c("Mumbai", "Municipal Corporation of Greater Mumbai", "Mumbai Metropolitan Region Development Authority"),
        _c("Pune", "Pune Municipal Corporation", "Pune Metropolitan Region Development Authority"),
        _c("Pimpri-Chinchwad", "Pimpri Chinchwad Municipal Corporation"),
        _c("Nagpur", "Nagpur Municipal Corporation", "Nagpur Metropolitan Region Development Authority"),
        _c("Thane", "Thane Municipal Corporation"),
        _c("Nashik", "Nashik Municipal Corporation"),
        _c("Navi Mumbai", "Navi Mumbai Municipal Corporation", "CIDCO"),
        _c("Aurangabad (Chhatrapati Sambhajinagar)", "Chhatrapati Sambhajinagar Municipal Corporation"),
    ], rule_set_keys=["Maharashtra-UDCPR"]),
    Jurisdiction("MN", "Manipur", "STATE", "Imphal", [
        _c("Imphal", "Imphal Municipal Corporation"),
    ]),
    Jurisdiction("ML", "Meghalaya", "STATE", "Shillong", [
        _c("Shillong", "Shillong Municipal Board"),
        _c("Tura"),
    ]),
    Jurisdiction("MZ", "Mizoram", "STATE", "Aizawl", [
        _c("Aizawl", "Aizawl Municipal Corporation"),
        _c("Lunglei"),
    ]),
    Jurisdiction("NL", "Nagaland", "STATE", "Kohima", [
        _c("Kohima", "Kohima Municipal Council"),
        _c("Dimapur", "Dimapur Municipal Council"),
    ]),
    Jurisdiction("OD", "Odisha", "STATE", "Bhubaneswar", [
        _c("Bhubaneswar", "Bhubaneswar Municipal Corporation", "Bhubaneswar Development Authority"),
        _c("Cuttack", "Cuttack Municipal Corporation"),
        _c("Rourkela", "Rourkela Municipal Corporation"),
    ], aliases=["OR"]),
    Jurisdiction("PB", "Punjab", "STATE", "Chandigarh", [
        _c("Ludhiana", "Municipal Corporation Ludhiana"),
        _c("Amritsar", "Municipal Corporation Amritsar"),
        _c("Jalandhar", "Municipal Corporation Jalandhar"),
        _c("Mohali (SAS Nagar)", "Greater Mohali Area Development Authority"),
    ]),
    Jurisdiction("RJ", "Rajasthan", "STATE", "Jaipur", [
        _c("Jaipur", "Jaipur Development Authority"),
        _c("Jodhpur", "Jodhpur Development Authority"),
        _c("Udaipur"),
        _c("Kota"),
    ]),
    Jurisdiction("SK", "Sikkim", "STATE", "Gangtok", [
        _c("Gangtok", "Gangtok Municipal Corporation"),
    ]),
    Jurisdiction("TN", "Tamil Nadu", "STATE", "Chennai", [
        _c("Chennai", "Greater Chennai Corporation", "Chennai Metropolitan Development Authority"),
        _c("Coimbatore", "Coimbatore City Municipal Corporation"),
        _c("Madurai", "Madurai Municipal Corporation"),
        _c("Tiruchirappalli", "Tiruchirappalli City Municipal Corporation"),
    ]),
    Jurisdiction("TS", "Telangana", "STATE", "Hyderabad", [
        _c("Hyderabad", "Greater Hyderabad Municipal Corporation", "Hyderabad Metropolitan Development Authority"),
        _c("Warangal", "Greater Warangal Municipal Corporation"),
        _c("Karimnagar"),
    ], aliases=["TG"]),
    Jurisdiction("TR", "Tripura", "STATE", "Agartala", [
        _c("Agartala", "Agartala Municipal Corporation"),
    ]),
    Jurisdiction("UP", "Uttar Pradesh", "STATE", "Lucknow", [
        _c("Lucknow", "Lucknow Municipal Corporation", "Lucknow Development Authority"),
        _c("Noida", "New Okhla Industrial Development Authority"),
        _c("Ghaziabad", "Ghaziabad Development Authority"),
        _c("Kanpur", "Kanpur Development Authority"),
        _c("Varanasi", "Varanasi Development Authority"),
        _c("Agra", "Agra Development Authority"),
    ]),
    Jurisdiction("UK", "Uttarakhand", "STATE", "Dehradun", [
        _c("Dehradun", "Mussoorie Dehradun Development Authority"),
        _c("Haridwar", "Haridwar Roorkee Development Authority"),
        _c("Haldwani"),
    ], aliases=["UT"]),
    Jurisdiction("WB", "West Bengal", "STATE", "Kolkata", [
        _c("Kolkata", "Kolkata Municipal Corporation", "Kolkata Metropolitan Development Authority"),
        _c("Howrah", "Howrah Municipal Corporation"),
        _c("Siliguri", "Siliguri Municipal Corporation"),
        _c("Durgapur", "Durgapur Municipal Corporation"),
    ]),
]

UNION_TERRITORIES: List[Jurisdiction] = [
    Jurisdiction("AN", "Andaman and Nicobar Islands", "UT", "Sri Vijaya Puram", [
        _c("Sri Vijaya Puram (Port Blair)", "Sri Vijaya Puram Municipal Council"),
    ]),
    Jurisdiction("CH", "Chandigarh", "UT", "Chandigarh", [
        _c("Chandigarh", "Municipal Corporation Chandigarh"),
    ]),
    Jurisdiction("DH", "Dadra and Nagar Haveli and Daman and Diu", "UT", "Daman", [
        _c("Daman", "Daman Municipal Council"),
        _c("Silvassa", "Silvassa Municipal Council"),
        _c("Diu", "Diu Municipal Council"),
    ]),
    Jurisdiction("DL", "Delhi", "UT", "New Delhi", [
        _c("New Delhi", "New Delhi Municipal Council", "Delhi Development Authority"),
        _c("Delhi", "Municipal Corporation of Delhi", "Delhi Development Authority"),
    ]),
    Jurisdiction("JK", "Jammu and Kashmir", "UT", "Srinagar (summer) / Jammu (winter)", [
        _c("Srinagar", "Srinagar Municipal Corporation", "Srinagar Development Authority"),
        _c("Jammu", "Jammu Municipal Corporation", "Jammu Development Authority"),
    ]),
    Jurisdiction("LA", "Ladakh", "UT", "Leh", [
        _c("Leh"),
        _c("Kargil"),
    ]),
    Jurisdiction("LD", "Lakshadweep", "UT", "Kavaratti", [
        _c("Kavaratti"),
    ]),
    Jurisdiction("PY", "Puducherry", "UT", "Puducherry", [
        _c("Puducherry", "Puducherry Municipality"),
        _c("Karaikal"),
    ]),
]

ALL_JURISDICTIONS: List[Jurisdiction] = STATES + UNION_TERRITORIES

_BY_CODE: Dict[str, Jurisdiction] = {}
for _j in ALL_JURISDICTIONS:
    _BY_CODE[_j.code] = _j
    for _alias in _j.aliases:
        _BY_CODE[_alias] = _j

# Legacy project.jurisdiction values created before the India-wide registry.
LEGACY_RULE_SET_TO_STATE: Dict[str, str] = {
    "Maharashtra-UDCPR": "MH",
    "Karnataka-KMC": "KA",
}


def get_jurisdiction(code: Optional[str]) -> Optional[Jurisdiction]:
    if not code:
        return None
    code = code.strip().upper()
    if code.startswith(f"{COUNTRY_CODE}-"):
        code = code[len(COUNTRY_CODE) + 1:]
    return _BY_CODE.get(code)


def find_by_name(name: Optional[str]) -> Optional[Jurisdiction]:
    if not name:
        return None
    needle = name.strip().lower()
    for j in ALL_JURISDICTIONS:
        if j.name.lower() == needle:
            return j
    return None


def state_for_legacy_rule_set(rule_set_key: Optional[str]) -> Optional[Jurisdiction]:
    code = LEGACY_RULE_SET_TO_STATE.get(rule_set_key or "")
    return get_jurisdiction(code) if code else None


def default_rule_set_key(state: Jurisdiction) -> str:
    """Primary rule-set key stored on ``project.jurisdiction`` for a State/UT.

    States without a rule set get a stable ``IN-XX`` key so that rules can be
    attached later (through the regulation database) without code changes.
    """
    return state.rule_set_keys[0] if state.rule_set_keys else state.iso_code


def applicable_rule_set_keys(
    state_code: Optional[str],
    project_rule_set_key: Optional[str],
    local_authority: Optional[str] = None,
) -> List[str]:
    """Return rule-set keys, most general first, for hierarchical rule selection."""
    keys: List[str] = list(CENTRAL_RULE_SET_KEYS)
    state = get_jurisdiction(state_code) or state_for_legacy_rule_set(project_rule_set_key)
    if state is not None:
        keys.append(state.iso_code)
        keys.extend(state.rule_set_keys)
        if local_authority:
            keys.append(local_authority_key(state.code, local_authority))
    if project_rule_set_key and project_rule_set_key not in keys:
        keys.append(project_rule_set_key)
    # stable de-duplication
    seen: set[str] = set()
    return [k for k in keys if not (k in seen or seen.add(k))]


def local_authority_key(state_code: str, authority_name: str) -> str:
    slug = "".join(ch if ch.isalnum() else "-" for ch in authority_name.strip()).strip("-")
    while "--" in slug:
        slug = slug.replace("--", "-")
    return f"{COUNTRY_CODE}-{state_code.upper()}-LA-{slug}"


def serialize(j: Jurisdiction) -> dict:
    return {
        "code": j.code,
        "iso_code": j.iso_code,
        "name": j.name,
        "kind": j.kind,
        "capital": j.capital,
        "rule_set_keys": list(j.rule_set_keys),
        "cities": [
            {"name": c.name, "local_authorities": list(c.local_authorities), "reference_only": True}
            for c in j.cities
        ],
    }
