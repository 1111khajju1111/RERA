"""Regulatory documents, RAG chunks/embeddings, compliance rules, runs, and findings."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin, utcnow


class Regulation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Uploaded or curated statutory/regulatory source document."""

    __tablename__ = "regulations"

    uploaded_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    authority: Mapped[str] = mapped_column(String(200), nullable=False)
    jurisdiction: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    document_type: Mapped[str] = mapped_column(String(80), nullable=False)
    version: Mapped[str] = mapped_column(String(60), default="1.0", nullable=False)
    amendment_date: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    effective_date: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    source_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    verification_status: Mapped[str] = mapped_column(String(40), default="VERIFIED", nullable=False)
    stored_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    file_format: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    chunk_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    metadata_json: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    # India-wide regulatory hierarchy & provenance (see app.jurisdictions.india)
    country_code: Mapped[str] = mapped_column(String(4), default="IN", nullable=False)
    state_code: Mapped[Optional[str]] = mapped_column(String(8), index=True, nullable=True)
    city: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    local_authority: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    regulation_level: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    regulation_category: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    source_organisation: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    superseded_date: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    reviewer: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    last_verified_at: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)

    chunks: Mapped[list["RegulationChunk"]] = relationship(
        back_populates="regulation", cascade="all, delete-orphan"
    )


class RegulationChunk(UUIDPrimaryKeyMixin, Base):
    """Chunked regulatory passage with metadata and embedding vector."""

    __tablename__ = "regulation_chunks"

    regulation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("regulations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    clause_ref: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    page_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    # Stored as JSONB float vector for universal PostgreSQL compatibility;
    # mirrored to native pgvector column when extension is installed.
    embedding_vector: Mapped[Optional[list[float]]] = mapped_column(JSONB, nullable=True)
    embedding_model: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    metadata_json: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    regulation: Mapped["Regulation"] = relationship(back_populates="chunks")


class ComplianceRule(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Deterministic building compliance rule definition."""

    __tablename__ = "compliance_rules"

    rule_code: Mapped[str] = mapped_column(String(60), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    jurisdiction: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    building_category: Mapped[str] = mapped_column(String(120), default="Residential", nullable=False)
    parameter_key: Mapped[str] = mapped_column(String(120), nullable=False)
    operator: Mapped[str] = mapped_column(String(20), nullable=False)  # <=, >=, ==, between
    threshold_value: Mapped[float] = mapped_column(Float, nullable=False)
    threshold_max: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    unit: Mapped[str] = mapped_column(String(40), nullable=False)
    severity: Mapped[str] = mapped_column(String(30), default="High", nullable=False)
    applicability_conditions: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    source_document: Mapped[str] = mapped_column(String(255), nullable=False)
    clause_ref: Mapped[str] = mapped_column(String(120), nullable=False)
    page_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    effective_date: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    version: Mapped[str] = mapped_column(String(40), default="1.0", nullable=False)
    verification_status: Mapped[str] = mapped_column(String(40), default="VERIFIED", nullable=False)
    reviewer_metadata: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_statutory_rera: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # numeric | range | boolean | evidence
    rule_type: Mapped[str] = mapped_column(String(20), default="numeric", nullable=False)
    regulation_level: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    regulation_category: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    state_code: Mapped[Optional[str]] = mapped_column(String(8), index=True, nullable=True)
    local_authority: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    source_organisation: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    source_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    superseded_date: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    amendment_date: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    source_document_version: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    plain_language: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # Full RASE structure (requirements / applicability / selection / exceptions).
    # When empty, the flat fields above are converted to RASE at evaluation time.
    rase_spec: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    # Evidence for verification: the official clause, word for word, and the uploaded copy it comes from.
    source_excerpt: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source_regulation_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("regulations.id", ondelete="SET NULL"), nullable=True
    )

    versions: Mapped[list["RuleVersion"]] = relationship(back_populates="rule", cascade="all, delete-orphan")


class RuleVersion(UUIDPrimaryKeyMixin, Base):
    """Immutable snapshot of a compliance rule version for reproducibility."""

    __tablename__ = "rule_versions"

    rule_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("compliance_rules.id", ondelete="CASCADE"), index=True, nullable=False
    )
    version: Mapped[str] = mapped_column(String(40), nullable=False)
    snapshot_json: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    change_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    rule: Mapped["ComplianceRule"] = relationship(back_populates="versions")


class ComplianceRun(UUIDPrimaryKeyMixin, Base):
    """Execution record of the deterministic compliance rule engine."""

    __tablename__ = "compliance_runs"

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    triggered_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    jurisdiction: Mapped[str] = mapped_column(String(120), nullable=False)
    rule_engine_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    rag_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="COMPLETED", nullable=False)
    total_rules: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    passed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    not_detected_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    needs_review_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    not_applicable_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    engine_version: Mapped[str] = mapped_column(String(20), default="2.0", nullable=False)
    input_snapshot: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    executed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    project: Mapped["Project"] = relationship(back_populates="compliance_runs")
    findings: Mapped[list["ComplianceFinding"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )


class ComplianceFinding(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Individual deterministic compliance evaluation finding."""

    __tablename__ = "compliance_findings"

    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("compliance_runs.id", ondelete="CASCADE"), index=True, nullable=False
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    rule_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("compliance_rules.id", ondelete="SET NULL"), nullable=True
    )
    rule_code: Mapped[str] = mapped_column(String(60), nullable=False)
    rule_name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False)  # PASS, FAIL, NOT DETECTED, NEEDS REVIEW
    severity: Mapped[str] = mapped_column(String(30), nullable=False)  # Critical, High, Medium, Low, Informational
    description: Mapped[str] = mapped_column(Text, nullable=False)
    location_in_drawing: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    affected_object_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    floor_label: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    measured_value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    required_value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    difference_value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    unit: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    review_status: Mapped[str] = mapped_column(String(40), default="PENDING_REVIEW", nullable=False)
    rag_explanation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    rule_verification_status: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    rule_version: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    regulation_level: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    source_document: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    clause_ref: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    plain_explanation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    decision_trace: Mapped[list[Any]] = mapped_column(JSONB, default=list, nullable=False)

    run: Mapped["ComplianceRun"] = relationship(back_populates="findings")
    evidence_items: Mapped[list["FindingEvidence"]] = relationship(
        back_populates="finding", cascade="all, delete-orphan"
    )


