"""Projects, persistent settings toggles, dashboard analytics, buildings, sites, and floors."""

from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, get_owned_project
from app.jurisdictions.coverage import coverage_for_state
from app.jurisdictions.india import default_rule_set_key, get_jurisdiction, state_for_legacy_rule_set
from app.models.analysis import ActivityLog
from app.models.auth import User
from app.models.compliance import ComplianceFinding, ComplianceRun
from app.models.drawing import Drawing, UploadedFile
from app.models.mixins import utcnow
from app.models.project import Building, Floor, Project, ProjectSettings, Room, Site
from app.schemas.project import (
    BuildingCreateRequest,
    BuildingResponse,
    FloorConfigRequest,
    FloorResponse,
    ProjectCreateRequest,
    ProjectResponse,
    ProjectSettingsResponse,
    ProjectSettingsUpdateRequest,
    ProjectUpdateRequest,
    SiteUpsertRequest,
    ToggleSettingRequest,
)
from app.services.activity_service import log_activity

router = APIRouter(prefix="/api/projects", tags=["Projects"])
buildings_router = APIRouter(prefix="/api/buildings", tags=["Buildings"])


def _ensure_settings(db: Session, project: Project, actor_id: uuid.UUID) -> ProjectSettings:
    if project.settings is not None:
        return project.settings
    settings_row = ProjectSettings(
        project_id=project.id,
        rule_engine_enabled=True,
        rag_enabled=True,
        updated_by=actor_id,
    )
    db.add(settings_row)
    db.flush()
    return settings_row


def _settings_response(project: Project, settings_row: ProjectSettings) -> ProjectSettingsResponse:
    return ProjectSettingsResponse(
        project_id=project.id,
        rule_engine_enabled=settings_row.rule_engine_enabled,
        rag_enabled=settings_row.rag_enabled,
        include_unverified_rules=settings_row.include_unverified_rules,
        updated_at=settings_row.updated_at,
        updated_by=settings_row.updated_by,
    )


def _resolve_location(state_code: Optional[str], jurisdiction: Optional[str]) -> tuple[Optional[str], str]:
    """Return (state_code, rule_set_key) from either a State/UT code or a legacy rule-set key."""
    state = get_jurisdiction(state_code) if state_code else None
    if state_code and state is None:
        raise HTTPException(status_code=422, detail=f"Unknown Indian State/UT code '{state_code}'.")
    if state is None and jurisdiction:
        state = state_for_legacy_rule_set(jurisdiction)
    if state is None:
        if jurisdiction:
            return None, jurisdiction
        state = get_jurisdiction("MH")  # historical default of this application
    key = jurisdiction if (jurisdiction and jurisdiction in state.rule_set_keys) else default_rule_set_key(state)
    return state.code, key


def _serialize_project(db: Session, project: Project) -> ProjectResponse:
    drawings_count = db.scalar(
        select(func.count(Drawing.id)).where(Drawing.project_id == project.id)
    ) or 0
    findings_count = db.scalar(
        select(func.count(ComplianceFinding.id)).where(ComplianceFinding.project_id == project.id)
    ) or 0
    settings_resp = None
    if project.settings is not None:
        settings_resp = _settings_response(project, project.settings)
    state = get_jurisdiction(project.state_code)
    return ProjectResponse(
        id=project.id,
        owner_id=project.owner_id,
        name=project.name,
        description=project.description,
        jurisdiction=project.jurisdiction,
        building_category=project.building_category,
        status=project.status,
        vastu_enabled=project.vastu_enabled,
        country_code=project.country_code or "IN",
        state_code=project.state_code,
        state_name=state.name if state else None,
        city=project.city,
        local_authority=project.local_authority,
        occupancy_type=project.occupancy_type,
        project_category=project.project_category,
        coverage_status=coverage_for_state(db, project.state_code)["status"],
        created_at=project.created_at,
        updated_at=project.updated_at,
        settings=settings_resp,
        drawings_count=int(drawings_count),
        findings_count=int(findings_count),
    )


