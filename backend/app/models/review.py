"""Expert review records: human checks of what the system extracted or decided.

A review never overwrites the system's own output. It stores a snapshot of the prediction next to
the reviewer's value, so the two can be compared (and exported as ground truth) later.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import UUIDPrimaryKeyMixin, utcnow


class ExpertReview(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "expert_reviews"

    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False)
    drawing_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("drawings.id", ondelete="SET NULL"), nullable=True)
    # parameter | object | finding
    target_type: Mapped[str] = mapped_column(String(20), nullable=False)
    target_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    # e.g. corridor_width_m, object_type, measurements.width_m, status
    field: Mapped[str] = mapped_column(String(120), nullable=False)
    element_type: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)  # wall, room, door, window, dimension, area, boundary, compliance
    predicted_value: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    expert_value: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    # CONFIRMED | CORRECTED | REJECTED | SUPPLIED (no prediction existed)
    action: Mapped[str] = mapped_column(String(20), nullable=False)
    reviewer_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewer_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    rerun_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    changed_findings: Mapped[List[Dict[str, Any]]] = mapped_column(JSONB, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
