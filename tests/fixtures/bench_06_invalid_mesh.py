"""Benchmark 6 — Intentionally Invalid Mesh that MUST FAIL deterministic validation.

Injected defects:
1. Open shell (deleted top face -> boundary edges -> fails watertight_manifold)
2. Unapplied non-uniform scale (1.5, 1.0, 1.0) -> fails applied_transforms_and_grounding
3. Disconnected inverted floating shard in the same object -> fails disconnected_components
   and inconsistent/negative volume checks.
"""

import bmesh
from mathutils import Matrix

from lib.blender_common import assign_color_material, create_mesh_object, setup_mm_scene

setup_mm_scene()

bm = bmesh.new()
# Main 20mm cube missing its top face (+Z)
bmesh.ops.create_cube(bm, size=20.0, matrix=Matrix.Translation((0.0, 0.0, 10.0)))
bm.faces.ensure_lookup_table()
top_faces = [f for f in bm.faces if f.normal.z > 0.5]
bmesh.ops.delete(bm, geom=top_faces, context="FACES")

# Add a disconnected inverted floating cube shard
ret = bmesh.ops.create_cube(bm, size=6.0, matrix=Matrix.Translation((25.0, 0.0, 22.0)))
shard_faces = [f for f in bm.faces if all(v in ret["verts"] for v in f.verts)]
bmesh.ops.reverse_faces(bm, faces=shard_faces)

obj = create_mesh_object("Intentional_Invalid_Mesh", bm)
# Deliberately leave unapplied scale and off-bed Z location
obj.scale = (1.5, 1.0, 1.0)
obj.location = (0.0, 0.0, 2.0)
assign_color_material(obj, "PETG_AlertRed", (0.85, 0.20, 0.20, 1.0))
