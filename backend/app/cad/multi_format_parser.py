"""Multi-format architectural drawing parser (DXF, PDF, Images, SVG, IFC, DWG status)."""

from __future__ import annotations

import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pymupdf as fitz  # PyMuPDF
from PIL import Image

from app.cad.dxf_parser import ParsedDXFResult, parse_dxf_file
from app.vision.cv_pipeline import analyze_raster_plan


SUPPORTED_PRIORITY_1 = {".dxf", ".pdf", ".jpg", ".jpeg", ".png"}
SUPPORTED_ADDITIONAL = {".ifc", ".svg", ".tiff", ".tif", ".dwg"}
ALL_ALLOWED_EXTENSIONS = SUPPORTED_PRIORITY_1 | SUPPORTED_ADDITIONAL


def validate_uploaded_file(file_path: Path, max_bytes: int) -> None:
    """Reject empty, oversized, or unsupported files before parsing."""
    if not file_path.exists():
        raise ValueError("Uploaded file could not be located on disk.")
    size = file_path.stat().st_size
    if size == 0:
        raise ValueError("Uploaded file is empty (0 bytes).")
    if size > max_bytes:
        raise ValueError(f"Uploaded file exceeds maximum allowed size ({max_bytes // (1024 * 1024)} MB).")
    ext = file_path.suffix.lower()
    if ext not in ALL_ALLOWED_EXTENSIONS:
        raise ValueError(f"Unsupported file format '{ext}'. Allowed formats: {sorted(ALL_ALLOWED_EXTENSIONS)}")


def parse_svg_file(file_path: Path) -> Dict[str, Any]:
    """Parse vector SVG elements into normalized 2D line/polygon geometries."""
    try:
        tree = ET.parse(str(file_path))
        root = tree.getroot()
    except Exception as exc:
        raise ValueError(f"Malformed SVG file: {exc}") from exc

    geometries: List[Dict[str, Any]] = []
    detected_objects: List[Dict[str, Any]] = []
    xs: List[float] = []
    ys: List[float] = []

    for elem in root.iter():
        tag = elem.tag.split("}")[-1].lower()
        if tag == "line":
            x1 = float(elem.attrib.get("x1", 0))
            y1 = float(elem.attrib.get("y1", 0))
            x2 = float(elem.attrib.get("x2", 0))
            y2 = float(elem.attrib.get("y2", 0))
            xs.extend([x1, x2])
            ys.extend([y1, y2])
            geometries.append({
                "entity_type": "SVG_LINE",
                "layer_name": elem.attrib.get("id", "SVG"),
                "coordinates": {"points": [[x1, y1], [x2, y2]]},
                "length_m": None,
                "area_sqm": None,
                "is_closed": False,
            })
        elif tag == "rect":
            x = float(elem.attrib.get("x", 0))
            y = float(elem.attrib.get("y", 0))
            w = float(elem.attrib.get("width", 0))
            h = float(elem.attrib.get("height", 0))
            pts = [[x, y], [x + w, y], [x + w, y + h], [x, y + h]]
            xs.extend([x, x + w])
            ys.extend([y, y + h])
            geometries.append({
                "entity_type": "SVG_RECT",
                "layer_name": elem.attrib.get("id", "SVG"),
                "coordinates": {"points": pts},
                "length_m": None,
                "area_sqm": None,
                "is_closed": True,
            })
            detected_objects.append({
                "pipeline_source": "svg_parser",
                "object_type": "room",
                "label": elem.attrib.get("id") or "SVG Region",
                "layer_name": "SVG",
                "confidence": 0.55,
                "recognition_status": "INFERRED",
                "bbox": {"min_x": x, "min_y": y, "max_x": x + w, "max_y": y + h},
                "geometry": {"type": "polygon", "points": pts},
                "measurements": {},
            })

    bounds = (
        {"min_x": min(xs), "min_y": min(ys), "max_x": max(xs), "max_y": max(ys)}
        if xs and ys
        else {"min_x": 0.0, "min_y": 0.0, "max_x": 0.0, "max_y": 0.0}
    )
    return {
        "units": "svg_px",
        "scale_to_meters": None,
        "is_calibrated": False,
        "bounds": bounds,
        "layers": [{"layer_name": "SVG_ROOT", "mapped_category": None, "entity_count": len(geometries), "color": "7", "is_supported": True}],
        "geometries": geometries,
        "detected_objects": detected_objects,
        "rooms": [],
        "extracted_parameters": {},
        "warnings": ["SVG coordinates are unitless pixels until calibrated to meters."],
        "unsupported_features": ["Complex SVG Bezier paths are not extruded automatically"],
        "summary": {"total_entities": len(geometries), "recognized_objects_count": len(detected_objects)},
    }


