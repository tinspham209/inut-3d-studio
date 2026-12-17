"""Benchmark 2 — 50mm Layered Relief Keychain with closed SVG contour and keyring hole."""

from pathlib import Path
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

from lib.blender_common import (
    assign_color_material,
    boolean_op,
    center_and_ground,
    clean_mesh,
    create_mesh_object,
    import_svg_extruded,
    setup_mm_scene,
)

WIDTH_MM = 50.0
DEPTH_MM = 28.0
BASE_THICKNESS_MM = 3.0
RELIEF_HEIGHT_MM = 1.2
CORNER_RADIUS_MM = 6.0
HOLE_DIAMETER_MM = 5.0
HOLE_OFFSET_X_MM = -18.5
SVG_FIXTURE = Path(__file__).resolve().parent / "keychain_emblem.svg"
if not SVG_FIXTURE.is_file():
    proj_root = Path(globals().get("INUT_PROJECT_ROOT", Path.cwd()))
    SVG_FIXTURE = proj_root / "tests" / "fixtures" / "keychain_emblem.svg"


def _make_rounded_rect_plate(width: float, depth: float, thickness: float, radius: float, segs_per_corner: int = 12):
    r = min(radius, width * 0.45, depth * 0.45)
    hx = width * 0.5 - r
    hy = depth * 0.5 - r
    corners = [
        (hx, hy, 0.0, math.pi * 0.5),
        (-hx, hy, math.pi * 0.5, math.pi),
        (-hx, -hy, math.pi, math.pi * 1.5),
        (hx, -hy, math.pi * 1.5, math.pi * 2.0),
    ]
    pts = []
    for cx, cy, a0, a1 in corners:
        for i in range(segs_per_corner):
            ang = a0 + (a1 - a0) * (i / segs_per_corner)
            pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))

    bm = bmesh.new()
    bottom_verts = [bm.verts.new((x, y, 0.0)) for x, y in pts]
    face = bm.faces.new(bottom_verts)
    ret = bmesh.ops.extrude_face_region(bm, geom=[face])
    top_verts = [g for g in ret["geom"] if isinstance(g, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=top_verts, vec=Vector((0.0, 0.0, thickness)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return create_mesh_object("Keychain_Base", bm)


setup_mm_scene()
base = _make_rounded_rect_plate(WIDTH_MM, DEPTH_MM, BASE_THICKNESS_MM, CORNER_RADIUS_MM)

# Import exact closed SVG contour and extrude as raised relief layer slightly embedded into base
relief = import_svg_extruded(
    SVG_FIXTURE,
    target_width_mm=26.0,
    extrude_height_mm=RELIEF_HEIGHT_MM + 0.3,
    z_offset_mm=BASE_THICKNESS_MM - 0.3,
    name="SVG_Relief_Layer",
)
# Shift relief slightly +X to balance the keyring hole on the -X side
relief.location.x = 5.5
bpy.context.view_layer.update()
boolean_op(base, relief, operation="UNION", solver="EXACT", remove_cutter=True)

# Punch keyring through-hole cleanly using oversized exact cylinder cutter
bm_hole = bmesh.new()
bmesh.ops.create_cone(
    bm_hole,
    cap_ends=True,
    cap_tris=False,
    segments=48,
    radius1=HOLE_DIAMETER_MM * 0.5,
    radius2=HOLE_DIAMETER_MM * 0.5,
    depth=BASE_THICKNESS_MM + RELIEF_HEIGHT_MM + 6.0,
    matrix=Matrix.Translation((HOLE_OFFSET_X_MM, 0.0, (BASE_THICKNESS_MM + RELIEF_HEIGHT_MM) * 0.5)),
)
cutter = create_mesh_object("_HoleCutter", bm_hole)
boolean_op(base, cutter, operation="DIFFERENCE", solver="EXACT", remove_cutter=True)

base.name = "Layered_Relief_Keychain_50mm"
clean_mesh(base)
center_and_ground([base])
assign_color_material(base, "PETG_Teal", (0.16, 0.58, 0.62, 1.0))
