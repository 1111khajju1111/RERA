"""Expert review of extracted values and detected objects.

Rules this module enforces:
- the system's own prediction is never overwritten: a snapshot is stored with every review, and
  detected objects keep an `original_prediction` copy from before their first correction;
- every review records the reviewer, the time, the previous value and the new value;
- a correction can re-run the deterministic rules, and the review records which findings changed.
"""

from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.models.auth import User
from app.models.compliance import ComplianceFinding, ComplianceRun
from app.models.drawing import DetectedObject, ExtractedParameter
from app.models.project import Project
from app.models.review import ExpertReview
from app.services.activity_service import log_activity

ACTIONS = {"CONFIRMED", "CORRECTED", "REJECTED"}

PARAM_ELEMENT = {
    "plot_area_sqm": "boundary", "ground_coverage_sqm": "area", "ground_coverage_pct": "area",
    "floor_built_up_area_sqm": "area", "min_habitable_room_area_sqm": "room", "min_habitable_room_width_m": "dimension",
    "corridor_width_m": "dimension", "staircase_width_m": "dimension", "front_setback_m": "dimension",
    "rear_setback_m": "dimension", "side_setback_left_m": "dimension", "side_setback_right_m": "dimension",
    "building_height_m": "dimension", "parking_spaces": "count",
}


def reviewer_name(user: User) -> str:
    prof = getattr(user, "profile", None)
    name = getattr(prof, "full_name", None) if prof is not None else None
    return f"{name} <{user.email}>" if name else user.email


def _latest_findings(db: Session, project_id: uuid.UUID) -> Dict[str, str]:
    run = db.scalar(select(ComplianceRun).where(ComplianceRun.project_id == project_id).order_by(desc(ComplianceRun.executed_at)))
    if run is None:
        return {}
    return {f.rule_code: f.status for f in db.scalars(select(ComplianceFinding).where(ComplianceFinding.run_id == run.id)).all()}


def _rerun(db: Session, project: Project, user: User) -> Dict[str, Any]:
    from app.compliance.engine import run_compliance_evaluation

    before = _latest_findings(db, project.id)
    if not before:
        # nothing has been checked yet, so there is nothing to re-check
        return {"rerun_id": None, "changed": [], "note": "No earlier compliance run."}
    res = run_compliance_evaluation(db, project=project, user_id=user.id, include_ai_explanations=False)
    if res.get("disabled"):
        return {"rerun_id": None, "changed": [], "note": res.get("message")}
    after = _latest_findings(db, project.id)
    changed = [{"rule_code": code, "before": before.get(code), "after": st}
               for code, st in sorted(after.items()) if before.get(code) != st]
    return {"rerun_id": res["run"].id, "changed": changed, "note": None}


