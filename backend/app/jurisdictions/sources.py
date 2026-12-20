"""Official source register for jurisdictions.

Only addresses that are government websites and were checked on 2026-12-12 are listed. A listed
portal means "this is where the official documents are published"; it does NOT mean the
application has encoded or verified any rule from it. States not listed here have no checked
source address yet: the coverage matrix shows NOT AVAILABLE for them.

To add a State: put the authority's own government URL here (never a blog or commercial page),
with the date you checked it, then add documents and rules as described in docs/REGULATORY_COVERAGE.md.
"""

from __future__ import annotations

from typing import Dict, List, Optional

CHECKED_ON = "2026-12-12"

# Central sources that apply everywhere
CENTRAL_SOURCES: List[Dict[str, str]] = [
    {"category": "Central legislation", "title": "Real Estate (Regulation and Development) Act, 2016",
     "publisher": "India Code, Legislative Department, Government of India",
     "url": "https://www.indiacode.nic.in/handle/123456789/2158"},
]

STATE_SOURCES: Dict[str, Dict[str, Optional[Dict[str, str]]]] = {
    "AP": {
        "rera_portal": {"title": "Andhra Pradesh Real Estate Regulatory Authority (APRERA)", "url": "https://rera.ap.gov.in/"},
        "building_rules": {
            "title": "Andhra Pradesh Building Rules, 2017 (G.O.Ms.No.119, MA&UD, 28-03-2017) and amendments",
            "url": None,
            "note": ("No official consolidated copy was found. Amendments exist (e.g. G.O.Ms.No.401/2017, 223/2018, 180/2020); "
                     "encoded values come from a secondary copy and are NEEDS HUMAN REVIEW."),
        },
    },
    "TS": {
        "rera_portal": {"title": "Telangana Real Estate Regulatory Authority (TG RERA)", "url": "https://rera.telangana.gov.in/"},
        "building_rules": {
            "title": "Telangana Building Rules, 2012 (G.O.Ms.No.168, MA&UD, 07-04-2012) and amendments",
            "url": "https://buildnow.telangana.gov.in/go-and-act",
            "note": ("Official list of government orders. The 2012 rules have been amended many times, most recently by orders "
                     "of 16-01-2026 and 21-03-2026 (the latter changed the high-rise threshold); no consolidated official "
                     "text was found, so no rules are encoded yet."),
        },
    },
    "MH": {
        "rera_portal": {"title": "Maharashtra Real Estate Regulatory Authority (MahaRERA)", "url": "https://maharera.maharashtra.gov.in/"},
        "building_rules": {
            "title": "Unified Development Control and Promotion Regulations (UDCPR), 2020",
            "url": None,
            "note": "Starter values from a secondary summary; the gazetted text has not been checked.",
        },
    },
    "KA": {
        "rera_portal": {"title": "Real Estate Regulatory Authority, Karnataka (K-RERA)", "url": "https://rera.karnataka.gov.in/"},
        "building_rules": None,
    },
}


def sources_for(code: Optional[str]) -> Dict[str, Optional[Dict[str, str]]]:
    return STATE_SOURCES.get((code or "").upper(), {})
