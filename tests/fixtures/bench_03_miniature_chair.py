"""Benchmark 3 — Hard-Surface Miniature Chair (structural multi-member CSG)."""

import bmesh
import bpy
from mathutils import Matrix

from lib.blender_common import (
    add_corner_brace,
    assign_color_material,
    boolean_op,
    center_and_ground,
    clean_mesh,
    create_mesh_object,
    setup_mm_scene,
)

WIDTH_MM = 32.0
DEPTH_MM = 32.0
SEAT_Z_MM = 20.0
SEAT_THICK_MM = 4.0
TOTAL_HEIGHT_MM = 56.0
LEG_MM = 4.0
OVERLAP = 0.4


def _box(name: str, sx: float, sy: float, sz: float, cx: float, cy: float, cz: float):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, verts=bm.verts, vec=(sx, sy, sz))
    bmesh.ops.translate(bm, verts=bm.verts, vec=(cx, cy, cz))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return create_mesh_object(name, bm)


setup_mm_scene()

# Primary seat slab
chair = _box("Miniature_Chair", WIDTH_MM, DEPTH_MM, SEAT_THICK_MM, 0.0, 0.0, SEAT_Z_MM + SEAT_THICK_MM * 0.5)

half_x = WIDTH_MM * 0.5 - LEG_MM * 0.5
half_y = DEPTH_MM * 0.5 - LEG_MM * 0.5

# Front legs (from Z=0 to Z=SEAT_Z_MM + OVERLAP)
front_leg_h = SEAT_Z_MM + OVERLAP
for sx_sign in (-1.0, 1.0):
    leg = _box("FrontLeg", LEG_MM, LEG_MM, front_leg_h, sx_sign * half_x, -half_y, front_leg_h * 0.5)
    boolean_op(chair, leg, operation="UNION", solver="EXACT", remove_cutter=True)

# Rear full-height legs/backrest stiles (from Z=0 to Z=TOTAL_HEIGHT_MM)
for sx_sign in (-1.0, 1.0):
    stile = _box("RearStile", LEG_MM, LEG_MM, TOTAL_HEIGHT_MM, sx_sign * half_x, half_y, TOTAL_HEIGHT_MM * 0.5)
    boolean_op(chair, stile, operation="UNION", solver="EXACT", remove_cutter=True)

# Two backrest horizontal rails connecting rear stiles
rail_w = WIDTH_MM - LEG_MM + OVERLAP * 2.0
for rail_z in (38.0, TOTAL_HEIGHT_MM - 3.0):
    rail = _box("BackRail", rail_w, LEG_MM * 0.85, 6.0, 0.0, half_y, rail_z)
    boolean_op(chair, rail, operation="UNION", solver="EXACT", remove_cutter=True)

# Lower side stretchers for stiffness
stretcher_y = DEPTH_MM - LEG_MM + OVERLAP * 2.0
for sx_sign in (-1.0, 1.0):
    st = _box("SideStretcher", LEG_MM * 0.75, stretcher_y, 3.5, sx_sign * half_x, 0.0, 8.0)
    boolean_op(chair, st, operation="UNION", solver="EXACT", remove_cutter=True)

# Preserve the unbraced case as an overhang-warning control.
if globals().get("INUT_SPEC", {}).get("corner_braces"):
    for sx in (-1, 1):
        for sy in (-1, 1):
            post = (sx * half_x, sy * half_y)
            add_corner_brace(chair, foot_xy=post, top_z=SEAT_Z_MM, width=3.8,
                             reach_xy=(-sx*11.6, -sy*11.6), rise=12.0)
            add_corner_brace(chair, foot_xy=post, top_z=6.25, width=2.8,
                             reach_xy=(0, -sy*5), rise=5.5)
        for z in (35, 50):
            add_corner_brace(chair, foot_xy=(sx * half_x, half_y), top_z=z,
                             width=3.2, reach_xy=(-sx*8, 0), rise=8.5)

chair.name = "HardSurface_Miniature_Chair"
clean_mesh(chair)
center_and_ground([chair])
assign_color_material(chair, "PETG_SlateBlue", (0.28, 0.42, 0.62, 1.0))
