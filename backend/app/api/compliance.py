"""Compliance rule engine execution, rules catalog, regulatory document library, and RAG search."""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.compliance.engine import run_compliance_evaluation
from app.compliance.rase import validate_rase
from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import get_current_user, get_owned_project, require_admin_user
from app.models.analysis import ReviewAction
from app.models.auth import User
from app.models.compliance import (
    ComplianceFinding,
    ComplianceRule,
    ComplianceRun,
    FindingEvidence,
    Regulation,
    RegulationChunk,
    RuleVersion,
)
from app.jurisdictions.india import applicable_rule_set_keys, get_jurisdiction
from app.models.mixins import utcnow
from app.models.project import Project
from app.rag.rag_service import extract_document_pages, ingest_regulation_document, search_regulatory_passages
from app.schemas.analysis import ReviewActionRequest
from app.schemas.compliance import (
    ComplianceFindingResponse,
    ComplianceRuleCreateRequest,
    ComplianceRuleResponse,
    ComplianceRunResponse,
    FindingEvidenceResponse,
    RagSearchRequest,
    RegulationResponse,
)
from app.services.activity_service import log_activity

compliance_router = APIRouter(prefix="/api/compliance", tags=["Compliance"])
rules_router = APIRouter(prefix="/api/rules", tags=["Compliance Rules"])
regulations_router = APIRouter(prefix="/api/regulations", tags=["Regulatory Library"])
rag_router = APIRouter(prefix="/api/rag", tags=["RAG Retrieval"])


def _serialize_finding(db: Session, f: ComplianceFinding) -> ComplianceFindingResponse:
    evs = db.scalars(select(FindingEvidence).where(FindingEvidence.finding_id == f.id)).all()
    rule = db.get(ComplianceRule, f.rule_id) if f.rule_id else None
    return ComplianceFindingResponse(
        id=f.id,
        run_id=f.run_id,
        project_id=f.project_id,
        rule_code=f.rule_code,
        rule_name=f.rule_name,
        category=f.category,
        status=f.status,
        severity=f.severity,
        description=f.description,
        location_in_drawing=f.location_in_drawing,
        affected_object_id=f.affected_object_id,
        floor_label=f.floor_label,
        measured_value=f.measured_value,
        required_value=f.required_value,
        difference_value=f.difference_value,
        unit=f.unit,
        confidence=f.confidence,
        review_status=f.review_status,
        rag_explanation=f.rag_explanation,
        is_statutory_rera=rule.is_statutory_rera if rule else f.rule_code.startswith("RERA-"),
        rule_version=f.rule_version or (rule.version if rule else "1.0"),
        rule_verification_status=f.rule_verification_status or (rule.verification_status if rule else None),
        regulation_level=f.regulation_level,
        source_document=f.source_document or (rule.source_document if rule else None),
        clause_ref=f.clause_ref or (rule.clause_ref if rule else None),
        plain_explanation=f.plain_explanation,
        decision_trace=f.decision_trace or [],
        created_at=f.created_at,
        evidence_items=[
            FindingEvidenceResponse(
                id=e.id,
                source_document=e.source_document,
                clause_ref=e.clause_ref,
                page_number=e.page_number,
                excerpt=e.excerpt,
                similarity_score=e.similarity_score,
            )
            for e in evs
        ],
    )