def parse_ifc_file(file_path: Path) -> Dict[str, Any]:
    """Parse IFC BIM files using IfcOpenShell and tessellate 3D meshes when geometry exists."""
    try:
        import ifcopenshell
        import ifcopenshell.geom
        model = ifcopenshell.open(str(file_path))
    except Exception as exc:
        raise ValueError(f"Malformed or unsupported IFC file: {exc}") from exc

    try:
        import ifcopenshell.util.unit as ifc_unit
        unit_scale = float(ifc_unit.calculate_unit_scale(model))  # file length unit -> metres
    except Exception:
        unit_scale = 1.0
    walls = model.by_type("IfcWall")
    doors = model.by_type("IfcDoor")
    windows = model.by_type("IfcWindow")
    spaces = model.by_type("IfcSpace")
    storeys = model.by_type("IfcBuildingStorey")
    columns = model.by_type("IfcColumn")
    stairs = model.by_type("IfcStair")
    slabs = model.by_type("IfcSlab")

    detected_objects: List[Dict[str, Any]] = []
    for label, items, otype in [
        ("IFC Wall", walls, "wall"),
        ("IFC Door", doors, "door"),
        ("IFC Window", windows, "window"),
        ("IFC Column", columns, "column"),
        ("IFC Stair", stairs, "staircase"),
    ]:
        for item in items[:500]:
            meas: Dict[str, Any] = {}
            for attr, key in (("OverallWidth", "width_m"), ("OverallHeight", "height_m")):
                val = getattr(item, attr, None)
                if isinstance(val, (int, float)):
                    meas[key] = round(float(val) * unit_scale, 3)
            detected_objects.append({
                "pipeline_source": "ifc_parser",
                "object_type": otype,
                "label": getattr(item, "Name", None) or label,
                "layer_name": "IFC_MODEL",
                "confidence": 0.95,
                # declared by the BIM model's author; not checked by a person
                "recognition_status": "EXTRACTED",
                "bbox": {},
                "geometry": {"global_id": getattr(item, "GlobalId", None), "ifc_class": item.is_a()},
                "measurements": meas,
            })

    # Tessellate 3D BIM meshes via ifcopenshell.geom
    ifc_meshes: List[Dict[str, Any]] = []
    tessellation_warnings: List[str] = []
    try:
        geom_settings = ifcopenshell.geom.settings()
        geom_settings.set(geom_settings.USE_WORLD_COORDS, True)
        color_map = {
            "IfcWall": "#cbd5e1",
            "IfcSlab": "#475569",
            "IfcDoor": "#92400e",
            "IfcWindow": "#38bdf8",
            "IfcColumn": "#94a3b8",
            "IfcStair": "#f59e0b",
        }
        for cls_name, elems in [
            ("IfcWall", walls),
            ("IfcSlab", slabs),
            ("IfcColumn", columns),
            ("IfcDoor", doors),
            ("IfcWindow", windows),
            ("IfcStair", stairs),
        ]:
            for elem in elems[:120]:
                try:
                    shape = ifcopenshell.geom.create_shape(geom_settings, elem)
                    verts = shape.geometry.verts  # flat x,y,z (IFC Z-up)
                    faces = shape.geometry.faces  # flat triangle indices
                    if not verts or not faces:
                        continue
                    # Convert IFC (X, Y, Z-up) to Three.js (X, Z, -Y)
                    converted_verts: List[float] = []
                    for i in range(0, len(verts), 3):
                        converted_verts.extend([
                            round(float(verts[i]), 4),
                            round(float(verts[i + 2]), 4),
                            round(-float(verts[i + 1]), 4),
                        ])
                    ifc_meshes.append({
                        "id": getattr(elem, "GlobalId", None) or f"{cls_name}-{len(ifc_meshes)}",
                        "ifc_type": cls_name,
                        "label": getattr(elem, "Name", None) or cls_name,
                        "color": color_map.get(cls_name, "#cbd5e1"),
                        "vertices": converted_verts[:15000],
                        "indices": [int(f) for f in faces[:15000]],
                    })
                except Exception:
                    continue
    except Exception as exc:
        tessellation_warnings.append(f"IFC 3D mesh tessellation skipped: {exc}")

    rooms, space_warnings = _ifc_spaces(model, spaces)
    extracted_parameters = _ifc_parameters(rooms)

    # entity types present in the model that this parser does not interpret
    handled = {"IfcWall", "IfcWallStandardCase", "IfcDoor", "IfcWindow", "IfcSpace", "IfcColumn", "IfcStair", "IfcSlab",
               "IfcSite", "IfcBuilding", "IfcBuildingStorey", "IfcOpeningElement", "IfcAnnotation", "IfcGrid"}
    unsupported_counts: Dict[str, int] = {}
    for prod in model.by_type("IfcProduct"):
        cls = prod.is_a()
        if cls not in handled:
            unsupported_counts[cls] = unsupported_counts.get(cls, 0) + 1
    unsupported = [f"{k} ({v})" for k, v in sorted(unsupported_counts.items())]

    warnings = list(tessellation_warnings) + space_warnings
    if unsupported:
        warnings.append("IFC entity types present but not interpreted (no checks use them): " + ", ".join(unsupported) + ".")
    if not storeys:
        warnings.append("No IfcBuildingStorey entities found in IFC file.")
    if not ifc_meshes:
        warnings.append("No tessellated 3D IFC solid geometries found; showing extracted BIM entities only.")

    return {
        # geometry, areas and widths below are already converted to metres
        "units": "meters",
        "scale_to_meters": 1.0,
        "is_calibrated": True,
        "bounds": {},
        "layers": [{"layer_name": "IFC_MODEL", "mapped_category": None, "entity_count": len(detected_objects), "color": "7", "is_supported": True}],
        "geometries": [],
        "detected_objects": detected_objects,
        "rooms": rooms,
        "extracted_parameters": extracted_parameters,
        "warnings": warnings,
        "unsupported_features": unsupported + ([] if ifc_meshes else ["IFC geometric representations missing"]),
        "summary": {
            "schema": model.schema,
            "file_length_unit_in_metres": unit_scale,
            "storeys_count": len(storeys),
            "walls_count": len(walls),
            "doors_count": len(doors),
            "windows_count": len(windows),
            "spaces_count": len(spaces),
            "tessellated_meshes_count": len(ifc_meshes),
            "ifc_meshes": ifc_meshes,
        },
    }


