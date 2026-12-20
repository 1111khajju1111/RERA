"""Project, settings, site, building, floor, and room models."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin, utcnow


class Project(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Top-level building compliance audit project."""

    __tablename__ = "projects"

    owner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    jurisdiction: Mapped[str] = mapped_column(String(120), default="Maharashtra-UDCPR", nullable=False)
    building_category: Mapped[str] = mapped_column(String(120), default="Residential", nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="DRAFT", nullable=False)
    vastu_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # Location (India-wide registry, app.jurisdictions.india)
    country_code: Mapped[str] = mapped_column(String(4), default="IN", nullable=False)
    state_code: Mapped[Optional[str]] = mapped_column(String(8), index=True, nullable=True)
    city: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    local_authority: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    occupancy_type: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    project_category: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)

    owner: Mapped["User"] = relationship(back_populates="projects")
    settings: Mapped["ProjectSettings"] = relationship(
        back_populates="project", uselist=False, cascade="all, delete-orphan"
    )
    sites: Mapped[list["Site"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    buildings: Mapped[list["Building"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    uploaded_files: Mapped[list["UploadedFile"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    drawings: Mapped[list["Drawing"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    compliance_runs: Mapped[list["ComplianceRun"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )


class ProjectSettings(UUIDPrimaryKeyMixin, Base):
    """Persistent ON/OFF toggles for Compliance Rule Engine and RAG."""

    __tablename__ = "project_settings"

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    rule_engine_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    rag_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # When true, rules whose official source has not been verified are still
    # evaluated, but every resulting finding is labelled with that status.
    include_unverified_rules: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )
    updated_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    project: Mapped["Project"] = relationship(back_populates="settings")


class Site(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Geographical parcel / site metadata."""

    __tablename__ = "sites"

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    city: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    state: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    plot_area_sqm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    road_width_m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    boundary_geojson: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    planning_authority: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    zoning_designation: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    metadata_json: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)

    project: Mapped["Project"] = relationship(back_populates="sites")


class Building(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Building structure within a project."""

    __tablename__ = "buildings"

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    building_type: Mapped[str] = mapped_column(String(100), default="Residential", nullable=False)
    total_floors: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    building_height_m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    total_built_up_area_sqm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ground_coverage_sqm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    front_setback_m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    rear_setback_m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    side_setback_left_m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    side_setback_right_m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    parking_spaces: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    staircase_width_m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    corridor_width_m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    metadata_json: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)

    project: Mapped["Project"] = relationship(back_populates="buildings")
    floors: Mapped[list["Floor"]] = relationship(back_populates="building", cascade="all, delete-orphan")


class Floor(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Individual building floor."""

    __tablename__ = "floors"

    building_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("buildings.id", ondelete="CASCADE"), index=True, nullable=False
    )
    drawing_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("drawings.id", ondelete="SET NULL"), nullable=True
    )
    floor_number: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    elevation_m: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    floor_to_floor_height_m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    slab_thickness_m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    area_sqm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    height_is_estimated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    building: Mapped["Building"] = relationship(back_populates="floors")
    rooms: Mapped[list["Room"]] = relationship(back_populates="floor", cascade="all, delete-orphan")


class Room(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Extracted or manually annotated room on a floor."""

    __tablename__ = "rooms"

    floor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("floors.id", ondelete="CASCADE"), index=True, nullable=False
    )
    drawing_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("drawings.id", ondelete="SET NULL"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    room_type: Mapped[str] = mapped_column(String(80), default="unclassified", nullable=False)
    area_sqm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    width_m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    length_m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    centroid_x: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    centroid_y: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    polygon_points: Mapped[list[Any]] = mapped_column(JSONB, default=list, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    is_inferred: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    floor: Mapped["Floor"] = relationship(back_populates="rooms")
