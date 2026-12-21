"""Rule Studio: regulation text -> RASE draft -> human review -> rule (human-in-the-loop).

Drafts never influence compliance results. Approval (administrators only) creates a
ComplianceRule with verification_status = NEEDS REVIEW: an approved structure is not
the same as a verified source, which needs a separate check of the official text.
"""

from __future__ import annotations

import copy
import json
import re
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.compliance.ap_rules import OCCUPANCY_TYPES
from app.compliance.rase import evaluate_rase, validate_rase
from app.core.database import get_db
from app.core.deps import get_current_user, require_admin_user
from app.jurisdictions.india import get_jurisdiction
from app.models.auth import User
from app.models.compliance import ComplianceRule, RaseLearningRound, RuleDraft, RuleVersion
from app.rase_extraction import active_learning as AL
from app.rase_extraction.llm import KNOWN_PARAMS, SYSTEM_PROMPT, extract_with_llm, llm_available
from app.rase_extraction.structure import parse_structure, to_bcrl_yaml_tree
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
    use_structure: bool = True


class StructureRequest(BaseModel):
    text: str = Field(min_length=10, max_length=50000)


class RoundRequest(BaseModel):
    extractor: str = Field(default="heuristic", pattern="^(heuristic|llm)$")
    notes: Optional[str] = Field(default=None, max_length=2000)


BENCH = Path(__file__).resolve().parents[1] / "evaluation" / "benchmarks"
REFERENCE_SETS = {
    "development": ("rase_extraction_reference.json", None),
    "phrasing_variants_test": ("rase_phrasing_variants.json", "test"),
}


def _reference_records(name: str) -> List[Dict[str, Any]]:
    fname, split = REFERENCE_SETS[name]
    path = BENCH / fname
    if not path.exists():
        return []
    recs = json.loads(path.read_text())["records"]
    return [r for r in recs if split is None or r.get("split") == split]


def _bank(db: Session) -> List[Dict[str, Any]]:
    """Expert-approved drafts: the only training signal for the learning loop."""
    rows = db.scalars(select(RuleDraft).where(RuleDraft.status == "APPROVED").order_by(RuleDraft.updated_at)).all()
    return AL.examples_from_drafts(rows)


def _current_round(db: Session) -> int:
    return int(db.scalar(select(func.max(RaseLearningRound.round_number))) or 0)


def _predict(clause: str, extractor: str, bank: List[Dict[str, Any]], lexicon: Dict[str, Any]) -> Dict[str, Any]:
    """One clause -> RASE draft + confidence, using what the loop has learned so far."""
    h = AL.extract_with_lexicon(clause, lexicon)
    if extractor == "llm":
        examples = AL.select_examples(clause, bank, k=4)
        res = extract_with_llm(clause, examples=examples)
        spec = res["rase"] or {"requirements": [], "applicability": [], "selection": [], "exceptions": []}
        conf = AL.confidence(clause, res["rase"], other=h["rase"])
        return {"spec": spec, "errors": res["errors"], "raw": res["raw"], "extractor": res["model"] or "llm",
                "confidence": conf, "examples_used": len(examples)}
    spec = h["rase"]
    return {"spec": spec, "errors": validate_rase(spec) + h["unmapped"], "raw": None, "extractor": "heuristic",
            "confidence": AL.confidence(clause, spec), "examples_used": 0}