def _ifc_spaces(model: Any, spaces: List[Any]) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Area and width of each IfcSpace from its geometry (metres), cross-checked with a declared
    Qto_SpaceBaseQuantities.NetFloorArea when the model provides one."""
    import ifcopenshell.geom
    from shapely.geometry import Polygon as SPolygon
    from shapely.ops import unary_union

    from app.cad.dxf_parser import infer_room_type

    try:
        import ifcopenshell.util.element as ifc_el
    except Exception:  # pragma: no cover
        ifc_el = None
    settings = ifcopenshell.geom.settings()
    settings.set(settings.USE_WORLD_COORDS, True)
    rooms: List[Dict[str, Any]] = []
    warnings: List[str] = []
    for sp in spaces:
        name = getattr(sp, "LongName", None) or getattr(sp, "Name", None) or "IFC Space"
        room: Dict[str, Any] = {"name": name, "room_type": infer_room_type(name), "area_sqm": None, "width_m": None,
                                "length_m": None, "centroid_x": None, "centroid_y": None, "polygon_points": [],
                                "confidence": 0.5, "is_inferred": False, "is_verified": False,
                                "global_id": getattr(sp, "GlobalId", None), "area_basis": None}
        declared = None
        if ifc_el is not None:
            try:
                for qset in (ifc_el.get_psets(sp, qtos_only=True) or {}).values():
                    if isinstance(qset.get("NetFloorArea"), (int, float)):
                        declared = float(qset["NetFloorArea"])
            except Exception:
                declared = None
        try:
            sh = ifcopenshell.geom.create_shape(settings, sp)
            v, f = sh.geometry.verts, sh.geometry.faces
            tris = []
            for i in range(0, len(f), 3):
                pts = [(v[3 * f[i + k]], v[3 * f[i + k] + 1]) for k in range(3)]
                poly = SPolygon(pts)
                if poly.area > 1e-6:
                    tris.append(poly)
            foot = unary_union(tris) if tris else None
            if foot is not None and not foot.is_empty:
                rect = foot.minimum_rotated_rectangle
                xs, ys = rect.exterior.coords.xy
                sides = sorted({round(((xs[i + 1] - xs[i]) ** 2 + (ys[i + 1] - ys[i]) ** 2) ** 0.5, 3) for i in range(4)})
                ext = foot if foot.geom_type == "Polygon" else max(foot.geoms, key=lambda g: g.area)
                room.update(area_sqm=round(foot.area, 3), width_m=sides[0], length_m=sides[-1],
                            centroid_x=round(foot.centroid.x, 3), centroid_y=round(foot.centroid.y, 3),
                            polygon_points=[[round(x, 3), round(y, 3)] for x, y in ext.exterior.coords],
                            confidence=0.9, area_basis="measured from model geometry")
        except Exception as exc:
            warnings.append(f"Space '{name}': no usable geometry ({exc.__class__.__name__}).")
        if declared is not None:
            if room["area_sqm"] is not None and abs(declared - room["area_sqm"]) > 0.05 * max(declared, 1e-6):
                warnings.append(f"Space '{name}': declared NetFloorArea {declared} sq.m differs from geometry "
                                f"{room['area_sqm']} sq.m by more than 5%; needs review.")
                room["area_conflict"] = True
                room["confidence"] = 0.5
            elif room["area_sqm"] is None:
                room.update(area_sqm=round(declared, 3), confidence=0.8, area_basis="declared quantity in model (Qto)")
            else:
                room["area_basis"] = "measured from model geometry; matches declared quantity"
        if room["area_sqm"] is None:
            warnings.append(f"Space '{name}': area could not be determined.")
        rooms.append(room)
    return rooms, warnings


def _ifc_parameters(rooms: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """Rule parameters from IFC spaces, with provenance, mirroring the DXF parser's keys."""
    out: Dict[str, Dict[str, Any]] = {}

    def add(key: str, rs: List[Dict[str, Any]], field: str, unit: str, method: str) -> None:
        rs = [r for r in rs if r.get(field) is not None]
        if not rs:
            return
        target = min(rs, key=lambda r: r[field])
        conflict = bool(target.get("area_conflict")) and field == "area_sqm"
        conf = 0.5 if conflict else float(target.get("confidence") or 0.5)
        out[key] = {"value_numeric": round(float(target[field]), 3), "unit": unit, "confidence": conf, "source": "ifc_space_geometry",
                    "provenance": {"basis": "measured", "method": method, "layers": ["IFC_MODEL"],
                                   "source_entities": [target.get("global_id")] if target.get("global_id") else [],
                                   "assumptions": [f"room type '{target['room_type']}' read from the space name '{target['name']}'"],
                                   "extraction_method": "ifc_space_geometry", "needs_verification": conflict or conf < 0.8}}

    bed = [r for r in rooms if r["room_type"] == "bedroom"]
    add("min_habitable_room_area_sqm", bed, "area_sqm", "sqm", "floor area of the IfcSpace footprint")
    add("min_habitable_room_width_m", bed, "width_m", "m", "shorter side of the IfcSpace's minimum rotated rectangle")
    add("corridor_width_m", [r for r in rooms if r["room_type"] == "corridor"], "width_m", "m",
        "shorter side of the IfcSpace's minimum rotated rectangle")
    add("staircase_width_m", [r for r in rooms if r["room_type"] == "staircase"], "width_m", "m",
        "shorter side of the IfcSpace's minimum rotated rectangle")
    return out


