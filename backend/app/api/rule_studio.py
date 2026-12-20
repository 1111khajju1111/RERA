"""Rule Studio: regulation text -> RASE draft -> human review -> rule (human-in-the-loop).

Drafts never influence compliance results. Approval (administrators only) creates a
ComplianceRule with verification_status = NEEDS REVIEW: an approved structure is not
the same as a verified source, which needs a separate check of the official text.
"""

from __future__ import annotations

import re
import uuid
from typing import Any, Dict, List, Optional

import yaml
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.compliance.ap_rules import OCCUPANCY_TYPES
from app.compliance.rase import evaluate_rase, validate_rase
from app.core.database import get_db
from app.core.deps import get_current_user, require_admin_user
from app.jurisdictions.india import get_jurisdiction
from app.models.auth import User
from app.models.compliance import ComplianceRule, RuleDraft, RuleVersion
from app.rase_extraction.heuristic import extract as heuristic_extract
from app.rase_extraction.llm import KNOWN_PARAMS, extract_with_llm, llm_available
from app.services.activity_service import log_activity

rule_studio_router = APIRouter(prefix="/api/rule-studio", tags=["Rule Studio"])


class ExtractRequest(BaseModel):
    text: str = Field(min_length=10, max_length=20000)
    extractor: str = Field(default="heuristic", pattern="^(heuristic|llm)$")
    split_clauses: bool = True
    source_document: Optional[str] = Field(default=None, max_length=255)
    clause_ref: Optional[str] = Field(default=None, max_length=120)
    page_number: Optional[int] = Field(default=None, ge=1)
    source_url: Optional[str] = Field(default=None, max_length=1000)
    state_code: Optional[str] = Field(default=None, max_length=8)


class DraftUpdate(BaseModel):
    rase_spec: Optional[Dict[str, Any]] = None
    proposed_rule: Optional[Dict[str, Any]] = None
    review_notes: Optional[str] = Field(default=None, max_length=4000)


class DraftTest(BaseModel):
    parameters: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    context: Dict[str, Any] = Field(default_factory=dict)


class ApproveRequest(BaseModel):
    rule_code: str = Field(min_length=3, max_length=60, pattern=r"^[A-Za-z0-9._-]+$")
    name: str = Field(min_length=3, max_length=255)
    category: str = Field(min_length=2, max_length=80)
    severity: str = Field(default="High", pattern="^(Critical|High|Medium|Low|Informational)$")
    building_category: str = Field(default="All", max_length=120)
    review_notes: Optional[str] = Field(default=None, max_length=4000)


def _split(text: str) -> List[str]:
    parts = re.split(r"(?<=[.;])\s+(?=[A-Z(])|\n{2,}", text.strip())
    clauses = [p.strip() for p in parts if p and re.search(r"\b(shall|must|should|minimum|maximum|not less than|not exceed)\b", p, re.I)]
    return clauses or [text.strip()]


def _draft_dict(d: RuleDraft) -> Dict[str, Any]:
    return {
        "id": str(d.id), "source_text": d.source_text, "source_document": d.source_document, "clause_ref": d.clause_ref,
        "page_number": d.page_number, "source_url": d.source_url, "state_code": d.state_code, "jurisdiction": d.jurisdiction,
        "extractor": d.extractor, "rase_spec": d.rase_spec, "proposed_rule": d.proposed_rule,
        "validation_errors": d.validation_errors, "status": d.status, "review_notes": d.review_notes,
        "created_rule_id": str(d.created_rule_id) if d.created_rule_id else None,
        "created_at": d.created_at.isoformat(), "updated_at": d.updated_at.isoformat(),
    }


def _owned(db: Session, draft_id: uuid.UUID, user: User) -> RuleDraft:
    d = db.get(RuleDraft, draft_id)
    if d is None:
        raise HTTPException(status_code=404, detail="Draft not found.")
    if d.owner_id != user.id and not user.is_admin:
        raise HTTPException(status_code=403, detail="You do not have access to this draft.")
    return d