def review_parameter(
    db: Session, *, project: Project, user: User, parameter_key: str, action: str,
    value_numeric: Optional[float] = None, unit: Optional[str] = None, note: Optional[str] = None, rerun: bool = True,
) -> ExpertReview:
    action = action.upper()
    if action not in ACTIONS:
        raise ValueError(f"action must be one of {sorted(ACTIONS)}")
    auto = db.scalars(
        select(ExtractedParameter).where(ExtractedParameter.project_id == project.id,
                                         ExtractedParameter.parameter_key == parameter_key,
                                         ExtractedParameter.source != "manual_engineer_input")
        .order_by(desc(ExtractedParameter.confidence))
    ).first()
    predicted = None
    if auto is not None:
        predicted = {"value": auto.value_numeric, "unit": auto.unit, "confidence": auto.confidence, "source": auto.source,
                     "parameter_id": str(auto.id), "provenance": (auto.metadata_json or {}).get("provenance")}
    if action == "CONFIRMED":
        if predicted is None or predicted["value"] is None:
            raise ValueError("There is no extracted value to confirm; use CORRECTED to supply one.")
        value_numeric, unit = predicted["value"], predicted["unit"]
    if action == "CORRECTED" and value_numeric is None:
        raise ValueError("A corrected value is required.")
    if action == "CORRECTED" and predicted is None:
        action_store = "SUPPLIED"
    else:
        action_store = action

    manual = db.scalar(select(ExtractedParameter).where(
        ExtractedParameter.project_id == project.id, ExtractedParameter.parameter_key == parameter_key,
        ExtractedParameter.source == "manual_engineer_input"))
    previous_manual = None
    if manual is not None:
        previous_manual = {"value": manual.value_numeric, "unit": manual.unit, "is_verified": manual.is_verified}

    if action == "REJECTED":
        # the extracted value is wrong and no replacement is known: remove any manual override,
        # and keep the automatic value marked as rejected so the engine cannot treat it as trusted
        if manual is not None:
            db.delete(manual)
        if auto is not None:
            auto.metadata_json = {**(auto.metadata_json or {}), "rejected_by_reviewer": True}
            auto.confidence = min(auto.confidence, 0.3)
            auto.is_verified = False
    else:
        if manual is None:
            manual = ExtractedParameter(project_id=project.id, parameter_key=parameter_key, source="manual_engineer_input")
            db.add(manual)
        manual.value_numeric = float(value_numeric)
        manual.unit = unit
        manual.is_verified = True
        manual.confidence = 1.0
        manual.drawing_id = auto.drawing_id if auto is not None else None
        manual.metadata_json = {"provenance": {"basis": "measured", "method": "checked by a reviewer",
                                               "needs_verification": False, "reviewer": reviewer_name(user)}}

    review = ExpertReview(
        project_id=project.id, drawing_id=auto.drawing_id if auto is not None else None, target_type="parameter",
        target_id=str(auto.id) if auto is not None else None, field=parameter_key,
        element_type=PARAM_ELEMENT.get(parameter_key, "measurement"), predicted_value=predicted,
        expert_value=None if action == "REJECTED" else {"value": float(value_numeric), "unit": unit, "previous_manual": previous_manual},
        action=action_store, reviewer_id=user.id, reviewer_name=reviewer_name(user), note=note,
    )
    db.add(review)
    db.flush()
    if rerun:
        out = _rerun(db, project, user)
        review.rerun_id = out["rerun_id"]
        review.changed_findings = out["changed"]
    log_activity(db, user_id=user.id, project_id=project.id, action_type="EXPERT_REVIEW",
                 description=f"{action_store} {parameter_key}: {predicted['value'] if predicted else '—'} → "
                             f"{'rejected' if action == 'REJECTED' else value_numeric} {unit or ''}".strip(),
                 entity_type="expert_review", entity_id=str(review.id))
    db.commit()
    db.refresh(review)
    return review


def snapshot_object(obj: DetectedObject) -> Dict[str, Any]:
    return {"object_type": obj.object_type, "label": obj.label, "confidence": obj.confidence,
            "recognition_status": obj.recognition_status, "measurements": dict(obj.measurements_json or {}),
            "layer_name": obj.layer_name}


def review_object(
    db: Session, *, project: Project, user: User, obj: DetectedObject, action: str, object_type: Optional[str] = None,
    label: Optional[str] = None, measurements: Optional[Dict[str, Any]] = None, note: Optional[str] = None,
) -> ExpertReview:
    action = action.upper()
    if action not in ACTIONS:
        raise ValueError(f"action must be one of {sorted(ACTIONS)}")
    before = snapshot_object(obj)
    if obj.original_prediction is None:
        obj.original_prediction = before
    if action == "CORRECTED":
        if object_type:
            obj.object_type = object_type
        if label is not None:
            obj.label = label
        if measurements:
            obj.measurements_json = {**(obj.measurements_json or {}), **measurements}
        obj.manually_verified = True
        obj.recognition_status = "CORRECTED"
    elif action == "CONFIRMED":
        obj.manually_verified = True
        obj.recognition_status = "VERIFIED"
    else:
        obj.manually_verified = False
        obj.recognition_status = "REJECTED"
    review = ExpertReview(
        project_id=project.id, drawing_id=obj.drawing_id, target_type="object", target_id=str(obj.id),
        field="object", element_type=(object_type or before["object_type"]), predicted_value=obj.original_prediction,
        expert_value=None if action == "REJECTED" else snapshot_object(obj), action=action, reviewer_id=user.id,
        reviewer_name=reviewer_name(user), note=note,
    )
    db.add(review)
    log_activity(db, user_id=user.id, project_id=project.id, action_type="EXPERT_REVIEW",
                 description=f"{action} {before['object_type']} '{before['label']}'", entity_type="expert_review",
                 entity_id=str(obj.id))
    db.commit()
    db.refresh(review)
    return review


