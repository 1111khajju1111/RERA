"""GIS Maps, Historical Disasters, Vastu Advisory, Reports, and Guided Sample Demo endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import get_current_user, get_owned_project
from app.gis.disaster_service import fetch_historical_disasters
from app.gis.gis_service import (
    GIS_DATA_SOURCES,
    NO_OFFICIAL_GIS_WARNING,
    build_preliminary_eligibility,
    fetch_nearby_osm_features,
    geocode_address,
    reverse_geocode,
    transform_local_footprint_to_geojson,
)
from app.models.analysis import (
    ReviewAction,
    CorrectionProposal,
    DisasterEvent,
    GeneratedReport,
    MapAnalysis,
    VastuAnalysis,
)
from app.jurisdictions.coverage import coverage_for_state
from app.jurisdictions.india import get_jurisdiction
from app.models.auth import User
from app.models.compliance import ComplianceFinding, ComplianceRun, FindingEvidence
from app.models.drawing import Drawing, ExtractedParameter, UploadedFile
from app.models.project import Building, Floor, Project, Room, Site
from app.reports.report_generator import generate_docx_report, generate_pdf_report, generate_xlsx_report
from app.schemas.analysis import MapAnalysisRequest, ReportGenerateRequest, VastuRequest
from app.services.activity_service import log_activity
from app.services.vastu_service import analyze_vastu_advisory

maps_router = APIRouter(prefix="/api/maps", tags=["GIS & Site Eligibility"])
disasters_router = APIRouter(prefix="/api/disasters", tags=["Historical Disasters"])
vastu_router = APIRouter(prefix="/api/vastu", tags=["Vastu Advisory"])
REPORT_FORMAT_VERSION = "3.0"

reports_router = APIRouter(prefix="/api/reports", tags=["Audit Reports"])


@maps_router.get("/project/{project_id}")
def get_project_map_analyses(
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    rows = db.scalars(
        select(MapAnalysis).where(MapAnalysis.project_id == project.id).order_by(desc(MapAnalysis.created_at))
    ).all()
    return [
        {
            "id": str(r.id),
            "latitude": r.latitude,
            "longitude": r.longitude,
            "address": r.address,
            "site_boundary_geojson": r.site_boundary_geojson,
            "footprint_geojson": r.footprint_geojson,
            "georeference_transform": r.georeference_transform,
            "eligibility_result": r.eligibility_result,
            "nearby_features": r.nearby_features,
            "verification_status": r.verification_status,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@maps_router.post("/project/{project_id}/analyze")
def analyze_site_and_georeference(
    payload: MapAnalysisRequest,
    project: Project = Depends(get_owned_project),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Geocode site, transform calibrated building footprint to WGS84, and assess preliminary eligibility."""
    lat, lon, resolved_addr = payload.latitude, payload.longitude, payload.address
    rev_info = None

    if ((lat is None or lon is None) or payload.search_by_address) and payload.address:
        geo = geocode_address(payload.address)
        if geo is None:
            raise HTTPException(
                status_code=503,
                detail="Geocoding provider could not resolve address or is unavailable. Check address spelling or enter latitude and longitude directly.",
            )
        lat, lon = geo["latitude"], geo["longitude"]
        resolved_addr = geo.get("display_name") or payload.address
        rev_info = geo
    elif lat is not None and lon is not None:
        rev_info = reverse_geocode(lat, lon)
        if not resolved_addr and rev_info:
            resolved_addr = rev_info.get("display_name")
    else:
        raise HTTPException(status_code=400, detail="Provide either an address or latitude/longitude coordinates.")

    nearby_osm = fetch_nearby_osm_features(lat, lon)
    eligibility = build_preliminary_eligibility(
        lat=lat,
        lon=lon,
        reverse_info=rev_info,
        nearby_osm=nearby_osm,
        jurisdiction=project.jurisdiction,
        state_code=project.state_code,
    )

    footprint_geojson = None
    if payload.drawing_id:
        drawing = db.get(Drawing, payload.drawing_id)
        if drawing and drawing.project_id == project.id:
            if not drawing.is_calibrated and not payload.is_georeferenced:
                eligibility["potential_constraints"].insert(
                    0,
                    "Selected drawing is uncalibrated; footprint overlay is a scaled preview, not survey-accurate georeferencing.",
                )
            b = drawing.bounds_json or {}
            minx, miny = float(b.get("min_x", 0.0)), float(b.get("min_y", 0.0))
            maxx, maxy = float(b.get("max_x", 12.0)), float(b.get("max_y", 10.0))
            if maxx > minx and maxy > miny:
                pts = [[minx, miny], [maxx, miny], [maxx, maxy], [minx, maxy]]
                footprint_geojson = transform_local_footprint_to_geojson(
                    points_local_m=pts,
                    anchor_lat=lat,
                    anchor_lon=lon,
                    rotation_deg=payload.rotation_deg,
                    scale_factor=payload.scale_factor,
                    offset_x_m=payload.offset_x_m,
                    offset_y_m=payload.offset_y_m,
                )

    site = db.scalar(select(Site).where(Site.project_id == project.id))
    if site is None:
        site = Site(project_id=project.id)
        db.add(site)
    site.latitude = lat
    site.longitude = lon
    site.address = resolved_addr
    if payload.site_boundary_geojson:
        site.boundary_geojson = payload.site_boundary_geojson
    site.planning_authority = eligibility["identified_authority"]

    analysis = MapAnalysis(
        project_id=project.id,
        latitude=lat,
        longitude=lon,
        address=resolved_addr,
        site_boundary_geojson=payload.site_boundary_geojson,
        footprint_geojson=footprint_geojson,
        georeference_transform={
            "rotation_deg": payload.rotation_deg,
            "scale_factor": payload.scale_factor,
            "offset_x_m": payload.offset_x_m,
            "offset_y_m": payload.offset_y_m,
            "opacity": payload.opacity,
            "is_georeferenced": payload.is_georeferenced,
        },
        eligibility_result=eligibility,
        nearby_features=nearby_osm,
        verification_status="GEOREFERENCED_PRELIMINARY" if payload.is_georeferenced else "UNVERIFIED_PRELIMINARY",
    )
    db.add(analysis)
    log_activity(
        db,
        user_id=current_user.id,
        project_id=project.id,
        action_type="GIS_SITE_ANALYZED",
        description=f"Analyzed GIS site context at ({lat:.5f}, {lon:.5f})",
        entity_type="map_analysis",
        entity_id=str(project.id),
    )
    db.commit()
    db.refresh(analysis)

    return {
        "id": str(analysis.id),
        "latitude": analysis.latitude,
        "longitude": analysis.longitude,
        "address": analysis.address,
        "site_boundary_geojson": analysis.site_boundary_geojson,
        "footprint_geojson": analysis.footprint_geojson,
        "georeference_transform": analysis.georeference_transform,
        "eligibility_result": analysis.eligibility_result,
        "nearby_features": analysis.nearby_features,
        "verification_status": analysis.verification_status,
        "data_sources": GIS_DATA_SOURCES,
        "official_gis_available": False,
        "warning": NO_OFFICIAL_GIS_WARNING,
        "created_at": analysis.created_at.isoformat(),
    }


