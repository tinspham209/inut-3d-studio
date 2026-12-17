"""Phase 5 — Fast Multi-View Workbench Renderer (Blender Python).

Renders front, back, left, right, top (orthographic), and perspective (3/4 view)
PNG screenshots for visual inspection against reference images.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Dict, List

import bpy
from mathutils import Euler, Vector

from lib.blender_common import combined_world_bbox_mm, get_mm_scale_factor, get_printable_mesh_objects


def _configure_workbench(scene: bpy.types.Scene, resolution: int) -> None:
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = resolution
    scene.render.resolution_y = resolution
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = False

    shading = scene.display.shading
    shading.light = "STUDIO"
    shading.color_type = "MATERIAL"
    shading.show_cavity = True
    shading.cavity_type = "BOTH"
    shading.cavity_ridge_factor = 0.8
    shading.cavity_valley_factor = 0.8
    shading.show_object_outline = True
    shading.object_outline_color = (0.12, 0.12, 0.14)
    shading.background_type = "VIEWPORT"
    shading.background_color = (0.92, 0.93, 0.95)


def render_multiview_previews(output_dir: Path, resolution: int = 640, transparent_view=None) -> Dict[str, str]:
    """Render 6 canonical Workbench views into output_dir and return view->path map."""
    scene = bpy.context.scene
    objs = get_printable_mesh_objects(scene)
    if not objs:
        raise RuntimeError("Cannot render previews: no printable mesh objects found.")

    output_dir.mkdir(parents=True, exist_ok=True)
    _configure_workbench(scene, resolution)

    mm_factor = get_mm_scale_factor(scene)
    mn_mm, mx_mm = combined_world_bbox_mm(objs, scene)
    # Convert back to Blender scene units for camera placement
    mn = mn_mm / mm_factor
    mx = mx_mm / mm_factor
    center = 0.5 * (mn + mx)
    size = mx - mn
    max_dim = max(size.x, size.y, size.z, 1e-3)
    diag = max(size.length, max_dim)

    cam_data = bpy.data.cameras.new("_INUT_PreviewCam")
    cam_obj = bpy.data.objects.new("_INUT_PreviewCam", cam_data)
    scene.collection.objects.link(cam_obj)
    prev_cam = scene.camera
    scene.camera = cam_obj

    dist = max(diag * 2.4, max_dim * 2.5)
    cam_data.clip_start = max(0.01, dist * 0.002)
    cam_data.clip_end = max(1000.0, dist * 20.0)

    # Orthographic framing scales with generous 28% margin
    margin = 1.28
    views: List[tuple] = [
        ("front", "ORTHO", Vector((0.0, -1.0, 0.0)), max(size.x, size.z) * margin, None),
        ("back", "ORTHO", Vector((0.0, 1.0, 0.0)), max(size.x, size.z) * margin, None),
        ("left", "ORTHO", Vector((-1.0, 0.0, 0.0)), max(size.y, size.z) * margin, None),
        ("right", "ORTHO", Vector((1.0, 0.0, 0.0)), max(size.y, size.z) * margin, None),
        ("top", "ORTHO", Vector((0.0, 0.0, 1.0)), max(size.x, size.y) * margin, Euler((0.0, 0.0, 0.0), "XYZ")),
        (
            "perspective",
            "PERSP",
            Vector((math.cos(math.radians(-52.0)) * math.cos(math.radians(28.0)),
                    math.sin(math.radians(-52.0)) * math.cos(math.radians(28.0)),
                    math.sin(math.radians(28.0)))).normalized(),
            None,
            None,
        ),
    ]

    rendered: Dict[str, str] = {}
    try:
        for view_name, cam_type, offset_dir, ortho_scale, explicit_euler in views:
            scene.render.film_transparent = view_name == transparent_view
            cam_data.type = cam_type
            if cam_type == "ORTHO":
                cam_data.ortho_scale = max(ortho_scale or max_dim, 1e-3)
                cam_obj.location = center + offset_dir * dist
            else:
                cam_data.lens = 50.0
                # 50mm lens on 36mm sensor has half-FOV ~19.8 deg -> dist ~ diag * 1.95
                persp_dist = max(diag * 1.95, max_dim * 2.1)
                cam_obj.location = center + offset_dir * persp_dist

            if explicit_euler is not None:
                cam_obj.rotation_euler = explicit_euler
            else:
                direction = (center - cam_obj.location).normalized()
                cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

            bpy.context.view_layer.update()
            out_path = output_dir / f"preview_{view_name}.png"
            scene.render.filepath = str(out_path)
            bpy.ops.render.render(write_still=True)
            rendered[view_name] = str(out_path)
    finally:
        scene.camera = prev_cam
        bpy.data.objects.remove(cam_obj, do_unlink=True)
        bpy.data.cameras.remove(cam_data, do_unlink=True)

    return rendered
