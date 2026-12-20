"""2D-to-3D building scene generator from parsed floor geometries and explicit/labeled parameters."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional


def generate_3d_scene(
    *,
    drawing_bounds: Dict[str, Any],
    geometries: List[Dict[str, Any]],
    detected_objects: List[Dict[str, Any]],
    rooms: List[Dict[str, Any]],
    floors: List[Dict[str, Any]],
    ifc_meshes: Optional[List[Dict[str, Any]]] = None,
    wall_height_m: Optional[float] = None,
    slab_thickness_m: Optional[float] = None,
    door_height_m: float = 2.1,
    window_sill_m: float = 0.9,
    window_height_m: float = 1.2,
    is_calibrated: bool = True,
) -> Dict[str, Any]:
    """Construct parametric 3D mesh specifications for React Three Fiber."""
    height_is_estimated = wall_height_m is None
    slab_is_estimated = slab_thickness_m is None
    eff_wall_h = wall_height_m if wall_height_m is not None else 3.0
    eff_slab_t = slab_thickness_m if slab_thickness_m is not None else 0.15

    warnings: List[str] = []
    if height_is_estimated:
        warnings.append(
            f"Wall height was not specified; using labeled estimate of {eff_wall_h:.2f} m."
        )
    if slab_is_estimated:
        warnings.append(
            f"Slab thickness was not specified; using labeled estimate of {eff_slab_t:.2f} m."
        )
    if not is_calibrated:
        warnings.append(
            "Drawing scale is not calibrated in meters; 3D dimensions reflect uncalibrated units."
        )

    # Center scene around origin for comfortable orbit & first-person exploration
    min_x = float(drawing_bounds.get("min_x", 0.0))
    max_x = float(drawing_bounds.get("max_x", 20.0))
    min_y = float(drawing_bounds.get("min_y", 0.0))
    max_y = float(drawing_bounds.get("max_y", 20.0))
    cx = (min_x + max_x) / 2.0
    cy = (min_y + max_y) / 2.0

    walls_3d: List[Dict[str, Any]] = []
    doors_3d: List[Dict[str, Any]] = []
    windows_3d: List[Dict[str, Any]] = []
    columns_3d: List[Dict[str, Any]] = []
    rooms_3d: List[Dict[str, Any]] = []
    boundaries_3d: List[Dict[str, Any]] = []

    wall_objects = [o for o in detected_objects if o.get("object_type") == "wall"]
    # Fallback to line geometries if no wall-specific objects were tagged
    if not wall_objects:
        for idx, g in enumerate(geometries):
            if g.get("entity_type") == "LINE":
                pts = g.get("coordinates", {}).get("points", [])
                if len(pts) == 2:
                    wall_objects.append({
                        "id": f"geom-{idx}",
                        "label": f"Inferred Wall {idx + 1}",
                        "geometry": {"type": "line", "points": pts},
                        "layer_name": g.get("layer_name"),
                    })

    for idx, wobj in enumerate(wall_objects):
        geom = wobj.get("geometry", {})
        pts = geom.get("points", [])
        if len(pts) < 2:
            continue
        segments = [[pts[i], pts[i + 1]] for i in range(len(pts) - 1)]
        if geom.get("type") == "polygon" and len(pts) >= 3:
            segments.append([pts[-1], pts[0]])

        for s_idx, (p1, p2) in enumerate(segments):
            x1, z1 = float(p1[0]) - cx, -(float(p1[1]) - cy)
            x2, z2 = float(p2[0]) - cx, -(float(p2[1]) - cy)
            length = math.hypot(x2 - x1, z2 - z1)
            if length < 0.15:
                continue
            angle = math.atan2(z2 - z1, x2 - x1)
            walls_3d.append({
                "id": str(wobj.get("id", f"wall-{idx}-{s_idx}")),
                "label": wobj.get("label") or f"Wall {idx + 1}",
                "center": [round((x1 + x2) / 2, 3), round(eff_wall_h / 2, 3), round((z1 + z2) / 2, 3)],
                "length": round(length, 3),
                "height": eff_wall_h,
                "thickness": 0.23,
                "rotation_y": round(-angle, 5),
                "is_estimated": height_is_estimated,
            })

    for idx, obj in enumerate(detected_objects):
        otype = obj.get("object_type")
        geom = obj.get("geometry", {})
        if otype == "door":
            center = geom.get("center") or geom.get("point")
            if not center and geom.get("points"):
                pts = geom["points"]
                center = [sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)]
            if center:
                width = float(obj.get("measurements", {}).get("door_width_m") or 0.9)
                doors_3d.append({
                    "id": str(obj.get("id", f"door-{idx}")),
                    "label": obj.get("label") or "Door",
                    "position": [round(center[0] - cx, 3), round(door_height_m / 2, 3), round(-(center[1] - cy), 3)],
                    "width": width,
                    "height": door_height_m,
                    "thickness": 0.08,
                })
        elif otype == "window":
            pts = geom.get("points")
            if pts and len(pts) >= 2:
                x1, z1 = pts[0][0] - cx, -(pts[0][1] - cy)
                x2, z2 = pts[1][0] - cx, -(pts[1][1] - cy)
                length = max(0.6, math.hypot(x2 - x1, z2 - z1))
                angle = math.atan2(z2 - z1, x2 - x1)
                windows_3d.append({
                    "id": str(obj.get("id", f"win-{idx}")),
                    "label": obj.get("label") or "Window",
                    "position": [round((x1 + x2) / 2, 3), round(window_sill_m + window_height_m / 2, 3), round((z1 + z2) / 2, 3)],
                    "width": round(length, 3),
                    "height": window_height_m,
                    "thickness": 0.14,
                    "rotation_y": round(-angle, 5),
                })
        elif otype == "column":
            center = geom.get("center") or geom.get("point")
            if center:
                columns_3d.append({
                    "id": str(obj.get("id", f"col-{idx}")),
                    "label": obj.get("label") or "Column",
                    "position": [round(center[0] - cx, 3), round(eff_wall_h / 2, 3), round(-(center[1] - cy), 3)],
                    "radius": float(geom.get("radius_m") or 0.22),
                    "height": eff_wall_h,
                })
        elif otype == "boundary" and geom.get("points"):
            pts = [[round(p[0] - cx, 3), 0.02, round(-(p[1] - cy), 3)] for p in geom["points"]]
            boundaries_3d.append({"id": str(obj.get("id", f"bnd-{idx}")), "points": pts})

    for idx, r in enumerate(rooms):
        pts = r.get("polygon_points") or []
        if len(pts) < 3:
            continue
        norm_pts = [[round(p[0] - cx, 3), round(-(p[1] - cy), 3)] for p in pts]
        rcx = r.get("centroid_x")
        rcy = r.get("centroid_y")
        rooms_3d.append({
            "id": str(r.get("id", f"room-{idx}")),
            "name": r.get("name", f"Room {idx + 1}"),
            "room_type": r.get("room_type", "unclassified"),
            "area_sqm": r.get("area_sqm"),
            "polygon_2d": norm_pts,
            "label_position": [
                round((rcx - cx) if rcx is not None else 0.0, 3),
                0.25,
                round(-(rcy - cy) if rcy is not None else 0.0, 3),
            ],
        })

    # If multiple floors configured on building, include floor elevation offsets
    floor_stack = floors or [
        {
            "floor_number": 0,
            "name": "Ground Floor",
            "elevation_m": 0.0,
            "floor_to_floor_height_m": eff_wall_h,
            "slab_thickness_m": eff_slab_t,
            "height_is_estimated": height_is_estimated,
        }
    ]

    span_w = max(8.0, max_x - min_x)
    span_d = max(8.0, max_y - min_y)

    return {
        "parameters": {
            "wall_height_m": eff_wall_h,
            "slab_thickness_m": eff_slab_t,
            "door_height_m": door_height_m,
            "window_sill_m": window_sill_m,
            "window_height_m": window_height_m,
            "height_is_estimated": height_is_estimated,
            "slab_is_estimated": slab_is_estimated,
            "is_calibrated": is_calibrated,
        },
        "warnings": warnings,
        "bounds_3d": {"width": round(span_w, 2), "depth": round(span_d, 2), "center_offset": [round(cx, 3), round(cy, 3)]},
        "floors": floor_stack,
        "walls": walls_3d,
        "doors": doors_3d,
        "windows": windows_3d,
        "columns": columns_3d,
        "rooms": rooms_3d,
        "boundaries": boundaries_3d,
        "ifc_meshes": ifc_meshes or [],
    }