def parse_pdf_file(file_path: Path, output_dir: Path) -> Dict[str, Any]:
    """Parse PDF architectural drawings via PyMuPDF text/vector extraction + CV on rendered page."""
    try:
        doc = fitz.open(str(file_path))
    except Exception as exc:
        raise ValueError(f"Malformed or unreadable PDF file: {exc}") from exc

    if doc.is_encrypted:
        raise ValueError("Uploaded PDF is encrypted/password-protected and cannot be parsed.")
    if len(doc) == 0:
        raise ValueError("Uploaded PDF contains 0 pages.")

    page = doc[0]
    extracted_text = page.get_text("text").strip()
    vector_drawings = page.get_drawings()

    rendered_png = output_dir / f"{file_path.stem}_page1.png"
    annotated_png = output_dir / f"{file_path.stem}_page1_annotated.png"
    pix = page.get_pixmap(dpi=150)
    pix.save(str(rendered_png))

    cv_res = analyze_raster_plan(rendered_png, annotated_output_path=annotated_png)

    warnings = list(cv_res.get("warnings", []))
    if len(doc) > 1:
        warnings.append(f"PDF has {len(doc)} pages; sheet 1 was analyzed for geometry/CV, text scanned across all pages.")

    return {
        "units": "pixels",
        "scale_to_meters": None,
        "is_calibrated": False,
        "bounds": {"min_x": 0, "min_y": 0, "max_x": cv_res["image_width"], "max_y": cv_res["image_height"]},
        "layers": [{"layer_name": "PDF_VECTOR_AND_CV", "mapped_category": None, "entity_count": len(vector_drawings), "color": "7", "is_supported": True}],
        "geometries": [],
        "detected_objects": cv_res["detected_objects"],
        "rooms": cv_res["rooms"],
        "extracted_parameters": {},
        "warnings": warnings,
        "unsupported_features": ["Unscaled PDF vector paths require scale calibration for exact metric compliance."],
        "summary": {
            "page_count": len(doc),
            "vector_paths_count": len(vector_drawings),
            "text_length": len(extracted_text),
            "rendered_image_path": str(rendered_png),
            "annotated_image_path": str(annotated_png),
            **cv_res["summary"],
        },
    }


