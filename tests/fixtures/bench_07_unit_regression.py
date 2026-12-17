"""Benchmark 7 — Export Unit-Conversion Regression Test (Meter Scene -> Millimeter Exports).

Deliberately builds a 0.020 m (20 mm) cube in Blender's default METRIC scale_length=1.0
(1 BU = 1 meter) scene to verify that our STL and 3MF exporters accurately convert to
20.0 x 20.0 x 20.0 mm without any 1000x scaling bug (0.02 mm or 20000 mm).
"""

import bmesh
import bpy

from lib.blender_common import assign_color_material, center_and_ground, clean_mesh, create_mesh_object

# Explicitly use standard Blender 1-meter scene units
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 1.0
scene.unit_settings.length_unit = "METERS"

bm = bmesh.new()
bmesh.ops.create_cube(bm, size=0.020)  # 0.020 meters == 20.0 mm
obj = create_mesh_object("MeterScene_Cube_20mm", bm)
clean_mesh(obj)
center_and_ground([obj])
assign_color_material(obj, "PETG_UnitTestGreen", (0.24, 0.66, 0.34, 1.0))