class FindingEvidence(UUIDPrimaryKeyMixin, Base):
    """Traceable source clause and RAG passage backing a compliance finding."""

    __tablename__ = "finding_evidence"

    finding_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("compliance_findings.id", ondelete="CASCADE"), index=True, nullable=False
    )
    regulation_chunk_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("regulation_chunks.id", ondelete="SET NULL"), nullable=True
    )
    source_document: Mapped[str] = mapped_column(String(255), nullable=False)
    clause_ref: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    page_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    excerpt: Mapped[str] = mapped_column(Text, nullable=False)
    similarity_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    finding: Mapped["ComplianceFinding"] = relationship(back_populates="evidence_items")


class RuleDraft(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A machine-extracted RASE rule awaiting human review (human-in-the-loop).

    Drafts never affect compliance results. Only an approved draft becomes a
    ComplianceRule, and it starts as NEEDS REVIEW until its source is verified.
    """

    __tablename__ = "rule_drafts"

    owner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    source_text: Mapped[str] = mapped_column(Text, nullable=False)
    source_document: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    clause_ref: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    page_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    source_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    state_code: Mapped[Optional[str]] = mapped_column(String(8), nullable=True)
    jurisdiction: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    extractor: Mapped[str] = mapped_column(String(80), nullable=False)
    rase_spec: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    proposed_rule: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    validation_errors: Mapped[List[str]] = mapped_column(JSONB, default=list, nullable=False)
    raw_output: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="DRAFT", nullable=False)  # DRAFT, APPROVED, REJECTED
    reviewer_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    review_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_rule_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("compliance_rules.id", ondelete="SET NULL"), nullable=True
    )
    # Progressive active learning (base paper Sec. III-C): the machine prediction is kept unchanged
    # so the expert's correction can be measured, plus the proxy confidence used for pooling.
    original_rase: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    confidence_pool: Mapped[Optional[str]] = mapped_column(String(10), nullable=True, index=True)  # HIGH / LOW
    confidence_signals: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    learning_round: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    examples_used: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class RaseLearningRound(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One iteration of the human-in-the-loop learning cycle and the learner's scores at that point."""

    __tablename__ = "rase_learning_rounds"

    round_number: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    started_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_examples: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    lexicon_size: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    redrafted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    pool_counts: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    metrics: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
