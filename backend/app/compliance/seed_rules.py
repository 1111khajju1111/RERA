"""Starter compliance rules (pending source verification) and public statutory RERA 2016 reference passages."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.compliance import ComplianceRule, Regulation, RuleVersion
from app.compliance.ap_rules import AP_NOTE, AP_REFERENCE_PAGES, AP_RULES, AP_SOURCE
from app.rag.rag_service import ingest_regulation_document

INITIAL_RULES = [
    {
        "rule_code": "UDCPR-FSI-01",
        "name": "Maximum Base Floor Space Index (FSI / FAR)",
        "category": "FAR / FSI",
        "jurisdiction": "Maharashtra-UDCPR",
        "building_category": "Residential",
        "parameter_key": "far_fsi",
        "operator": "<=",
        "threshold_value": 1.10,
        "unit": "ratio",
        "severity": "Critical",
        "applicability_conditions": {},
        "source_document": "Maharashtra UDCPR 2020 (Unified Development Control & Promotion Regulations)",
        "clause_ref": "Reg. 6.1.1 / Table 6-A",
        "page_number": 42,
        "effective_date": "2020-12-02",
        "version": "1.0",
        "is_statutory_rera": False,
    },
    {
        "rule_code": "UDCPR-COV-01",
        "name": "Maximum Permissible Ground Coverage",
        "category": "Ground coverage",
        "jurisdiction": "Maharashtra-UDCPR",
        "building_category": "Residential",
        "parameter_key": "ground_coverage_pct",
        "operator": "<=",
        "threshold_value": 50.0,
        "unit": "%",
        "severity": "High",
        "applicability_conditions": {},
        "source_document": "Maharashtra UDCPR 2020",
        "clause_ref": "Reg. 6.2",
        "page_number": 45,
        "effective_date": "2020-12-02",
        "version": "1.0",
        "is_statutory_rera": False,
    },
    {
        "rule_code": "UDCPR-SB-FRONT-01",
        "name": "Minimum Front Margin / Setback (9m-12m Road)",
        "category": "Setbacks",
        "jurisdiction": "Maharashtra-UDCPR",
        "building_category": "Residential",
        "parameter_key": "front_setback_m",
        "operator": ">=",
        "threshold_value": 4.5,
        "unit": "m",
        "severity": "Critical",
        "applicability_conditions": {
            "all": [{"param": "road_width_m", "op": "between", "value": 9.0, "value_max": 12.0, "unit": "m"}]
        },
        "source_document": "Maharashtra UDCPR 2020",
        "clause_ref": "Reg. 6.2.1 / Table 6-D",
        "page_number": 48,
        "effective_date": "2020-12-02",
        "version": "1.1",
        "is_statutory_rera": False,
    },
    {
        "rule_code": "UDCPR-SB-REAR-01",
        "name": "Minimum Rear Marginal Open Space",
        "category": "Setbacks",
        "jurisdiction": "Maharashtra-UDCPR",
        "building_category": "Residential",
        "parameter_key": "rear_setback_m",
        "operator": ">=",
        "threshold_value": 3.0,
        "unit": "m",
        "severity": "High",
        "applicability_conditions": {},
        "source_document": "Maharashtra UDCPR 2020",
        "clause_ref": "Reg. 6.2.2 / Table 6-D",
        "page_number": 49,
        "effective_date": "2020-12-02",
        "version": "1.0",
        "is_statutory_rera": False,
    },
    {
        "rule_code": "UDCPR-SB-SIDE-L-01",
        "name": "Minimum Left Side Marginal Open Space",
        "category": "Setbacks",
        "jurisdiction": "Maharashtra-UDCPR",
        "building_category": "Residential",
        "parameter_key": "side_setback_left_m",
        "operator": ">=",
        "threshold_value": 3.0,
        "unit": "m",
        "severity": "High",
        "applicability_conditions": {},
        "source_document": "Maharashtra UDCPR 2020",
        "clause_ref": "Reg. 6.2.2 / Table 6-D",
        "page_number": 49,
        "effective_date": "2020-12-02",
        "version": "1.0",
        "is_statutory_rera": False,
    },
    {
        "rule_code": "UDCPR-SB-SIDE-R-01",
        "name": "Minimum Right Side Marginal Open Space",
        "category": "Setbacks",
        "jurisdiction": "Maharashtra-UDCPR",
        "building_category": "Residential",
        "parameter_key": "side_setback_right_m",
        "operator": ">=",
        "threshold_value": 3.0,
        "unit": "m",
        "severity": "High",
        "applicability_conditions": {},
        "source_document": "Maharashtra UDCPR 2020",
        "clause_ref": "Reg. 6.2.2 / Table 6-D",
        "page_number": 49,
        "effective_date": "2020-12-02",
        "version": "1.0",
        "is_statutory_rera": False,
    },
    {
        "rule_code": "UDCPR-HEIGHT-01",
        "name": "Maximum Non-High-Rise Building Height",
        "category": "Building height",
        "jurisdiction": "Maharashtra-UDCPR",
        "building_category": "Residential",
        "parameter_key": "building_height_m",
        "operator": "<=",
        "threshold_value": 15.0,
        "unit": "m",
        "severity": "High",
        "applicability_conditions": {},
        "source_document": "Maharashtra UDCPR 2020",
        "clause_ref": "Reg. 6.4 / NBC Part IV",
        "page_number": 52,
        "effective_date": "2020-12-02",
        "version": "1.0",
        "is_statutory_rera": False,
    },
    {
        "rule_code": "UDCPR-STAIR-01",
        "name": "Minimum Staircase Clear Width (Residential Building)",
        "category": "Staircase requirements",
        "jurisdiction": "Maharashtra-UDCPR",
        "building_category": "Residential",
        "parameter_key": "staircase_width_m",
        "operator": ">=",
        "threshold_value": 1.2,
        "unit": "m",
        "severity": "Critical",
        "applicability_conditions": {},
        "source_document": "Maharashtra UDCPR 2020 / NBC Part IV Fire & Life Safety",
        "clause_ref": "Reg. 9.10",
        "page_number": 91,
        "effective_date": "2020-12-02",
        "version": "1.0",
        "is_statutory_rera": False,
    },
    {
        "rule_code": "UDCPR-CORR-01",
        "name": "Minimum Common Corridor Width",
        "category": "Corridor dimensions",
        "jurisdiction": "Maharashtra-UDCPR",
        "building_category": "Residential",
        "parameter_key": "corridor_width_m",
        "operator": ">=",
        "threshold_value": 1.2,
        "unit": "m",
        "severity": "High",
        "applicability_conditions": {},
        "source_document": "Maharashtra UDCPR 2020",
        "clause_ref": "Reg. 9.11",
        "page_number": 93,
        "effective_date": "2020-12-02",
        "version": "1.0",
        "is_statutory_rera": False,
    },
    {
        "rule_code": "UDCPR-ROOM-AREA-01",
        "name": "Minimum Habitable Bedroom / Main Room Area",
        "category": "Room dimensions",
        "jurisdiction": "Maharashtra-UDCPR",
        "building_category": "Residential",
        "parameter_key": "min_habitable_room_area_sqm",
        "operator": ">=",
        "threshold_value": 9.5,
        "unit": "sqm",
        "severity": "Medium",
        "applicability_conditions": {},
        "source_document": "Maharashtra UDCPR 2020",
        "clause_ref": "Reg. 9.2",
        "page_number": 82,
        "effective_date": "2020-12-02",
        "version": "1.0",
        "is_statutory_rera": False,
    },
    {
        "rule_code": "UDCPR-ROOM-WIDTH-01",
        "name": "Minimum Habitable Room Clear Width",
        "category": "Room dimensions",
        "jurisdiction": "Maharashtra-UDCPR",
        "building_category": "Residential",
        "parameter_key": "min_habitable_room_width_m",
        "operator": ">=",
        "threshold_value": 2.4,
        "unit": "m",
        "severity": "Medium",
        "applicability_conditions": {},
        "source_document": "Maharashtra UDCPR 2020",
        "clause_ref": "Reg. 9.2",
        "page_number": 82,
        "effective_date": "2020-12-02",
        "version": "1.0",
        "is_statutory_rera": False,
    },
    {
        "rule_code": "UDCPR-PARK-01",
        "name": "Minimum On-Site Car Parking Provision",
        "category": "Parking",
        "jurisdiction": "Maharashtra-UDCPR",
        "building_category": "Residential",
        "parameter_key": "parking_spaces",
        "operator": ">=",
        "threshold_value": 2.0,
        "unit": "spaces",
        "severity": "Medium",
        "applicability_conditions": {},
        "source_document": "Maharashtra UDCPR 2020",
        "clause_ref": "Reg. 8.1 / Table 8-A",
        "page_number": 74,
        "effective_date": "2020-12-02",
        "version": "1.0",
        "is_statutory_rera": False,
    },
    {
        "rule_code": "RERA-SEC4-AREA-01",
        "name": "RERA Act Section 4(2)(h) Apartment Carpet Area Disclosure",
        "category": "RERA Statutory Obligation",
        "jurisdiction": "India-RERA-2016",
        "building_category": "All",
        "parameter_key": "rera_carpet_area_disclosure_provided",
        "operator": "is_true",
        "threshold_value": 1.0,
        "unit": "bool",
        "severity": "High",
        "applicability_conditions": {},
        "source_document": "The Real Estate (Regulation and Development) Act, 2016",
        "clause_ref": "Section 4(2)(h)",
        "page_number": None,
        "effective_date": "2016-05-01",
        "version": "2.0",
        "is_statutory_rera": True,
        "rule_type": "evidence",
        "regulation_level": 1,
        "regulation_category": "RERA statutory obligation",
        "source_organisation": "India Code (Legislative Department, Ministry of Law and Justice)",
        "source_url": "https://www.indiacode.nic.in/handle/123456789/2158",
        "plain_language": (
            "When registering a project, the promoter must disclose the number, type and carpet area of the "
            "apartments for sale. This is a document requirement: a drawing alone cannot prove it."
        ),
    },
    {
        "rule_code": "KMC-FSI-01",
        "name": "Karnataka Residential Base FAR Limit",
        "category": "FAR / FSI",
        "jurisdiction": "Karnataka-KMC",
        "building_category": "Residential",
        "parameter_key": "far_fsi",
        "operator": "<=",
        "threshold_value": 1.75,
        "unit": "ratio",
        "severity": "Critical",
        "applicability_conditions": {},
        "source_document": "Karnataka Town & Country Planning / BBMP Zonal Regulations",
        "clause_ref": "Table 10 / Zonal Reg.",
        "page_number": 18,
        "effective_date": "2015-01-01",
        "version": "1.0",
        "is_statutory_rera": False,
    },
]

RERA_PUBLIC_STATUTE_PAGES = [
    {
        "page_number": 1,
        "text": (
            "Section 4(2)(d): The promoter shall enclose the sanctioned plan, layout plan and specifications "
            "of the proposed project or the phase thereof, and the whole project as sanctioned by the competent authority.\n\n"
            "Section 4(2)(h): The promoter shall disclose the number, type and the carpet area of apartments for sale "
            "in the project along with the area of the exclusive balcony or verandah areas and the exclusive open terrace areas."
        ),
    },
    {
        "page_number": 2,
        "text": (
            "Section 14(1): Adherence to sanctioned plans and project specifications by the promoter — The proposed project "
            "shall be developed and completed by the promoter in accordance with the sanctioned plans, layout plans and "
            "specifications as approved by the competent authorities.\n\n"
            "Section 14(2): The promoter shall not make any additions and alterations in the sanctioned plans, layout plans "
            "and specifications of the building or the common areas within the project without the previous written consent "
            "of at least two-thirds of the allottees, other than the promoter."
        ),
    },
]

UDCPR_REFERENCE_SUMMARY_PAGES = [
    {
        "page_number": 42,
        "text": (
            "Reg. 6.1.1 / Table 6-A (Maharashtra UDCPR): Basic FSI for non-congested residential plots up to 12m road width "
            "is 1.10. FSI equals Total Built-Up Area divided by Net Plot Area.\n\n"
            "Reg. 6.2 (Ground Coverage): Maximum permissible ground coverage for residential plots is 50% of net plot area."
        ),
    },
    {
        "page_number": 48,
        "text": (
            "Reg. 6.2.1 / Table 6-D (Setbacks & Marginal Open Spaces): Front marginal open space for residential buildings "
            "abutting roads between 9m and 12m width must be at least 4.5 meters. Rear and side marginal open spaces for "
            "buildings up to 15m height must be at least 3.0 meters.\n\n"
            "Reg. 9.2 (Habitable Room Dimensions): Every habitable bedroom or living room shall have a minimum floor area "
            "of 9.5 sq.m. and a minimum clear width of 2.4 meters.\n\n"
            "Reg. 9.10 & 9.11 (Means of Access, Staircases & Corridors): Minimum clear width of residential staircase "
            "and common corridor shall be 1.2 meters for safe evacuation and fire life-safety circulation."
        ),
    },
]


# Thresholds that are one row of a table whose value depends on the plot. They must not be applied as a
# single fixed number everywhere (brief, Part 2.5). The engine reports NEEDS REVIEW for them until a reviewer
# confirms for the project that the stored row applies (see app.compliance.engine.apply_context_dependency).
CONTEXT_DEPENDENT_RULES = {
    "UDCPR-FSI-01": ["road width", "plot area", "type of area (municipal corporation, council, rural)", "premium FSI and TDR"],
    "UDCPR-COV-01": ["zone", "plot area", "use"],
    "UDCPR-HEIGHT-01": ["road width", "fire-service clearance", "zone"],
    "UDCPR-PARK-01": ["number and size of units", "city class", "use"],
    "UDCPR-SB-REAR-01": ["building height", "plot depth"],
    "UDCPR-SB-SIDE-L-01": ["building height", "plot width"],
    "UDCPR-SB-SIDE-R-01": ["building height", "plot width"],
    "KMC-FSI-01": ["zone", "road width", "planning authority"],
}

for _r in INITIAL_RULES:
    if _r["rule_code"] in CONTEXT_DEPENDENT_RULES:
        _r["applicability_conditions"] = {**(_r.get("applicability_conditions") or {}),
                                          "context_dependent": {"depends_on": CONTEXT_DEPENDENT_RULES[_r["rule_code"]]}}
        _r["version"] = "1.1"

UNVERIFIED_SEED_NOTE = (
    "Threshold transcribed from a secondary summary of the regulation. The clause number, page number and "
    "current applicability have NOT been checked against the official gazetted text. A qualified reviewer "
    "must verify this rule before it is relied on."
)

_STATE_DEFAULTS = {
    "Maharashtra-UDCPR": {
        "state_code": "MH",
        "regulation_level": 3,
        "regulation_category": "State development regulation",
        "source_organisation": "Urban Development Department, Government of Maharashtra",
    },
    "Karnataka-KMC": {
        "state_code": "KA",
        "regulation_level": 4,
        "regulation_category": "Local building bye-law",
        "source_organisation": "Karnataka Urban Development Department / local planning authority (to be confirmed)",
    },
}


def _seed_rule_values(rule_def: dict) -> dict:
    values = dict(rule_def)
    if values.get("jurisdiction") == "Maharashtra-UDCPR":
        values.setdefault("source_document_version", "UDCPR 2020 per secondary summary; gazette edition and amendments not checked")
    for k, v in _STATE_DEFAULTS.get(values["jurisdiction"], {}).items():
        values.setdefault(k, v)
    values.setdefault("rule_type", "range" if values.get("operator") == "between" else "numeric")
    return values


def seed_initial_compliance_data(db: Session) -> None:
    """Idempotently seed starter rules and public statutory references.

    Starter rules are seeded with verification_status = "NEEDS REVIEW" because their
    references were not checked against official gazetted documents. Rules that a
    reviewer has since verified in the database are left untouched.
    """
    for rule_def in [*INITIAL_RULES, *AP_RULES]:
        values = _seed_rule_values(rule_def)
        existing = db.scalar(select(ComplianceRule).where(ComplianceRule.rule_code == values["rule_code"]))
        if existing is None:
            rule = ComplianceRule(
                **values,
                verification_status="NEEDS REVIEW",
                reviewer_metadata={"status_reason": AP_NOTE if values.get("state_code") == "AP" else UNVERIFIED_SEED_NOTE,
                                   "seeded_by": "system"},
                is_active=True,
            )
            db.add(rule)
            db.flush()
            db.add(
                RuleVersion(
                    rule_id=rule.id,
                    version=rule.version,
                    snapshot_json=values,
                    change_note="Initial starter rule (pending source verification)",
                )
            )
            continue

        meta = existing.reviewer_metadata or {}
        is_system_seed = meta.get("seeded_by") == "system" or str(meta.get("verified_by", "")).startswith("System Seed")
        if not is_system_seed:
            continue  # a human reviewer owns this rule now
        changed = False
        version_changed = existing.version != values.get("version")
        # Upgrade legacy seeds that were wrongly marked VERIFIED without a source check.
        if existing.verification_status == "VERIFIED":
            existing.verification_status = "NEEDS REVIEW"
            changed = True
        for k, v in values.items():
            if k in {"rule_code"}:
                continue
            if getattr(existing, k, None) != v and (version_changed or getattr(existing, k, None) is None):
                setattr(existing, k, v)
                changed = True
        if changed:
            existing.reviewer_metadata = {"status_reason": UNVERIFIED_SEED_NOTE, "seeded_by": "system"}
            db.add(
                RuleVersion(
                    rule_id=existing.id,
                    version=existing.version,
                    snapshot_json=values,
                    change_note="Starter rule metadata updated; status set to NEEDS REVIEW pending source verification",
                )
            )

    existing_rera = db.scalar(
        select(Regulation).where(Regulation.title == "The Real Estate (Regulation and Development) Act, 2016 - Key Plan Clauses")
    )
    if existing_rera is None:
        rera_reg = Regulation(
            title="The Real Estate (Regulation and Development) Act, 2016 - Key Plan Clauses",
            authority="Parliament of India / Ministry of Housing & Urban Affairs",
            jurisdiction="India-RERA-2016",
            document_type="Central Statute",
            version="2016",
            effective_date="2016-05-01",
            source_url="https://www.indiacode.nic.in/handle/123456789/2158",
            verification_status="PARTIALLY VERIFIED",
            file_format="txt",
            regulation_level=1,
            regulation_category="RERA statutory obligation",
            source_organisation="India Code",
            metadata_json={"note": "Short excerpts of selected sections. Compare with the official India Code text before citing."},
        )
        db.add(rera_reg)
        db.flush()
        ingest_regulation_document(db, regulation=rera_reg, pages=RERA_PUBLIC_STATUTE_PAGES)
    elif existing_rera.verification_status == "VERIFIED" and existing_rera.regulation_level is None:
        existing_rera.verification_status = "PARTIALLY VERIFIED"
        existing_rera.regulation_level = 1
        existing_rera.regulation_category = "RERA statutory obligation"
        existing_rera.source_organisation = "India Code"

    existing_udcpr = db.scalar(
        select(Regulation).where(Regulation.title == "Maharashtra UDCPR 2020 - Core Dimensional Rules Reference")
    )
    if existing_udcpr is None:
        udcpr_reg = Regulation(
            title="Maharashtra UDCPR 2020 - Core Dimensional Rules Reference",
            authority="Urban Development Department, Government of Maharashtra",
            jurisdiction="Maharashtra-UDCPR",
            document_type="Development Control Regulation",
            version="2020",
            effective_date="2020-12-02",
            verification_status="NEEDS REVIEW",
            file_format="txt",
            state_code="MH",
            regulation_level=3,
            regulation_category="State development regulation",
            source_organisation="Urban Development Department, Government of Maharashtra",
            metadata_json={"note": UNVERIFIED_SEED_NOTE},
        )
        db.add(udcpr_reg)
        db.flush()
        ingest_regulation_document(db, regulation=udcpr_reg, pages=UDCPR_REFERENCE_SUMMARY_PAGES)
    elif existing_udcpr.verification_status == "VERIFIED" and existing_udcpr.regulation_level is None:
        existing_udcpr.verification_status = "NEEDS REVIEW"
        existing_udcpr.state_code = "MH"
        existing_udcpr.regulation_level = 3
        existing_udcpr.regulation_category = "State development regulation"
        existing_udcpr.metadata_json = {"note": UNVERIFIED_SEED_NOTE}

    existing_ap = db.scalar(select(Regulation).where(Regulation.title == "Andhra Pradesh Building Rules 2017 - Reference Summary"))
    if existing_ap is None:
        ap_reg = Regulation(
            title="Andhra Pradesh Building Rules 2017 - Reference Summary",
            authority="Municipal Administration & Urban Development Department, Government of Andhra Pradesh",
            jurisdiction="IN-AP",
            document_type="State Building Rules",
            version="2017 (G.O.Ms.No.119)",
            effective_date="2017-03-28",
            verification_status="NEEDS REVIEW",
            file_format="txt",
            state_code="AP",
            regulation_level=3,
            regulation_category="State development regulation",
            source_organisation="MA&UD Department, Government of Andhra Pradesh",
            metadata_json={"note": AP_NOTE, "source": AP_SOURCE},
        )
        db.add(ap_reg)
        db.flush()
        ingest_regulation_document(db, regulation=ap_reg, pages=AP_REFERENCE_PAGES)

    db.commit()
