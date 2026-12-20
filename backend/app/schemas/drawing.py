"""Pydantic schemas for file uploads, CAD intelligence, vision, and 3D scene."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class UploadedFileResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    original_filename: str
    file_extension: str
    file_size_bytes: int
    drawing_category: str
    upload_status: str
    processing_status: str
    extraction_status: str
    warnings: List[Any] = Field(default_factory=list)
    unsupported_features: List[Any] = Field(default_factory=list)
    error_message: Optional[str] = None
    created_at: datetime


class LayerMappingItem(BaseModel):
    layer_id: uuid.UUID
    mapped_category: Optional[str] = None
    is_visible: Optional[bool] = None


class LayerMappingUpdateRequest(BaseModel):
    mappings: List[LayerMappingItem]


class DrawingLayerResponse(BaseModel):
    id: uuid.UUID
    layer_name: str
    mapped_category: Optional[str] = None
    entity_count: int
    color: Optional[str] = None
    is_visible: bool
    is_supported: bool


class DetectedObjectResponse(BaseModel):
    id: uuid.UUID
    drawing_id: uuid.UUID
    pipeline_source: str
    object_type: str
    label: Optional[str] = None
    layer_name: Optional[str] = None
    confidence: float
    recognition_status: str
    bbox_json: Dict[str, Any]
    geometry_json: Dict[str, Any]
    measurements_json: Dict[str, Any]
    manually_verified: bool


class ObjectCorrectionRequest(BaseModel):
    object_type: Optional[str] = None
    label: Optional[str] = None
    manually_verified: Optional[bool] = None
    measurements_json: Optional[Dict[str, Any]] = None


class RasterCalibrationRequest(BaseModel):
    pixel_distance: float = Field(gt=0)
    known_meters: float = Field(gt=0)


class DrawingResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    uploaded_file_id: uuid.UUID
    title: str
    sheet_type: str
    floor_label: Optional[str] = None
    source_format: str
    units: str
    scale_factor_to_meters: Optional[float] = None
    is_calibrated: bool
    bounds_json: Dict[str, Any]
    summary_json: Dict[str, Any]
    warnings: List[Any] = Field(default_factory=list)
    parsed_at: Optional[datetime] = None
    layers: List[DrawingLayerResponse] = Field(default_factory=list)
    objects_count: int = 0


class Scene3DConfigRequest(BaseModel):
    wall_height_m: Optional[float] = Field(default=None, gt=1.5, le=15.0)
    slab_thickness_m: Optional[float] = Field(default=None, gt=0.05, le=1.5)
    door_height_m: Optional[float] = Field(default=2.1, gt=1.5, le=3.5)
    window_sill_m: Optional[float] = Field(default=0.9, ge=0.0, le=2.0)
    window_height_m: Optional[float] = Field(default=1.2, gt=0.3, le=3.0)


class ParameterUpsertRequest(BaseModel):
    parameter_key: str = Field(min_length=1, max_length=120)
    value_numeric: Optional[float] = None
    value_text: Optional[str] = None
    unit: Optional[str] = None
    is_verified: bool = True