def serialize(r: ExpertReview) -> Dict[str, Any]:
    return {"id": str(r.id), "project_id": str(r.project_id), "drawing_id": str(r.drawing_id) if r.drawing_id else None,
            "target_type": r.target_type, "target_id": r.target_id, "field": r.field, "element_type": r.element_type,
            "predicted_value": r.predicted_value, "expert_value": r.expert_value, "action": r.action,
            "reviewer_name": r.reviewer_name, "note": r.note, "rerun_id": str(r.rerun_id) if r.rerun_id else None,
            "changed_findings": r.changed_findings or [], "created_at": r.created_at.isoformat()}


def ground_truth_records(db: Session, project_id: uuid.UUID) -> List[Dict[str, Any]]:
    """Expert value = ground truth; the stored prediction = prediction. Latest review per field wins.

    Rows where no prediction existed (SUPPLIED) or the reviewer rejected the value without giving the
    right one are left out of the numeric set, and counted separately.
    """
    rows = db.scalars(select(ExpertReview).where(ExpertReview.project_id == project_id, ExpertReview.target_type == "parameter")
                      .order_by(ExpertReview.created_at)).all()
    latest: Dict[str, ExpertReview] = {}
    for r in rows:
        latest[r.field] = r
    out = []
    for key, r in latest.items():
        if r.action not in {"CONFIRMED", "CORRECTED"} or not r.predicted_value or r.predicted_value.get("value") is None:
            continue
        out.append({"id": f"{project_id}:{key}", "parameter": key, "group": PARAM_ELEMENT.get(key, "measurement"),
                    "y_true": r.expert_value["value"], "unit": r.expert_value.get("unit") or "",
                    "y_pred": r.predicted_value["value"], "pred_unit": r.predicted_value.get("unit") or "",
                    "drawing_id": str(r.drawing_id) if r.drawing_id else None, "reviewer": r.reviewer_name,
                    "reviewed_at": r.created_at.isoformat(), "review_action": r.action})
    return out


def review_threshold(db: Session, *, project: Project, user: User, rule_code: str, action: str,
                     note: Optional[str] = None, rerun: bool = True) -> ExpertReview:
    """Confirm (or withdraw) that a context-dependent rule's stored table value applies to this project."""
    from app.models.compliance import ComplianceRule

    action = action.upper()
    if action not in {"CONFIRMED", "REJECTED"}:
        raise ValueError("action must be CONFIRMED or REJECTED")
    rule = db.scalar(select(ComplianceRule).where(ComplianceRule.rule_code == rule_code))
    if rule is None:
        raise ValueError(f"Unknown rule '{rule_code}'.")
    dep = (rule.applicability_conditions or {}).get("context_dependent")
    if not dep:
        raise ValueError(f"Rule '{rule_code}' does not depend on plot context; nothing to confirm.")
    if action == "CONFIRMED" and not (note or "").strip():
        raise ValueError("Say why the stored value applies (e.g. road width, zone, plot size checked).")
    review = ExpertReview(
        project_id=project.id, target_type="threshold", target_id=str(rule.id), field=rule_code, element_type="compliance",
        predicted_value={"threshold": rule.threshold_value, "unit": rule.unit, "depends_on": dep.get("depends_on")},
        expert_value={"applies": action == "CONFIRMED"}, action=action, reviewer_id=user.id,
        reviewer_name=reviewer_name(user), note=note,
    )
    db.add(review)
    db.flush()
    if rerun:
        out = _rerun(db, project, user)
        review.rerun_id = out["rerun_id"]
        review.changed_findings = out["changed"]
    log_activity(db, user_id=user.id, project_id=project.id, action_type="EXPERT_REVIEW",
                 description=f"Threshold {rule_code} {action.lower()} for this project", entity_type="expert_review",
                 entity_id=str(review.id))
    db.commit()
    db.refresh(review)
    return review
