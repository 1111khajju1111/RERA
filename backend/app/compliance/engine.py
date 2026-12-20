"""Deterministic Building Compliance Rule Engine (strictly decoupled from LLM & Vastu)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.compliance.rase import evaluate_rase, legacy_to_rase
from app.core.units import convert as convert_unit
from app.jurisdictions.india import applicable_rule_set_keys
from app.models.compliance import (
    ComplianceFinding,
    ComplianceRule,
    ComplianceRun,
    FindingEvidence,
)
from app.models.drawing import DetectedObject, Drawing, ExtractedParameter
from app.models.project import Building, Floor, Project, ProjectSettings, Room, Site
from app.rag.rag_service import search_regulatory_passages
from app.services.activity_service import log_activity
from app.services.groq_service import explain_finding_with_rag


def collect_project_parameters(
    db: Session,
    project: Project,
) -> Tuple[Dict[str, Dict[str, Any]], List[str]]:
    """Aggregate normalized parameters from Site, Building, Floors, Rooms, and CAD Extraction."""
    params: Dict[str, Dict[str, Any]] = {}
    conflicts: List[str] = []

    def set_param(key: str, val: Optional[float], unit: str, source: str, confidence: float, is_verified: bool) -> None:
        if val is None:
            return
        existing = params.get(key)
        if existing is not None:
            prev_val = existing["value"]
            if prev_val and abs(prev_val - val) / max(abs(prev_val), 1e-6) > 0.15:
                if bool(is_verified) != bool(existing["is_verified"]):
                    # A person-verified value settles the disagreement with an unverified extraction;
                    # the disagreement is still recorded for the audit trail.
                    conflicts.append(
                        f"Resolved by verified value for '{key}': {existing['source']}={prev_val} vs {source}={val}"
                    )
                else:
                    conflicts.append(
                        f"Conflicting values for '{key}': {existing['source']}={prev_val} vs {source}={val}"
                    )
                    existing["conflict"] = True
            # Prefer verified manual/building input over lower-confidence inferred extraction
            if (is_verified and not existing["is_verified"]) or (confidence > existing["confidence"]):
                params[key] = {
                    "value": float(val),
                    "unit": unit,
                    "source": source,
                    "confidence": confidence,
                    "is_verified": is_verified,
                    "conflict": existing.get("conflict", False),
                }
        else:
            params[key] = {
                "value": float(val),
                "unit": unit,
                "source": source,
                "confidence": confidence,
                "is_verified": is_verified,
                "conflict": False,
            }

    # 1. Extracted CAD parameters
    ext_rows = db.scalars(select(ExtractedParameter).where(ExtractedParameter.project_id == project.id)).all()
    for p in ext_rows:
        if p.value_numeric is not None:
            set_param(
                p.parameter_key,
                p.value_numeric,
                p.unit or "",
                p.source,
                p.confidence,
                p.is_verified,
            )

    # 2. Site metadata
    site = db.scalar(select(Site).where(Site.project_id == project.id))
    if site is not None:
        set_param("plot_area_sqm", site.plot_area_sqm, "sqm", "site_record", 1.0, True)
        set_param("road_width_m", site.road_width_m, "m", "site_record", 1.0, True)

    # 3. Building & Floor records
    building = db.scalar(select(Building).where(Building.project_id == project.id))
    if building is not None:
        set_param("building_height_m", building.building_height_m, "m", "building_record", 1.0, True)
        set_param("total_built_up_area_sqm", building.total_built_up_area_sqm, "sqm", "building_record", 1.0, True)
        set_param("ground_coverage_sqm", building.ground_coverage_sqm, "sqm", "building_record", 1.0, True)
        set_param("front_setback_m", building.front_setback_m, "m", "building_record", 1.0, True)
        set_param("rear_setback_m", building.rear_setback_m, "m", "building_record", 1.0, True)
        set_param("side_setback_left_m", building.side_setback_left_m, "m", "building_record", 1.0, True)
        set_param("side_setback_right_m", building.side_setback_right_m, "m", "building_record", 1.0, True)
        if building.parking_spaces is not None:
            set_param("parking_spaces", float(building.parking_spaces), "spaces", "building_record", 1.0, True)
        set_param("staircase_width_m", building.staircase_width_m, "m", "building_record", 1.0, True)
        set_param("corridor_width_m", building.corridor_width_m, "m", "building_record", 1.0, True)

        floors = db.scalars(select(Floor).where(Floor.building_id == building.id)).all()
        if floors:
            if "building_height_m" not in params:
                total_h = sum((f.floor_to_floor_height_m or 0.0) for f in floors if f.floor_to_floor_height_m)
                if total_h > 0:
                    set_param("building_height_m", round(total_h, 2), "m", "floor_heights_sum", 0.9, True)
            if "total_built_up_area_sqm" not in params:
                total_floor_area = sum((f.area_sqm or 0.0) for f in floors if f.area_sqm)
                if total_floor_area > 0:
                    set_param("total_built_up_area_sqm", round(total_floor_area, 2), "sqm", "floors_area_sum", 0.85, False)

    # 4. Fallback total_built_up_area_sqm from single floor extraction if missing
    if "total_built_up_area_sqm" not in params and "floor_built_up_area_sqm" in params:
        fb = params["floor_built_up_area_sqm"]
        floors_mult = building.total_floors if (building and building.total_floors) else 1
        set_param(
            "total_built_up_area_sqm",
            round(fb["value"] * floors_mult, 2),
            "sqm",
            "floor_extraction_scaled",
            fb["confidence"],
            fb["is_verified"],
        )

    # 5. Derived ratios (FAR / FSI and Ground Coverage %)
    if "plot_area_sqm" in params and params["plot_area_sqm"]["value"] > 0:
        plot_area = params["plot_area_sqm"]["value"]
        if "total_built_up_area_sqm" in params:
            bua = params["total_built_up_area_sqm"]
            fsi = round(bua["value"] / plot_area, 3)
            set_param(
                "far_fsi",
                fsi,
                "ratio",
                "computed_bua_div_plot",
                min(bua["confidence"], params["plot_area_sqm"]["confidence"]),
                bua["is_verified"] and params["plot_area_sqm"]["is_verified"],
            )
        if "ground_coverage_sqm" in params:
            cov = params["ground_coverage_sqm"]
            cov_pct = round((cov["value"] / plot_area) * 100.0, 2)
            set_param(
                "ground_coverage_pct",
                cov_pct,
                "%",
                "computed_coverage_pct",
                min(cov["confidence"], params["plot_area_sqm"]["confidence"]),
                cov["is_verified"] and params["plot_area_sqm"]["is_verified"],
            )

    return params, conflicts


ENGINE_VERSION = "2.0"

# Rule verification statuses that may be evaluated when the project opts in to
# unverified rules. REJECTED / SUPERSEDED rules are never evaluated.
EVALUABLE_UNVERIFIED = {"NEEDS REVIEW", "PARTIALLY VERIFIED", "UNVERIFIED", "PENDING VERIFICATION"}

LOW_CONFIDENCE_THRESHOLD = 0.55

_OPERATORS = {"<=", ">=", "<", ">", "==", "between", "is_true", "is_false"}

_PARAM_LABELS = {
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
    "total_built_up_area_sqm": "total built-up area",
}


def _label(key: str) -> str:
    return _PARAM_LABELS.get(key, key.replace("_", " "))


def rule_to_spec(rule: ComplianceRule) -> Dict[str, Any]:
    """Plain-dict snapshot of a rule; this is what the evaluator and audit record use."""
    return {
        "rule_code": rule.rule_code,
        "name": rule.name,
        "category": rule.category,
        "jurisdiction": rule.jurisdiction,
        "rule_type": getattr(rule, "rule_type", None) or ("range" if rule.operator == "between" else "numeric"),
        "parameter_key": rule.parameter_key,
        "operator": rule.operator,
        "threshold_value": rule.threshold_value,
        "threshold_max": rule.threshold_max,
        "unit": rule.unit,
        "applicability_conditions": rule.applicability_conditions or {},
        "required_parameters": (rule.applicability_conditions or {}).get("required_parameters", []),
        "version": rule.version,
        "verification_status": rule.verification_status,
        "source_document": rule.source_document,
        "clause_ref": rule.clause_ref,
        "regulation_level": getattr(rule, "regulation_level", None),
        "rase": getattr(rule, "rase_spec", None) or None,
    }


def _compare(val: float, op: str, req: float, req_max: Optional[float]) -> Optional[bool]:
    eps = 1e-9 * max(1.0, abs(req))  # boundary values are compliant for inclusive operators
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
    if op == "between":
        if req_max is None:
            return None
        lo, hi = min(req, req_max), max(req, req_max)
        return (lo - eps) <= val <= (hi + eps)
    return None


def _condition_holds(cond: Dict[str, Any], params: Dict[str, Dict[str, Any]]) -> Optional[bool]:
    key = cond.get("param")
    info = params.get(key) if key else None
    if info is None:
        return None
    val = info["value"]
    if cond.get("unit"):
        val = convert_unit(val, info.get("unit"), cond.get("unit"))
        if val is None:
            return None
    return _compare(float(val), str(cond.get("op", ">=")), float(cond.get("value", 0)), cond.get("value_max"))


def check_applicability(
    spec: Dict[str, Any], params: Dict[str, Dict[str, Any]], context: Dict[str, Any]
) -> Tuple[str, str]:
    """Return ("APPLICABLE" | "NOT APPLICABLE" | "UNKNOWN", reason)."""
    cond = spec.get("applicability_conditions") or {}
    cats = cond.get("building_categories")
    if cats and context.get("building_category") and context["building_category"] not in cats and "All" not in cats:
        return "NOT APPLICABLE", f"This rule only applies to {', '.join(cats)} buildings."
    occ = cond.get("occupancy_types")
    if occ:
        if not context.get("occupancy_type"):
            return "UNKNOWN", "The building occupancy type is needed to decide whether this rule applies."
        if context["occupancy_type"] not in occ:
            return "NOT APPLICABLE", f"This rule only applies to occupancy: {', '.join(occ)}."
    all_c = cond.get("all") or []
    any_c = cond.get("any") or []
    for c in all_c:
        ok = _condition_holds(c, params)
        if ok is None:
            return "UNKNOWN", f"We need the {_label(c.get('param', ''))} to decide whether this rule applies."
        if not ok:
            return "NOT APPLICABLE", (
                f"Applies only when {_label(c['param'])} {c.get('op')} {c.get('value')} {c.get('unit', '')}".strip() + "."
            )
    if any_c:
        results = [_condition_holds(c, params) for c in any_c]
        if not any(r is True for r in results):
            if any(r is None for r in results):
                return "UNKNOWN", "Some information needed to decide whether this rule applies is missing."
            return "NOT APPLICABLE", "None of the conditions for this rule apply to this project."
    return "APPLICABLE", ""


def evaluate_rule_spec(
    spec: Dict[str, Any],
    params: Dict[str, Dict[str, Any]],
    context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Pure deterministic evaluation of one rule. No database, no LLM.

    Rules are evaluated in RASE form (Requirement / Applicability / Selection /
    Exception, see ``app.compliance.rase``). Flat legacy rules are converted
    automatically, so their behaviour is unchanged. Returns status
    (PASS | FAIL | NOT DETECTED | NEEDS REVIEW | NOT APPLICABLE), the measured value
    of the primary requirement, a technical description, a plain-language
    explanation, a confidence and the clause-by-clause decision trace.
    """
    context = context or {}
    rase = spec.get("rase") or legacy_to_rase(spec)
    res = evaluate_rase(rase, params, context, rule_type=spec.get("rule_type") or "numeric")
    return apply_context_dependency(spec, res, context)


