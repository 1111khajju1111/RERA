"""Service layer for persisting parsed CAD/BIM/CV drawings and re-evaluating layers."""

from __future__ import annotations

import logging
import uuid
from pathlib import Path
from typing import Any, Dict, Optional

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.cad.dxf_parser import parse_dxf_file
from app.cad.multi_format_parser import parse_drawing_file
from app.core.database import SessionLocal
from app.models.drawing import (
    DetectedObject,
    Drawing,
    DrawingLayer,
    ExtractedParameter,
    Geometry,
    UploadedFile,
)
from app.models.mixins import utcnow
from app.models.project import Building, Floor, Project, Room
from app.services.activity_service import log_activity

logger = logging.getLogger(__name__)


def _persist_parsed_drawing(
    db: Session,
    *,
    uploaded: UploadedFile,
    project: Project,
    parsed: Dict[str, Any],
    floor_label: Optional[str] = None,
    existing_drawing: Optional[Drawing] = None,
) -> Drawing:
    if existing_drawing is None:
        drawing = Drawing(
            project_id=project.id,
            uploaded_file_id=uploaded.id,
            title=Path(uploaded.original_filename).stem,
            sheet_type=uploaded.drawing_category,
            floor_label=floor_label or "Ground Floor",
            source_format=parsed["source_format"],
            units=parsed["units"],
            scale_factor_to_meters=parsed.get("scale_to_meters"),
            is_calibrated=bool(parsed.get("is_calibrated", False)),
            bounds_json=parsed.get("bounds", {}),
            summary_json=parsed.get("summary", {}),
            warnings=parsed.get("warnings", []),
            parsed_at=utcnow(),
        )
        db.add(drawing)
        db.flush()
    else:
        drawing = existing_drawing
        drawing.units = parsed["units"]
        drawing.scale_factor_to_meters = parsed.get("scale_to_meters")
        drawing.is_calibrated = bool(parsed.get("is_calibrated", False))
        drawing.bounds_json = parsed.get("bounds", {})
        drawing.summary_json = parsed.get("summary", {})
        drawing.warnings = parsed.get("warnings", [])
        drawing.parsed_at = utcnow()
        # Clear previous extracted artifacts for clean re-parse
        db.execute(delete(DrawingLayer).where(DrawingLayer.drawing_id == drawing.id))
        db.execute(delete(DetectedObject).where(DetectedObject.drawing_id == drawing.id))
        db.execute(delete(Geometry).where(Geometry.drawing_id == drawing.id))
        db.execute(delete(Room).where(Room.drawing_id == drawing.id))
        db.execute(delete(ExtractedParameter).where(ExtractedParameter.drawing_id == drawing.id))

    for layer_info in parsed.get("layers", []):
        db.add(
            DrawingLayer(
                drawing_id=drawing.id,
                layer_name=layer_info["layer_name"],
                mapped_category=layer_info.get("mapped_category"),
                entity_count=int(layer_info.get("entity_count", 0)),
                color=layer_info.get("color"),
                is_visible=True,
                is_supported=bool(layer_info.get("is_supported", True)),
            )
        )

    for g in parsed.get("geometries", [])[:5000]:
        db.add(
            Geometry(
                drawing_id=drawing.id,
                entity_type=g["entity_type"],
                layer_name=g.get("layer_name"),
                coordinates_json=g.get("coordinates", {}),
                length_m=g.get("length_m"),
                area_sqm=g.get("area_sqm"),
                is_closed=bool(g.get("is_closed", False)),
            )
        )

    for obj in parsed.get("detected_objects", [])[:3000]:
        db.add(
            DetectedObject(
                drawing_id=drawing.id,
                pipeline_source=obj.get("pipeline_source", "cad_parser"),
                object_type=obj.get("object_type", "unknown"),
                label=obj.get("label"),
                layer_name=obj.get("layer_name"),
                confidence=float(obj.get("confidence", 0.5)),
                recognition_status=obj.get("recognition_status", "INFERRED"),
                bbox_json=obj.get("bbox", {}),
                geometry_json=obj.get("geometry", {}),
                measurements_json=obj.get("measurements", {}),
                manually_verified=False,
            )
        )

    # Ensure primary building & floor exist for rooms
    building = db.scalar(select(Building).where(Building.project_id == project.id))
    if building is None:
        building = Building(
            project_id=project.id,
            name=f"{project.name} - Primary Structure",
            building_type=project.building_category,
        )
        db.add(building)
        db.flush()

    floor = db.scalar(select(Floor).where(Floor.building_id == building.id, Floor.drawing_id == drawing.id))
    if floor is None:
        existing_floors_count = len(
            db.scalars(select(Floor).where(Floor.building_id == building.id)).all()
        )
        floor = Floor(
            building_id=building.id,
            drawing_id=drawing.id,
            floor_number=existing_floors_count,
            name=drawing.floor_label or f"Floor {existing_floors_count}",
            elevation_m=existing_floors_count * 3.0,
            height_is_estimated=True,
        )
        db.add(floor)
        db.flush()

    total_room_area = 0.0
    for r in parsed.get("rooms", []):
        area_val = r.get("area_sqm")
        if area_val:
            total_room_area += float(area_val)
        db.add(
            Room(
                floor_id=floor.id,
                drawing_id=drawing.id,
                name=r["name"],
                room_type=r.get("room_type", "unclassified"),
                area_sqm=area_val,
                width_m=r.get("width_m"),
                length_m=r.get("length_m"),
                centroid_x=r.get("centroid_x"),
                centroid_y=r.get("centroid_y"),
                polygon_points=r.get("polygon_points", []),
                confidence=float(r.get("confidence", 0.5)),
                is_inferred=bool(r.get("is_inferred", True)),
                is_verified=bool(r.get("is_verified", False)),
            )
        )
    if total_room_area > 0:
        floor.area_sqm = round(total_room_area, 2)

    for param_key, pdata in parsed.get("extracted_parameters", {}).items():
        db.add(
            ExtractedParameter(
                project_id=project.id,
                drawing_id=drawing.id,
                parameter_key=param_key,
                value_numeric=pdata.get("value_numeric"),
                value_text=pdata.get("value_text"),
                unit=pdata.get("unit"),
                source=pdata.get("source", "cad_extraction"),
                confidence=float(pdata.get("confidence", 0.5)),
                # Automatic extraction is never "verified": only a person can verify a value
                # (calibration fixes the scale, it does not check what was recognised).
                is_verified=False,
                metadata_json={"provenance": pdata.get("provenance") or {}},
            )
        )

    return drawing