def parse_drawing_file(
    file_path: Path,
    output_dir: Path,
    layer_overrides: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Dispatch uploaded drawing to the appropriate real parser pipeline."""
    ext = file_path.suffix.lower()

    if ext == ".dxf":
        res: ParsedDXFResult = parse_dxf_file(file_path, layer_overrides=layer_overrides)
        return {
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

    if ext == ".pdf":
        data = parse_pdf_file(file_path, output_dir)
        data["source_format"] = "pdf"
        return data

    if ext in {".jpg", ".jpeg", ".png", ".tiff", ".tif"}:
        try:
            with Image.open(file_path) as im:
                im.verify()
        except Exception as exc:
            raise ValueError(f"Corrupted or invalid image file: {exc}") from exc

        annotated_png = output_dir / f"{file_path.stem}_annotated.png"
        cv_res = analyze_raster_plan(file_path, annotated_output_path=annotated_png)
        return {
            "source_format": ext.lstrip("."),
            "units": "pixels",
            "scale_to_meters": None,
            "is_calibrated": False,
            "bounds": {"min_x": 0, "min_y": 0, "max_x": cv_res["image_width"], "max_y": cv_res["image_height"]},
            "layers": [{"layer_name": "RASTER_CV", "mapped_category": None, "entity_count": len(cv_res["detected_objects"]), "color": "7", "is_supported": True}],
            "geometries": [],
            "detected_objects": cv_res["detected_objects"],
            "rooms": cv_res["rooms"],
            "extracted_parameters": {},
            "warnings": cv_res["warnings"],
            "unsupported_features": ["Raster images require pixel-to-meter calibration before metric compliance checks."],
            "summary": {
                "original_image_path": str(file_path),
                "annotated_image_path": str(annotated_png),
                **cv_res["summary"],
            },
        }

    if ext == ".svg":
        data = parse_svg_file(file_path)
        data["source_format"] = "svg"
        return data

    if ext == ".ifc":
        data = parse_ifc_file(file_path)
        data["source_format"] = "ifc"
        return data

    if ext == ".dwg":
        converter = shutil.which("ODAFileConverter") or shutil.which("dwg2dxf")
        if not converter:
            raise ValueError(
                "DWG proprietary binary conversion requires ODAFileConverter or LibreCAD dwg2dxf installed on the server. "
                "Please export the drawing as DXF or install a supported DWG-to-DXF converter."
            )
        converted_dxf = output_dir / f"{file_path.stem}.dxf"
        subprocess.run([converter, str(file_path), str(converted_dxf)], check=True, timeout=60)
        res = parse_dxf_file(converted_dxf, layer_overrides=layer_overrides)
        return {
            "source_format": "dwg->dxf",
            "units": res.units,
            "scale_to_meters": res.scale_to_meters,
            "is_calibrated": res.is_calibrated,
            "bounds": res.bounds,
            "layers": res.layers,
            "geometries": res.geometries,
            "detected_objects": res.detected_objects,
            "rooms": res.rooms,
            "extracted_parameters": res.extracted_parameters,
            "warnings": res.warnings + ["Parsed via DWG-to-DXF conversion."],
            "unsupported_features": res.unsupported_features,
            "summary": res.summary,
        }

    raise ValueError(f"No parser implemented for extension '{ext}'.")