def apply_context_dependency(spec: Dict[str, Any], res: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
    """A threshold that depends on plot context is not applied as a fixed number until a reviewer
    confirms, for this project, that the stored table row applies. Until then a PASS or FAIL becomes
    NEEDS REVIEW; the explanation still says what the result would be."""
    dep = (spec.get("applicability_conditions") or {}).get("context_dependent")
    if not dep or res.get("status") not in ("PASS", "FAIL"):
        return res
    if spec.get("rule_code") in set(context.get("confirmed_thresholds") or []):
        return {**res, "trace": [*res.get("trace", []), {
            "id": "A-ctx", "kind": "applicability", "param": "context.threshold_confirmed", "op": "is_true",
            "result": True, "text": "a reviewer confirmed this table value applies to the plot",
            "reason": "Threshold confirmed for this project by a reviewer."}]}
    depends = ", ".join(dep.get("depends_on") or ["plot context"])
    would = res["status"]
    return {
        **res,
        "status": "NEEDS REVIEW",
        "confidence": 0.0,
        "description": f"Threshold not confirmed for this plot (depends on {depends}). Against the stored value the result would be {would}. {res.get('description') or ''}".strip(),
        "plain_explanation": (f"This limit is not the same for every plot: it changes with {depends}. "
                              f"Against the value we have stored, this would {'pass' if would == 'PASS' else 'not pass'}, "
                              "but a reviewer must first confirm that this value applies to your plot."),
        "would_be_status": would,
        "trace": [*res.get("trace", []), {
            "id": "A-ctx", "kind": "applicability", "param": "context.threshold_confirmed", "op": "is_true", "result": None,
            "text": f"the stored limit applies to this plot (depends on {depends})",
            "reason": "Not yet confirmed by a reviewer for this project."}],
    }


def _evaluate_rule_deterministically(
    rule: ComplianceRule,
    param_info: Optional[Dict[str, Any]],
) -> Tuple[str, Optional[float], Optional[float], str, float]:
    """Backward-compatible wrapper returning (status, measured, diff, description, confidence)."""
    spec = rule_to_spec(rule)
    params = {rule.parameter_key: param_info} if param_info is not None else {}
    r = evaluate_rule_spec(spec, params, {})
    return r["status"], r["measured_value"], r["difference_value"], r["description"], r["confidence"]


def select_applicable_rules(db: Session, project: Project, include_unverified: bool) -> Tuple[List[ComplianceRule], List[str]]:
    """Hierarchical rule selection: central -> state -> local authority, filtered by category & status."""
    keys = applicable_rule_set_keys(project.state_code, project.jurisdiction, project.local_authority)
    allowed = {"VERIFIED"} | (EVALUABLE_UNVERIFIED if include_unverified else set())
    today = datetime.now(timezone.utc).date().isoformat()
    rows = db.scalars(
        select(ComplianceRule).where(
            ComplianceRule.is_active.is_(True),
            ComplianceRule.jurisdiction.in_(keys),
            (ComplianceRule.building_category == project.building_category)
            | (ComplianceRule.building_category == "All"),
        ).order_by(ComplianceRule.rule_code)
    ).all()
    selected = [
        r for r in rows
        if r.verification_status in allowed and not (r.superseded_date and r.superseded_date <= today)
    ]
    return selected, keys


def run_compliance_evaluation(
    db: Session,
    *,
    project: Project,
    user_id: uuid.UUID,
    include_ai_explanations: bool = True,
    parameter_overrides: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """Execute the compliance rule engine respecting persistent Rule Engine & RAG toggles."""
    settings_row = project.settings
    rule_engine_enabled = settings_row.rule_engine_enabled if settings_row else True
    rag_enabled = settings_row.rag_enabled if settings_row else True

    if not rule_engine_enabled:
        return {
            "disabled": True,
            "rule_engine_enabled": False,
            "rag_enabled": rag_enabled,
            "message": "Compliance Rule Engine is disabled.",
            "run": None,
        }

    include_unverified = bool(getattr(settings_row, "include_unverified_rules", True)) if settings_row else True
    rules, rule_set_keys = select_applicable_rules(db, project, include_unverified)

    params, conflicts = collect_project_parameters(db, project)
    if parameter_overrides:
        for ok_key, ok_val in parameter_overrides.items():
            if ok_val is not None:
                prev_unit = params.get(ok_key, {}).get("unit", "")
                params[ok_key] = {
                    "value": float(ok_val),
                    "unit": prev_unit,
                    "source": "proposed_correction_revision",
                    "confidence": 1.0,
                    "is_verified": True,
                    "conflict": False,
                }
        # Recompute derived ratios when underlying plot/area overrides are applied
        if "plot_area_sqm" in params and params["plot_area_sqm"]["value"] > 0:
            pa = params["plot_area_sqm"]["value"]
            if "total_built_up_area_sqm" in params:
                params["far_fsi"] = {
                    "value": round(params["total_built_up_area_sqm"]["value"] / pa, 3),
                    "unit": "ratio",
                    "source": "proposed_correction_revision",
                    "confidence": 1.0,
                    "is_verified": True,
                    "conflict": False,
                }
            if "ground_coverage_sqm" in params:
                params["ground_coverage_pct"] = {
                    "value": round((params["ground_coverage_sqm"]["value"] / pa) * 100.0, 2),
                    "unit": "%",
                    "source": "proposed_correction_revision",
                    "confidence": 1.0,
                    "is_verified": True,
                    "conflict": False,
                }

    primary_drawing = db.scalar(select(Drawing).where(Drawing.project_id == project.id))
    drawing_objects = (
        db.scalars(select(DetectedObject).where(DetectedObject.drawing_id == primary_drawing.id)).all()
        if primary_drawing
        else []
    )

    def _match_affected_object(rule: ComplianceRule) -> Optional[uuid.UUID]:
        pk = rule.parameter_key
        target_types: List[str] = []
        if "corridor" in pk:
            target_types = ["room", "corridor"]
        elif "staircase" in pk:
            target_types = ["staircase", "room"]
        elif "setback" in pk or "coverage" in pk:
            target_types = ["boundary", "wall"]
        elif "parking" in pk:
            target_types = ["parking"]
        elif "room" in pk:
            target_types = ["room"]

        for obj in drawing_objects:
            lbl = (obj.label or "").lower()
            if "corridor" in pk and "corridor" in lbl:
                return obj.id
            if "staircase" in pk and "stair" in lbl:
                return obj.id
            if "room" in pk and "bed" in lbl:
                return obj.id
            if obj.object_type in target_types:
                return obj.id
        return None

    run = ComplianceRun(
        project_id=project.id,
        triggered_by=user_id,
        jurisdiction=project.jurisdiction,
        rule_engine_enabled=True,
        rag_enabled=rag_enabled,
        status="COMPLETED",
        total_rules=len(rules),
        engine_version=ENGINE_VERSION,
        input_snapshot={
            "engine_version": ENGINE_VERSION,
            "parameters": params,
            "conflicts": conflicts,
            "proposed_overrides": parameter_overrides or {},
            "location": {
                "country_code": project.country_code,
                "state_code": project.state_code,
                "city": project.city,
                "local_authority": project.local_authority,
            },
            "rule_set_keys": rule_set_keys,
            "include_unverified_rules": include_unverified,
            "rules": [rule_to_spec(r) for r in rules],
        },
    )
    db.add(run)
    db.flush()

    passed_c = failed_c = not_det_c = needs_rev_c = not_app_c = 0
    from app.models.review import ExpertReview

    confirmed: Dict[str, bool] = {}
    for rv in db.scalars(select(ExpertReview).where(ExpertReview.project_id == project.id, ExpertReview.target_type == "threshold")
                         .order_by(ExpertReview.created_at)).all():
        confirmed[rv.field] = rv.action == "CONFIRMED"
    context = {"building_category": project.building_category, "occupancy_type": project.occupancy_type,
               "confirmed_thresholds": sorted(k for k, ok in confirmed.items() if ok)}
    findings: List[ComplianceFinding] = []

    for rule in rules:
        evaluation = evaluate_rule_spec(rule_to_spec(rule), params, context)
        status_val = evaluation["status"]
        measured_val = evaluation["measured_value"]
        diff_val = evaluation["difference_value"]
        desc_text = evaluation["description"]
        conf_val = evaluation["confidence"]

        if status_val == "PASS":
            passed_c += 1
        elif status_val == "FAIL":
            failed_c += 1
        elif status_val == "NOT DETECTED":
            not_det_c += 1
        elif status_val == "NOT APPLICABLE":
            not_app_c += 1
        else:
            needs_rev_c += 1

        rag_expl: Optional[str] = None
        evidence_records: List[FindingEvidence] = []

        if rag_enabled and status_val != "NOT APPLICABLE":
            rag_res = search_regulatory_passages(
                db,
                query=f"{rule.name} {rule.clause_ref} {rule.category}",
                jurisdiction=rule.jurisdiction,
                top_k=2,
            )
            passages = rag_res.get("results", [])
            for p in passages:
                ev = FindingEvidence(
                    regulation_chunk_id=p["chunk_id"],
                    source_document=p["regulation_title"],
                    clause_ref=p.get("clause_ref"),
                    page_number=p.get("page_number"),
                    excerpt=p["content"][:500],
                    similarity_score=p.get("similarity_score"),
                )
                evidence_records.append(ev)
            if include_ai_explanations and status_val in {"FAIL", "NEEDS REVIEW"} and passages:
                rag_expl = explain_finding_with_rag(
                    finding_summary=f"{rule.rule_code} - {rule.name}: {desc_text}",
                    passages=passages,
                )
        else:
            # Deterministic rule source metadata still attached as rule provenance
            evidence_records.append(
                FindingEvidence(
                    source_document=rule.source_document,
                    clause_ref=rule.clause_ref,
                    page_number=rule.page_number,
                    excerpt="Regulatory RAG retrieval disabled; deterministic rule metadata provenance attached.",
                    similarity_score=None,
                )
            )

        finding = ComplianceFinding(
            run_id=run.id,
            project_id=project.id,
            rule_id=rule.id,
            rule_code=rule.rule_code,
            rule_name=rule.name,
            category=rule.category,
            status=status_val,
            severity=rule.severity,  # Strictly derived from verified rule metadata
            description=desc_text,
            location_in_drawing=primary_drawing.floor_label if primary_drawing else None,
            affected_object_id=_match_affected_object(rule),
            floor_label=primary_drawing.floor_label if primary_drawing else "Ground Floor",
            measured_value=measured_val,
            required_value=rule.threshold_value,
            difference_value=diff_val,
            unit=rule.unit,
            confidence=conf_val,
            review_status="PENDING_REVIEW",
            rag_explanation=rag_expl,
            rule_verification_status=rule.verification_status,
            rule_version=rule.version,
            regulation_level=rule.regulation_level,
            source_document=rule.source_document,
            clause_ref=rule.clause_ref,
            plain_explanation=evaluation["plain_explanation"],
            decision_trace=evaluation.get("trace") or [],
        )
        db.add(finding)
        db.flush()
        for ev in evidence_records:
            ev.finding_id = finding.id
            db.add(ev)
        findings.append(finding)

    run.passed_count = passed_c
    run.failed_count = failed_c
    run.not_detected_count = not_det_c
    run.needs_review_count = needs_rev_c
    run.not_applicable_count = not_app_c

    log_activity(
        db,
        user_id=user_id,
        project_id=project.id,
        action_type="COMPLIANCE_RUN_EXECUTED",
        description=(
            f"Executed {len(rules)} compliance rules ({project.jurisdiction}): "
            f"{passed_c} PASS, {failed_c} FAIL, {not_det_c} NOT DETECTED, {needs_rev_c} NEEDS REVIEW, "
            f"{not_app_c} NOT APPLICABLE"
        ),
        entity_type="compliance_run",
        entity_id=str(run.id),
    )
    db.commit()
    db.refresh(run)

    return {
        "disabled": False,
        "rule_engine_enabled": True,
        "rag_enabled": rag_enabled,
        "message": (
            "Compliance evaluation completed."
            if rules
            else "No rules are available for this location yet. Your drawing was still analysed, "
            "but nothing was marked as passing or failing."
        ),
        "run": run,
    }
