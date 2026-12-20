"""API routers for file uploads, CAD intelligence, Vision inspection, and 3D scene generation."""

from __future__ import annotations

import hashlib
import os
import re
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.cad.multi_format_parser import ALL_ALLOWED_EXTENSIONS, validate_uploaded_file
from app.cad.scene_3d import generate_3d_scene
from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import get_current_user, get_owned_project
from app.models.auth import User
from app.models.drawing import (
    DetectedObject,
    Drawing,
    DrawingLayer,
    ExtractedParameter,
    Geometry,
    UploadedFile,
)
from app.models.project import Building, Floor, Project, Room
from app.schemas.drawing import (
    DetectedObjectResponse,
    DrawingLayerResponse,
    DrawingResponse,
    LayerMappingUpdateRequest,
    ObjectCorrectionRequest,
    ParameterUpsertRequest,
    RasterCalibrationRequest,
    Scene3DConfigRequest,
    UploadedFileResponse,
)
from app.services.activity_service import log_activity
from app.services.drawing_service import process_uploaded_file_task, reparse_dxf_with_layer_overrides
from app.vision.cv_pipeline import analyze_raster_plan

uploads_router = APIRouter(prefix="/api/uploads", tags=["Uploads"])
drawings_router = APIRouter(prefix="/api/drawings", tags=["Drawings"])
cad_router = APIRouter(prefix="/api/cad", tags=["CAD Intelligence"])
extraction_router = APIRouter(prefix="/api/extraction", tags=["Extraction"])
objects_router = APIRouter(prefix="/api/objects", tags=["Objects"])


def _safe_filename(name: str) -> str:
    base = Path(name).name
    return re.sub(r"[^A-Za-z0-9._-]", "_", base) or "drawing"


def _serialize_upload(u: UploadedFile) -> UploadedFileResponse:
    return UploadedFileResponse(
        id=u.id,
        project_id=u.project_id,
        original_filename=u.original_filename,
        file_extension=u.file_extension,
        file_size_bytes=u.file_size_bytes,
        drawing_category=u.drawing_category,
        upload_status=u.upload_status,
        processing_status=u.processing_status,
        extraction_status=u.extraction_status,
        warnings=u.warnings or [],
        unsupported_features=u.unsupported_features or [],
        error_message=u.error_message,
        created_at=u.created_at,
    )


def _get_owned_drawing(db: Session, drawing_id: uuid.UUID, user: User) -> tuple[Drawing, Project]:
    drawing = db.get(Drawing, drawing_id)
    if drawing is None:
        raise HTTPException(status_code=404, detail="Drawing not found.")
    project = db.get(Project, drawing.project_id)
    if project is None or project.owner_id != user.id:
        raise HTTPException(status_code=403, detail="Access denied to this drawing.")
    return drawing, project


@uploads_router.post("/project/{project_id}", response_model=UploadedFileResponse, status_code=201)
async def upload_drawing(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    drawing_category: str = Form(default="floor_plan"),
    floor_label: Optional[str] = Form(default="Ground Floor"),
    process_sync: bool = Form(default=False),
    project: Project = Depends(get_owned_project),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UploadedFileResponse:
    """Upload an architectural drawing, validate it, preserve original file, and trigger parsing."""
    settings = get_settings()
    orig_name = _safe_filename(file.filename or "plan.dxf")
    ext = Path(orig_name).suffix.lower()

    if ext not in ALL_ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported format '{ext}'. Supported: {sorted(ALL_ALLOWED_EXTENSIONS)}",
        )

    raw_bytes = await file.read()
    if len(raw_bytes) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty (0 bytes).")
    if len(raw_bytes) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds {settings.max_upload_size_mb} MB limit.",
        )

    project_dir = Path(settings.upload_dir) / str(project.id)
    project_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}_{orig_name}"
    stored_path = project_dir / stored_name
    stored_path.write_bytes(raw_bytes)

    try:
        validate_uploaded_file(stored_path, settings.max_upload_bytes)
    except ValueError as exc:
        stored_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    sha256_hex = hashlib.sha256(raw_bytes).hexdigest()
    uploaded = UploadedFile(
        project_id=project.id,
        uploaded_by=current_user.id,
        original_filename=orig_name,
        stored_path=str(stored_path),
        file_extension=ext,
        mime_type=file.content_type,
        file_size_bytes=len(raw_bytes),
        sha256_hash=sha256_hex,
        drawing_category=drawing_category,
        upload_status="UPLOADED",
        processing_status="PENDING",
        extraction_status="PENDING",
    )
    db.add(uploaded)
    log_activity(
        db,
        user_id=current_user.id,
        project_id=project.id,
        action_type="FILE_UPLOADED",
        description=f"Uploaded {orig_name} ({len(raw_bytes)} bytes)",
        entity_type="uploaded_file",
        entity_id=str(uploaded.id),
    )
    db.commit()
    db.refresh(uploaded)

    if process_sync:
        process_uploaded_file_task(uploaded.id, current_user.id, floor_label)
        db.expire_all()
        uploaded = db.get(UploadedFile, uploaded.id) or uploaded
    else:
        background_tasks.add_task(process_uploaded_file_task, uploaded.id, current_user.id, floor_label)

    return _serialize_upload(uploaded)


