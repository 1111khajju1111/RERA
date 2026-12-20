"""Pydantic schemas for corrections, AI chat, GIS, disasters, Vastu, reviews, and reports."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ChatMessageRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    session_id: Optional[uuid.UUID] = None
    mode: str = Field(default="simple", pattern="^(simple|technical)$")


class ChatMessageResponse(BaseModel):
    id: uuid.UUID
    session_id: uuid.UUID
    role: str
    content: str
    rag_used: bool
    citations_json: List[Dict[str, Any]] = Field(default_factory=list)
    model_used: Optional[str] = None
    created_at: datetime
    safety_flags: List[str] = Field(default_factory=list)


class CorrectionProposalResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    finding_id: uuid.UUID
    title: str
    rationale: str
    original_parameters: Dict[str, Any]
    proposed_parameters: Dict[str, Any]
    proposed_geometry_delta: Dict[str, Any]
    status: str
    requires_professional_approval: bool
    recheck_result_json: Dict[str, Any]
    created_at: datetime


class CorrectionDecisionRequest(BaseModel):
    decision: str = Field(pattern="^(ACCEPTED|REJECTED)$")
    notes: Optional[str] = None


class ReviewActionRequest(BaseModel):
    finding_id: Optional[uuid.UUID] = None
    decision: str = Field(pattern="^(APPROVED|FLAGGED|DISMISSED|NEEDS_INFO)$")
    notes: Optional[str] = None


class MapAnalysisRequest(BaseModel):
    address: Optional[str] = None
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    search_by_address: bool = False
    site_boundary_geojson: Optional[Dict[str, Any]] = None
    drawing_id: Optional[uuid.UUID] = None
    rotation_deg: float = 0.0
    scale_factor: float = Field(default=1.0, gt=0.01, le=100.0)
    offset_x_m: float = 0.0
    offset_y_m: float = 0.0
    opacity: float = Field(default=0.4, ge=0.05, le=1.0)
    is_georeferenced: bool = False


class VastuRequest(BaseModel):
    drawing_id: Optional[uuid.UUID] = None
    north_angle_deg: float = Field(default=0.0, ge=0.0, lt=360.0)


class ReportGenerateRequest(BaseModel):
    report_format: str = Field(default="pdf", pattern="^(pdf|docx|xlsx)$")
    run_id: Optional[uuid.UUID] = None
    include_snapshots: bool = True
