"""Evaluation datasets, immutable dataset versions, and reproducible evaluation runs."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin, utcnow


class EvaluationDataset(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "evaluation_datasets"

    owner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # classification | multilabel | regression | detection | segmentation | retrieval | compliance | llm_answer
    task_type: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    data_source: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    licence: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    versions: Mapped[List["EvaluationDatasetVersion"]] = relationship(
        back_populates="dataset", cascade="all, delete-orphan", order_by="EvaluationDatasetVersion.version_number"
    )


class EvaluationDatasetVersion(UUIDPrimaryKeyMixin, Base):
    """Immutable snapshot of labelled records. Editing data creates a new version."""

    __tablename__ = "evaluation_dataset_versions"

    dataset_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("evaluation_datasets.id", ondelete="CASCADE"), index=True, nullable=False
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    records: Mapped[List[Dict[str, Any]]] = mapped_column(JSONB, default=list, nullable=False)
    record_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    split_counts: Mapped[Dict[str, int]] = mapped_column(JSONB, default=dict, nullable=False)
    ground_truth_source: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    annotation_info: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # UNVERIFIED | PARTIALLY_VERIFIED | EXPERT_VERIFIED
    label_verification_status: Mapped[str] = mapped_column(String(30), default="UNVERIFIED", server_default="UNVERIFIED", nullable=False)
    label_verified_by: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    label_verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    quality_report: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    checksum_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    change_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    dataset: Mapped["EvaluationDataset"] = relationship(back_populates="versions")


class EvaluationRun(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "evaluation_runs"

    owner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    dataset_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("evaluation_dataset_versions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    task_type: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    system_name: Mapped[str] = mapped_column(String(160), nullable=False)
    system_version: Mapped[str] = mapped_column(String(80), nullable=False)
    # "uploaded" (predictions supplied by the user) or "live:<evaluator>" (predictions produced now by this app)
    prediction_source: Mapped[str] = mapped_column(String(80), nullable=False)
    split: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    # True only when every scored record belongs to the dataset's 'test' split
    is_held_out_test: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    jurisdiction: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    config: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    sample_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    result: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    predictions: Mapped[List[Dict[str, Any]]] = mapped_column(JSONB, default=list, nullable=False)
    duration_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="COMPLETED", nullable=False)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
