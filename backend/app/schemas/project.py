"""Pydantic schemas for projects, settings toggles, sites, buildings, and floors."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ProjectCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    description: Optional[str] = None
    # Legacy rule-set key. When state_code is given and jurisdiction is omitted,
    # the server derives it from the India jurisdiction registry.
    jurisdiction: Optional[str] = Field(default=None, max_length=120)
    country_code: str = Field(default="IN", pattern="^IN$")
    state_code: Optional[str] = Field(default=None, max_length=8)
    city: Optional[str] = Field(default=None, max_length=120)
    local_authority: Optional[str] = Field(default=None, max_length=200)
    occupancy_type: Optional[str] = Field(default=None, max_length=80)
    project_category: Optional[str] = Field(default=None, max_length=80)
    building_category: str = Field(default="Residential", max_length=120)
    vastu_enabled: bool = True
    rule_engine_enabled: bool = True
    rag_enabled: bool = True


class ProjectUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=255)
    description: Optional[str] = None
    jurisdiction: Optional[str] = Field(default=None, max_length=120)
    building_category: Optional[str] = Field(default=None, max_length=120)
    status: Optional[str] = Field(default=None, max_length=40)
    vastu_enabled: Optional[bool] = None
    state_code: Optional[str] = Field(default=None, max_length=8)
    city: Optional[str] = Field(default=None, max_length=120)
    local_authority: Optional[str] = Field(default=None, max_length=200)
    occupancy_type: Optional[str] = Field(default=None, max_length=80)
    project_category: Optional[str] = Field(default=None, max_length=80)


class ProjectSettingsResponse(BaseModel):
    project_id: uuid.UUID
    rule_engine_enabled: bool
    rag_enabled: bool
    include_unverified_rules: bool = True
    updated_at: datetime
    updated_by: Optional[uuid.UUID] = None


class ToggleSettingRequest(BaseModel):
    enabled: bool


class ProjectSettingsUpdateRequest(BaseModel):
    rule_engine_enabled: Optional[bool] = None
    rag_enabled: Optional[bool] = None
    include_unverified_rules: Optional[bool] = None


class ProjectResponse(BaseModel):
    id: uuid.UUID
    owner_id: uuid.UUID
    name: str
    description: Optional[str] = None
    jurisdiction: str
    building_category: str
    status: str
    vastu_enabled: bool
    country_code: str = "IN"
    state_code: Optional[str] = None
    state_name: Optional[str] = None
    city: Optional[str] = None
    local_authority: Optional[str] = None
    occupancy_type: Optional[str] = None
    project_category: Optional[str] = None
    coverage_status: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    settings: Optional[ProjectSettingsResponse] = None
    drawings_count: int = 0
    findings_count: int = 0


class SiteUpsertRequest(BaseModel):
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    plot_area_sqm: Optional[float] = Field(default=None, gt=0)
    road_width_m: Optional[float] = Field(default=None, gt=0)
    boundary_geojson: Optional[Dict[str, Any]] = None
    planning_authority: Optional[str] = None
    zoning_designation: Optional[str] = None


class BuildingCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    building_type: str = Field(default="Residential", max_length=100)
    total_floors: Optional[int] = Field(default=None, ge=1, le=200)
    building_height_m: Optional[float] = Field(default=None, gt=0)
    total_built_up_area_sqm: Optional[float] = Field(default=None, gt=0)
    ground_coverage_sqm: Optional[float] = Field(default=None, gt=0)
    front_setback_m: Optional[float] = Field(default=None, ge=0)
    rear_setback_m: Optional[float] = Field(default=None, ge=0)
    side_setback_left_m: Optional[float] = Field(default=None, ge=0)
    side_setback_right_m: Optional[float] = Field(default=None, ge=0)
    parking_spaces: Optional[int] = Field(default=None, ge=0)
    staircase_width_m: Optional[float] = Field(default=None, gt=0)
    corridor_width_m: Optional[float] = Field(default=None, gt=0)


class BuildingResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    name: str
    building_type: str
    total_floors: Optional[int] = None
    building_height_m: Optional[float] = None
    total_built_up_area_sqm: Optional[float] = None
    ground_coverage_sqm: Optional[float] = None
    front_setback_m: Optional[float] = None
    rear_setback_m: Optional[float] = None
    side_setback_left_m: Optional[float] = None
    side_setback_right_m: Optional[float] = None
    parking_spaces: Optional[int] = None
    staircase_width_m: Optional[float] = None
    corridor_width_m: Optional[float] = None
    created_at: datetime
    updated_at: datetime


class FloorConfigRequest(BaseModel):
    floor_number: int = 0
    name: str = "Ground Floor"
    floor_to_floor_height_m: Optional[float] = Field(default=None, gt=0, le=15)
    slab_thickness_m: Optional[float] = Field(default=None, gt=0, le=2)
    drawing_id: Optional[uuid.UUID] = None
    area_sqm: Optional[float] = Field(default=None, gt=0)


class FloorResponse(BaseModel):
    id: uuid.UUID
    building_id: uuid.UUID
    drawing_id: Optional[uuid.UUID] = None
    floor_number: int
    name: str
    elevation_m: float
    floor_to_floor_height_m: Optional[float] = None
    slab_thickness_m: Optional[float] = None
    area_sqm: Optional[float] = None
    height_is_estimated: bool
    rooms_count: int = 0