@router.get("/dashboard/summary")
def get_dashboard_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Return real database-backed engineering dashboard metrics for the current user."""
    project_ids_stmt = select(Project.id).where(Project.owner_id == current_user.id)
    project_ids = list(db.scalars(project_ids_stmt).all())

    total_projects = len(project_ids)
    if not project_ids:
        return {
            "total_projects": 0,
            "total_uploaded_drawings": 0,
            "total_compliance_checks": 0,
            "passed_checks": 0,
            "failed_checks": 0,
            "not_detected_checks": 0,
            "needs_review_checks": 0,
            "critical_findings": 0,
            "recent_projects": [],
            "recent_activity": [],
            "analysis_history": [],
            "compliance_trends": [],
        }

    total_drawings = db.scalar(
        select(func.count(UploadedFile.id)).where(UploadedFile.project_id.in_(project_ids))
    ) or 0

    latest_run_ids_subq = (
        select(
            ComplianceRun.project_id,
            func.max(ComplianceRun.executed_at).label("max_exec"),
        )
        .where(ComplianceRun.project_id.in_(project_ids))
        .group_by(ComplianceRun.project_id)
        .subquery()
    )

    latest_runs = db.scalars(
        select(ComplianceRun).join(
            latest_run_ids_subq,
            (ComplianceRun.project_id == latest_run_ids_subq.c.project_id)
            & (ComplianceRun.executed_at == latest_run_ids_subq.c.max_exec),
        )
    ).all()

    latest_run_ids = [r.id for r in latest_runs]
    total_checks = sum(r.total_rules for r in latest_runs)
    passed_checks = sum(r.passed_count for r in latest_runs)
    failed_checks = sum(r.failed_count for r in latest_runs)
    not_detected_checks = sum(r.not_detected_count for r in latest_runs)
    needs_review_checks = sum(r.needs_review_count for r in latest_runs)

    critical_findings = 0
    if latest_run_ids:
        critical_findings = (
            db.scalar(
                select(func.count(ComplianceFinding.id)).where(
                    ComplianceFinding.run_id.in_(latest_run_ids),
                    ComplianceFinding.status == "FAIL",
                    ComplianceFinding.severity == "Critical",
                )
            )
            or 0
        )

    recent_projects_rows = db.scalars(
        select(Project)
        .where(Project.owner_id == current_user.id)
        .order_by(desc(Project.updated_at))
        .limit(6)
    ).all()

    recent_activity_rows = db.scalars(
        select(ActivityLog)
        .where(
            (ActivityLog.user_id == current_user.id) | (ActivityLog.project_id.in_(project_ids))
        )
        .order_by(desc(ActivityLog.created_at))
        .limit(15)
    ).all()

    all_runs = db.scalars(
        select(ComplianceRun)
        .where(ComplianceRun.project_id.in_(project_ids))
        .order_by(desc(ComplianceRun.executed_at))
        .limit(12)
    ).all()

    project_name_map = {p.id: p.name for p in recent_projects_rows}
    for p in db.scalars(select(Project).where(Project.id.in_(project_ids))).all():
        project_name_map[p.id] = p.name

    return {
        "total_projects": total_projects,
        "total_uploaded_drawings": int(total_drawings),
        "total_compliance_checks": int(total_checks),
        "passed_checks": int(passed_checks),
        "failed_checks": int(failed_checks),
        "not_detected_checks": int(not_detected_checks),
        "needs_review_checks": int(needs_review_checks),
        "critical_findings": int(critical_findings),
        "recent_projects": [_serialize_project(db, p).model_dump() for p in recent_projects_rows],
        "recent_activity": [
            {
                "id": str(a.id),
                "project_id": str(a.project_id) if a.project_id else None,
                "action_type": a.action_type,
                "description": a.description,
                "created_at": a.created_at.isoformat(),
            }
            for a in recent_activity_rows
        ],
        "analysis_history": [
            {
                "run_id": str(r.id),
                "project_id": str(r.project_id),
                "project_name": project_name_map.get(r.project_id, "Project"),
                "jurisdiction": r.jurisdiction,
                "total_rules": r.total_rules,
                "passed": r.passed_count,
                "failed": r.failed_count,
                "not_detected": r.not_detected_count,
                "needs_review": r.needs_review_count,
                "executed_at": r.executed_at.isoformat(),
            }
            for r in all_runs
        ],
        "compliance_trends": [
            {
                "date": r.executed_at.strftime("%Y-%m-%d %H:%M"),
                "passed": r.passed_count,
                "failed": r.failed_count,
                "needs_review": r.needs_review_count,
                "not_detected": r.not_detected_count,
            }
            for r in reversed(all_runs)
        ],
    }


@router.get("", response_model=List[ProjectResponse])
def list_projects(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[ProjectResponse]:
    projects = db.scalars(
        select(Project)
        .where(Project.owner_id == current_user.id)
        .order_by(desc(Project.updated_at))
        .offset(skip)
        .limit(limit)
    ).all()
    return [_serialize_project(db, p) for p in projects]


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    state_code, rule_set_key = _resolve_location(payload.state_code, payload.jurisdiction)
    project = Project(
        owner_id=current_user.id,
        name=payload.name.strip(),
        description=payload.description,
        jurisdiction=rule_set_key,
        building_category=payload.building_category,
        status="ACTIVE",
        vastu_enabled=payload.vastu_enabled,
        country_code="IN",
        state_code=state_code,
        city=payload.city,
        local_authority=payload.local_authority,
        occupancy_type=payload.occupancy_type,
        project_category=payload.project_category,
    )
    db.add(project)
    db.flush()

    settings_row = ProjectSettings(
        project_id=project.id,
        rule_engine_enabled=payload.rule_engine_enabled,
        rag_enabled=payload.rag_enabled,
        updated_by=current_user.id,
    )
    db.add(settings_row)

    building = Building(
        project_id=project.id,
        name=f"{project.name} - Primary Structure",
        building_type=payload.building_category,
    )
    db.add(building)

    log_activity(
        db,
        user_id=current_user.id,
        project_id=project.id,
        action_type="PROJECT_CREATED",
        description=f"Created project '{project.name}' ({project.jurisdiction})",
        entity_type="project",
        entity_id=str(project.id),
    )
    db.commit()
    db.refresh(project)
    return _serialize_project(db, project)


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    return _serialize_project(db, project)


@router.patch("/{project_id}", response_model=ProjectResponse)
def update_project(
    payload: ProjectUpdateRequest,
    project: Project = Depends(get_owned_project),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    if payload.name is not None:
        project.name = payload.name.strip()
    if payload.description is not None:
        project.description = payload.description
    if payload.state_code is not None or payload.jurisdiction is not None:
        state_code, rule_set_key = _resolve_location(payload.state_code, payload.jurisdiction)
        project.state_code = state_code
        project.jurisdiction = rule_set_key
    for attr in ("city", "local_authority", "occupancy_type", "project_category"):
        val = getattr(payload, attr)
        if val is not None:
            setattr(project, attr, val or None)
    if payload.building_category is not None:
        project.building_category = payload.building_category
    if payload.status is not None:
        project.status = payload.status
    if payload.vastu_enabled is not None:
        project.vastu_enabled = payload.vastu_enabled

    log_activity(
        db,
        user_id=current_user.id,
        project_id=project.id,
        action_type="PROJECT_UPDATED",
        description=f"Updated project '{project.name}'",
        entity_type="project",
        entity_id=str(project.id),
    )
    db.commit()
    db.refresh(project)
    return _serialize_project(db, project)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
) -> None:
    db.delete(project)
    db.commit()


# --- Rule Engine & RAG ON/OFF Control Panel Endpoints ---


@router.get("/{project_id}/settings", response_model=ProjectSettingsResponse)
def get_project_settings(
    project: Project = Depends(get_owned_project),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectSettingsResponse:
    settings_row = _ensure_settings(db, project, current_user.id)
    db.commit()
    db.refresh(settings_row)
    return _settings_response(project, settings_row)


@router.patch("/{project_id}/settings", response_model=ProjectSettingsResponse)
def update_project_settings(
    payload: ProjectSettingsUpdateRequest,
    project: Project = Depends(get_owned_project),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectSettingsResponse:
    settings_row = _ensure_settings(db, project, current_user.id)
    if payload.rule_engine_enabled is not None:
        settings_row.rule_engine_enabled = payload.rule_engine_enabled
    if payload.rag_enabled is not None:
        settings_row.rag_enabled = payload.rag_enabled
    if payload.include_unverified_rules is not None:
        settings_row.include_unverified_rules = payload.include_unverified_rules
    settings_row.updated_at = utcnow()
    settings_row.updated_by = current_user.id

    log_activity(
        db,
        user_id=current_user.id,
        project_id=project.id,
        action_type="PROJECT_SETTINGS_UPDATED",
        description=(
            f"Updated engine controls: Rule Engine={'ON' if settings_row.rule_engine_enabled else 'OFF'}, "
            f"RAG={'ON' if settings_row.rag_enabled else 'OFF'}"
        ),
        entity_type="project_settings",
        entity_id=str(project.id),
    )
    db.commit()
    db.refresh(settings_row)
    return _settings_response(project, settings_row)


@router.put("/{project_id}/settings/rule-engine", response_model=ProjectSettingsResponse)
def toggle_rule_engine(
    payload: ToggleSettingRequest,
    project: Project = Depends(get_owned_project),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectSettingsResponse:
    """Independently toggle the deterministic Compliance Rule Engine ON or OFF."""
    settings_row = _ensure_settings(db, project, current_user.id)
    settings_row.rule_engine_enabled = payload.enabled
    settings_row.updated_at = utcnow()
    settings_row.updated_by = current_user.id

    log_activity(
        db,
        user_id=current_user.id,
        project_id=project.id,
        action_type="RULE_ENGINE_TOGGLED",
        description=f"Compliance Rule Engine set to {'ON' if payload.enabled else 'OFF'}",
        entity_type="project_settings",
        entity_id=str(project.id),
    )
    db.commit()
    db.refresh(settings_row)
    return _settings_response(project, settings_row)


@router.put("/{project_id}/settings/rag", response_model=ProjectSettingsResponse)
def toggle_rag(
    payload: ToggleSettingRequest,
    project: Project = Depends(get_owned_project),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectSettingsResponse:
    """Independently toggle RAG vector retrieval ON or OFF."""
    settings_row = _ensure_settings(db, project, current_user.id)
    settings_row.rag_enabled = payload.enabled
    settings_row.updated_at = utcnow()
    settings_row.updated_by = current_user.id

    log_activity(
        db,
        user_id=current_user.id,
        project_id=project.id,
        action_type="RAG_TOGGLED",
        description=f"Regulatory RAG retrieval set to {'ON' if payload.enabled else 'OFF'}",
        entity_type="project_settings",
        entity_id=str(project.id),
    )
    db.commit()
    db.refresh(settings_row)
    return _settings_response(project, settings_row)


# --- Site & Building Endpoints ---


@router.get("/{project_id}/site")
def get_project_site(
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    site = db.scalar(select(Site).where(Site.project_id == project.id))
    if site is None:
        return {"site": None}
    return {
        "site": {
            "id": str(site.id),
            "project_id": str(site.project_id),
            "address": site.address,
            "city": site.city,
            "state": site.state,
            "latitude": site.latitude,
            "longitude": site.longitude,
            "plot_area_sqm": site.plot_area_sqm,
            "road_width_m": site.road_width_m,
            "boundary_geojson": site.boundary_geojson,
            "planning_authority": site.planning_authority,
            "zoning_designation": site.zoning_designation,
        }
    }


@router.put("/{project_id}/site")
def upsert_project_site(
    payload: SiteUpsertRequest,
    project: Project = Depends(get_owned_project),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    site = db.scalar(select(Site).where(Site.project_id == project.id))
    if site is None:
        site = Site(project_id=project.id)
        db.add(site)

    for field_name in [
        "address",
        "city",
        "state",
        "latitude",
        "longitude",
        "plot_area_sqm",
        "road_width_m",
        "boundary_geojson",
        "planning_authority",
        "zoning_designation",
    ]:
        val = getattr(payload, field_name)
        if val is not None:
            setattr(site, field_name, val)

    log_activity(
        db,
        user_id=current_user.id,
        project_id=project.id,
        action_type="SITE_UPDATED",
        description="Updated site parcel parameters and boundary",
        entity_type="site",
        entity_id=str(project.id),
    )
    db.commit()
    db.refresh(site)
    return {
        "id": str(site.id),
        "project_id": str(site.project_id),
        "address": site.address,
        "city": site.city,
        "state": site.state,
        "latitude": site.latitude,
        "longitude": site.longitude,
        "plot_area_sqm": site.plot_area_sqm,
        "road_width_m": site.road_width_m,
        "boundary_geojson": site.boundary_geojson,
        "planning_authority": site.planning_authority,
        "zoning_designation": site.zoning_designation,
    }


@buildings_router.get("/project/{project_id}", response_model=List[BuildingResponse])
def list_buildings(
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
) -> List[BuildingResponse]:
    rows = db.scalars(select(Building).where(Building.project_id == project.id)).all()
    return [
        BuildingResponse(
            id=b.id,
            project_id=b.project_id,
            name=b.name,
            building_type=b.building_type,
            total_floors=b.total_floors,
            building_height_m=b.building_height_m,
            total_built_up_area_sqm=b.total_built_up_area_sqm,
            ground_coverage_sqm=b.ground_coverage_sqm,
            front_setback_m=b.front_setback_m,
            rear_setback_m=b.rear_setback_m,
            side_setback_left_m=b.side_setback_left_m,
            side_setback_right_m=b.side_setback_right_m,
            parking_spaces=b.parking_spaces,
            staircase_width_m=b.staircase_width_m,
            corridor_width_m=b.corridor_width_m,
            created_at=b.created_at,
            updated_at=b.updated_at,
        )
        for b in rows
    ]


@buildings_router.post("/project/{project_id}", response_model=BuildingResponse, status_code=status.HTTP_201_CREATED)
def create_building(
    payload: BuildingCreateRequest,
    project: Project = Depends(get_owned_project),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BuildingResponse:
    building = Building(project_id=project.id, **payload.model_dump())
    db.add(building)
    log_activity(
        db,
        user_id=current_user.id,
        project_id=project.id,
        action_type="BUILDING_CREATED",
        description=f"Added building '{building.name}'",
        entity_type="building",
        entity_id=str(project.id),
    )
    db.commit()
    db.refresh(building)
    return BuildingResponse(
        id=building.id,
        project_id=building.project_id,
        name=building.name,
        building_type=building.building_type,
        total_floors=building.total_floors,
        building_height_m=building.building_height_m,
        total_built_up_area_sqm=building.total_built_up_area_sqm,
        ground_coverage_sqm=building.ground_coverage_sqm,
        front_setback_m=building.front_setback_m,
        rear_setback_m=building.rear_setback_m,
        side_setback_left_m=building.side_setback_left_m,
        side_setback_right_m=building.side_setback_right_m,
        parking_spaces=building.parking_spaces,
        staircase_width_m=building.staircase_width_m,
        corridor_width_m=building.corridor_width_m,
        created_at=building.created_at,
        updated_at=building.updated_at,
    )


@buildings_router.patch("/{building_id}", response_model=BuildingResponse)
def update_building(
    building_id: uuid.UUID,
    payload: BuildingCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BuildingResponse:
    building = db.get(Building, building_id)
    if building is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Building not found.")
    project = db.get(Project, building.project_id)
    if project is None or project.owner_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    for key, val in payload.model_dump(exclude_unset=True).items():
        setattr(building, key, val)

    log_activity(
        db,
        user_id=current_user.id,
        project_id=project.id,
        action_type="BUILDING_UPDATED",
        description=f"Updated building parameters for '{building.name}'",
        entity_type="building",
        entity_id=str(building.id),
    )
    db.commit()
    db.refresh(building)
    return BuildingResponse(
        id=building.id,
        project_id=building.project_id,
        name=building.name,
        building_type=building.building_type,
        total_floors=building.total_floors,
        building_height_m=building.building_height_m,
        total_built_up_area_sqm=building.total_built_up_area_sqm,
        ground_coverage_sqm=building.ground_coverage_sqm,
        front_setback_m=building.front_setback_m,
        rear_setback_m=building.rear_setback_m,
        side_setback_left_m=building.side_setback_left_m,
        side_setback_right_m=building.side_setback_right_m,
        parking_spaces=building.parking_spaces,
        staircase_width_m=building.staircase_width_m,
        corridor_width_m=building.corridor_width_m,
        created_at=building.created_at,
        updated_at=building.updated_at,
    )


@buildings_router.get("/{building_id}/floors", response_model=List[FloorResponse])
def list_floors(
    building_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[FloorResponse]:
    building = db.get(Building, building_id)
    if building is None:
        raise HTTPException(status_code=404, detail="Building not found.")
    project = db.get(Project, building.project_id)
    if project is None or project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied.")

    floors = db.scalars(
        select(Floor).where(Floor.building_id == building_id).order_by(Floor.floor_number)
    ).all()
    results = []
    for f in floors:
        rooms_count = db.scalar(select(func.count(Room.id)).where(Room.floor_id == f.id)) or 0
        results.append(
            FloorResponse(
                id=f.id,
                building_id=f.building_id,
                drawing_id=f.drawing_id,
                floor_number=f.floor_number,
                name=f.name,
                elevation_m=f.elevation_m,
                floor_to_floor_height_m=f.floor_to_floor_height_m,
                slab_thickness_m=f.slab_thickness_m,
                area_sqm=f.area_sqm,
                height_is_estimated=f.height_is_estimated,
                rooms_count=int(rooms_count),
            )
        )
    return results


@buildings_router.post("/{building_id}/floors", response_model=FloorResponse, status_code=201)
def upsert_floor(
    building_id: uuid.UUID,
    payload: FloorConfigRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FloorResponse:
    building = db.get(Building, building_id)
    if building is None:
        raise HTTPException(status_code=404, detail="Building not found.")
    project = db.get(Project, building.project_id)
    if project is None or project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied.")

    floor = db.scalar(
        select(Floor).where(Floor.building_id == building_id, Floor.floor_number == payload.floor_number)
    )
    if floor is None:
        floor = Floor(building_id=building_id, floor_number=payload.floor_number, name=payload.name)
        db.add(floor)
    else:
        floor.name = payload.name

    if payload.floor_to_floor_height_m is not None:
        floor.floor_to_floor_height_m = payload.floor_to_floor_height_m
        floor.height_is_estimated = False
    if payload.slab_thickness_m is not None:
        floor.slab_thickness_m = payload.slab_thickness_m
    if payload.drawing_id is not None:
        floor.drawing_id = payload.drawing_id
    if payload.area_sqm is not None:
        floor.area_sqm = payload.area_sqm

    height = floor.floor_to_floor_height_m or 3.0
    floor.elevation_m = round(payload.floor_number * height, 3)

    db.commit()
    db.refresh(floor)
    rooms_count = db.scalar(select(func.count(Room.id)).where(Room.floor_id == floor.id)) or 0
    return FloorResponse(
        id=floor.id,
        building_id=floor.building_id,
        drawing_id=floor.drawing_id,
        floor_number=floor.floor_number,
        name=floor.name,
        elevation_m=floor.elevation_m,
        floor_to_floor_height_m=floor.floor_to_floor_height_m,
        slab_thickness_m=floor.slab_thickness_m,
        area_sqm=floor.area_sqm,
        height_is_estimated=floor.height_is_estimated,
        rooms_count=int(rooms_count),
    )