@compliance_router.post("/project/{project_id}/run")
def execute_compliance_run(
    include_ai_explanations: bool = Query(default=True),
    project: Project = Depends(get_owned_project),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Execute deterministic compliance evaluation respecting Rule Engine & RAG toggles."""
    res = run_compliance_evaluation(
        db,
        project=project,
        user_id=current_user.id,
        include_ai_explanations=include_ai_explanations,
    )
    if res["disabled"]:
        return {
            "status": "DISABLED",
            "rule_engine_enabled": False,
            "rag_enabled": res["rag_enabled"],
            "message": res["message"],
            "run": None,
        }

    run: ComplianceRun = res["run"]
    findings = db.scalars(
        select(ComplianceFinding).where(ComplianceFinding.run_id == run.id)
    ).all()
    return {
        "status": "COMPLETED",
        "rule_engine_enabled": True,
        "rag_enabled": res["rag_enabled"],
        "message": res["message"],
        "run": ComplianceRunResponse(
            id=run.id,
            project_id=run.project_id,
            jurisdiction=run.jurisdiction,
            rule_engine_enabled=run.rule_engine_enabled,
            rag_enabled=run.rag_enabled,
            status=run.status,
            message=res["message"],
            total_rules=run.total_rules,
            passed_count=run.passed_count,
            failed_count=run.failed_count,
            not_detected_count=run.not_detected_count,
            needs_review_count=run.needs_review_count,
            not_applicable_count=run.not_applicable_count,
            engine_version=run.engine_version,
            executed_at=run.executed_at,
            findings=[_serialize_finding(db, f) for f in findings],
        ).model_dump(),
    }


@compliance_router.get("/project/{project_id}/runs")
def list_compliance_runs(
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    runs = db.scalars(
        select(ComplianceRun)
        .where(ComplianceRun.project_id == project.id)
        .order_by(desc(ComplianceRun.executed_at))
    ).all()
    output = []
    for r in runs:
        findings = db.scalars(select(ComplianceFinding).where(ComplianceFinding.run_id == r.id)).all()
        output.append({
            "id": str(r.id),
            "project_id": str(r.project_id),
            "jurisdiction": r.jurisdiction,
            "rule_engine_enabled": r.rule_engine_enabled,
            "rag_enabled": r.rag_enabled,
            "status": r.status,
            "total_rules": r.total_rules,
            "passed_count": r.passed_count,
            "failed_count": r.failed_count,
            "not_detected_count": r.not_detected_count,
            "needs_review_count": r.needs_review_count,
            "not_applicable_count": r.not_applicable_count,
            "engine_version": r.engine_version,
            "executed_at": r.executed_at.isoformat(),
            "findings": [_serialize_finding(db, f).model_dump() for f in findings],
        })
    return output


@compliance_router.post("/project/{project_id}/review")
def submit_finding_review(
    payload: ReviewActionRequest,
    project: Project = Depends(get_owned_project),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Record human engineering review & approval decision on a compliance finding."""
    if payload.finding_id is not None:
        finding = db.get(ComplianceFinding, payload.finding_id)
        if finding is None or finding.project_id != project.id:
            raise HTTPException(status_code=404, detail="Compliance finding not found.")
        finding.review_status = payload.decision

    action = ReviewAction(
        project_id=project.id,
        finding_id=payload.finding_id,
        reviewer_id=current_user.id,
        decision=payload.decision,
        notes=payload.notes,
    )
    db.add(action)
    log_activity(
        db,
        user_id=current_user.id,
        project_id=project.id,
        action_type="FINDING_REVIEWED",
        description=f"Reviewer marked finding as {payload.decision}",
        entity_type="review_action",
        entity_id=str(payload.finding_id or project.id),
    )
    db.commit()
    return {"message": "Review decision recorded.", "decision": payload.decision}


# --- Rules Catalog ---


@rules_router.get("", response_model=List[ComplianceRuleResponse])
def list_rules(
    jurisdiction: Optional[str] = None,
    category: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[ComplianceRuleResponse]:
    stmt = select(ComplianceRule).where(ComplianceRule.is_active.is_(True))
    if jurisdiction:
        stmt = stmt.where(ComplianceRule.jurisdiction == jurisdiction)
    if category:
        stmt = stmt.where(ComplianceRule.category == category)
    rows = db.scalars(stmt.order_by(ComplianceRule.rule_code)).all()
    return [ComplianceRuleResponse.model_validate(r, from_attributes=True) for r in rows]


@rules_router.post("", response_model=ComplianceRuleResponse, status_code=201)
def create_rule(
    payload: ComplianceRuleCreateRequest,
    admin_user: User = Depends(require_admin_user),
    db: Session = Depends(get_db),
) -> ComplianceRuleResponse:
    existing = db.scalar(select(ComplianceRule).where(ComplianceRule.rule_code == payload.rule_code))
    if existing is not None:
        raise HTTPException(status_code=409, detail="Rule code already exists.")
    if payload.rase_spec is not None:
        problems = validate_rase(payload.rase_spec)
        if problems:
            raise HTTPException(status_code=422, detail="Invalid RASE spec: " + "; ".join(problems))

    rule = ComplianceRule(
        **payload.model_dump(),
        reviewer_metadata={"added_by": str(admin_user.id)},
        is_active=True,
    )
    db.add(rule)
    db.flush()
    db.add(
        RuleVersion(
            rule_id=rule.id,
            version=rule.version,
            snapshot_json=payload.model_dump(),
            change_note="Created via API",
        )
    )
    db.commit()
    db.refresh(rule)
    return ComplianceRuleResponse.model_validate(rule, from_attributes=True)


# --- Regulatory Document Library & RAG Ingestion ---


@regulations_router.get("", response_model=List[RegulationResponse])
def list_regulations(
    jurisdiction: Optional[str] = None,
    search: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[RegulationResponse]:
    stmt = select(Regulation)
    if jurisdiction:
        stmt = stmt.where(Regulation.jurisdiction == jurisdiction)
    if search:
        stmt = stmt.where(Regulation.title.ilike(f"%{search}%"))
    rows = db.scalars(stmt.order_by(desc(Regulation.created_at))).all()
    return [RegulationResponse.model_validate(r, from_attributes=True) for r in rows]


@regulations_router.get("/{regulation_id}/chunks")
def get_regulation_chunks(
    regulation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    reg = db.get(Regulation, regulation_id)
    if reg is None:
        raise HTTPException(status_code=404, detail="Regulatory document not found.")
    chunks = db.scalars(
        select(RegulationChunk)
        .where(RegulationChunk.regulation_id == reg.id)
        .order_by(RegulationChunk.chunk_index)
    ).all()
    return {
        "regulation": {
            "id": str(reg.id),
            "title": reg.title,
            "authority": reg.authority,
            "jurisdiction": reg.jurisdiction,
            "version": reg.version,
            "effective_date": reg.effective_date,
            "verification_status": reg.verification_status,
        },
        "chunks": [
            {
                "id": str(c.id),
                "chunk_index": c.chunk_index,
                "clause_ref": c.clause_ref,
                "page_number": c.page_number,
                "content": c.content,
                "embedding_model": c.embedding_model,
            }
            for c in chunks
        ],
    }


@regulations_router.post("/upload", response_model=RegulationResponse, status_code=201)
async def upload_regulation_document(
    file: UploadFile = File(...),
    title: str = Form(...),
    authority: str = Form(...),
    jurisdiction: str = Form(...),
    document_type: str = Form(default="Development Control Regulation"),
    version: str = Form(default="1.0"),
    effective_date: Optional[str] = Form(default=None),
    source_url: Optional[str] = Form(default=None),
    verification_status: str = Form(default="NEEDS REVIEW"),
    state_code: Optional[str] = Form(default=None),
    regulation_level: Optional[int] = Form(default=None),
    regulation_category: Optional[str] = Form(default=None),
    source_organisation: Optional[str] = Form(default=None),
    admin_user: User = Depends(require_admin_user),
    db: Session = Depends(get_db),
) -> RegulationResponse:
    """Ingest a legitimate regulatory PDF, DOCX, or TXT document into the RAG vector store."""
    settings = get_settings()
    if verification_status not in {"VERIFIED", "PARTIALLY VERIFIED", "NEEDS REVIEW", "UNVERIFIED"}:
        raise HTTPException(status_code=422, detail="verification_status must be VERIFIED, PARTIALLY VERIFIED, NEEDS REVIEW or UNVERIFIED.")
    if state_code and get_jurisdiction(state_code) is None:
        raise HTTPException(status_code=422, detail=f"Unknown Indian State/UT code '{state_code}'.")
    if regulation_level is not None and not 1 <= regulation_level <= 6:
        raise HTTPException(status_code=422, detail="regulation_level must be between 1 and 6.")
    ext = Path(file.filename or "doc.txt").suffix.lower()
    if ext not in {".pdf", ".docx", ".txt", ".md"}:
        raise HTTPException(status_code=400, detail="Supported regulatory formats: PDF, DOCX, TXT, MD.")

    raw = await file.read()
    if not raw or len(raw) > settings.max_upload_bytes:
        raise HTTPException(status_code=400, detail="File is empty or exceeds maximum upload size.")

    reg_dir = Path(settings.upload_dir) / "regulations"
    reg_dir.mkdir(parents=True, exist_ok=True)
    stored_path = reg_dir / f"{uuid.uuid4().hex}{ext}"
    stored_path.write_bytes(raw)

    try:
        pages = extract_document_pages(stored_path)
    except ValueError as exc:
        stored_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    reg = Regulation(
        uploaded_by=admin_user.id,
        title=title.strip(),
        authority=authority.strip(),
        jurisdiction=jurisdiction.strip(),
        document_type=document_type.strip(),
        version=version.strip(),
        effective_date=effective_date,
        source_url=source_url,
        verification_status=verification_status,
        stored_path=str(stored_path),
        file_format=ext.lstrip("."),
        state_code=(get_jurisdiction(state_code).code if state_code else None),
        regulation_level=regulation_level,
        regulation_category=regulation_category,
        source_organisation=source_organisation,
        reviewer=(admin_user.email if verification_status == "VERIFIED" else None),
        last_verified_at=(utcnow().date().isoformat() if verification_status == "VERIFIED" else None),
    )
    db.add(reg)
    db.flush()

    try:
        chunk_count = ingest_regulation_document(db, regulation=reg, pages=pages)
    except ValueError as exc:
        db.rollback()
        stored_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    log_activity(
        db,
        user_id=admin_user.id,
        action_type="REGULATION_INGESTED",
        description=f"Ingested regulatory document '{reg.title}' ({chunk_count} chunks)",
        entity_type="regulation",
        entity_id=str(reg.id),
    )
    db.commit()
    db.refresh(reg)
    return RegulationResponse.model_validate(reg, from_attributes=True)


@rag_router.post("/search")
def rag_search(
    payload: RagSearchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Perform semantic vector search over regulatory chunks, respecting project RAG toggle."""
    jurisdictions: Optional[List[str]] = None
    if payload.project_id is not None:
        project = db.get(Project, payload.project_id)
        if project is None or project.owner_id != current_user.id:
            raise HTTPException(status_code=403, detail="Access denied to project.")
        if project.settings and not project.settings.rag_enabled:
            return {
                "rag_enabled": False,
                "evidence_found": False,
                "message": "Regulatory retrieval (RAG) is disabled for this project.",
                "results": [],
            }
        if not payload.jurisdiction:
            jurisdictions = applicable_rule_set_keys(project.state_code, project.jurisdiction, project.local_authority)

    res = search_regulatory_passages(
        db,
        query=payload.query,
        jurisdiction=payload.jurisdiction,
        jurisdictions=jurisdictions,
        top_k=payload.top_k,
    )
    return {"rag_enabled": True, **res}
