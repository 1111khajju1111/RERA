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
from app.compliance import verification as V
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
    RuleEvidenceUpdate,
    RuleUnverifyRequest,
    RuleVerifyRequest,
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
    if payload.verification_status == "VERIFIED":
        raise HTTPException(status_code=422, detail=(
            "A new rule cannot start as VERIFIED. Create it as NEEDS REVIEW, add the official evidence, "
            "then verify it with POST /api/rules/{id}/verify."))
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


# --- Rule verification: evidence, checklist, verify / unverify, audit ---------------------------------------


def _has_uploaded_source(db: Session, rule: ComplianceRule) -> bool:
    return bool(rule.source_regulation_id and db.get(Regulation, rule.source_regulation_id))


def _rule_snapshot(rule: ComplianceRule) -> Dict[str, Any]:
    return ComplianceRuleResponse.model_validate(rule, from_attributes=True).model_dump(mode="json")


def _source_passages(db: Session, rule: ComplianceRule, limit: int = 5) -> List[Dict[str, Any]]:
    """Passages of the uploaded official document on the rule's page or clause (for the side-by-side view)."""
    reg = db.get(Regulation, rule.source_regulation_id) if rule.source_regulation_id else None
    if reg is None and rule.source_document:
        reg = db.scalar(select(Regulation).where(Regulation.title.ilike(rule.source_document)).limit(1))
    if reg is None:
        return []
    stmt = select(RegulationChunk).where(RegulationChunk.regulation_id == reg.id)
    rows = db.scalars(stmt.order_by(RegulationChunk.chunk_index)).all()
    clause = (rule.clause_ref or "").lower().replace(" ", "")
    hits = [c for c in rows if (rule.page_number and c.page_number == rule.page_number)
            or (clause and c.clause_ref and clause in c.clause_ref.lower().replace(" ", ""))]
    return [{"regulation_id": str(reg.id), "regulation_title": reg.title, "authority": reg.authority,
             "page_number": c.page_number, "clause_ref": c.clause_ref, "content": c.content} for c in hits[:limit]]


def _rule_detail(db: Session, rule: ComplianceRule) -> Dict[str, Any]:
    uploaded = _has_uploaded_source(db, rule)
    versions = db.scalars(select(RuleVersion).where(RuleVersion.rule_id == rule.id).order_by(desc(RuleVersion.created_at))).all()
    return {
        "rule": _rule_snapshot(rule),
        "checklist": V.verification_checklist(rule, None, uploaded),
        "evidence": V.evidence_score(rule, uploaded),
        "numbers_in_rule": V.rule_numbers(rule),
        "source_passages": _source_passages(db, rule),
        "versions": [{"version": v.version, "change_note": v.change_note, "created_at": v.created_at.isoformat()} for v in versions],
    }


