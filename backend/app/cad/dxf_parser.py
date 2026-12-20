"""Real DXF CAD parser using ezdxf and Shapely geometric analysis."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import ezdxf
from shapely.geometry import LineString, Point, Polygon


def clean_mtext_string(raw: str) -> str:
    """Strip AutoCAD MTEXT formatting codes while preserving readable labels."""
    text = str(raw).replace("\\P", " ").replace("\\~", " ")
    text = re.sub(r"\{\\[fFcChHwWaAqQtTpP][^;]*;", "", text)
    text = re.sub(r"\\[LlOoKk]", "", text)
    text = text.replace("{", "").replace("}", "")
    return re.sub(r"\s+", " ", text).strip()

# DXF $INSUNITS header codes to meters
INSUNITS_TO_METERS: Dict[int, Tuple[str, float]] = {
    0: ("unitless", 1.0),
    1: ("inches", 0.0254),
    2: ("feet", 0.3048),
    4: ("millimeters", 0.001),
    5: ("centimeters", 0.01),
    6: ("meters", 1.0),
    7: ("kilometers", 1000.0),
}

DEFAULT_LAYER_KEYWORDS: Dict[str, List[str]] = {
    "wall": ["wall", "a-wall", "walls", "masonry", "partition"],
    "door": ["door", "a-door", "doors", "opening"],
    "window": ["win", "window", "a-glaz", "windows", "glazing"],
    "room": ["room", "area", "space", "a-area", "zone"],
    "staircase": ["stair", "stairs", "staircase", "a-flor-strs"],
    "column": ["col", "column", "s-cols", "pillar", "grid-col"],
    "beam": ["beam", "s-beam"],
    "parking": ["park", "parking", "car", "garage"],
    "boundary": ["site", "plot", "boundary", "prop", "setback", "parcel"],
    "dimension": ["dim", "dims", "a-anno-dims"],
    "text": ["text", "anno", "label", "room-name"],
}

ROOM_TYPE_KEYWORDS: Dict[str, List[str]] = {
    "bedroom": ["bed", "bedroom", "master bed", "mbr"],
    "kitchen": ["kitchen", "pantry", "kit"],
    "bathroom": ["bath", "toilet", "wc", "washroom", "restroom"],
    "living": ["living", "hall", "lounge", "drawing", "dining"],
    "balcony": ["balcony", "terrace", "verandah", "deck"],
    "corridor": ["corridor", "passage", "hallway", "lobby", "foyer"],
    "staircase": ["stair", "staircase", "lift", "elevator"],
    "parking": ["parking", "garage", "stilt"],
    "entrance": ["entrance", "entry", "porch", "main door"],
}


def infer_layer_category(layer_name: str) -> Optional[str]:
    lowered = layer_name.lower()
    for category, keywords in DEFAULT_LAYER_KEYWORDS.items():
        if any(kw in lowered for kw in keywords):
            return category
    return None


def infer_room_type(label: str) -> str:
    lowered = label.lower()
    for rtype, keywords in ROOM_TYPE_KEYWORDS.items():
        if any(kw in lowered for kw in keywords):
            return rtype
    return "unclassified"


@dataclass
class ParsedDXFResult:
    units: str
    scale_to_meters: float
    is_calibrated: bool
    bounds: Dict[str, float]
    layers: List[Dict[str, Any]]
    geometries: List[Dict[str, Any]]
    detected_objects: List[Dict[str, Any]]
    rooms: List[Dict[str, Any]]
    extracted_parameters: Dict[str, Dict[str, Any]]
    warnings: List[str] = field(default_factory=list)
    unsupported_features: List[str] = field(default_factory=list)
    summary: Dict[str, Any] = field(default_factory=dict)


def parse_dxf_file(
    file_path: str | Path,
    layer_overrides: Optional[Dict[str, str]] = None,
) -> ParsedDXFResult:
    """Parse a DXF drawing into normalized geometry, recognized elements, and measurements."""
    layer_overrides = layer_overrides or {}
    warnings: List[str] = []
    unsupported_features: List[str] = []

    try:
        doc = ezdxf.readfile(str(file_path))
    except Exception as exc:
        raise ValueError(f"Invalid or unreadable DXF file: {exc}") from exc

    insunits = int(doc.header.get("$INSUNITS", 0))
    if insunits in INSUNITS_TO_METERS:
        units, scale = INSUNITS_TO_METERS[insunits]
    else:
        units, scale = "unitless", 1.0
        warnings.append(f"Unrecognized DXF $INSUNITS code ({insunits}); assuming 1 drawing unit = 1 meter.")

    is_calibrated = insunits in {1, 2, 4, 5, 6, 7}
    if not is_calibrated:
        warnings.append(
            "DXF $INSUNITS is unitless (0). Measurements assume 1 unit = 1 meter until calibrated."
        )

    msp = doc.modelspace()
    layer_stats: Dict[str, Dict[str, Any]] = {}
    for layer in doc.layers:
        lname = layer.dxf.name
        mapped = layer_overrides.get(lname) or infer_layer_category(lname)
        layer_stats[lname] = {
            "layer_name": lname,
            "mapped_category": mapped,
            "entity_count": 0,
            "color": str(layer.color),
            "is_supported": True,
        }

    geometries: List[Dict[str, Any]] = []
    detected_objects: List[Dict[str, Any]] = []
    text_annotations: List[Dict[str, Any]] = []
    dimension_values: List[Dict[str, Any]] = []
    closed_polygons: List[Dict[str, Any]] = []
    all_x: List[float] = []
    all_y: List[float] = []

    def track_point(px: float, py: float) -> Tuple[float, float]:
        mx, my = round(px * scale, 4), round(py * scale, 4)
        all_x.append(mx)
        all_y.append(my)
        return mx, my

    for entity in msp:
        etype = entity.dxftype()
        lname = entity.dxf.layer if hasattr(entity.dxf, "layer") else "0"
        if lname not in layer_stats:
            layer_stats[lname] = {
                "layer_name": lname,
                "mapped_category": layer_overrides.get(lname) or infer_layer_category(lname),
                "entity_count": 0,
                "color": "7",
                "is_supported": True,
            }
        layer_stats[lname]["entity_count"] += 1
        mapped_cat = layer_stats[lname]["mapped_category"]

        if etype == "LINE":
            p1 = track_point(entity.dxf.start.x, entity.dxf.start.y)
            p2 = track_point(entity.dxf.end.x, entity.dxf.end.y)
            length = round(math.hypot(p2[0] - p1[0], p2[1] - p1[1]), 4)
            geom_item = {
                "entity_type": "LINE",
                "layer_name": lname,
                "coordinates": {"points": [list(p1), list(p2)]},
                "length_m": length,
                "area_sqm": None,
                "is_closed": False,
            }
            geometries.append(geom_item)

            obj_type = mapped_cat if mapped_cat in {"wall", "window", "door", "staircase", "boundary"} else "line_segment"
            if obj_type != "line_segment":
                detected_objects.append({
                    "pipeline_source": "cad_parser",
                    "object_type": obj_type,
                    "label": f"{obj_type.title()} ({lname})",
                    "layer_name": lname,
                    "confidence": 0.85 if mapped_cat else 0.55,
                    "recognition_status": "VERIFIED" if mapped_cat else "INFERRED",
                    "bbox": {
                        "min_x": min(p1[0], p2[0]),
                        "min_y": min(p1[1], p2[1]),
                        "max_x": max(p1[0], p2[0]),
                        "max_y": max(p1[1], p2[1]),
                    },
                    "geometry": {"type": "line", "points": [list(p1), list(p2)]},
                    "measurements": {"length_m": length},
                })

        elif etype in {"LWPOLYLINE", "POLYLINE"}:
            pts: List[Tuple[float, float]] = []
            if etype == "LWPOLYLINE":
                for p in entity.get_points("xy"):
                    pts.append(track_point(p[0], p[1]))
                is_closed = bool(entity.closed)
            else:
                for v in entity.vertices:
                    pts.append(track_point(v.dxf.location.x, v.dxf.location.y))
                is_closed = bool(entity.is_closed)

            if len(pts) < 2:
                continue
            if not is_closed and len(pts) >= 3 and math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]) < 0.05:
                is_closed = True

            line = LineString(pts)
            length = round(float(line.length), 4)
            area_sqm: Optional[float] = None
            if is_closed and len(pts) >= 3:
                poly = Polygon(pts)
                if not poly.is_valid:
                    poly = poly.buffer(0)
                if poly.is_valid and poly.area > 0.01:
                    area_sqm = round(float(poly.area), 4)
                    closed_polygons.append({
                        "layer_name": lname,
                        "handle": getattr(entity.dxf, "handle", None),
                        "mapped_category": mapped_cat,
                        "points": [list(p) for p in pts],
                        "polygon": poly,
                        "area_sqm": area_sqm,
                    })

            geometries.append({
                "entity_type": etype,
                "layer_name": lname,
                "coordinates": {"points": [list(p) for p in pts]},
                "length_m": length,
                "area_sqm": area_sqm,
                "is_closed": is_closed,
            })

            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            if mapped_cat in {"wall", "boundary", "parking", "staircase", "column", "beam", "window", "door"}:
                detected_objects.append({
                    "pipeline_source": "cad_parser",
                    "object_type": mapped_cat,
                    "label": f"{mapped_cat.title()} ({lname})",
                    "layer_name": lname,
                    "confidence": 0.9 if area_sqm or mapped_cat else 0.65,
                    "recognition_status": "INFERRED",
                    "bbox": {"min_x": min(xs), "min_y": min(ys), "max_x": max(xs), "max_y": max(ys)},
                    "geometry": {"type": "polygon" if is_closed else "polyline", "points": [list(p) for p in pts]},
                    "measurements": {
                        "length_m": length,
                        "area_sqm": area_sqm,
                        "width_m": round(max(xs) - min(xs), 4),
                        "depth_m": round(max(ys) - min(ys), 4),
                    },
                })

        elif etype == "CIRCLE":
            cx, cy = track_point(entity.dxf.center.x, entity.dxf.center.y)
            r = round(float(entity.dxf.radius) * scale, 4)
            area = round(math.pi * r * r, 4)
            geometries.append({
                "entity_type": "CIRCLE",
                "layer_name": lname,
                "coordinates": {"center": [cx, cy], "radius_m": r},
                "length_m": round(2 * math.pi * r, 4),
                "area_sqm": area,
                "is_closed": True,
            })
            if mapped_cat == "column" or r <= 0.75:
                detected_objects.append({
                    "pipeline_source": "cad_parser",
                    "object_type": mapped_cat or "column",
                    "label": f"Circular {mapped_cat or 'Column'}",
                    "layer_name": lname,
                    "confidence": 0.85 if mapped_cat == "column" else 0.6,
                    "recognition_status": "INFERRED",
                    "bbox": {"min_x": cx - r, "min_y": cy - r, "max_x": cx + r, "max_y": cy + r},
                    "geometry": {"type": "circle", "center": [cx, cy], "radius_m": r},
                    "measurements": {"diameter_m": round(2 * r, 4), "area_sqm": area},
                })

        elif etype == "ARC":
            cx, cy = track_point(entity.dxf.center.x, entity.dxf.center.y)
            r = round(float(entity.dxf.radius) * scale, 4)
            start_a = float(entity.dxf.start_angle)
            end_a = float(entity.dxf.end_angle)
            span = (end_a - start_a) % 360.0
            geometries.append({
                "entity_type": "ARC",
                "layer_name": lname,
                "coordinates": {"center": [cx, cy], "radius_m": r, "start_angle": start_a, "end_angle": end_a},
                "length_m": round(r * math.radians(span), 4),
                "area_sqm": None,
                "is_closed": False,
            })
            if mapped_cat == "door" or (0.6 <= r <= 1.5 and 70 <= span <= 110):
                detected_objects.append({
                    "pipeline_source": "cad_parser",
                    "object_type": "door",
                    "label": "Door Swing Arc",
                    "layer_name": lname,
                    "confidence": 0.88 if mapped_cat == "door" else 0.72,
                    "recognition_status": "INFERRED",
                    "bbox": {"min_x": cx - r, "min_y": cy - r, "max_x": cx + r, "max_y": cy + r},
                    "geometry": {"type": "arc", "center": [cx, cy], "radius_m": r, "start_angle": start_a, "end_angle": end_a},
                    "measurements": {"door_width_m": r},
                })

        elif etype in {"TEXT", "MTEXT"}:
            text_val = entity.dxf.text if etype == "TEXT" else entity.text
            text_clean = clean_mtext_string(text_val)
            ins = entity.dxf.insert
            tx, ty = track_point(ins.x, ins.y)
            text_annotations.append({"text": text_clean, "x": tx, "y": ty, "layer_name": lname})
            geometries.append({
                "entity_type": etype,
                "layer_name": lname,
                "coordinates": {"point": [tx, ty], "text": text_clean},
                "length_m": None,
                "area_sqm": None,
                "is_closed": False,
            })

        elif etype == "DIMENSION":
            try:
                meas = float(entity.get_measurement()) * scale
                dimension_values.append({"value_m": round(meas, 4), "layer_name": lname})
            except Exception:
                pass
            geometries.append({
                "entity_type": "DIMENSION",
                "layer_name": lname,
                "coordinates": {},
                "length_m": dimension_values[-1]["value_m"] if dimension_values else None,
                "area_sqm": None,
                "is_closed": False,
            })

        elif etype == "INSERT":
            bname = str(entity.dxf.name)
            ix, iy = track_point(entity.dxf.insert.x, entity.dxf.insert.y)
            bcat = infer_layer_category(bname) or mapped_cat or "block"
            detected_objects.append({
                "pipeline_source": "cad_parser",
                "object_type": bcat,
                "label": bname,
                "layer_name": lname,
                "confidence": 0.82 if bcat != "block" else 0.5,
                "recognition_status": "INFERRED",
                "bbox": {"min_x": ix - 0.5, "min_y": iy - 0.5, "max_x": ix + 0.5, "max_y": iy + 0.5},
                "geometry": {"type": "point", "point": [ix, iy], "block_name": bname},
                "measurements": {},
            })
        else:
            if etype not in unsupported_features:
                unsupported_features.append(etype)

    # Identify plot boundary vs rooms vs building footprint from closed polygons
    plot_polygon: Optional[Polygon] = None
    building_footprint_poly: Optional[Polygon] = None
    rooms: List[Dict[str, Any]] = []

    boundary_candidates = [p for p in closed_polygons if p["mapped_category"] == "boundary"]
    if boundary_candidates:
        best_boundary = max(boundary_candidates, key=lambda p: p["area_sqm"])
        plot_polygon = best_boundary["polygon"]
    footprint_info: Optional[Dict[str, Any]] = None

    # Detect rectangular columns from small closed polygons on column layers or small square sections
    for poly_info in closed_polygons:
        if poly_info["mapped_category"] == "column" or (
            poly_info["area_sqm"] <= 1.2 and poly_info["mapped_category"] in {None, "wall"}
        ):
            poly = poly_info["polygon"]
            minx, miny, maxx, maxy = poly.bounds
            w, h = maxx - minx, maxy - miny
            if 0.15 <= w <= 1.2 and 0.15 <= h <= 1.2 and (poly_info["mapped_category"] == "column" or abs(w - h) < 0.25):
                c = poly.centroid
                detected_objects.append({
                    "pipeline_source": "cad_parser",
                    "object_type": "column",
                    "label": f"Rectangular Column ({w:.2f}x{h:.2f}m)",
                    "layer_name": poly_info["layer_name"],
                    "confidence": 0.85 if poly_info["mapped_category"] == "column" else 0.62,
                    "recognition_status": "INFERRED",
                    "bbox": {"min_x": minx, "min_y": miny, "max_x": maxx, "max_y": maxy},
                    "geometry": {"type": "point", "point": [round(c.x, 3), round(c.y, 3)], "width_m": round(w, 3), "depth_m": round(h, 3)},
                    "measurements": {"width_m": round(w, 3), "depth_m": round(h, 3), "area_sqm": poly_info["area_sqm"]},
                })

    non_boundary_polys = [
        p for p in closed_polygons
        if p["mapped_category"] not in {"boundary", "column", "beam", "parking"} and p["area_sqm"] >= 1.5
    ]

    # --- Room recognition -------------------------------------------------------------
    # Step 1: separate enclosing footprints (polygons that contain >= 2 other polygons)
    # from room candidates.
    room_candidates: List[tuple[int, Dict[str, Any]]] = []
    for idx, poly_info in enumerate(non_boundary_polys):
        poly: Polygon = poly_info["polygon"]
        contained_children = sum(
            1
            for other in non_boundary_polys
            if other is not poly_info and poly.buffer(0.05).contains(other["polygon"])
        )
        if contained_children >= 2:
            if building_footprint_poly is None or poly.area > building_footprint_poly.area:
                building_footprint_poly = poly
                footprint_info = poly_info
            continue
        room_candidates.append((idx, poly_info))

    # Step 2: label association (documented confidence scheme, see docs/CAD_EXTRACTION.md)
    #   a) a label belongs to the smallest room polygon that contains it (0.25 m tolerance);
    #      if several labels fall in one room, the label nearest the room centroid wins;
    #   b) labels left over are assigned to the nearest still-unlabelled room within
    #      LABEL_PROXIMITY_M, at a lower confidence, because drafters often place a label
    #      slightly outside a narrow room such as a staircase.
    LABEL_PROXIMITY_M = 1.5
    assigned: Dict[int, tuple[str, float]] = {}
    label_conf: Dict[int, float] = {}
    leftovers: List[Dict[str, Any]] = []
    by_room: Dict[int, List[Dict[str, Any]]] = {}
    for t in text_annotations:
        pt = Point(t["x"], t["y"])
        hosts = [
            (pi["polygon"].area, ci)
            for ci, (_, pi) in enumerate(room_candidates)
            if pi["polygon"].contains(pt) or pi["polygon"].buffer(0.25).contains(pt)
        ]
        if hosts:
            by_room.setdefault(min(hosts)[1], []).append(t)
        else:
            leftovers.append(t)
    for ci, texts in by_room.items():
        centroid_pt = room_candidates[ci][1]["polygon"].centroid
        texts_sorted = sorted(texts, key=lambda t: Point(t["x"], t["y"]).distance(centroid_pt))
        assigned[ci] = (texts_sorted[0]["text"], 0.88)
        leftovers.extend(texts_sorted[1:])
    for t in leftovers:
        pt = Point(t["x"], t["y"])
        free = [
            (pi["polygon"].distance(pt), ci)
            for ci, (_, pi) in enumerate(room_candidates)
            if ci not in assigned
        ]
        if free:
            dist, ci = min(free)
            if dist <= LABEL_PROXIMITY_M:
                assigned[ci] = (t["text"], 0.70)
                warnings.append(
                    f"Label '{t['text']}' was outside every room outline; assigned to the nearest unlabelled room "
                    f"({dist:.2f} m away). Please confirm."
                )

    for ci, (idx, poly_info) in enumerate(room_candidates):
        poly = poly_info["polygon"]
        matched_labels = [assigned[ci][0]] if ci in assigned else []
        label_confidence = assigned[ci][1] if ci in assigned else 0.52

        room_name = matched_labels[0] if matched_labels else f"Space {idx + 1}"
        room_type = infer_room_type(room_name) if matched_labels else (poly_info["mapped_category"] or "unclassified")
        minx, miny, maxx, maxy = poly.bounds
        centroid = poly.centroid

        if room_type == "parking":
            detected_objects.append({
                "pipeline_source": "cad_parser",
                "object_type": "parking",
                "label": room_name,
                "layer_name": poly_info["layer_name"],
                "confidence": 0.85,
                "recognition_status": "INFERRED",
                "bbox": {"min_x": minx, "min_y": miny, "max_x": maxx, "max_y": maxy},
                "geometry": {"type": "polygon", "points": poly_info["points"]},
                "measurements": {"area_sqm": poly_info["area_sqm"]},
            })
            continue

        rooms.append({
            "name": room_name,
            "room_type": room_type,
            "area_sqm": round(poly_info["area_sqm"], 2),
            "width_m": round(maxx - minx, 2),
            "length_m": round(maxy - miny, 2),
            "centroid_x": round(centroid.x, 3),
            "centroid_y": round(centroid.y, 3),
            "polygon_points": poly_info["points"],
            "layer_name": poly_info["layer_name"],
            "handle": poly_info.get("handle"),
            "vertex_count": len(poly_info["points"]),
            "confidence": label_confidence,
            "is_inferred": True,
            "is_verified": False,
        })
        detected_objects.append({
            "pipeline_source": "cad_parser",
            "object_type": "room",
            "label": room_name,
            "layer_name": poly_info["layer_name"],
            "confidence": label_confidence,
            "recognition_status": "INFERRED",
            "bbox": {"min_x": minx, "min_y": miny, "max_x": maxx, "max_y": maxy},
            "geometry": {"type": "polygon", "points": poly_info["points"]},
            "measurements": {
                "area_sqm": round(poly_info["area_sqm"], 2),
                "width_m": round(maxx - minx, 2),
                "length_m": round(maxy - miny, 2),
            },
        })

    # Compute building footprint if not explicitly separated
    if building_footprint_poly is None and rooms:
        from shapely.ops import unary_union
        room_polys = [Polygon(r["polygon_points"]).buffer(0.15) for r in rooms if len(r["polygon_points"]) >= 3]
        if room_polys:
            building_footprint_poly = unary_union(room_polys)

    # Extract compliance-ready parameters cleanly without fabricating missing items
    extracted_parameters: Dict[str, Dict[str, Any]] = {}

    if plot_polygon is not None:
        extracted_parameters["plot_area_sqm"] = {
            "value_numeric": round(float(plot_polygon.area), 2),
            "unit": "sqm",
            "confidence": 0.9 if is_calibrated else 0.55,
            "source": "cad_boundary_polygon",
        }

    if building_footprint_poly is not None:
        footprint_area = round(float(building_footprint_poly.area), 2)
        extracted_parameters["ground_coverage_sqm"] = {
            "value_numeric": footprint_area,
            "unit": "sqm",
            "confidence": 0.85 if is_calibrated else 0.5,
            "source": "cad_footprint_geometry",
        }
        if plot_polygon is not None and plot_polygon.area > 0:
            cov_pct = round((footprint_area / float(plot_polygon.area)) * 100.0, 2)
            extracted_parameters["ground_coverage_pct"] = {
                "value_numeric": cov_pct,
                "unit": "%",
                "confidence": 0.85 if is_calibrated else 0.5,
                "source": "cad_footprint_vs_plot",
            }
            p_minx, p_miny, p_maxx, p_maxy = plot_polygon.bounds
            b_minx, b_miny, b_maxx, b_maxy = building_footprint_poly.bounds
            extracted_parameters["front_setback_m"] = {
                "value_numeric": round(max(0.0, b_miny - p_miny), 2),
                "unit": "m",
                "confidence": 0.8 if is_calibrated else 0.45,
                "source": "cad_boundary_vs_footprint_south_front",
            }
            extracted_parameters["rear_setback_m"] = {
                "value_numeric": round(max(0.0, p_maxy - b_maxy), 2),
                "unit": "m",
                "confidence": 0.8 if is_calibrated else 0.45,
                "source": "cad_boundary_vs_footprint_north_rear",
            }
            extracted_parameters["side_setback_left_m"] = {
                "value_numeric": round(max(0.0, b_minx - p_minx), 2),
                "unit": "m",
                "confidence": 0.8 if is_calibrated else 0.45,
                "source": "cad_boundary_vs_footprint_west",
            }
            extracted_parameters["side_setback_right_m"] = {
                "value_numeric": round(max(0.0, p_maxx - b_maxx), 2),
                "unit": "m",
                "confidence": 0.8 if is_calibrated else 0.45,
                "source": "cad_boundary_vs_footprint_east",
            }

    if rooms:
        total_room_area = round(sum(r["area_sqm"] for r in rooms), 2)
        extracted_parameters["floor_built_up_area_sqm"] = {
            "value_numeric": total_room_area,
            "unit": "sqm",
            "confidence": 0.82 if is_calibrated else 0.48,
            "source": "cad_room_sum",
        }
        bedrooms = [r for r in rooms if r["room_type"] == "bedroom"]
        if bedrooms:
            extracted_parameters["min_habitable_room_area_sqm"] = {
                "value_numeric": round(min(r["area_sqm"] for r in bedrooms), 2),
                "unit": "sqm",
                "confidence": 0.82 if is_calibrated else 0.48,
                "source": "cad_bedroom_min_area",
            }
            extracted_parameters["min_habitable_room_width_m"] = {
                "value_numeric": round(min(min(r["width_m"], r["length_m"]) for r in bedrooms), 2),
                "unit": "m",
                "confidence": 0.82 if is_calibrated else 0.48,
                "source": "cad_bedroom_min_width",
            }
        corridors = [r for r in rooms if r["room_type"] == "corridor"]
        if corridors:
            extracted_parameters["corridor_width_m"] = {
                "value_numeric": round(min(min(r["width_m"], r["length_m"]) for r in corridors), 2),
                "unit": "m",
                "confidence": 0.78 if is_calibrated else 0.45,
                "source": "cad_corridor_min_width",
            }
        stairs = [r for r in rooms if r["room_type"] == "staircase"]
        if stairs:
            extracted_parameters["staircase_width_m"] = {
                "value_numeric": round(min(min(r["width_m"], r["length_m"]) for r in stairs), 2),
                "unit": "m",
                "confidence": 0.75 if is_calibrated else 0.45,
                "source": "cad_staircase_room_bounds",
            }

    parking_objs = [o for o in detected_objects if o["object_type"] == "parking"]
    if parking_objs:
        extracted_parameters["parking_spaces"] = {
            "value_numeric": float(len(parking_objs)),
            "unit": "spaces",
            "confidence": 0.8,
            "source": "cad_parking_objects",
        }

    _annotate_provenance(
        extracted_parameters, rooms=rooms, is_calibrated=is_calibrated,
        plot_info=best_boundary if plot_polygon is not None else None, footprint_info=footprint_info,
    )

    if not rooms:
        warnings.append("No closed room boundaries were detected; verify polyline closure or layer mapping.")
    if plot_polygon is None:
        warnings.append("No site/plot boundary polygon detected; setback and ground coverage checks require manual site input or boundary layer mapping.")

    bounds = (
        {
            "min_x": min(all_x),
            "min_y": min(all_y),
            "max_x": max(all_x),
            "max_y": max(all_y),
            "width_m": round(max(all_x) - min(all_x), 3),
            "height_m": round(max(all_y) - min(all_y), 3),
        }
        if all_x and all_y
        else {"min_x": 0.0, "min_y": 0.0, "max_x": 0.0, "max_y": 0.0, "width_m": 0.0, "height_m": 0.0}
    )

    summary = {
        "total_entities": len(geometries),
        "total_layers": len(layer_stats),
        "recognized_objects_count": len(detected_objects),
        "rooms_count": len(rooms),
        "doors_count": sum(1 for o in detected_objects if o["object_type"] == "door"),
        "windows_count": sum(1 for o in detected_objects if o["object_type"] == "window"),
        "walls_count": sum(1 for o in detected_objects if o["object_type"] == "wall"),
        "parking_count": len(parking_objs),
        "dimensions_found": len(dimension_values),
        "text_annotations_found": len(text_annotations),
    }

    return ParsedDXFResult(
        units=units,
        scale_to_meters=scale,
        is_calibrated=is_calibrated,
        bounds=bounds,
        layers=list(layer_stats.values()),
        geometries=geometries,
        detected_objects=detected_objects,
        rooms=rooms,
        extracted_parameters=extracted_parameters,
        warnings=warnings,
        unsupported_features=unsupported_features,
        summary=summary,
    )


# ---------------------------------------------------------------------------
# Provenance: how each extracted value was obtained
# ---------------------------------------------------------------------------

def _is_axis_rectangle(points: List[List[float]], tol: float = 0.02) -> bool:
    pts = [tuple(p) for p in points]
    if len(pts) >= 2 and pts[0] == pts[-1]:
        pts = pts[:-1]
    if len(pts) != 4:
        return False
    xs = sorted({round(p[0] / tol) for p in pts})
    ys = sorted({round(p[1] / tol) for p in pts})
    return len(xs) == 2 and len(ys) == 2


def _annotate_provenance(params: Dict[str, Dict[str, Any]], *, rooms: List[Dict[str, Any]], is_calibrated: bool,
                         plot_info: Optional[Dict[str, Any]], footprint_info: Optional[Dict[str, Any]]) -> None:
    """Attach basis (measured / inferred / estimated), method, layers, source entities and
    needs_verification to every extracted parameter.

    measured  - read directly from closed geometry in a drawing with known units;
    inferred  - depends on an assumption (orientation, a room type read from a text label, a layer name);
    estimated - an approximation (bounding-box width of a non-rectangular room, assumed drawing scale).
    """
    def rooms_of(rtype: str) -> List[Dict[str, Any]]:
        return [r for r in rooms if r.get("room_type") == rtype]

    def width_basis(rs: List[Dict[str, Any]], key: str) -> Dict[str, Any]:
        target = min(rs, key=lambda r: min(r["width_m"], r["length_m"])) if rs else None
        rect = bool(target) and _is_axis_rectangle(target.get("polygon_points") or [])
        return {
            "basis": "measured" if rect else "estimated",
            "method": "shorter side of the axis-aligned room polygon" if rect else
                      "shorter side of the room's bounding box (room is not a simple rectangle, so this over- or under-states the clear width)",
            "layers": sorted({r.get("layer_name") for r in rs if r.get("layer_name")}),
            "source_entities": [target.get("handle")] if target and target.get("handle") else [],
            "assumptions": [f"room type '{key}' recognised from its text label"],
        }

    def area_basis(rs: List[Dict[str, Any]], key: str) -> Dict[str, Any]:
        target = min(rs, key=lambda r: r["area_sqm"]) if rs else None
        return {"basis": "measured", "method": "shoelace area of the closed room polygon",
                "layers": sorted({r.get("layer_name") for r in rs if r.get("layer_name")}),
                "source_entities": [target.get("handle")] if target and target.get("handle") else [],
                "assumptions": [f"room type '{key}' recognised from its text label"]}

    fp_explicit = footprint_info is not None
    fp = {"basis": "measured" if fp_explicit else "estimated",
          "method": "area of the enclosing building polygon" if fp_explicit else
                    "union of room polygons grown by 0.15 m to approximate wall thickness",
          "layers": [footprint_info["layer_name"]] if fp_explicit else sorted({r.get("layer_name") for r in rooms if r.get("layer_name")}),
          "source_entities": [footprint_info.get("handle")] if fp_explicit and footprint_info.get("handle") else [],
          "assumptions": []}
    plot = {"basis": "measured", "method": "shoelace area of the largest closed polyline on a boundary layer",
            "layers": [plot_info["layer_name"]] if plot_info else [],
            "source_entities": [plot_info.get("handle")] if plot_info and plot_info.get("handle") else [], "assumptions": []}
    setback_assume = "the bottom edge of the drawing is the road-facing front; setback is the bounding-box gap, not the minimum perpendicular distance"
    table: Dict[str, Dict[str, Any]] = {
        "plot_area_sqm": plot,
        "ground_coverage_sqm": fp,
        "ground_coverage_pct": {**fp, "method": "footprint area / plot area x 100", "layers": fp["layers"] + plot["layers"],
                                "source_entities": fp["source_entities"] + plot["source_entities"]},
        "floor_built_up_area_sqm": {"basis": "measured", "method": "sum of recognised room polygon areas (walls excluded)",
                                    "layers": sorted({r.get("layer_name") for r in rooms if r.get("layer_name")}),
                                    "source_entities": [r["handle"] for r in rooms if r.get("handle")][:50], "assumptions": []},
        "min_habitable_room_area_sqm": area_basis(rooms_of("bedroom"), "bedroom"),
        "min_habitable_room_width_m": width_basis(rooms_of("bedroom"), "bedroom"),
        "corridor_width_m": width_basis(rooms_of("corridor"), "corridor"),
        "staircase_width_m": width_basis(rooms_of("staircase"), "staircase"),
        "parking_spaces": {"basis": "inferred", "method": "count of objects on parking layers", "layers": [], "source_entities": [],
                           "assumptions": ["every object on a parking layer is one car space"]},
    }
    for side in ("front_setback_m", "rear_setback_m", "side_setback_left_m", "side_setback_right_m"):
        table[side] = {"basis": "inferred", "method": "gap between footprint and plot bounding boxes",
                       "layers": fp["layers"] + plot["layers"], "source_entities": fp["source_entities"] + plot["source_entities"],
                       "assumptions": [setback_assume]}

    for key, p in params.items():
        prov = dict(table.get(key) or {"basis": "inferred", "method": p.get("source") or "unknown", "layers": [],
                                       "source_entities": [], "assumptions": []})
        prov["assumptions"] = list(prov.get("assumptions") or [])
        if not is_calibrated and prov["basis"] == "measured":
            prov["basis"] = "estimated"
            prov["assumptions"].append("drawing units unknown; 1 unit assumed to be 1 metre")
        prov["extraction_method"] = p.get("source")
        prov["needs_verification"] = prov["basis"] != "measured" or float(p.get("confidence", 0)) < 0.8
        p["provenance"] = prov