def _apply_prediction(d: RuleDraft, pred: Dict[str, Any], round_no: int) -> None:
    d.extractor = pred["extractor"]
    d.rase_spec = pred["spec"]
    d.original_rase = copy.deepcopy(pred["spec"])
    d.validation_errors = pred["errors"]
    d.raw_output = pred["raw"]
    d.confidence = pred["confidence"]["score"]
    d.confidence_pool = pred["confidence"]["pool"]
    d.confidence_signals = {**pred["confidence"]["signals"], "reasons": pred["confidence"]["reasons"]}
    d.learning_round = round_no
    d.examples_used = pred["examples_used"]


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
        "original_rase": d.original_rase, "confidence": d.confidence, "confidence_pool": d.confidence_pool,
        "confidence_signals": d.confidence_signals or {}, "learning_round": d.learning_round,
        "examples_used": d.examples_used,
        "edited_by_expert": bool(d.original_rase is not None and d.original_rase != d.rase_spec),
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
    items: List[tuple[str, Optional[str]]] = []
    structure = parse_structure(payload.text) if payload.use_structure and payload.split_clauses else None
    if structure and structure["has_structure"] and structure["clauses"]:
        for c in structure["clauses"]:
            ref = " > ".join(x for x in (payload.clause_ref, c["path"]) if x) or None
            items.append((c["text"], ref[:120] if ref else None))
    else:
        clauses = _split(payload.text) if payload.split_clauses else [payload.text.strip()]
        items = [(c, payload.clause_ref) for c in clauses]
    if len(items) > 40:
        raise HTTPException(status_code=422, detail="At most 40 clauses per request. Split the document into smaller parts.")
    bank = _bank(db)
    lexicon = AL.learn_lexicon(bank)
    round_no = _current_round(db)
    out: List[RuleDraft] = []
    for clause, ref in items:
        d = RuleDraft(
            owner_id=current_user.id, source_text=clause, source_document=payload.source_document, clause_ref=ref,
            page_number=payload.page_number, source_url=payload.source_url, state_code=state.code if state else None,
            jurisdiction=state.iso_code if state else None, extractor="heuristic", rase_spec={},
            proposed_rule={"name": clause[:120], "category": "Extracted rule"}, validation_errors=[],
        )
        _apply_prediction(d, _predict(clause, payload.extractor, bank, lexicon), round_no)
        db.add(d)
        out.append(d)
    db.commit()
    return [_draft_dict(d) for d in out]


