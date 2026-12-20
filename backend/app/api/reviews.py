"""Expert review API: confirm, correct or reject extracted measurements and detected objects.

Predictions are never overwritten: every review keeps the system's value next to the reviewer's.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, get_owned_project
from app.models.auth import User
from app.models.drawing import DetectedObject, Drawing
from app.models.evaluation import EvaluationDataset
from app.models.project import Project
from app.models.review import ExpertReview
from app.services import review_service as RS

reviews_router = APIRouter(prefix="/api/reviews", tags=["Expert Review"])


class ParameterReviewRequest(BaseModel):
    parameter_key: str = Field(min_length=1, max_length=120)
    action: Literal["CONFIRMED", "CORRECTED", "REJECTED"]
    value_numeric: Optional[float] = None
    unit: Optional[str] = Field(default=None, max_length=40)
    note: Optional[str] = Field(default=None, max_length=2000)
    rerun: bool = True


class ObjectReviewRequest(BaseModel):
    action: Literal["CONFIRMED", "CORRECTED", "REJECTED"]
    object_type: Optional[str] = Field(default=None, max_length=80)
    label: Optional[str] = Field(default=None, max_length=160)
    measurements: Optional[Dict[str, Any]] = None
    note: Optional[str] = Field(default=None, max_length=2000)


@reviews_router.get("/project/{project_id}")
def list_reviews(project: Project = Depends(get_owned_project), db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    """Full audit trail of human reviews for a project, newest first."""
    rows = db.scalars(select(ExpertReview).where(ExpertReview.project_id == project.id).order_by(desc(ExpertReview.created_at))).all()
    return [RS.serialize(r) for r in rows]


@reviews_router.post("/project/{project_id}/parameters", status_code=201)
def review_parameter(payload: ParameterReviewRequest, project: Project = Depends(get_owned_project),
                     current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Dict[str, Any]:
    try:
        r = RS.review_parameter(db, project=project, user=current_user, parameter_key=payload.parameter_key,
                                action=payload.action, value_numeric=payload.value_numeric, unit=payload.unit,
                                note=payload.note, rerun=payload.rerun)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return RS.serialize(r)


@reviews_router.post("/objects/{object_id}", status_code=201)
def review_object(object_id: uuid.UUID, payload: ObjectReviewRequest, current_user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)) -> Dict[str, Any]:
    obj = db.get(DetectedObject, object_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="Detected object not found.")
    drawing = db.get(Drawing, obj.drawing_id)
    project = db.get(Project, drawing.project_id) if drawing else None
    if project is None or project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied to this drawing.")
    try:
        r = RS.review_object(db, project=project, user=current_user, obj=obj, action=payload.action,
                             object_type=payload.object_type, label=payload.label, measurements=payload.measurements,
                             note=payload.note)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return RS.serialize(r)


class ThresholdReviewRequest(BaseModel):
    rule_code: str = Field(min_length=2, max_length=60)
    action: Literal["CONFIRMED", "REJECTED"]
    note: Optional[str] = Field(default=None, max_length=2000)
    rerun: bool = True


@reviews_router.post("/project/{project_id}/thresholds", status_code=201)
def review_threshold(payload: ThresholdReviewRequest, project: Project = Depends(get_owned_project),
                     current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Confirm that a context-dependent table value (FSI, coverage, height ...) applies to this plot."""
    try:
        r = RS.review_threshold(db, project=project, user=current_user, rule_code=payload.rule_code,
                                action=payload.action, note=payload.note, rerun=payload.rerun)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return RS.serialize(r)


@reviews_router.get("/project/{project_id}/ground-truth")
def ground_truth(project: Project = Depends(get_owned_project), db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Reviewed measurements as a regression dataset: y_true = reviewer, y_pred = system."""
    recs = RS.ground_truth_records(db, project.id)
    return {"task_type": "regression", "ground_truth_source": "expert review in RERA Auditor AI",
            "record_count": len(recs), "records": recs}


@reviews_router.post("/project/{project_id}/ground-truth/dataset", status_code=201)
def ground_truth_dataset(project: Project = Depends(get_owned_project), current_user: User = Depends(get_current_user),
                         db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Save the reviewed measurements as a new evaluation dataset (or a new version of the project's one)."""
    from app.api.evaluation import _dataset_dict, _new_version

    recs = RS.ground_truth_records(db, project.id)
    if not recs:
        raise HTTPException(status_code=422, detail="No confirmed or corrected measurements to export yet.")
    name = f"Expert-reviewed measurements: {project.name}"[:200]
    ds = db.scalar(select(EvaluationDataset).where(EvaluationDataset.owner_id == current_user.id, EvaluationDataset.name == name))
    if ds is None:
        ds = EvaluationDataset(owner_id=current_user.id, name=name, task_type="regression", is_synthetic=False,
                               description="Measurements extracted by the system (y_pred) and checked by a reviewer (y_true).",
                               data_source=f"Project {project.id}", licence="Project-internal")
        db.add(ds)
        db.flush()
    reviewers = sorted({r["reviewer"] for r in recs if r.get("reviewer")})
    v = _new_version(db, ds, recs, ground_truth_source="expert review in RERA Auditor AI",
                     annotation_info=f"Reviewed in the application by {', '.join(reviewers)}. One reviewer per value; "
                                     "no second annotator, so no inter-annotator agreement is available.",
                     change_note=f"Exported {len(recs)} reviewed measurements")
    v.label_verification_status = "PARTIALLY_VERIFIED"
    v.label_verified_by = ", ".join(reviewers)[:200]
    v.label_verified_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(ds)
    return _dataset_dict(db, ds, detail=True)
