#!/usr/bin/env python3
"""Build a small, clearly SYNTHETIC IFC4 residence for testing the IFC parser.

Units are millimetres on purpose (common in real IFC exports) so that unit handling is tested.
Contents: 1 storey, 4 walls, 4 spaces (two bedrooms, a corridor, a staircase) with base quantities on
some and geometry only on others, 1 door with OverallWidth, 1 window, and 1 IfcRailing, which the
parser does not support (to test graceful handling).

    python scripts/generate_sample_ifc.py [output.ifc]
"""
import sys
from pathlib import Path

import ifcopenshell
import ifcopenshell.api as api

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "sample-data" / "sample_residence_synthetic.ifc"


def main() -> None:
    m = api.run("project.create_file", version="IFC4")
    project = api.run("root.create_entity", m, ifc_class="IfcProject", name="Synthetic Residence (test data)")
    length = api.run("unit.add_si_unit", m, unit_type="LENGTHUNIT", prefix="MILLI")
    area = api.run("unit.add_si_unit", m, unit_type="AREAUNIT")
    api.run("unit.assign_unit", m, units=[length, area])
    ctx = api.run("context.add_context", m, context_type="Model")
    body = api.run("context.add_context", m, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=ctx)

    site = api.run("root.create_entity", m, ifc_class="IfcSite", name="Plot")
    bldg = api.run("root.create_entity", m, ifc_class="IfcBuilding", name="House")
    storey = api.run("root.create_entity", m, ifc_class="IfcBuildingStorey", name="Ground Floor")
    api.run("aggregate.assign_object", m, relating_object=project, products=[site])
    api.run("aggregate.assign_object", m, relating_object=site, products=[bldg])
    api.run("aggregate.assign_object", m, relating_object=bldg, products=[storey])

    def place(el, x, y, z=0.0):
        import numpy as np
        mat = np.eye(4)
        mat[0][3], mat[1][3], mat[2][3] = x, y, z
        api.run("geometry.edit_object_placement", m, product=el, matrix=mat, is_si=False)

    # walls (mm): 10 m x 8 m outline, 230 mm thick, 3 m high
    for i, (x, y, length_mm, rot) in enumerate([(0, 0, 10000, 0), (0, 8000, 10000, 0), (0, 0, 8000, 90), (10000, 0, 8000, 90)]):
        w = api.run("root.create_entity", m, ifc_class="IfcWall", name=f"External wall {i + 1}")
        rep = api.run("geometry.add_wall_representation", m, context=body, length=length_mm / 1000, height=3.0, thickness=0.23)
        api.run("geometry.assign_representation", m, product=w, representation=rep)
        import numpy as np, math
        mat = np.eye(4)
        a = math.radians(rot)
        mat[0][0], mat[0][1], mat[1][0], mat[1][1] = math.cos(a), -math.sin(a), math.sin(a), math.cos(a)
        mat[0][3], mat[1][3] = x, y
        api.run("geometry.edit_object_placement", m, product=w, matrix=mat, is_si=False)
        api.run("spatial.assign_container", m, relating_structure=storey, products=[w])

    def space(name, x, y, w_mm, d_mm, with_qto):
        sp = api.run("root.create_entity", m, ifc_class="IfcSpace", name=name)
        sp.LongName = name
        prof = m.create_entity("IfcRectangleProfileDef", ProfileType="AREA", XDim=w_mm, YDim=d_mm,
                               Position=m.createIfcAxis2Placement2D(m.createIfcCartesianPoint((w_mm / 2, d_mm / 2))))
        solid = m.createIfcExtrudedAreaSolid(prof, m.createIfcAxis2Placement3D(m.createIfcCartesianPoint((0.0, 0.0, 0.0))),
                                             m.createIfcDirection((0.0, 0.0, 1.0)), 2900.0)
        rep = m.createIfcShapeRepresentation(body, "Body", "SweptSolid", [solid])
        api.run("geometry.assign_representation", m, product=sp, representation=rep)
        place(sp, x, y)
        api.run("aggregate.assign_object", m, relating_object=storey, products=[sp])
        if with_qto:
            q = api.run("pset.add_qto", m, product=sp, name="Qto_SpaceBaseQuantities")
            api.run("pset.edit_qto", m, qto=q, properties={"NetFloorArea": round(w_mm * d_mm / 1e6, 3)})
        return sp

    space("Bedroom 1", 230, 230, 3400, 3200, True)        # 10.88 sq.m, declared quantity
    space("Bedroom 2", 3800, 230, 2900, 3100, False)      # 8.99 sq.m, geometry only, 2.9 m wide
    space("Corridor", 230, 3600, 9540, 950, False)        # 0.95 m wide
    space("Staircase", 6900, 230, 1000, 2900, True)       # 1.0 m wide

    door = api.run("root.create_entity", m, ifc_class="IfcDoor", name="Main door")
    door.OverallWidth, door.OverallHeight = 900.0, 2100.0
    api.run("spatial.assign_container", m, relating_structure=storey, products=[door])
    win = api.run("root.create_entity", m, ifc_class="IfcWindow", name="Bedroom window")
    win.OverallWidth, win.OverallHeight = 1200.0, 1200.0
    api.run("spatial.assign_container", m, relating_structure=storey, products=[win])
    rail = api.run("root.create_entity", m, ifc_class="IfcRailing", name="Stair railing")
    api.run("spatial.assign_container", m, relating_structure=storey, products=[rail])

    OUT.parent.mkdir(parents=True, exist_ok=True)
    m.write(str(OUT))
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