def process_uploaded_file_task(
    uploaded_file_id: uuid.UUID,
    user_id: uuid.UUID,
    floor_label: Optional[str] = None,
) -> None:
    """Background worker that parses an uploaded drawing and updates DB statuses."""
    db = SessionLocal()
    try:
        uploaded = db.get(UploadedFile, uploaded_file_id)
        if uploaded is None:
            return
        project = db.get(Project, uploaded.project_id)
        if project is None:
            return

        uploaded.processing_status = "PROCESSING"
        db.commit()

        file_path = Path(uploaded.stored_path)
        output_dir = file_path.parent
        parsed = parse_drawing_file(file_path, output_dir)

        drawing = _persist_parsed_drawing(
            db,
            uploaded=uploaded,
            project=project,
            parsed=parsed,
            floor_label=floor_label,
        )

        uploaded.processing_status = "COMPLETED"
        uploaded.extraction_status = "EXTRACTED" if parsed.get("detected_objects") or parsed.get("geometries") else "PARTIAL"
        uploaded.warnings = parsed.get("warnings", [])
        uploaded.unsupported_features = parsed.get("unsupported_features", [])
        uploaded.error_message = None

        log_activity(
            db,
            user_id=user_id,
            project_id=project.id,
            action_type="DRAWING_PARSED",
            description=f"Parsed {uploaded.original_filename} ({parsed['source_format'].upper()}): {len(parsed.get('detected_objects', []))} objects",
            entity_type="drawing",
            entity_id=str(drawing.id),
        )
        db.commit()
    except Exception as exc:
        logger.exception("Failed processing uploaded file %s", uploaded_file_id)
        db.rollback()
        uploaded = db.get(UploadedFile, uploaded_file_id)
        if uploaded is not None:
            uploaded.processing_status = "FAILED"
            uploaded.extraction_status = "FAILED"
            uploaded.error_message = str(exc)
            log_activity(
                db,
                user_id=user_id,
                project_id=uploaded.project_id,
                action_type="DRAWING_PARSE_FAILED",
                description=f"Failed parsing {uploaded.original_filename}: {exc}",
                entity_type="uploaded_file",
                entity_id=str(uploaded.id),
            )
            db.commit()
    finally:
        db.close()


def reparse_dxf_with_layer_overrides(
    db: Session,
    *,
    drawing: Drawing,
    project: Project,
    user_id: uuid.UUID,
    layer_overrides: Dict[str, str],
) -> Drawing:
    """Re-run DXF parser using updated user-configured CAD layer mappings."""
    uploaded = db.get(UploadedFile, drawing.uploaded_file_id)
    if uploaded is None:
        raise ValueError("Original uploaded file record missing.")
    if drawing.source_format != "dxf":
        raise ValueError("Layer re-mapping re-extraction is only supported for DXF drawings.")

    res = parse_dxf_file(Path(uploaded.stored_path), layer_overrides=layer_overrides)
    parsed = {
        "source_format": "dxf",
        "units": res.units,
        "scale_to_meters": res.scale_to_meters,
        "is_calibrated": res.is_calibrated,
        "bounds": res.bounds,
        "layers": res.layers,
        "geometries": res.geometries,
        "detected_objects": res.detected_objects,
        "rooms": res.rooms,
        "extracted_parameters": res.extracted_parameters,
        "warnings": res.warnings,
        "unsupported_features": res.unsupported_features,
        "summary": res.summary,
    }
    updated = _persist_parsed_drawing(
        db,
        uploaded=uploaded,
        project=project,
        parsed=parsed,
        floor_label=drawing.floor_label,
        existing_drawing=drawing,
    )
    log_activity(
        db,
        user_id=user_id,
        project_id=project.id,
        action_type="CAD_LAYERS_REMAPPED",
        description=f"Updated CAD layer mapping and re-extracted {drawing.title}",
        entity_type="drawing",
        entity_id=str(drawing.id),
    )
    db.commit()
    db.refresh(updated)
    return updated