@rule_studio_router.get("/status")
def studio_status(current_user: User = Depends(get_current_user)) -> Dict[str, Any]:
    return {
        "extractors": {
            "heuristic": {"available": True, "description": "Rule-based baseline. Fast and transparent; only knows common parameters."},
            "llm": {**llm_available(), "description": "LLM extractor with schema validation. Output is a draft only."},
        },
        "known_parameters": KNOWN_PARAMS,
        "occupancy_types": OCCUPANCY_TYPES,
        "is_admin": current_user.is_admin,
        "notice": "Drafts never change compliance results. Approved rules start as NEEDS REVIEW until their source is verified.",
    }


@rule_studio_router.post("/extract", status_code=201)
def extract_drafts(payload: ExtractRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    state = get_jurisdiction(payload.state_code) if payload.state_code else None
    if payload.state_code and state is None:
        raise HTTPException(status_code=422, detail=f"Unknown Indian State/UT code '{payload.state_code}'.")
    if payload.extractor == "llm" and not llm_available()["available"]:
        raise HTTPException(status_code=422, detail=f"The LLM extractor is not available: {llm_available()['reason']}")
    clauses = _split(payload.text) if payload.split_clauses else [payload.text.strip()]
    if len(clauses) > 40:
        raise HTTPException(status_code=422, detail="At most 40 clauses per request. Split the document into smaller parts.")
    out: List[RuleDraft] = []
    for clause in clauses:
        if payload.extractor == "llm":
            res = extract_with_llm(clause)
            spec = res["rase"] or {"requirements": [], "applicability": [], "selection": [], "exceptions": []}
            errors, raw, extractor = res["errors"], res["raw"], res["model"] or "llm"
        else:
            res = heuristic_extract(clause)
            spec = res["rase"]
            errors = validate_rase(spec) + res["unmapped"]
            raw, extractor = None, "heuristic"
        d = RuleDraft(
            owner_id=current_user.id, source_text=clause, source_document=payload.source_document, clause_ref=payload.clause_ref,
            page_number=payload.page_number, source_url=payload.source_url, state_code=state.code if state else None,
            jurisdiction=state.iso_code if state else None, extractor=extractor, rase_spec=spec,
            proposed_rule={"name": clause[:120], "category": "Extracted rule"}, validation_errors=errors, raw_output=raw,
        )
        db.add(d)
        out.append(d)
    db.commit()
    return [_draft_dict(d) for d in out]


@rule_studio_router.get("/drafts")
def list_drafts(status: Optional[str] = Query(default=None, pattern="^(DRAFT|APPROVED|REJECTED)$"),
                current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    stmt = select(RuleDraft)
    if not current_user.is_admin:
        stmt = stmt.where(RuleDraft.owner_id == current_user.id)
    if status:
        stmt = stmt.where(RuleDraft.status == status)
    return [_draft_dict(d) for d in db.scalars(stmt.order_by(desc(RuleDraft.created_at)).limit(300)).all()]


@rule_studio_router.patch("/drafts/{draft_id}")
def update_draft(draft_id: uuid.UUID, payload: DraftUpdate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Dict[str, Any]:
    d = _owned(db, draft_id, current_user)
    if d.status != "DRAFT":
        raise HTTPException(status_code=409, detail="Only drafts that are still under review can be edited.")
    if payload.rase_spec is not None:
        d.rase_spec = payload.rase_spec
        d.validation_errors = validate_rase(payload.rase_spec)
    if payload.proposed_rule is not None:
        d.proposed_rule = payload.proposed_rule
    if payload.review_notes is not None:
        d.review_notes = payload.review_notes
    db.commit()
    return _draft_dict(d)


@rule_studio_router.post("/drafts/{draft_id}/test")
def test_draft(draft_id: uuid.UUID, payload: DraftTest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Try the draft on sample values before approving it. Nothing is stored."""
    d = _owned(db, draft_id, current_user)
    problems = validate_rase(d.rase_spec)
    if problems:
        raise HTTPException(status_code=422, detail="Fix the draft first: " + "; ".join(problems))
    params = {k: {"confidence": 1.0, "is_verified": True, "conflict": False, **v} for k, v in payload.parameters.items()}
    return evaluate_rase(d.rase_spec, params, payload.context)


@rule_studio_router.post("/drafts/{draft_id}/approve")
def approve_draft(draft_id: uuid.UUID, payload: ApproveRequest, admin: User = Depends(require_admin_user), db: Session = Depends(get_db)) -> Dict[str, Any]:
    d = _owned(db, draft_id, admin)
    if d.status != "DRAFT":
        raise HTTPException(status_code=409, detail="This draft was already reviewed.")
    problems = validate_rase(d.rase_spec)
    if problems:
        raise HTTPException(status_code=422, detail="The draft is not a valid rule: " + "; ".join(problems))
    if not d.source_document or not d.clause_ref:
        raise HTTPException(status_code=422, detail="Add the source document and clause reference before approving.")
    if db.scalar(select(ComplianceRule).where(ComplianceRule.rule_code == payload.rule_code)):
        raise HTTPException(status_code=409, detail="A rule with this code already exists.")
    r1 = d.rase_spec["requirements"][0]
    bool_op = r1["op"] in {"is_true", "is_false", "exists"}
    rule = ComplianceRule(
        rule_code=payload.rule_code, name=payload.name, category=payload.category,
        jurisdiction=d.jurisdiction or "India-RERA-2016", building_category=payload.building_category,
        parameter_key=r1["param"], operator=r1["op"], threshold_value=1.0 if bool_op else float(r1["value"]),
        threshold_max=r1.get("value_max"), unit=r1.get("unit") or "", severity=payload.severity,
        applicability_conditions={}, source_document=d.source_document, clause_ref=d.clause_ref,
        page_number=d.page_number, source_url=d.source_url, version="1.0", verification_status="NEEDS REVIEW",
        rule_type="evidence" if bool_op else "numeric", state_code=d.state_code, rase_spec=d.rase_spec,
        regulation_level=3 if d.state_code else 1, plain_language=d.source_text,
        reviewer_metadata={"approved_structure_by": admin.email, "extractor": d.extractor, "draft_id": str(d.id),
                           "status_reason": "Structure approved in Rule Studio; source text not yet verified against the official document."},
        is_active=True,
    )
    db.add(rule)
    db.flush()
    db.add(RuleVersion(rule_id=rule.id, version="1.0", snapshot_json={"rase": d.rase_spec, "source_text": d.source_text},
                       change_note=f"Created from Rule Studio draft ({d.extractor})"))
    d.status, d.reviewer_id, d.created_rule_id = "APPROVED", admin.id, rule.id
    d.review_notes = payload.review_notes or d.review_notes
    log_activity(db, user_id=admin.id, action_type="RULE_DRAFT_APPROVED",
                 description=f"Approved RASE draft as rule {rule.rule_code} (NEEDS REVIEW)", entity_type="compliance_rule",
                 entity_id=str(rule.id))
    db.commit()
    return {"draft": _draft_dict(d), "rule_id": str(rule.id), "rule_code": rule.rule_code, "verification_status": rule.verification_status}


@rule_studio_router.post("/drafts/{draft_id}/reject")
def reject_draft(draft_id: uuid.UUID, payload: DraftUpdate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Dict[str, Any]:
    d = _owned(db, draft_id, current_user)
    if d.status != "DRAFT":
        raise HTTPException(status_code=409, detail="This draft was already reviewed.")
    d.status, d.reviewer_id = "REJECTED", current_user.id
    d.review_notes = payload.review_notes or d.review_notes
    db.commit()
    return _draft_dict(d)


@rule_studio_router.get("/drafts/{draft_id}/export")
def export_draft(draft_id: uuid.UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Response:
    """RASE as YAML (structure inspired by the BCRL format used in RASE research)."""
    d = _owned(db, draft_id, current_user)
    doc = {"source": {"document": d.source_document, "clause": d.clause_ref, "page": d.page_number, "url": d.source_url,
                      "jurisdiction": d.jurisdiction, "text": d.source_text},
           "extractor": d.extractor, "status": d.status, "rase": d.rase_spec}
    return Response(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True), media_type="application/yaml",
                    headers={"Content-Disposition": f'attachment; filename="rase_{str(d.id)[:8]}.yaml"'})