@rules_router.get("/verification-audit")
def verification_audit(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Dict[str, Any]:
    """How many rules are verified, and which VERIFIED rules lack the evidence the checklist requires."""
    rules = db.scalars(select(ComplianceRule).where(ComplianceRule.is_active.is_(True)).order_by(ComplianceRule.rule_code)).all()
    by_status: Dict[str, int] = {}
    weak, rows = [], []
    for r in rules:
        by_status[r.verification_status] = by_status.get(r.verification_status, 0) + 1
        uploaded = _has_uploaded_source(db, r)
        gaps = V.evidence_gaps(r, uploaded)
        score = V.evidence_score(r, uploaded)
        rows.append({"id": str(r.id), "rule_code": r.rule_code, "name": r.name, "state_code": r.state_code,
                     "jurisdiction": r.jurisdiction, "verification_status": r.verification_status,
                     "evidence_done": score["done"], "evidence_total": score["total"]})
        if r.verification_status == "VERIFIED" and gaps:
            weak.append({"rule_code": r.rule_code, "missing": [g["label"] for g in gaps]})
    return {"total_active": len(rules), "by_status": by_status, "verified_without_full_evidence": weak, "rules": rows,
            "policy": "A rule is VERIFIED only after a named, qualified reviewer confirms it against the official text "
                      "and every evidence item is recorded. Nothing is verified automatically."}


@rules_router.get("/{rule_id}")
def get_rule(rule_id: uuid.UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Dict[str, Any]:
    rule = db.get(ComplianceRule, rule_id)
    if rule is None:
        raise HTTPException(status_code=404, detail="Rule not found.")
    return _rule_detail(db, rule)


@rules_router.patch("/{rule_id}/evidence")
def update_rule_evidence(rule_id: uuid.UUID, payload: RuleEvidenceUpdate, admin_user: User = Depends(require_admin_user),
                         db: Session = Depends(get_db)) -> Dict[str, Any]:
    rule = db.get(ComplianceRule, rule_id)
    if rule is None:
        raise HTTPException(status_code=404, detail="Rule not found.")
    changes = payload.model_dump(exclude_unset=True)
    note = changes.pop("change_note", None)
    if changes.get("source_regulation_id") and db.get(Regulation, changes["source_regulation_id"]) is None:
        raise HTTPException(status_code=422, detail="The linked regulation document does not exist.")
    changed = [k for k, v in changes.items() if getattr(rule, k) != v]
    if not changed:
        return _rule_detail(db, rule)
    for k in changed:
        setattr(rule, k, changes[k])
    reverted = False
    if rule.verification_status == "VERIFIED":
        rule.verification_status = "NEEDS REVIEW"
        rule.reviewer_metadata = {**(rule.reviewer_metadata or {}),
                                  "status_reason": "Evidence changed after verification; verify again."}
        reverted = True
    db.add(RuleVersion(rule_id=rule.id, version=rule.version, snapshot_json=_rule_snapshot(rule),
                       change_note=(note or "Evidence updated") + f" ({', '.join(changed)})"
                       + ("; verification withdrawn" if reverted else "")))
    log_activity(db, user_id=admin_user.id, action_type="RULE_EVIDENCE_UPDATED",
                 description=f"Updated evidence of {rule.rule_code}: {', '.join(changed)}", entity_type="compliance_rule",
                 entity_id=str(rule.id))
    db.commit()
    db.refresh(rule)
    return _rule_detail(db, rule)


@rules_router.post("/{rule_id}/verify")
def verify_rule(rule_id: uuid.UUID, payload: RuleVerifyRequest, admin_user: User = Depends(require_admin_user),
                db: Session = Depends(get_db)) -> Dict[str, Any]:
    rule = db.get(ComplianceRule, rule_id)
    if rule is None:
        raise HTTPException(status_code=404, detail="Rule not found.")
    checklist = V.verification_checklist(rule, payload.model_dump(), _has_uploaded_source(db, rule))
    missing = V.failed(checklist)
    if missing:
        raise HTTPException(status_code=422, detail={
            "message": "This rule cannot be marked VERIFIED yet.",
            "missing": [{"key": m["key"], "label": m["label"], "detail": m["detail"]} for m in missing]})
    now = utcnow()
    rule.verification_status = "VERIFIED"
    rule.reviewer_metadata = {
        **(rule.reviewer_metadata or {}),
        "reviewed_by": payload.reviewer_name, "reviewer_qualification": payload.reviewer_qualification,
        "reviewed_at": now.date().isoformat(), "verified_by_account": admin_user.email,
        "amendments_checked_through": payload.amendments_checked_through, "review_note": payload.review_note,
        "status_reason": None,
    }
    db.add(RuleVersion(rule_id=rule.id, version=rule.version, snapshot_json=_rule_snapshot(rule),
                       change_note=f"Verified by {payload.reviewer_name} ({payload.reviewer_qualification}); "
                                   f"amendments checked through {payload.amendments_checked_through}"))
    log_activity(db, user_id=admin_user.id, action_type="RULE_VERIFIED",
                 description=f"{rule.rule_code} verified by {payload.reviewer_name}", entity_type="compliance_rule",
                 entity_id=str(rule.id))
    db.commit()
    db.refresh(rule)
    return _rule_detail(db, rule)


@rules_router.post("/{rule_id}/unverify")
def unverify_rule(rule_id: uuid.UUID, payload: RuleUnverifyRequest, admin_user: User = Depends(require_admin_user),
                  db: Session = Depends(get_db)) -> Dict[str, Any]:
    rule = db.get(ComplianceRule, rule_id)
    if rule is None:
        raise HTTPException(status_code=404, detail="Rule not found.")
    rule.verification_status = "NEEDS REVIEW"
    rule.reviewer_metadata = {**(rule.reviewer_metadata or {}), "status_reason": payload.reason,
                              "unverified_by_account": admin_user.email, "unverified_at": utcnow().date().isoformat()}
    db.add(RuleVersion(rule_id=rule.id, version=rule.version, snapshot_json=_rule_snapshot(rule),
                       change_note=f"Verification withdrawn: {payload.reason}"))
    log_activity(db, user_id=admin_user.id, action_type="RULE_UNVERIFIED", description=f"{rule.rule_code}: {payload.reason}",
                 entity_type="compliance_rule", entity_id=str(rule.id))
    db.commit()
    db.refresh(rule)
    return _rule_detail(db, rule)