@disasters_router.post("/project/{project_id}/analyze")
def analyze_historical_disasters(
    latitude: float,
    longitude: float,
    radius_km: int = 250,
    project: Project = Depends(get_owned_project),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Retrieve historical disaster exposure indicators near site coordinates."""
    res = fetch_historical_disasters(latitude, longitude, radius_km=radius_km)

    # Replace previous cached events for project
    prev = db.scalars(select(DisasterEvent).where(DisasterEvent.project_id == project.id)).all()
    for p in prev:
        db.delete(p)
    db.flush()

    for ev in res["events"]:
        db.add(
            DisasterEvent(
                project_id=project.id,
                category=ev["category"],
                title=ev["title"],
                event_date=ev.get("event_date"),
                area_description=ev.get("area_description"),
                latitude=ev.get("latitude"),
                longitude=ev.get("longitude"),
                distance_km=ev.get("distance_km"),
                magnitude_or_severity=ev.get("magnitude_or_severity"),
                data_source=ev["data_source"],
                data_coverage=ev["data_coverage"],
                uncertainty_note=ev["uncertainty_note"],
            )
        )

    log_activity(
        db,
        user_id=current_user.id,
        project_id=project.id,
        action_type="DISASTER_EXPOSURE_CHECKED",
        description=f"Retrieved {len(res['events'])} historical hazard record(s) near ({latitude:.4f}, {longitude:.4f})",
        entity_type="disaster_event",
        entity_id=str(project.id),
    )
    db.commit()
    return res


@disasters_router.get("/project/{project_id}")
def list_historical_disasters(
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    rows = db.scalars(select(DisasterEvent).where(DisasterEvent.project_id == project.id)).all()
    return [
        {
            "id": str(r.id),
            "category": r.category,
            "title": r.title,
            "event_date": r.event_date,
            "area_description": r.area_description,
            "latitude": r.latitude,
            "longitude": r.longitude,
            "distance_km": r.distance_km,
            "magnitude_or_severity": r.magnitude_or_severity,
            "data_source": r.data_source,
            "data_coverage": r.data_coverage,
            "uncertainty_note": r.uncertainty_note,
        }
        for r in rows
    ]


@vastu_router.post("/project/{project_id}/analyze")
def run_vastu_analysis(
    payload: VastuRequest,
    project: Project = Depends(get_owned_project),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Run optional traditional Vastu advisory (strictly excluded from statutory compliance)."""
    if not project.vastu_enabled:
        return {
            "enabled": False,
            "message": "Vastu advisory module is disabled for this project.",
            "observations": [],
        }

    if payload.drawing_id:
        rooms = db.scalars(select(Room).where(Room.drawing_id == payload.drawing_id)).all()
    else:
        building = db.scalar(select(Building).where(Building.project_id == project.id))
        rooms = []
        if building:
            floors = db.scalars(select(Floor).where(Floor.building_id == building.id)).all()
            for fl in floors:
                rooms.extend(db.scalars(select(Room).where(Room.floor_id == fl.id)).all())

    room_dicts = [
        {
            "name": r.name,
            "room_type": r.room_type,
            "centroid_x": r.centroid_x,
            "centroid_y": r.centroid_y,
            "confidence": r.confidence,
        }
        for r in rooms
    ]
    res = analyze_vastu_advisory(rooms=room_dicts, north_angle_deg=payload.north_angle_deg)

    record = VastuAnalysis(
        project_id=project.id,
        drawing_id=payload.drawing_id,
        north_angle_deg=payload.north_angle_deg,
        is_enabled=True,
        observations_json=res["observations"],
    )
    db.add(record)
    log_activity(
        db,
        user_id=current_user.id,
        project_id=project.id,
        action_type="VASTU_ADVISORY_RUN",
        description=f"Generated traditional Vastu advisory ({len(res['observations'])} room observations)",
        entity_type="vastu_analysis",
        entity_id=str(project.id),
    )
    db.commit()
    return {"enabled": True, **res}


@reports_router.post("/project/{project_id}/generate")
def generate_audit_report(
    payload: ReportGenerateRequest,
    project: Project = Depends(get_owned_project),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Generate downloadable PDF, DOCX, or XLSX report matching stored database records."""
    settings = get_settings()
    report_dir = Path(settings.report_dir) / str(project.id)
    report_dir.mkdir(parents=True, exist_ok=True)

    run = (
        db.get(ComplianceRun, payload.run_id)
        if payload.run_id
        else db.scalar(
            select(ComplianceRun)
            .where(ComplianceRun.project_id == project.id)
            .order_by(desc(ComplianceRun.executed_at))
        )
    )

    if run is not None and run.project_id != project.id:
        raise HTTPException(status_code=404, detail="Compliance run not found for this project.")

    findings = []
    if run:
        f_rows = db.scalars(select(ComplianceFinding).where(ComplianceFinding.run_id == run.id)).all()
        for f in f_rows:
            evs = db.scalars(select(FindingEvidence).where(FindingEvidence.finding_id == f.id)).all()
            findings.append({
                "rule_code": f.rule_code,
                "rule_name": f.rule_name,
                "category": f.category,
                "status": f.status,
                "severity": f.severity,
                "description": f.description,
                "measured_value": f.measured_value,
                "required_value": f.required_value,
                "unit": f.unit,
                "review_status": f.review_status,
                "rule_verification_status": f.rule_verification_status,
                "rule_version": f.rule_version,
                "source_document": f.source_document,
                "clause_ref": f.clause_ref,
                "plain_explanation": f.plain_explanation,
                "human_reviewed": (f.review_status or "PENDING_REVIEW") != "PENDING_REVIEW",
                "decision_trace": f.decision_trace or [],
                "location": f.location_in_drawing or f.floor_label,
                "evidence": [
                    {"source_document": e.source_document, "clause_ref": e.clause_ref, "page_number": e.page_number}
                    for e in evs
                ],
            })

    drawings = db.scalars(select(Drawing).where(Drawing.project_id == project.id)).all()
    corrections = db.scalars(select(CorrectionProposal).where(CorrectionProposal.project_id == project.id)).all()
    map_row = db.scalar(
        select(MapAnalysis).where(MapAnalysis.project_id == project.id).order_by(desc(MapAnalysis.created_at))
    )

    state = get_jurisdiction(project.state_code)
    coverage = coverage_for_state(db, project.state_code)
    reviews = db.scalars(
        select(ReviewAction).where(ReviewAction.project_id == project.id).order_by(desc(ReviewAction.created_at))
    ).all()
    snapshot_rules = (run.input_snapshot or {}).get("rules", []) if run else []

    from app.api.evaluation import _run_dict
    from app.models.drawing import ExtractedParameter
    from app.models.evaluation import EvaluationRun
    from app.models.review import ExpertReview

    chosen: Dict[str, Any] = {}
    for prow in db.scalars(select(ExtractedParameter).where(ExtractedParameter.project_id == project.id)).all():
        cur = chosen.get(prow.parameter_key)
        rank = (prow.is_verified, prow.confidence)
        if cur is None or rank > (cur.is_verified, cur.confidence):
            chosen[prow.parameter_key] = prow
    measurements = []
    for key, prow in sorted(chosen.items()):
        prov = (prow.metadata_json or {}).get("provenance") or {}
        basis = "verified by reviewer" if prow.is_verified else (prov.get("basis") or "inferred")
        measurements.append({"parameter": key, "value": prow.value_numeric if prow.value_numeric is not None else prow.value_text,
                             "unit": prow.unit, "source": prow.source, "basis": basis, "confidence": round(prow.confidence, 2),
                             "method": prov.get("method") or prow.source,
                             "needs_verification": (not prow.is_verified) and bool(prov.get("needs_verification", True))})
    expert = db.scalars(select(ExpertReview).where(ExpertReview.project_id == project.id).order_by(desc(ExpertReview.created_at))).all()
    eval_runs = db.scalars(select(EvaluationRun).where(EvaluationRun.owner_id == current_user.id)
                           .order_by(desc(EvaluationRun.created_at)).limit(5)).all()
    report_data = {
        "report_version": REPORT_FORMAT_VERSION,
        "report_id": uuid.uuid4().hex[:12],
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "measurements": measurements,
        "expert_reviews": [
            {"date": e.created_at.strftime("%Y-%m-%d %H:%M UTC"), "reviewer": e.reviewer_name, "target": e.target_type,
             "field": e.field, "action": e.action, "predicted": e.predicted_value, "expert": e.expert_value, "note": e.note}
            for e in expert[:100]
        ],
        "unverified_rules": [r.get("rule_code") for r in snapshot_rules if r.get("verification_status") != "VERIFIED"],
        "evaluation_runs": [
            {k: d.get(k) for k in ("system_name", "task_type", "is_held_out_test", "headline", "created_at")}
            | {"dataset": (d.get("dataset") or {}).get("name"), "synthetic": (d.get("dataset") or {}).get("is_synthetic")}
            for d in (_run_dict(db, r, full=False) for r in eval_runs)
        ],
        "project": {
            "id": str(project.id),
            "name": project.name,
            "jurisdiction": project.jurisdiction,
            "building_category": project.building_category,
            "status": project.status,
            "state": state.name if state else None,
            "state_code": project.state_code,
            "city": project.city,
            "local_authority": project.local_authority,
            "occupancy_type": project.occupancy_type,
        },
        "coverage": {"status": coverage["status"], "message": coverage["plain_message"]},
        "engine_version": run.engine_version if run else None,
        "rule_set_keys": (run.input_snapshot or {}).get("rule_set_keys", []) if run else [],
        "applied_rules": [
            {"rule_code": r.get("rule_code"), "source_document": r.get("source_document"), "clause_ref": r.get("clause_ref"),
             "version": r.get("version"), "verification_status": r.get("verification_status"),
             "regulation_level": r.get("regulation_level")}
            for r in snapshot_rules
        ],
        "reviews": [
            {"decision": rv.decision, "notes": rv.notes, "finding_id": str(rv.finding_id) if rv.finding_id else None,
             "date": rv.created_at.strftime("%Y-%m-%d %H:%M UTC")}
            for rv in reviews[:50]
        ],
        "analysis_date": run.executed_at.strftime("%Y-%m-%d %H:%M UTC") if run else "No run executed",
        "drawings": [{"title": d.title, "format": d.source_format, "units": d.units} for d in drawings],
        "compliance_summary": {
            "total_rules": run.total_rules if run else 0,
            "passed": run.passed_count if run else 0,
            "failed": run.failed_count if run else 0,
            "not_detected": run.not_detected_count if run else 0,
            "needs_review": run.needs_review_count if run else 0,
            "not_applicable": run.not_applicable_count if run else 0,
        },
        "findings": findings,
        "corrections": [
            {"title": c.title, "status": c.status, "rationale": c.rationale,
             "original": c.original_parameters, "proposed": c.proposed_parameters}
            for c in corrections
        ],
        "map_context": (
            {
                "latitude": map_row.latitude,
                "longitude": map_row.longitude,
                "verification_status": map_row.verification_status,
            }
            if map_row
            else None
        ),
    }

    ext = payload.report_format.lower()
    fname = f"rera_audit_{project.id.hex[:8]}_{uuid.uuid4().hex[:6]}.{ext}"
    out_path = report_dir / fname

    if ext == "pdf":
        generate_pdf_report(out_path, report_data)
    elif ext == "docx":
        generate_docx_report(out_path, report_data)
    elif ext == "xlsx":
        generate_xlsx_report(out_path, report_data)

    rec = GeneratedReport(
        project_id=project.id,
        run_id=run.id if run else None,
        generated_by=current_user.id,
        report_format=ext,
        file_name=fname,
        stored_path=str(out_path),
        summary_snapshot=report_data["compliance_summary"],
    )
    db.add(rec)
    log_activity(
        db,
        user_id=current_user.id,
        project_id=project.id,
        action_type="REPORT_GENERATED",
        description=f"Generated {ext.upper()} compliance audit report ({fname})",
        entity_type="generated_report",
        entity_id=str(rec.id),
    )
    db.commit()
    db.refresh(rec)

    return {
        "id": str(rec.id),
        "report_format": rec.report_format,
        "file_name": rec.file_name,
        "download_url": f"/api/reports/{rec.id}/download",
        "created_at": rec.created_at.isoformat(),
    }


@reports_router.get("/project/{project_id}")
def list_project_reports(
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    rows = db.scalars(
        select(GeneratedReport)
        .where(GeneratedReport.project_id == project.id)
        .order_by(desc(GeneratedReport.created_at))
    ).all()
    return [
        {
            "id": str(r.id),
            "report_format": r.report_format,
            "file_name": r.file_name,
            "download_url": f"/api/reports/{r.id}/download",
            "summary_snapshot": r.summary_snapshot,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@reports_router.get("/{report_id}/download")
def download_report(
    report_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = db.get(GeneratedReport, report_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="Report not found.")
    project = db.get(Project, rec.project_id)
    if project is None or project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied.")
    if not Path(rec.stored_path).exists():
        raise HTTPException(status_code=404, detail="Report file missing on server.")
    return FileResponse(rec.stored_path, filename=rec.file_name)
