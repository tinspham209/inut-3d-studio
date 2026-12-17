"""Benchmark 4 — Simple Organic Mascot (observed silhouette + inferred rear/flat base).

Observed features (conceptual front reference): rounded torso, oversized round head,
two upright rounded ears, compact cute proportions (~36x32x50mm).
Inferred features: rear spherical fullness, smooth neck blend, flattened bottom bed-contact pad at Z=0.
"""

import bmesh
import bpy
from mathutils import Matrix

from lib.blender_common import (
    assign_color_material,
    boolean_op,
    center_and_ground,
    clean_mesh,
    create_mesh_object,
    setup_mm_scene,
)


def _ellipsoid(name: str, rx: float, ry: float, rz: float, cx: float, cy: float, cz: float, segs: int = 28, rings: int = 18):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0)
    bmesh.ops.scale(bm, verts=bm.verts, vec=(rx, ry, rz))
    bmesh.ops.translate(bm, verts=bm.verts, vec=(cx, cy, cz))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return create_mesh_object(name, bm)


setup_mm_scene()

# Primary torso (slightly truncated at bottom later for stable PETG bed adhesion)
mascot = _ellipsoid("Organic_Mascot", 17.5, 15.5, 19.0, 0.0, 0.0, 14.0)

# Head
head = _ellipsoid("Head", 14.5, 13.5, 13.5, 0.0, -0.5, 34.0)
boolean_op(mascot, head, operation="UNION", solver="EXACT", remove_cutter=True)

# Left & Right rounded ears
for sign in (-1.0, 1.0):
    ear = _ellipsoid("Ear", 4.6, 4.2, 7.2, sign * 9.5, 0.0, 45.0, segs=20, rings=14)
    boolean_op(mascot, ear, operation="UNION", solver="EXACT", remove_cutter=True)

# Smooth subtle snout
snout = _ellipsoid("Snout", 5.2, 4.5, 3.8, 0.0, -12.5, 32.0, segs=20, rings=14)
boolean_op(mascot, snout, operation="UNION", solver="EXACT", remove_cutter=True)

# Voxel remesh for organic continuity while keeping triangle count bounded (< 25k tris)
remesh = mascot.modifiers.new(name="OrganicRemesh", type="REMESH")
remesh.mode = "VOXEL"
remesh.voxel_size = 0.85
remesh.use_smooth_shade = False

bpy.ops.object.select_all(action="DESELECT")
mascot.select_set(True)
bpy.context.view_layer.objects.active = mascot
bpy.ops.object.modifier_apply(modifier=remesh.name)

# Flatten bottom cleanly at Z=0.0 so bed adhesion area is generous
bm_cut = bmesh.new()
bmesh.ops.create_cube(bm_cut, size=1.0)
bmesh.ops.scale(bm_cut, verts=bm_cut.verts, vec=(120.0, 120.0, 40.0))
bmesh.ops.translate(bm_cut, verts=bm_cut.verts, vec=(0.0, 0.0, -20.0))
bmesh.ops.recalc_face_normals(bm_cut, faces=bm_cut.faces)
floor_cutter = create_mesh_object("_FloorCut", bm_cut)
boolean_op(mascot, floor_cutter, operation="DIFFERENCE", solver="EXACT", remove_cutter=True)

mascot.name = "Organic_Mascot_Figure"
clean_mesh(mascot)
center_and_ground([mascot])
assign_color_material(mascot, "PETG_WarmCoral", (0.86, 0.48, 0.36, 1.0))
