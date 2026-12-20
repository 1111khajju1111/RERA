"""Drawing uploads, CAD layers, geometry, detected objects, and extracted parameters."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin, utcnow


class UploadedFile(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Preserved original uploaded drawing file metadata."""

    __tablename__ = "uploaded_files"

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    uploaded_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_path: Mapped[str] = mapped_column(Text, nullable=False)
    file_extension: Mapped[str] = mapped_column(String(20), nullable=False)
    mime_type: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    drawing_category: Mapped[str] = mapped_column(String(60), default="floor_plan", nullable=False)
    upload_status: Mapped[str] = mapped_column(String(40), default="UPLOADED", nullable=False)
    processing_status: Mapped[str] = mapped_column(String(40), default="PENDING", nullable=False)
    extraction_status: Mapped[str] = mapped_column(String(40), default="PENDING", nullable=False)
    warnings: Mapped[list[Any]] = mapped_column(JSONB, default=list, nullable=False)
    unsupported_features: Mapped[list[Any]] = mapped_column(JSONB, default=list, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    project: Mapped["Project"] = relationship(back_populates="uploaded_files")
    drawings: Mapped[list["Drawing"]] = relationship(
        back_populates="uploaded_file", cascade="all, delete-orphan"
    )


class Drawing(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Parsed architectural drawing sheet."""

    __tablename__ = "drawings"

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    uploaded_file_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("uploaded_files.id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    sheet_type: Mapped[str] = mapped_column(String(60), default="floor_plan", nullable=False)
    floor_label: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    source_format: Mapped[str] = mapped_column(String(20), nullable=False)
    units: Mapped[str] = mapped_column(String(40), default="meters", nullable=False)
    scale_factor_to_meters: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    is_calibrated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    bounds_json: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    summary_json: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    warnings: Mapped[list[Any]] = mapped_column(JSONB, default=list, nullable=False)
    parsed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    project: Mapped["Project"] = relationship(back_populates="drawings")
    uploaded_file: Mapped["UploadedFile"] = relationship(back_populates="drawings")
    layers: Mapped[list["DrawingLayer"]] = relationship(back_populates="drawing", cascade="all, delete-orphan")
    detected_objects: Mapped[list["DetectedObject"]] = relationship(
        back_populates="drawing", cascade="all, delete-orphan"
    )
    components: Mapped[list["BuildingComponent"]] = relationship(
        back_populates="drawing", cascade="all, delete-orphan"
    )
    geometries: Mapped[list["Geometry"]] = relationship(
        back_populates="drawing", cascade="all, delete-orphan"
    )


class DrawingLayer(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """CAD layer metadata and user-configurable semantic mapping."""

    __tablename__ = "drawing_layers"

    drawing_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("drawings.id", ondelete="CASCADE"), index=True, nullable=False
    )
    layer_name: Mapped[str] = mapped_column(String(200), nullable=False)
    mapped_category: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    entity_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    color: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    is_visible: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_supported: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    drawing: Mapped["Drawing"] = relationship(back_populates="layers")


class DetectedObject(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Object detected by CAD rules or CV pipeline with confidence and verification."""

    __tablename__ = "detected_objects"

    drawing_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("drawings.id", ondelete="CASCADE"), index=True, nullable=False
    )
    pipeline_source: Mapped[str] = mapped_column(String(40), default="cad_parser", nullable=False)
    object_type: Mapped[str] = mapped_column(String(80), nullable=False)
    label: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    layer_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    recognition_status: Mapped[str] = mapped_column(String(40), default="INFERRED", nullable=False)
    bbox_json: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    geometry_json: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    measurements_json: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    manually_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # Snapshot of the system's own output, taken before the first human correction,
    # so predictions are never silently replaced by expert values.
    original_prediction: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONB, nullable=True)

    drawing: Mapped["Drawing"] = relationship(back_populates="detected_objects")


class BuildingComponent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Structured architectural/3D component derived from CAD or verified detections."""

    __tablename__ = "building_components"

    drawing_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("drawings.id", ondelete="CASCADE"), index=True, nullable=False
    )
    floor_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("floors.id", ondelete="SET NULL"), nullable=True
    )
    component_type: Mapped[str] = mapped_column(String(80), nullable=False)
    name: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    geometry_2d: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    geometry_3d: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    dimensions_json: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    height_m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    thickness_m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    is_estimated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    drawing: Mapped["Drawing"] = relationship(back_populates="components")


class Geometry(UUIDPrimaryKeyMixin, Base):
    """Raw extracted geometric primitives from CAD/vector drawings."""

    __tablename__ = "geometries"

    drawing_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("drawings.id", ondelete="CASCADE"), index=True, nullable=False
    )
    entity_type: Mapped[str] = mapped_column(String(60), nullable=False)
    layer_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    coordinates_json: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    length_m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    area_sqm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    is_closed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    drawing: Mapped["Drawing"] = relationship(back_populates="geometries")


class ExtractedParameter(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Normalized building/site measurements extracted for compliance evaluation."""

    __tablename__ = "extracted_parameters"

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    drawing_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("drawings.id", ondelete="SET NULL"), index=True, nullable=True
    )
    parameter_key: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    value_numeric: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    value_text: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    unit: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    source: Mapped[str] = mapped_column(String(60), default="cad_extraction", nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    metadata_json: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
