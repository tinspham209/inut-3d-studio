"""Benchmark 8 — Multi-Part / Multi-Color Geometry-Only 3MF Export Test.

Creates two cleanly separated printable parts resting on Z=0 with distinct materials
and explicit 4.0 mm XY separation (zero piercing/overlap) to verify multi-object 3MF
export (`object_count == 2`, `build_item_count == 2`) and multi-part validator checks.
"""

import bmesh
from mathutils import Vector

from lib.blender_common import (
    assign_color_material,
    center_and_ground,
    clean_mesh,
    create_mesh_object,
    setup_mm_scene,
)

setup_mm_scene()


def _make_part(name: str, sx: float, sy: float, sz: float, cx: float, cy: float):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, verts=bm.verts, vec=(sx, sy, sz))
    bmesh.ops.translate(bm, verts=bm.verts, vec=Vector((cx, cy, sz * 0.5)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = create_mesh_object(name, bm)
    clean_mesh(obj)
    return obj


# Part 1: 40 x 28 x 4 mm base plate centered at X = -14 mm (spans -34..+6)
part_base = _make_part("PartA_BaseTray", 40.0, 28.0, 4.0, -14.0, 0.0)
assign_color_material(part_base, "ColorGroup_Charcoal", (0.20, 0.22, 0.26, 1.0))

# Part 2: 24 x 16 x 3 mm accent insert centered at X = +22 mm (spans +10..+34 -> 4 mm clean gap)
part_insert = _make_part("PartB_AccentBadge", 24.0, 16.0, 3.0, 22.0, 0.0)
assign_color_material(part_insert, "ColorGroup_Orange", (0.92, 0.44, 0.14, 1.0))

center_and_ground([part_base, part_insert])
