"""Benchmark 5 — Parametric Plate with Through-Hole (60 x 40 x 4 mm, 12 mm bore)."""

import math

import bmesh
from mathutils import Matrix, Vector

from lib.blender_common import (
    assign_color_material,
    boolean_op,
    center_and_ground,
    clean_mesh,
    create_mesh_object,
    setup_mm_scene,
)

WIDTH_MM = 60.0
DEPTH_MM = 40.0
THICKNESS_MM = 4.0
CORNER_RADIUS_MM = 4.0
HOLE_DIAMETER_MM = 12.0

assert HOLE_DIAMETER_MM < min(WIDTH_MM, DEPTH_MM) - 6.0, "Insufficient wall margin around through-hole."
assert THICKNESS_MM >= 1.2, "Plate thickness below PETG 3-perimeter floor."

setup_mm_scene()

r = min(CORNER_RADIUS_MM, WIDTH_MM * 0.4, DEPTH_MM * 0.4)
hx = WIDTH_MM * 0.5 - r
hy = DEPTH_MM * 0.5 - r
corners = [
    (hx, hy, 0.0, math.pi * 0.5),
    (-hx, hy, math.pi * 0.5, math.pi),
    (-hx, -hy, math.pi, math.pi * 1.5),
    (hx, -hy, math.pi * 1.5, math.pi * 2.0),
]
pts = []
for cx, cy, a0, a1 in corners:
    for i in range(12):
        ang = a0 + (a1 - a0) * (i / 12.0)
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))

bm = bmesh.new()
bottom_verts = [bm.verts.new((x, y, 0.0)) for x, y in pts]
face = bm.faces.new(bottom_verts)
ret = bmesh.ops.extrude_face_region(bm, geom=[face])
top_verts = [g for g in ret["geom"] if isinstance(g, bmesh.types.BMVert)]
bmesh.ops.translate(bm, verts=top_verts, vec=Vector((0.0, 0.0, THICKNESS_MM)))
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
plate = create_mesh_object("Parametric_Plate_With_Hole", bm)

bm_hole = bmesh.new()
bmesh.ops.create_cone(
    bm_hole,
    cap_ends=True,
    cap_tris=False,
    segments=64,
    radius1=HOLE_DIAMETER_MM * 0.5,
    radius2=HOLE_DIAMETER_MM * 0.5,
    depth=THICKNESS_MM + 6.0,
    matrix=Matrix.Translation((0.0, 0.0, THICKNESS_MM * 0.5)),
)
cutter = create_mesh_object("_ThroughHoleCutter", bm_hole)
boolean_op(plate, cutter, operation="DIFFERENCE", solver="EXACT", remove_cutter=True)

clean_mesh(plate)
center_and_ground([plate])
assign_color_material(plate, "PETG_DarkCharcoal", (0.22, 0.24, 0.27, 1.0))
