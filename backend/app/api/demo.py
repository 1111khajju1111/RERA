"""Guided sample demo endpoint loading real sample DXF plans into a project."""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import BASE_DIR, get_settings
from app.core.database import get_db
from app.core.deps import get_current_user, get_owned_project
from app.models.auth import User
from app.models.drawing import UploadedFile
from app.models.project import Building, Project, Site
from app.services.activity_service import log_activity
from app.services.drawing_service import process_uploaded_file_task

demo_router = APIRouter(prefix="/api/projects", tags=["Guided Sample Demo"])


@demo_router.post("/{project_id}/load-sample-demo")
def load_sample_demo(
    variant: str = Query(default="noncompliant", pattern="^(compliant|noncompliant|unitless)$"),
    project: Project = Depends(get_owned_project),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Load a verified sample DXF architectural drawing and site metrics for guided demonstration."""
    sample_dir = BASE_DIR.parent / "sample-data"
    file_map = {
        "compliant": "sample_compliant_residence.dxf",
        "noncompliant": "sample_noncompliant_residence.dxf",
        "unitless": "sample_unitless_plan.dxf",
    }
    src = sample_dir / file_map[variant]
    if not src.exists():
        raise HTTPException(status_code=404, detail=f"Sample DXF '{src.name}' not found.")

    settings = get_settings()
    proj_dir = Path(settings.upload_dir) / str(project.id)
    proj_dir.mkdir(parents=True, exist_ok=True)
    dest = proj_dir / src.name
    shutil.copy2(src, dest)
    raw = dest.read_bytes()

    uploaded = UploadedFile(
        project_id=project.id,
        uploaded_by=current_user.id,
        original_filename=src.name,
        stored_path=str(dest),
        file_extension=".dxf",
        mime_type="application/dxf",
        file_size_bytes=len(raw),
        sha256_hash=hashlib.sha256(raw).hexdigest(),
        drawing_category="floor_plan",
        upload_status="UPLOADED",
        processing_status="PENDING",
        extraction_status="PENDING",
    )
    db.add(uploaded)

    # Populate corresponding verified site/building metadata for realistic multi-module demo
    site = db.scalar(select(Site).where(Site.project_id == project.id))
    if site is None:
        site = Site(project_id=project.id)
        db.add(site)
    site.city = "Pune"
    site.state = "Maharashtra"
    site.latitude = 18.5204
    site.longitude = 73.8567
    site.road_width_m = 12.0
    site.address = "Sample Site Parcel, Shivajinagar, Pune, Maharashtra"

    building = db.scalar(select(Building).where(Building.project_id == project.id))
    if building is not None and variant != "unitless":
        building.total_floors = 2
        building.building_height_m = 6.4 if variant == "compliant" else 16.5

    log_activity(
        db,
        user_id=current_user.id,
        project_id=project.id,
        action_type="SAMPLE_DEMO_LOADED",
        description=f"Loaded guided sample DXF ({src.name})",
        entity_type="uploaded_file",
        entity_id=str(uploaded.id),
    )
    db.commit()
    db.refresh(uploaded)

    process_uploaded_file_task(uploaded.id, current_user.id, "Ground Floor")
    return {
        "message": f"Loaded and parsed sample DXF '{src.name}'.",
        "uploaded_file_id": str(uploaded.id),
        "variant": variant,
    }