@rule_studio_router.get("/drafts")
def list_drafts(status: Optional[str] = Query(default=None, pattern="^(DRAFT|APPROVED|REJECTED)$"),
                pool: Optional[str] = Query(default=None, pattern="^(HIGH|LOW)$"),
                order: str = Query(default="newest", pattern="^(newest|low_first|high_first)$"),
                current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    stmt = select(RuleDraft)
    if not current_user.is_admin:
        stmt = stmt.where(RuleDraft.owner_id == current_user.id)
    if status:
        stmt = stmt.where(RuleDraft.status == status)
    if pool:
        stmt = stmt.where(RuleDraft.confidence_pool == pool)
    to_review_first = (RuleDraft.status != "DRAFT").asc()  # drafts still waiting for review come first
    if order == "low_first":
        stmt = stmt.order_by(to_review_first, RuleDraft.confidence.asc().nulls_last(), desc(RuleDraft.created_at))
    elif order == "high_first":
        stmt = stmt.order_by(to_review_first, RuleDraft.confidence.desc().nulls_last(), desc(RuleDraft.created_at))
    else:
        stmt = stmt.order_by(desc(RuleDraft.created_at))
    return [_draft_dict(d) for d in db.scalars(stmt.limit(300)).all()]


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
        regulation_level=3 if d.state_code else 1, plain_language=d.source_text, source_excerpt=d.source_text,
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


# ---------------------------------------------------------------------------
# Progressive active learning (base paper Sec. III-C) and document structure (Sec. III, stage 1)
# ---------------------------------------------------------------------------

@rule_studio_router.get("/active-learning")
def active_learning_status(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Dict[str, Any]:
    bank = _bank(db)
    lexicon = AL.learn_lexicon(bank)
    pending = db.execute(
        select(RuleDraft.confidence_pool, func.count()).where(RuleDraft.status == "DRAFT").group_by(RuleDraft.confidence_pool)
    ).all()
    pools = {"HIGH": 0, "LOW": 0, "UNSCORED": 0}
    for pool, n in pending:
        pools[pool or "UNSCORED"] = int(n)
    rounds = db.scalars(select(RaseLearningRound).order_by(RaseLearningRound.round_number)).all()
    return {
        "current_round": _current_round(db),
        "threshold": AL.HIGH_CONFIDENCE_THRESHOLD,
        "approved_examples": len(bank),
        "seed_examples": 2,
        "lexicon_size": len(lexicon),
        "lexicon": [{"word": w, **v} for w, v in sorted(lexicon.items(), key=lambda kv: (-kv[1]["support"], kv[0]))[:40]],
        "pending_pools": pools,
        "corrections": AL.correction_stats(bank),
        "rounds": [{"round": r.round_number, "created_at": r.created_at.isoformat(), "approved_examples": r.approved_examples,
                    "lexicon_size": r.lexicon_size, "redrafted": r.redrafted, "pool_counts": r.pool_counts,
                    "metrics": r.metrics, "notes": r.notes} for r in rounds],
        "method": ("Approved rules teach the converters: the rule-based converter learns new words for each quantity, "
                   "and the AI converter receives the most similar approved rules as examples. Confidence is estimated "
                   "from the draft itself (no answer key), with the base paper's 70% threshold for the High pool."),
        "llm": llm_available(),
    }


@rule_studio_router.post("/active-learning/rounds", status_code=201)
def start_learning_round(payload: RoundRequest, admin: User = Depends(require_admin_user), db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Close the current round: learn from all approved rules, re-draft Low-confidence drafts nobody has
    edited yet, and score the learner on the reference sets. Approved and edited drafts are never touched."""
    if payload.extractor == "llm" and not llm_available()["available"]:
        raise HTTPException(status_code=422, detail=f"The LLM extractor is not available: {llm_available()['reason']}")
    bank = _bank(db)
    lexicon = AL.learn_lexicon(bank)
    new_round = _current_round(db) + 1
    redrafted = 0
    for d in db.scalars(select(RuleDraft).where(RuleDraft.status == "DRAFT")).all():
        untouched = d.original_rase is None or d.original_rase == d.rase_spec
        if d.confidence_pool == "HIGH" or not untouched:
            continue
        _apply_prediction(d, _predict(d.source_text, payload.extractor, bank, lexicon), new_round)
        redrafted += 1
    db.flush()
    pools = {"HIGH": 0, "LOW": 0}
    for pool, n in db.execute(select(RuleDraft.confidence_pool, func.count()).where(RuleDraft.status == "DRAFT")
                              .group_by(RuleDraft.confidence_pool)).all():
        if pool in pools:
            pools[pool] = int(n)
    metrics: Dict[str, Any] = {}
    for name in REFERENCE_SETS:
        recs = _reference_records(name)
        if recs:
            res = AL.evaluate_learner(recs, lexicon)
            metrics[name] = {"n": res["sample_count"], **{k: res["metrics"][k] for k in
                             ("clause_f1", "structural_similarity", "text_similarity", "value_accuracy", "exact_rule_rate")},
                             "pools": res["pools"]}
    rnd = RaseLearningRound(round_number=new_round, started_by=admin.id, approved_examples=len(bank),
                            lexicon_size=len(lexicon), redrafted=redrafted, pool_counts=pools, metrics=metrics,
                            notes=payload.notes)
    db.add(rnd)
    log_activity(db, user_id=admin.id, action_type="RASE_LEARNING_ROUND",
                 description=f"Learning round {new_round}: {len(bank)} approved examples, {redrafted} drafts re-drafted",
                 entity_type="rase_learning_round", entity_id=str(rnd.id))
    db.commit()
    return {"round": new_round, "approved_examples": len(bank), "lexicon_size": len(lexicon), "redrafted": redrafted,
            "pool_counts": pools, "metrics": metrics}


@rule_studio_router.get("/active-learning/training-pairs.jsonl")
def training_pairs(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Response:
    """Approved pairs in the chat fine-tuning format of the base paper (Algorithm 2), for fine-tuning an open model."""
    rows = AL.finetune_jsonl_rows(_bank(db), SYSTEM_PROMPT)
    body = "\n".join(json.dumps(r, ensure_ascii=False) for r in rows)
    return Response(body, media_type="application/x-ndjson",
                    headers={"Content-Disposition": 'attachment; filename="rase_training_pairs.jsonl"'})


@rule_studio_router.post("/structure")
def document_structure(payload: StructureRequest, current_user: User = Depends(get_current_user)) -> Dict[str, Any]:
    """Headings, numbered clauses and tables found in pasted regulation text, with rule-like sentences."""
    return parse_structure(payload.text)


@rule_studio_router.get("/export-document")
def export_document(status: Optional[str] = Query(default="APPROVED", pattern="^(DRAFT|APPROVED|REJECTED|ALL)$"),
                    current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Response:
    """All drafts as one nested YAML document (document -> clause -> RASE tags), the layout used in the base paper."""
    stmt = select(RuleDraft)
    if not current_user.is_admin:
        stmt = stmt.where(RuleDraft.owner_id == current_user.id)
    if status and status != "ALL":
        stmt = stmt.where(RuleDraft.status == status)
    drafts = [_draft_dict(d) for d in db.scalars(stmt.order_by(RuleDraft.source_document, RuleDraft.clause_ref)).all()]
    return Response(yaml.safe_dump(to_bcrl_yaml_tree(drafts), sort_keys=False, allow_unicode=True), media_type="application/yaml",
                    headers={"Content-Disposition": 'attachment; filename="rase_document.yaml"'})
