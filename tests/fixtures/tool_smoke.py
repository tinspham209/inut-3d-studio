"""Blender integration smoke test for the pinned helpers."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import bpy
from lib.blender_common import setup_mm_scene
from lib.modeling import bevel, sculpt, geometry_nodes

setup_mm_scene()
bpy.ops.mesh.primitive_cube_add(size=20)
obj = bpy.context.object
bevel(obj, 0.8)
assert len(obj.data.polygons) > 6 and not obj.modifiers
sculpt(obj, 1)
assert len(obj.data.polygons) > 100
geometry_nodes(obj, {"name": "INUT_Test", "inputs": [["Geometry", "GEOMETRY"]],
                     "outputs": [["Geometry", "GEOMETRY"]], "nodes": {},
                     "links": [["in.Geometry", "out.Geometry"]]})
assert obj.modifiers[-1].type == "NODES"
print("INUT_TOOLS_OK")
