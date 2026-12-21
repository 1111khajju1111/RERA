"""Pydantic schemas for compliance rules, runs, findings, regulations, and RAG."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ComplianceRuleCreateRequest(BaseModel):
    rule_code: str = Field(min_length=2, max_length=60)
    name: str = Field(min_length=3, max_length=255)
    category: str = Field(min_length=2, max_length=80)
    jurisdiction: str = Field(min_length=2, max_length=120)
    building_category: str = "Residential"
    parameter_key: str
    operator: str = Field(pattern="^(<=|>=|<|>|==|between|is_true|is_false)$")
    threshold_value: float
    threshold_max: Optional[float] = None
    unit: str
    severity: str = Field(default="High", pattern="^(Critical|High|Medium|Low|Informational)$")
    applicability_conditions: Dict[str, Any] = Field(default_factory=dict)
    source_document: str
    clause_ref: str
    page_number: Optional[int] = None
    effective_date: Optional[str] = None
    version: str = "1.0"
    verification_status: str = Field(default="NEEDS REVIEW", pattern="^(VERIFIED|PARTIALLY VERIFIED|NEEDS REVIEW|UNVERIFIED)$")
    is_statutory_rera: bool = False
    rule_type: str = Field(default="numeric", pattern="^(numeric|range|boolean|evidence)$")
    regulation_level: Optional[int] = Field(default=None, ge=1, le=6)
    regulation_category: Optional[str] = None
    state_code: Optional[str] = None
    local_authority: Optional[str] = None
    source_organisation: Optional[str] = None
    source_url: Optional[str] = None
    superseded_date: Optional[str] = None
    amendment_date: Optional[str] = None
    source_document_version: Optional[str] = None
    plain_language: Optional[str] = None
    rase_spec: Optional[Dict[str, Any]] = None


class ComplianceRuleResponse(BaseModel):
    id: uuid.UUID
    rule_code: str
    name: str
    category: str
    jurisdiction: str
    building_category: str
    parameter_key: str
    operator: str
    threshold_value: float
    threshold_max: Optional[float] = None
    unit: str
    severity: str
    applicability_conditions: Dict[str, Any]
    source_document: str
    clause_ref: str
    page_number: Optional[int] = None
    effective_date: Optional[str] = None
    version: str
    verification_status: str
    is_active: bool
    is_statutory_rera: bool
    rule_type: str = "numeric"
    regulation_level: Optional[int] = None
    regulation_category: Optional[str] = None
    state_code: Optional[str] = None
    local_authority: Optional[str] = None
    source_organisation: Optional[str] = None
    source_url: Optional[str] = None
    superseded_date: Optional[str] = None
    amendment_date: Optional[str] = None
    source_document_version: Optional[str] = None
    plain_language: Optional[str] = None
    rase_spec: Optional[Dict[str, Any]] = None
    source_excerpt: Optional[str] = None
    source_regulation_id: Optional[uuid.UUID] = None
    reviewer_metadata: Dict[str, Any] = Field(default_factory=dict)


class RuleEvidenceUpdate(BaseModel):
    """Evidence fields an administrator can fill in. Changing any of them on a VERIFIED rule sends it back to review."""
    source_document: Optional[str] = Field(default=None, min_length=2, max_length=255)
    source_organisation: Optional[str] = Field(default=None, max_length=200)
    clause_ref: Optional[str] = Field(default=None, min_length=1, max_length=120)
    page_number: Optional[int] = Field(default=None, ge=1, le=100000)
    source_url: Optional[str] = Field(default=None, max_length=2000)
    source_regulation_id: Optional[uuid.UUID] = None
    effective_date: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    amendment_date: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    superseded_date: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    source_document_version: Optional[str] = Field(default=None, max_length=120)
    source_excerpt: Optional[str] = Field(default=None, max_length=20000)
    change_note: Optional[str] = Field(default=None, max_length=1000)


class RuleVerifyRequest(BaseModel):
    reviewer_name: str = Field(min_length=2, max_length=200)
    reviewer_qualification: str = Field(min_length=2, max_length=200)
    amendments_checked_through: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    confirm_matches_official_text: bool
    review_note: Optional[str] = Field(default=None, max_length=2000)


class RuleUnverifyRequest(BaseModel):
    reason: str = Field(min_length=5, max_length=2000)


class FindingEvidenceResponse(BaseModel):
    id: uuid.UUID
    source_document: str
    clause_ref: Optional[str] = None
    page_number: Optional[int] = None
    excerpt: str
    similarity_score: Optional[float] = None


class ComplianceFindingResponse(BaseModel):
    id: uuid.UUID
    run_id: uuid.UUID
    project_id: uuid.UUID
    rule_code: str
    rule_name: str
    category: str
    status: str
    severity: str
    description: str
    location_in_drawing: Optional[str] = None
    affected_object_id: Optional[uuid.UUID] = None
    floor_label: Optional[str] = None
    measured_value: Optional[float] = None
    required_value: Optional[float] = None
    difference_value: Optional[float] = None
    unit: Optional[str] = None
    confidence: float
    review_status: str
    rag_explanation: Optional[str] = None
    is_statutory_rera: bool = False
    rule_version: str = "1.0"
    rule_verification_status: Optional[str] = None
    regulation_level: Optional[int] = None
    source_document: Optional[str] = None
    clause_ref: Optional[str] = None
    plain_explanation: Optional[str] = None
    decision_trace: List[Dict[str, Any]] = Field(default_factory=list)
    created_at: datetime
    evidence_items: List[FindingEvidenceResponse] = Field(default_factory=list)


class ComplianceRunResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    jurisdiction: str
    rule_engine_enabled: bool
    rag_enabled: bool
    status: str
    message: Optional[str] = None
    total_rules: int
    passed_count: int
    failed_count: int
    not_detected_count: int
    needs_review_count: int
    not_applicable_count: int = 0
    engine_version: str = "1.0"
    executed_at: datetime
    findings: List[ComplianceFindingResponse] = Field(default_factory=list)


class RegulationCreateMeta(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    authority: str = Field(min_length=2, max_length=200)
    jurisdiction: str = Field(min_length=2, max_length=120)
    document_type: str = "Development Control Regulation"
    version: str = "1.0"
    effective_date: Optional[str] = None
    source_url: Optional[str] = None
    verification_status: str = "VERIFIED"


class RegulationResponse(BaseModel):
    amendment_date: Optional[str] = None
    id: uuid.UUID
    title: str
    authority: str
    jurisdiction: str
    document_type: str
    version: str
    effective_date: Optional[str] = None
    source_url: Optional[str] = None
    verification_status: str
    file_format: Optional[str] = None
    chunk_count: int
    created_at: datetime
    state_code: Optional[str] = None
    regulation_level: Optional[int] = None
    regulation_category: Optional[str] = None
    source_organisation: Optional[str] = None


class RagSearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=1000)
    jurisdiction: Optional[str] = None
    top_k: int = Field(default=5, ge=1, le=20)
    project_id: Optional[uuid.UUID] = None


class RagPassageResult(BaseModel):
    chunk_id: uuid.UUID
    regulation_id: uuid.UUID
    regulation_title: str
    authority: str
    jurisdiction: str
    clause_ref: Optional[str] = None
    page_number: Optional[int] = None
    content: str
    similarity_score: float