@uploads_router.get("/project/{project_id}", response_model=List[UploadedFileResponse])
def list_project_uploads(
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
) -> List[UploadedFileResponse]:
    rows = db.scalars(
        select(UploadedFile)
        .where(UploadedFile.project_id == project.id)
        .order_by(desc(UploadedFile.created_at))
    ).all()
    return [_serialize_upload(r) for r in rows]


@uploads_router.get("/{file_id}", response_model=UploadedFileResponse)
def get_upload_status(
    file_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UploadedFileResponse:
    uploaded = db.get(UploadedFile, file_id)
    if uploaded is None:
        raise HTTPException(status_code=404, detail="Upload record not found.")
    project = db.get(Project, uploaded.project_id)
    if project is None or project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied.")
    return _serialize_upload(uploaded)


@drawings_router.get("/project/{project_id}", response_model=List[DrawingResponse])
def list_drawings(
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
) -> List[DrawingResponse]:
    drawings = db.scalars(
        select(Drawing).where(Drawing.project_id == project.id).order_by(desc(Drawing.created_at))
    ).all()
    results = []
    for d in drawings:
        layers = db.scalars(select(DrawingLayer).where(DrawingLayer.drawing_id == d.id)).all()
        obj_count = len(db.scalars(select(DetectedObject.id).where(DetectedObject.drawing_id == d.id)).all())
        results.append(
            DrawingResponse(
                id=d.id,
                project_id=d.project_id,
                uploaded_file_id=d.uploaded_file_id,
                title=d.title,
                sheet_type=d.sheet_type,
                floor_label=d.floor_label,
                source_format=d.source_format,
                units=d.units,
                scale_factor_to_meters=d.scale_factor_to_meters,
                is_calibrated=d.is_calibrated,
                bounds_json=d.bounds_json,
                summary_json=d.summary_json,
                warnings=d.warnings or [],
                parsed_at=d.parsed_at,
                layers=[
                    DrawingLayerResponse(
                        id=l.id,
                        layer_name=l.layer_name,
                        mapped_category=l.mapped_category,
                        entity_count=l.entity_count,
                        color=l.color,
                        is_visible=l.is_visible,
                        is_supported=l.is_supported,
                    )
                    for l in layers
                ],
                objects_count=obj_count,
            )
        )
    return results


@drawings_router.get("/{drawing_id}/details")
def get_drawing_details(
    drawing_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Return full extracted CAD geometries, CV objects, rooms, layers, and parameters."""
    drawing, project = _get_owned_drawing(db, drawing_id, current_user)
    layers = db.scalars(select(DrawingLayer).where(DrawingLayer.drawing_id == drawing.id)).all()
    geoms = db.scalars(select(Geometry).where(Geometry.drawing_id == drawing.id).limit(2500)).all()
    objs = db.scalars(select(DetectedObject).where(DetectedObject.drawing_id == drawing.id)).all()
    rooms = db.scalars(select(Room).where(Room.drawing_id == drawing.id)).all()
    params = db.scalars(
        select(ExtractedParameter).where(ExtractedParameter.drawing_id == drawing.id)
    ).all()

    return {
        "drawing": {
            "id": str(drawing.id),
            "project_id": str(drawing.project_id),
            "title": drawing.title,
            "sheet_type": drawing.sheet_type,
            "floor_label": drawing.floor_label,
            "source_format": drawing.source_format,
            "units": drawing.units,
            "scale_factor_to_meters": drawing.scale_factor_to_meters,
            "is_calibrated": drawing.is_calibrated,
            "bounds_json": drawing.bounds_json,
            "summary_json": drawing.summary_json,
            "warnings": drawing.warnings or [],
            "has_original_image": bool(
                drawing.summary_json.get("original_image_path")
                or drawing.summary_json.get("rendered_image_path")
            ),
            "has_annotated_image": bool(drawing.summary_json.get("annotated_image_path")),
        },
        "layers": [
            {
                "id": str(l.id),
                "layer_name": l.layer_name,
                "mapped_category": l.mapped_category,
                "entity_count": l.entity_count,
                "color": l.color,
                "is_visible": l.is_visible,
                "is_supported": l.is_supported,
            }
            for l in layers
        ],
        "geometries": [
            {
                "id": str(g.id),
                "entity_type": g.entity_type,
                "layer_name": g.layer_name,
                "coordinates": g.coordinates_json,
                "length_m": g.length_m,
                "area_sqm": g.area_sqm,
                "is_closed": g.is_closed,
            }
            for g in geoms
        ],
        "detected_objects": [
            {
                "id": str(o.id),
                "pipeline_source": o.pipeline_source,
                "object_type": o.object_type,
                "label": o.label,
                "layer_name": o.layer_name,
                "confidence": o.confidence,
                "recognition_status": o.recognition_status,
                "bbox_json": o.bbox_json,
                "geometry_json": o.geometry_json,
                "measurements_json": o.measurements_json,
                "manually_verified": o.manually_verified,
            }
            for o in objs
        ],
        "rooms": [
            {
                "id": str(r.id),
                "name": r.name,
                "room_type": r.room_type,
                "area_sqm": r.area_sqm,
                "width_m": r.width_m,
                "length_m": r.length_m,
                "centroid_x": r.centroid_x,
                "centroid_y": r.centroid_y,
                "polygon_points": r.polygon_points,
                "confidence": r.confidence,
                "is_inferred": r.is_inferred,
                "is_verified": r.is_verified,
            }
            for r in rooms
        ],
        "extracted_parameters": [
            {
                "id": str(p.id),
                "parameter_key": p.parameter_key,
                "value_numeric": p.value_numeric,
                "value_text": p.value_text,
                "unit": p.unit,
                "source": p.source,
                "confidence": p.confidence,
                "is_verified": p.is_verified,
                "provenance": (p.metadata_json or {}).get("provenance") or (
                    {"basis": "measured" if p.is_verified else "inferred", "method": "entered by an engineer", "needs_verification": not p.is_verified}
                    if p.source == "manual_engineer_input" else {}),
            }
            for p in params
        ],
    }


@drawings_router.get("/{drawing_id}/image/{kind}")
def get_drawing_image(
    drawing_id: uuid.UUID,
    kind: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Serve original or CV-annotated drawing image for raster/PDF inspection."""
    drawing, _ = _get_owned_drawing(db, drawing_id, current_user)
    if kind == "original":
        path_str = drawing.summary_json.get("original_image_path") or drawing.summary_json.get("rendered_image_path")
    elif kind == "annotated":
        path_str = drawing.summary_json.get("annotated_image_path")
    else:
        raise HTTPException(status_code=400, detail="Invalid image kind; use 'original' or 'annotated'.")

    if not path_str or not Path(path_str).exists():
        raise HTTPException(status_code=404, detail="Image not available for this drawing format.")
    return FileResponse(path_str)


@drawings_router.post("/{drawing_id}/calibrate")
def calibrate_raster_drawing(
    drawing_id: uuid.UUID,
    payload: RasterCalibrationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Calibrate pixel-to-meter scale on raster/PDF drawings and re-run CV measurement extraction."""
    drawing, project = _get_owned_drawing(db, drawing_id, current_user)
    ppm = payload.pixel_distance / payload.known_meters
    drawing.scale_factor_to_meters = round(1.0 / ppm, 6)
    drawing.units = "meters"
    drawing.is_calibrated = True

    img_path = drawing.summary_json.get("original_image_path") or drawing.summary_json.get("rendered_image_path")
    calibrated_areas: List[float] = []
    if img_path and Path(img_path).exists():
        annotated_path = drawing.summary_json.get("annotated_image_path")
        cv_res = analyze_raster_plan(img_path, annotated_output_path=annotated_path, pixels_per_meter=ppm)
        rooms = db.scalars(select(Room).where(Room.drawing_id == drawing.id)).all()
        for r, cv_r in zip(rooms, cv_res["rooms"]):
            r.area_sqm = cv_r["area_sqm"]
            r.width_m = cv_r["width_m"]
            r.length_m = cv_r["length_m"]
            r.polygon_points = cv_r["polygon_points"]
            if cv_r["area_sqm"]:
                calibrated_areas.append(float(cv_r["area_sqm"]))
        drawing.warnings = []

        if calibrated_areas:
            existing_bua = db.scalar(
                select(ExtractedParameter).where(
                    ExtractedParameter.drawing_id == drawing.id,
                    ExtractedParameter.parameter_key == "floor_built_up_area_sqm",
                )
            )
            if existing_bua is None:
                existing_bua = ExtractedParameter(
                    project_id=project.id,
                    drawing_id=drawing.id,
                    parameter_key="floor_built_up_area_sqm",
                    unit="sqm",
                    source="calibrated_cv_rooms",
                    confidence=0.65,
                    is_verified=False,
                )
                db.add(existing_bua)
            existing_bua.value_numeric = round(sum(calibrated_areas), 2)

    log_activity(
        db,
        user_id=current_user.id,
        project_id=project.id,
        action_type="DRAWING_CALIBRATED",
        description=f"Calibrated {drawing.title} scale ({ppm:.2f} px/m)",
        entity_type="drawing",
        entity_id=str(drawing.id),
    )
    db.commit()
    return {"is_calibrated": True, "pixels_per_meter": round(ppm, 4), "scale_factor_to_meters": drawing.scale_factor_to_meters}


@drawings_router.post("/{drawing_id}/3d-scene")
def build_3d_scene(
    drawing_id: uuid.UUID,
    payload: Scene3DConfigRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Generate parametric 3D building scene from 2D drawing geometry."""
    drawing, project = _get_owned_drawing(db, drawing_id, current_user)
    geoms = db.scalars(select(Geometry).where(Geometry.drawing_id == drawing.id).limit(2500)).all()
    objs = db.scalars(select(DetectedObject).where(DetectedObject.drawing_id == drawing.id)).all()
    rooms = db.scalars(select(Room).where(Room.drawing_id == drawing.id)).all()

    building = db.scalar(select(Building).where(Building.project_id == project.id))
    floors_data = []
    if building:
        floors = db.scalars(
            select(Floor).where(Floor.building_id == building.id).order_by(Floor.floor_number)
        ).all()
        floors_data = [
            {
                "id": str(f.id),
                "floor_number": f.floor_number,
                "name": f.name,
                "elevation_m": f.elevation_m,
                "floor_to_floor_height_m": f.floor_to_floor_height_m or payload.wall_height_m or 3.0,
                "slab_thickness_m": f.slab_thickness_m or payload.slab_thickness_m or 0.15,
                "height_is_estimated": f.floor_to_floor_height_m is None and payload.wall_height_m is None,
            }
            for f in floors
        ]

    scene = generate_3d_scene(
        drawing_bounds=drawing.bounds_json,
        geometries=[
            {"entity_type": g.entity_type, "layer_name": g.layer_name, "coordinates": g.coordinates_json}
            for g in geoms
        ],
        detected_objects=[
            {
                "id": str(o.id),
                "object_type": o.object_type,
                "label": o.label,
                "layer_name": o.layer_name,
                "geometry": o.geometry_json,
                "measurements": o.measurements_json,
            }
            for o in objs
        ],
        rooms=[
            {
                "id": str(r.id),
                "name": r.name,
                "room_type": r.room_type,
                "area_sqm": r.area_sqm,
                "centroid_x": r.centroid_x,
                "centroid_y": r.centroid_y,
                "polygon_points": r.polygon_points,
            }
            for r in rooms
        ],
        floors=floors_data,
        ifc_meshes=drawing.summary_json.get("ifc_meshes", []),
        wall_height_m=payload.wall_height_m,
        slab_thickness_m=payload.slab_thickness_m,
        door_height_m=payload.door_height_m or 2.1,
        window_sill_m=payload.window_sill_m or 0.9,
        window_height_m=payload.window_height_m or 1.2,
        is_calibrated=drawing.is_calibrated,
    )
    return scene


@cad_router.put("/{drawing_id}/layers")
def update_layer_mapping(
    drawing_id: uuid.UUID,
    payload: LayerMappingUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Update CAD layer visibility and semantic category mapping, then re-extract DXF."""
    drawing, project = _get_owned_drawing(db, drawing_id, current_user)
    layers = db.scalars(select(DrawingLayer).where(DrawingLayer.drawing_id == drawing.id)).all()
    layer_by_id = {l.id: l for l in layers}

    overrides: Dict[str, str] = {}
    for l in layers:
        if l.mapped_category:
            overrides[l.layer_name] = l.mapped_category

    for item in payload.mappings:
        layer_row = layer_by_id.get(item.layer_id)
        if layer_row is None:
            continue
        if item.mapped_category is not None:
            layer_row.mapped_category = item.mapped_category or None
            if item.mapped_category:
                overrides[layer_row.layer_name] = item.mapped_category
            else:
                overrides.pop(layer_row.layer_name, None)
        if item.is_visible is not None:
            layer_row.is_visible = item.is_visible

    db.flush()
    if drawing.source_format == "dxf":
        reparse_dxf_with_layer_overrides(
            db,
            drawing=drawing,
            project=project,
            user_id=current_user.id,
            layer_overrides=overrides,
        )
    else:
        db.commit()

    return {"message": "Layer mapping updated.", "drawing_id": str(drawing.id)}


@objects_router.patch("/{object_id}", response_model=DetectedObjectResponse)
def correct_detected_object(
    object_id: uuid.UUID,
    payload: ObjectCorrectionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DetectedObjectResponse:
    """Allow manual verification or correction of a CAD/CV detected object."""
    obj = db.get(DetectedObject, object_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="Detected object not found.")
    drawing, project = _get_owned_drawing(db, obj.drawing_id, current_user)

    from app.models.review import ExpertReview
    from app.services.review_service import reviewer_name, snapshot_object

    before = snapshot_object(obj)
    if obj.original_prediction is None:
        obj.original_prediction = before
    if payload.object_type is not None:
        obj.object_type = payload.object_type
    if payload.label is not None:
        obj.label = payload.label
    if payload.measurements_json is not None:
        obj.measurements_json = {**obj.measurements_json, **payload.measurements_json}
    if payload.manually_verified is not None:
        obj.manually_verified = payload.manually_verified
        if payload.manually_verified:
            obj.recognition_status = "VERIFIED"
            obj.confidence = 1.0

    after = snapshot_object(obj)
    db.add(ExpertReview(
        project_id=project.id, drawing_id=obj.drawing_id, target_type="object", target_id=str(obj.id), field="object",
        element_type=obj.object_type, predicted_value=obj.original_prediction, expert_value=after,
        action="CONFIRMED" if after == before else "CORRECTED", reviewer_id=current_user.id,
        reviewer_name=reviewer_name(current_user),
    ))
    log_activity(
        db,
        user_id=current_user.id,
        project_id=project.id,
        action_type="OBJECT_MANUALLY_CORRECTED",
        description=f"Verified/updated {obj.object_type} '{obj.label}' in {drawing.title}",
        entity_type="detected_object",
        entity_id=str(obj.id),
    )
    db.commit()
    db.refresh(obj)
    return DetectedObjectResponse(
        id=obj.id,
        drawing_id=obj.drawing_id,
        pipeline_source=obj.pipeline_source,
        object_type=obj.object_type,
        label=obj.label,
        layer_name=obj.layer_name,
        confidence=obj.confidence,
        recognition_status=obj.recognition_status,
        bbox_json=obj.bbox_json,
        geometry_json=obj.geometry_json,
        measurements_json=obj.measurements_json,
        manually_verified=obj.manually_verified,
    )


@extraction_router.get("/project/{project_id}/parameters")
def list_project_parameters(
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    rows = db.scalars(
        select(ExtractedParameter).where(ExtractedParameter.project_id == project.id)
    ).all()
    return [
        {
            "id": str(r.id),
            "parameter_key": r.parameter_key,
            "value_numeric": r.value_numeric,
            "value_text": r.value_text,
            "unit": r.unit,
            "source": r.source,
            "confidence": r.confidence,
            "is_verified": r.is_verified,
        }
        for r in rows
    ]


@extraction_router.post("/project/{project_id}/parameters")
def upsert_manual_parameter(
    payload: ParameterUpsertRequest,
    project: Project = Depends(get_owned_project),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Allow engineers to supply or verify missing architectural parameters."""
    row = db.scalar(
        select(ExtractedParameter).where(
            ExtractedParameter.project_id == project.id,
            ExtractedParameter.parameter_key == payload.parameter_key,
            ExtractedParameter.source == "manual_engineer_input",
        )
    )
    if row is None:
        row = ExtractedParameter(
            project_id=project.id,
            parameter_key=payload.parameter_key,
            source="manual_engineer_input",
            confidence=1.0,
        )
        db.add(row)

    from app.models.review import ExpertReview
    from app.services.review_service import reviewer_name

    auto = db.scalars(select(ExtractedParameter).where(
        ExtractedParameter.project_id == project.id, ExtractedParameter.parameter_key == payload.parameter_key,
        ExtractedParameter.source != "manual_engineer_input").order_by(ExtractedParameter.confidence.desc())).first()
    previous_manual = None if row.value_numeric is None and row.value_text is None else {
        "value": row.value_numeric if row.value_numeric is not None else row.value_text, "unit": row.unit, "is_verified": row.is_verified}
    row.value_numeric = payload.value_numeric
    row.value_text = payload.value_text
    row.unit = payload.unit
    row.is_verified = payload.is_verified
    row.confidence = 1.0 if payload.is_verified else 0.7
    db.add(ExpertReview(
        project_id=project.id, drawing_id=auto.drawing_id if auto else None, target_type="parameter",
        target_id=str(auto.id) if auto else None, field=payload.parameter_key, element_type="measurement",
        predicted_value={"value": auto.value_numeric, "unit": auto.unit, "confidence": auto.confidence, "source": auto.source} if auto else None,
        expert_value={"value": payload.value_numeric if payload.value_numeric is not None else payload.value_text,
                      "unit": payload.unit, "is_verified": payload.is_verified, "previous_manual": previous_manual},
        action=("CORRECTED" if auto else "SUPPLIED") if payload.is_verified else "SUPPLIED_UNVERIFIED",
        reviewer_id=current_user.id, reviewer_name=reviewer_name(current_user),
    ))

    log_activity(
        db,
        user_id=current_user.id,
        project_id=project.id,
        action_type="PARAMETER_UPDATED",
        description=f"Set parameter {payload.parameter_key} = {payload.value_numeric or payload.value_text} {payload.unit or ''}".strip(),
        entity_type="extracted_parameter",
        entity_id=str(project.id),
    )
    db.commit()
    db.refresh(row)
    return {
        "id": str(row.id),
        "parameter_key": row.parameter_key,
        "value_numeric": row.value_numeric,
        "value_text": row.value_text,
        "unit": row.unit,
        "source": row.source,
        "confidence": row.confidence,
        "is_verified": row.is_verified,
    }
