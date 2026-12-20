"""Computer vision pipeline for raster floor plans and rendered PDF sheets."""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

import cv2
import numpy as np
from PIL import Image

DIMENSION_TEXT_REGEX = re.compile(
    r"(\d+(?:\.\d+)?\s*(?:m|mm|cm|ft|'|\"|sq\.?m|sqft)?(?:\s*[xX×]\s*\d+(?:\.\d+)?\s*(?:m|mm|cm|ft|'|\" )?)?)",
    re.IGNORECASE,
)

logger = logging.getLogger(__name__)

_ocr_engine = None


def _get_ocr_engine():
    global _ocr_engine
    if _ocr_engine is not None:
        return _ocr_engine
    try:
        from rapidocr import RapidOCR
        _ocr_engine = RapidOCR()
    except Exception as exc:
        logger.warning("RapidOCR initialization failed: %s", exc)
        _ocr_engine = False
    return _ocr_engine


def analyze_raster_plan(
    image_path: str | Path,
    annotated_output_path: Optional[str | Path] = None,
    pixels_per_meter: Optional[float] = None,
) -> Dict[str, Any]:
    """Run OpenCV structural detection + RapidOCR text extraction on a plan image."""
    img = cv2.imread(str(image_path))
    if img is None:
        # Try via Pillow for uncommon TIFF/PNG encodings
        pil_img = Image.open(str(image_path)).convert("RGB")
        img = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)

    height, width = img.shape[:2]
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    blurred = cv2.GaussianBlur(gray, (3, 3), 0)
    _, binary = cv2.threshold(blurred, 200, 255, cv2.THRESH_BINARY_INV)

    # Detect structural wall line segments via probabilistic Hough transform
    edges = cv2.Canny(blurred, 50, 150, apertureSize=3)
    min_line_len = max(25, int(min(width, height) * 0.04))
    lines = cv2.HoughLinesP(edges, 1, np.pi / 180, threshold=50, minLineLength=min_line_len, maxLineGap=10)

    detected_objects: List[Dict[str, Any]] = []
    annotated = img.copy()
    scale = (1.0 / pixels_per_meter) if (pixels_per_meter and pixels_per_meter > 0) else 1.0
    is_calibrated = bool(pixels_per_meter and pixels_per_meter > 0)

    wall_count = 0
    if lines is not None:
        for idx, line in enumerate(lines[:180]):
            x1, y1, x2, y2 = [int(v) for v in np.asarray(line).reshape(-1)[:4]]
            # Keep predominantly orthogonal architectural segments
            dx, dy = abs(x2 - x1), abs(y2 - y1)
            if dx < 4 or dy < 4 or abs(dx - dy) > 8:
                wall_count += 1
                cv2.line(annotated, (x1, y1), (x2, y2), (0, 190, 255), 2)
                px_len = float(np.hypot(x2 - x1, y2 - y1))
                detected_objects.append({
                    "pipeline_source": "cv_pipeline",
                    "object_type": "wall",
                    "label": f"CV Wall Segment {wall_count}",
                    "layer_name": "CV_WALLS",
                    "confidence": 0.68,
                    "recognition_status": "INFERRED",
                    "bbox": {"min_x": min(x1, x2), "min_y": min(y1, y2), "max_x": max(x1, x2), "max_y": max(y1, y2)},
                    "geometry": {
                        "type": "line",
                        "points": [
                            [round(x1 * scale, 3), round((height - y1) * scale, 3)],
                            [round(x2 * scale, 3), round((height - y2) * scale, 3)],
                        ],
                    },
                    "measurements": {
                        "pixel_length": round(px_len, 2),
                        "length_m": round(px_len * scale, 3) if is_calibrated else None,
                    },
                })

    # Detect enclosed room-like regions using morphological closing + contours
    kernel = np.ones((5, 5), np.uint8)
    closed = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel, iterations=2)
    inverted = cv2.bitwise_not(closed)
    contours, _ = cv2.findContours(inverted, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)

    min_room_px_area = (width * height) * 0.008
    max_room_px_area = (width * height) * 0.65
    room_candidates = []
    for cnt in contours:
        area_px = cv2.contourArea(cnt)
        if min_room_px_area <= area_px <= max_room_px_area:
            x, y, w, h = cv2.boundingRect(cnt)
            if x <= 2 or y <= 2 or x + w >= width - 2 or y + h >= height - 2:
                continue
            room_candidates.append((x, y, w, h, area_px, cnt))

    # Run RapidOCR to read room labels and dimension callouts
    ocr_texts: List[Dict[str, Any]] = []
    ocr = _get_ocr_engine()
    if ocr and ocr is not False:
        try:
            ocr_result = ocr(str(image_path))
            # RapidOCR >=2.0 returns RapidOCROutput with .boxes and .txts and .scores
            boxes = getattr(ocr_result, "boxes", None)
            txts = getattr(ocr_result, "txts", None)
            scores = getattr(ocr_result, "scores", None)
            if boxes is not None and txts is not None:
                for b, txt, sc in zip(boxes, txts, scores or [0.75] * len(txts)):
                    xs = [float(p[0]) for p in b]
                    ys = [float(p[1]) for p in b]
                    ocr_texts.append({
                        "text": str(txt).strip(),
                        "confidence": round(float(sc), 3),
                        "cx": sum(xs) / len(xs),
                        "cy": sum(ys) / len(ys),
                        "bbox": [min(xs), min(ys), max(xs), max(ys)],
                    })
                    cv2.rectangle(
                        annotated,
                        (int(min(xs)), int(min(ys))),
                        (int(max(xs)), int(max(ys))),
                        (59, 130, 246),
                        1,
                    )
        except Exception as exc:
            logger.warning("RapidOCR failed on %s: %s", image_path, exc)

    rooms: List[Dict[str, Any]] = []
    for idx, (x, y, w, h, area_px, cnt) in enumerate(room_candidates[:40]):
        matched_text = [
            t["text"]
            for t in ocr_texts
            if x <= t["cx"] <= x + w and y <= t["cy"] <= y + h
        ]
        label = matched_text[0] if matched_text else f"Detected Region {idx + 1}"
        cv2.rectangle(annotated, (x, y), (x + w, y + h), (16, 185, 129), 2)
        cv2.putText(annotated, label[:24], (x + 6, y + 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (16, 185, 129), 1)

        poly_pts = [
            [round(x * scale, 3), round((height - y) * scale, 3)],
            [round((x + w) * scale, 3), round((height - y) * scale, 3)],
            [round((x + w) * scale, 3), round((height - (y + h)) * scale, 3)],
            [round(x * scale, 3), round((height - (y + h)) * scale, 3)],
        ]
        rooms.append({
            "name": label,
            "room_type": "unclassified",
            "area_sqm": round(area_px * (scale ** 2), 2) if is_calibrated else None,
            "width_m": round(w * scale, 2) if is_calibrated else None,
            "length_m": round(h * scale, 2) if is_calibrated else None,
            "centroid_x": round((x + w / 2) * scale, 3),
            "centroid_y": round((height - (y + h / 2)) * scale, 3),
            "polygon_points": poly_pts,
            "confidence": 0.65 if matched_text else 0.45,
            "is_inferred": True,
            "is_verified": False,
        })
        detected_objects.append({
            "pipeline_source": "cv_pipeline",
            "object_type": "room",
            "label": label,
            "layer_name": "CV_ROOMS",
            "confidence": 0.65 if matched_text else 0.45,
            "recognition_status": "INFERRED",
            "bbox": {"min_x": x, "min_y": y, "max_x": x + w, "max_y": y + h},
            "geometry": {"type": "polygon", "points": poly_pts},
            "measurements": {
                "pixel_area": round(area_px, 1),
                "area_sqm": round(area_px * (scale ** 2), 2) if is_calibrated else None,
            },
        })

    if annotated_output_path:
        cv2.imwrite(str(annotated_output_path), annotated)

    warnings = []
    if not is_calibrated:
        warnings.append(
            "Raster plan is uncalibrated. Provide a known pixel-to-meter scale before using measurements for compliance checks."
        )

    return {
        "image_width": width,
        "image_height": height,
        "is_calibrated": is_calibrated,
        "pixels_per_meter": pixels_per_meter,
        "detected_objects": detected_objects,
        "rooms": rooms,
        "ocr_texts": ocr_texts,
        "dimension_labels": [
            t["text"]
            for t in ocr_texts
            if any(ch.isdigit() for ch in t["text"]) and DIMENSION_TEXT_REGEX.search(t["text"])
        ],
        "annotated_image_path": str(annotated_output_path) if annotated_output_path else None,
        "warnings": warnings,
        "summary": {
            "walls_detected": wall_count,
            "rooms_detected": len(rooms),
            "ocr_tokens_detected": len(ocr_texts),
            "pipeline": "opencv_hough_contours_rapidocr",
        },
    }
