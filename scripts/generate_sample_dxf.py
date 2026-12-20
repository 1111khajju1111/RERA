"""Generate deterministic sample architectural DXF plans for testing and guided demo."""

from __future__ import annotations

from pathlib import Path

import ezdxf


def create_compliant_dxf(output_path: Path) -> None:
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 6  # Meters
    msp = doc.modelspace()

    for layer, color in [
        ("SITE_BOUNDARY", 3),
        ("A-WALL", 7),
        ("A-DOOR", 1),
        ("A-GLAZ", 4),
        ("A-AREA", 2),
        ("A-PARK", 5),
        ("A-ANNO-TEXT", 7),
    ]:
        if layer not in doc.layers:
            doc.layers.add(layer, color=color)

    # Plot boundary: 20m x 24m = 480 sqm
    msp.add_lwpolyline([(0, 0), (20, 0), (20, 24), (0, 24)], close=True, dxfattribs={"layer": "SITE_BOUNDARY"})

    # Building footprint: X from 3.5 to 16.5 (13m wide), Y from 5.0 to 20.0 (15m deep)
    # Front setback (Y=0 to 5.0) = 5.0m (>= 4.5m PASS)
    # Rear setback (Y=20.0 to 24.0) = 4.0m (>= 3.0m PASS)
    # Left setback = 3.5m, Right setback = 3.5m (>= 3.0m PASS)
    msp.add_lwpolyline([(3.5, 5.0), (16.5, 5.0), (16.5, 20.0), (3.5, 20.0)], close=True, dxfattribs={"layer": "A-WALL"})

    # Rooms inside building
    rooms = [
        ("Living Hall", (3.5, 5.0, 10.5, 11.5)),
        ("Kitchen", (10.5, 5.0, 16.5, 10.0)),
        ("Corridor", (3.5, 11.5, 16.5, 13.0)),      # 1.5m wide >= 1.2m PASS
        ("Master Bedroom", (3.5, 13.0, 8.5, 20.0)), # 5.0 x 7.0 = 35 sqm >= 9.5 sqm PASS
        ("Bedroom 2", (8.5, 13.0, 13.0, 17.5)),     # 4.5 x 4.5 = 20.25 sqm PASS
        ("Bathroom", (13.0, 13.0, 16.5, 16.5)),
        ("Staircase", (13.0, 16.5, 16.5, 20.0)),    # 3.5 x 3.5 >= 1.2m PASS
    ]
    for name, (x1, y1, x2, y2) in rooms:
        msp.add_lwpolyline([(x1, y1), (x2, y1), (x2, y2), (x1, y2)], close=True, dxfattribs={"layer": "A-WALL"})
        msp.add_text(name, dxfattribs={"layer": "A-ANNO-TEXT", "height": 0.35}).set_placement(((x1 + x2) / 2 - 1.0, (y1 + y2) / 2))

    # Doors & Windows
    msp.add_arc(center=(6.5, 5.0), radius=1.0, start_angle=0, end_angle=90, dxfattribs={"layer": "A-DOOR"})
    msp.add_arc(center=(6.0, 13.0), radius=0.9, start_angle=0, end_angle=90, dxfattribs={"layer": "A-DOOR"})
    msp.add_line((4.5, 5.0), (6.0, 5.0), dxfattribs={"layer": "A-GLAZ"})
    msp.add_line((11.5, 5.0), (13.5, 5.0), dxfattribs={"layer": "A-GLAZ"})

    # 2 Parking spaces in front margin
    msp.add_lwpolyline([(1.0, 0.5), (3.5, 0.5), (3.5, 4.5), (1.0, 4.5)], close=True, dxfattribs={"layer": "A-PARK"})
    msp.add_lwpolyline([(16.5, 0.5), (19.0, 0.5), (19.0, 4.5), (16.5, 4.5)], close=True, dxfattribs={"layer": "A-PARK"})

    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(str(output_path))


def create_noncompliant_dxf(output_path: Path) -> None:
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 6  # Meters
    msp = doc.modelspace()

    for layer, color in [
        ("SITE_BOUNDARY", 3),
        ("A-WALL", 7),
        ("A-DOOR", 1),
        ("A-PARK", 5),
        ("A-ANNO-TEXT", 7),
    ]:
        if layer not in doc.layers:
            doc.layers.add(layer, color=color)

    # Plot: 18m x 16m = 288 sqm
    msp.add_lwpolyline([(0, 0), (18, 0), (18, 16), (0, 16)], close=True, dxfattribs={"layer": "SITE_BOUNDARY"})

    # Violation footprint: front setback 2.0m (< 4.5m FAIL), left 1.5m (< 3.0m FAIL), right 1.5m (< 3.0m FAIL), rear 2.0m (< 3.0m FAIL)
    # Coverage = 15 x 12 = 180 sqm / 288 = 62.5% (> 50% FAIL)
    msp.add_lwpolyline([(1.5, 2.0), (16.5, 2.0), (16.5, 14.0), (1.5, 14.0)], close=True, dxfattribs={"layer": "A-WALL"})

    rooms = [
        ("Living Hall", (1.5, 2.0, 9.0, 7.0)),
        ("Kitchen", (9.0, 2.0, 16.5, 7.0)),
        ("Corridor", (1.5, 7.0, 16.5, 7.9)),   # 0.9m wide (< 1.2m FAIL)
        ("Small Bedroom", (1.5, 7.9, 4.5, 10.4)), # 3.0 x 2.5 = 7.5 sqm (< 9.5 sqm FAIL)
        ("Master Bedroom", (4.5, 7.9, 11.5, 14.0)),
        ("Staircase", (11.5, 7.9, 12.5, 14.0)), # 1.0m wide (< 1.2m FAIL)
    ]
    for name, (x1, y1, x2, y2) in rooms:
        msp.add_lwpolyline([(x1, y1), (x2, y1), (x2, y2), (x1, y2)], close=True, dxfattribs={"layer": "A-WALL"})
        msp.add_text(name, dxfattribs={"layer": "A-ANNO-TEXT", "height": 0.3}).set_placement(((x1 + x2) / 2 - 0.9, (y1 + y2) / 2))

    # Only 1 parking bay (< 2 FAIL)
    msp.add_lwpolyline([(0.5, 0.2), (2.8, 0.2), (2.8, 1.8), (0.5, 1.8)], close=True, dxfattribs={"layer": "A-PARK"})

    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(str(output_path))


def create_unitless_dxf(output_path: Path) -> None:
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 0  # Unitless
    msp = doc.modelspace()
    doc.layers.add("WALLS", color=7)
    msp.add_lwpolyline([(0, 0), (10, 0), (10, 8), (0, 8)], close=True, dxfattribs={"layer": "WALLS"})
    msp.add_text("Room A", dxfattribs={"layer": "WALLS", "height": 0.3}).set_placement((4, 4))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(str(output_path))


if __name__ == "__main__":
    base = Path(__file__).resolve().parents[1] / "sample-data"
    create_compliant_dxf(base / "sample_compliant_residence.dxf")
    create_noncompliant_dxf(base / "sample_noncompliant_residence.dxf")
    create_unitless_dxf(base / "sample_unitless_plan.dxf")
    print(f"Generated sample DXFs in {base}")
