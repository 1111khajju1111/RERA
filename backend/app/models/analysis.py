"""Corrections, AI chat, GIS maps, disasters, Vastu, reports, reviews, and audit logs."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin, utcnow


class CorrectionProposal(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Suggested non-destructive correction proposal for a compliance finding."""

    __tablename__ = "correction_proposals"

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    finding_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("compliance_findings.id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    original_parameters: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    proposed_parameters: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    proposed_geometry_delta: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="PROPOSED", nullable=False)  # PROPOSED, ACCEPTED, REJECTED
    requires_professional_approval: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    recheck_result_json: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)


class CorrectionRevision(UUIDPrimaryKeyMixin, Base):
    """Undo/redo revision log for proposed geometry and parameter adjustments."""

    __tablename__ = "correction_revisions"

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    proposal_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("correction_proposals.id", ondelete="SET NULL"), nullable=True
    )
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False)
    action: Mapped[str] = mapped_column(String(40), nullable=False)  # APPLY, ACCEPT, REJECT, UNDO, REDO
    state_snapshot: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    actor_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ChatSession(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """RERA AUDITOR AI ASSISTANT conversation session."""

    __tablename__ = "chat_sessions"

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(255), default="Compliance Assistant", nullable=False)

    messages: Mapped[list["ChatMessage"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )


class ChatMessage(UUIDPrimaryKeyMixin, Base):
    """Individual chatbot message with grounded citations metadata."""

    __tablename__ = "chat_messages"

    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("chat_sessions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)  # user, assistant
    content: Mapped[str] = mapped_column(Text, nullable=False)
    rag_used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    citations_json: Mapped[list[Any]] = mapped_column(JSONB, default=list, nullable=False)
    model_used: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    session: Mapped["ChatSession"] = relationship(back_populates="messages")


class MapAnalysis(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """GIS site placement, georeferencing transform, and preliminary eligibility."""

    __tablename__ = "map_analyses"

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    site_boundary_geojson: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    footprint_geojson: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    georeference_transform: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    eligibility_result: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    nearby_features: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    verification_status: Mapped[str] = mapped_column(String(60), default="UNVERIFIED_PRELIMINARY", nullable=False)


class DisasterEvent(UUIDPrimaryKeyMixin, Base):
    """Historical disaster exposure records near a project site."""

    __tablename__ = "disaster_events"

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    category: Mapped[str] = mapped_column(String(60), nullable=False)  # earthquake, flood, cyclone, landslide, fire
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    event_date: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    area_description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    distance_km: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    magnitude_or_severity: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    data_source: Mapped[str] = mapped_column(String(200), nullable=False)
    data_coverage: Mapped[str] = mapped_column(String(120), nullable=False)
    uncertainty_note: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class VastuAnalysis(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Optional traditional Vastu advisory analysis (excluded from statutory compliance)."""

    __tablename__ = "vastu_analyses"

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    drawing_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("drawings.id", ondelete="SET NULL"), nullable=True
    )
    north_angle_deg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    observations_json: Mapped[list[Any]] = mapped_column(JSONB, default=list, nullable=False)
    advisory_disclaimer: Mapped[str] = mapped_column(
        Text,
        default="Traditional Vastu advisory only. Excluded from statutory RERA and building-code compliance scores.",
        nullable=False,
    )


class GeneratedReport(UUIDPrimaryKeyMixin, Base):
    """Exported PDF, DOCX, or XLSX audit report record."""

    __tablename__ = "generated_reports"

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    run_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("compliance_runs.id", ondelete="SET NULL"), nullable=True
    )
    generated_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    report_format: Mapped[str] = mapped_column(String(20), nullable=False)  # pdf, docx, xlsx
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_path: Mapped[str] = mapped_column(Text, nullable=False)
    summary_snapshot: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ActivityLog(UUIDPrimaryKeyMixin, Base):
    """UTC timestamped audit trail of every major user and system action."""

    __tablename__ = "activity_logs"

    project_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=True
    )
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True
    )
    action_type: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    entity_type: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    entity_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    metadata_json: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True, nullable=False)


class ReviewAction(UUIDPrimaryKeyMixin, Base):
    """Human review and approval action on findings or corrections."""

    __tablename__ = "review_actions"

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    finding_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("compliance_findings.id", ondelete="CASCADE"), index=True, nullable=True
    )
    reviewer_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    decision: Mapped[str] = mapped_column(String(40), nullable=False)  # APPROVED, FLAGGED, DISMISSED, NEEDS_INFO
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
