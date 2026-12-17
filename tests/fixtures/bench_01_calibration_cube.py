"""Benchmark 1 — 20mm Calibration Cube (parametric/calibration)."""

import bmesh
import bpy
from lib.blender_common import (
    assign_color_material,
    center_and_ground,
    clean_mesh,
    create_mesh_object,
    setup_mm_scene,
)

SIZE_MM = 20.0

setup_mm_scene()
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=SIZE_MM)
obj = create_mesh_object("CalibrationCube_20mm", bm)
clean_mesh(obj)
center_and_ground([obj])
assign_color_material(obj, "PETG_CoolGray", (0.70, 0.74, 0.78, 1.0))
