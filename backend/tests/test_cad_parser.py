"""Unit tests for DXF CAD parser, multi-format validation, 3D scene builder, and CV pipeline."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest

from app.cad.dxf_parser import clean_mtext_string, parse_dxf_file
from app.cad.multi_format_parser import validate_uploaded_file
from app.cad.scene_3d import generate_3d_scene
from app.vision.cv_pipeline import analyze_raster_plan

SAMPLE_DIR = Path(__file__).resolve().parents[2] / "sample-data"


def test_parse_compliant_dxf():
    res = parse_dxf_file(SAMPLE_DIR / "sample_compliant_residence.dxf")
    assert res.units == "meters"
    assert res.is_calibrated is True
    assert res.extracted_parameters["plot_area_sqm"]["value_numeric"] == pytest.approx(480.0, rel=0.02)
    assert res.extracted_parameters["front_setback_m"]["value_numeric"] == pytest.approx(5.0, rel=0.05)
    assert res.extracted_parameters["rear_setback_m"]["value_numeric"] == pytest.approx(4.0, rel=0.05)
    assert res.extracted_parameters["parking_spaces"]["value_numeric"] == 2.0
    assert len(res.rooms) >= 5
    assert res.summary["doors_count"] >= 2


def test_parse_noncompliant_dxf():
    res = parse_dxf_file(SAMPLE_DIR / "sample_noncompliant_residence.dxf")
    assert res.extracted_parameters["front_setback_m"]["value_numeric"] == pytest.approx(2.0, rel=0.05)
    assert res.extracted_parameters["corridor_width_m"]["value_numeric"] == pytest.approx(0.9, rel=0.05)
    assert res.extracted_parameters["min_habitable_room_area_sqm"]["value_numeric"] == pytest.approx(7.5, rel=0.05)
    assert res.extracted_parameters["parking_spaces"]["value_numeric"] == 1.0


def test_parse_unitless_dxf_warns():
    res = parse_dxf_file(SAMPLE_DIR / "sample_unitless_plan.dxf")
    assert res.units == "unitless"
    assert res.is_calibrated is False
    assert any("unitless" in w.lower() for w in res.warnings)


def test_invalid_dxf_raises(tmp_path: Path):
    bad = tmp_path / "broken.dxf"
    bad.write_text("NOT A VALID DXF CONTENT", encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid or unreadable DXF"):
        parse_dxf_file(bad)


def test_empty_file_validation_raises(tmp_path: Path):
    empty = tmp_path / "empty.dxf"
    empty.write_bytes(b"")
    with pytest.raises(ValueError, match="empty"):
        validate_uploaded_file(empty, 1024 * 1024)


def test_3d_scene_generation_labels_estimated_heights():
    res = parse_dxf_file(SAMPLE_DIR / "sample_compliant_residence.dxf")
    scene = generate_3d_scene(
        drawing_bounds=res.bounds,
        geometries=res.geometries,
        detected_objects=res.detected_objects,
        rooms=res.rooms,
        floors=[],
        wall_height_m=None,
        slab_thickness_m=None,
        is_calibrated=res.is_calibrated,
    )
    assert scene["parameters"]["height_is_estimated"] is True
    assert scene["parameters"]["wall_height_m"] == 3.0
    assert len(scene["walls"]) > 0
    assert len(scene["rooms"]) >= 5


def test_cv_raster_pipeline_on_synthetic_plan(tmp_path: Path):
    img = np.full((400, 500, 3), 255, dtype=np.uint8)
    cv2.rectangle(img, (40, 40), (460, 360), (0, 0, 0), 4)
    cv2.line(img, (250, 40), (250, 360), (0, 0, 0), 4)
    cv2.line(img, (40, 200), (460, 200), (0, 0, 0), 4)

    src = tmp_path / "plan.png"
    ann = tmp_path / "plan_annotated.png"
    cv2.imwrite(str(src), img)

    out = analyze_raster_plan(src, annotated_output_path=ann)
    assert ann.exists()
    assert out["is_calibrated"] is False
    assert out["summary"]["walls_detected"] > 0
    assert any("uncalibrated" in w.lower() for w in out["warnings"])


def test_mtext_formatting_cleanup():
    raw = r"{\fArial|b0|i0;Master Bedroom}\P{\H0.7x;4.2m x 3.8m}"
    cleaned = clean_mtext_string(raw)
    assert cleaned == "Master Bedroom 4.2m x 3.8m"
