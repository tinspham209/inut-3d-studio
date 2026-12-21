"""Blender Python helper utilities for INUT 3D Studio.

Designed to be imported inside Blender's bundled Python (`bpy`, `bmesh`, `mathutils`).
Enforces the canonical millimeter coordinate convention (1 BU = 1 mm).
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Iterable, List, Optional, Sequence, Tuple

import bmesh
import bpy
from mathutils import Vector


def setup_mm_scene() -> bpy.types.Scene:
    """Reset to an empty factory scene configured for millimeters (1 BU = 1 mm)."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.001
    scene.unit_settings.length_unit = "MILLIMETERS"
    return scene


def get_mm_scale_factor(scene: bpy.types.Scene) -> float:
    """Factor to convert Blender world coordinates to millimeters.

    - When scale_length=0.001 (our canonical mm scene): returns 1.0 (1 BU = 1 mm).
    - When scale_length=1.0 (default Blender meter scene): returns 1000.0 (1 BU = 1000 mm).
    """
    if scene.unit_settings.system == "METRIC":
        return float(scene.unit_settings.scale_length) * 1000.0
    if scene.unit_settings.system == "IMPERIAL":
        return float(scene.unit_settings.scale_length) * 1000.0
    return 1.0


def evaluated_tri_bmesh_mm(
    eval_obj: bpy.types.Object, mm_factor: float
) -> bmesh.types.BMesh:
    """Build a triangulated BMesh in world millimeter coordinates from evaluated depsgraph."""
    mesh = eval_obj.to_mesh()
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
    finally:
        eval_obj.to_mesh_clear()

    mat = eval_obj.matrix_world
    for v in bm.verts:
        v.co = (mat @ v.co) * mm_factor

    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.verts.index_update()
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.index_update()
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    return bm


def get_printable_mesh_objects(scene: Optional[bpy.types.Scene] = None) -> List[bpy.types.Object]:
    """Return sorted list of printable mesh objects in the scene."""
    sc = scene or bpy.context.scene
    objs = []
    for obj in sc.objects:
        if obj.type != "MESH":
            continue
        if obj.name.startswith("_"):
            continue
        if obj.hide_viewport or obj.hide_render:
            continue
        # Exclude helper/cutter collections if present
        col_names = {c.name.lower() for c in obj.users_collection}
        if col_names & {"helpers", "cutters", "_helpers"}:
            continue
        objs.append(obj)
    objs.sort(key=lambda o: o.name)
    return objs


def assign_color_material(
    obj: bpy.types.Object,
    name: str,
    rgba: Tuple[float, float, float, float] = (0.82, 0.84, 0.88, 1.0),
) -> bpy.types.Material:
    """Assign a clean material for Workbench/multi-part color separation."""
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name=name)
    mat.diffuse_color = rgba
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)
    return mat


def create_mesh_object(name: str, bm: bmesh.types.BMesh, scene: Optional[bpy.types.Scene] = None) -> bpy.types.Object:
    """Create a Blender mesh object from a BMesh and link it into the scene."""
    sc = scene or bpy.context.scene
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    sc.collection.objects.link(obj)
    return obj


def clean_mesh(obj: bpy.types.Object, merge_distance: float = 1e-5) -> None:
    """Merge duplicate vertices, remove loose geometry, and ensure outward face normals."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=merge_distance)
    # Remove loose vertices and wire edges
    loose_edges = [e for e in bm.edges if len(e.link_faces) == 0]
    if loose_edges:
        bmesh.ops.delete(bm, geom=loose_edges, context="EDGES_FACES")
    loose_verts = [v for v in bm.verts if len(v.link_faces) == 0]
    if loose_verts:
        bmesh.ops.delete(bm, geom=loose_verts, context="VERTS")
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def apply_transforms(objs: Sequence[bpy.types.Object], location: bool = True) -> None:
    """Apply transforms cleanly on the specified objects."""
    if not objs:
        return
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objs:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.transform_apply(location=location, rotation=True, scale=True)


def combined_world_bbox_mm(
    objs: Sequence[bpy.types.Object],
    scene: Optional[bpy.types.Scene] = None,
) -> Tuple[Vector, Vector]:
    """Compute exact evaluated world-space AABB across objects in millimeters."""
    sc = scene or bpy.context.scene
    mm_factor = get_mm_scale_factor(sc)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    mn = Vector((math.inf, math.inf, math.inf))
    mx = Vector((-math.inf, -math.inf, -math.inf))

    for obj in objs:
        eval_obj = obj.evaluated_get(depsgraph)
        mesh = eval_obj.to_mesh()
        try:
            mat = eval_obj.matrix_world
            for v in mesh.vertices:
                p = (mat @ v.co) * mm_factor
                mn.x = min(mn.x, p.x)
                mn.y = min(mn.y, p.y)
                mn.z = min(mn.z, p.z)
                mx.x = max(mx.x, p.x)
                mx.y = max(mx.y, p.y)
                mx.z = max(mx.z, p.z)
        finally:
            eval_obj.to_mesh_clear()
    return mn, mx


def center_and_ground(objs: Sequence[bpy.types.Object], apply_location: bool = True) -> None:
    """Center assembly in XY around (0, 0), place min_z on Z=0, and apply transforms."""
    if not objs:
        return
    apply_transforms(objs, location=False)
    bpy.context.view_layer.update()
    mn, mx = combined_world_bbox_mm(objs)
    mm_factor = get_mm_scale_factor(bpy.context.scene)
    dx = -0.5 * (mn.x + mx.x) / mm_factor
    dy = -0.5 * (mn.y + mx.y) / mm_factor
    dz = -mn.z / mm_factor
    for obj in objs:
        obj.location.x += dx
        obj.location.y += dy
        obj.location.z += dz
    bpy.context.view_layer.update()
    apply_transforms(objs, location=apply_location)


def boolean_op(
    target: bpy.types.Object,
    cutter: bpy.types.Object,
    operation: str = "DIFFERENCE",
    solver: str = "EXACT",
    remove_cutter: bool = True,
) -> bpy.types.Object:
    """Apply a Boolean modifier cleanly and optionally delete the cutter object."""
    mod = target.modifiers.new(name=f"Bool_{operation}", type="BOOLEAN")
    mod.operation = operation
    mod.solver = solver
    mod.object = cutter

    bpy.ops.object.select_all(action="DESELECT")
    target.select_set(True)
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=mod.name)

    if remove_cutter:
        mesh_data = cutter.data
        bpy.data.objects.remove(cutter, do_unlink=True)
        if mesh_data and mesh_data.users == 0:
            bpy.data.meshes.remove(mesh_data)

    clean_mesh(target)
    return target


def import_svg_extruded(
    svg_path: Path,
    *,
    target_width_mm: Optional[float] = None,
    extrude_height_mm: float = 2.0,
    z_offset_mm: float = 0.0,
    name: str = "SVG_Extrusion",
    curve_resolution: int = 16,
) -> bpy.types.Object:
    """Import closed SVG contours accurately, convert to mesh, and extrude into a watertight solid."""
    existing = set(bpy.data.objects)
    bpy.ops.import_curve.svg(filepath=str(svg_path))
    imported = [o for o in bpy.data.objects if o not in existing and o.type == "CURVE"]
    if not imported:
        raise RuntimeError(f"No curve objects imported from SVG: {svg_path}")

    mesh_parts: List[bpy.types.Object] = []
    for idx, c_obj in enumerate(imported):
        curve = c_obj.data
        curve.dimensions = "2D"
        curve.fill_mode = "BOTH"
        curve.resolution_u = curve_resolution
        for spline in curve.splines:
            spline.use_cyclic_u = True

        bpy.ops.object.select_all(action="DESELECT")
        c_obj.select_set(True)
        bpy.context.view_layer.objects.active = c_obj
        bpy.ops.object.convert(target="MESH")
        m_obj = bpy.context.active_object
        m_obj.name = f"{name}_part_{idx}"
        mesh_parts.append(m_obj)

    # Remove any extra SVG collections while keeping objects in scene root collection
    scene = bpy.context.scene
    for m_obj in mesh_parts:
        if m_obj.name not in scene.collection.objects:
            scene.collection.objects.link(m_obj)
        for col in list(m_obj.users_collection):
            if col != scene.collection:
                col.objects.unlink(m_obj)

    # Join all imported SVG contour meshes into one object
    bpy.ops.object.select_all(action="DESELECT")
    for m_obj in mesh_parts:
        m_obj.select_set(True)
    bpy.context.view_layer.objects.active = mesh_parts[0]
    if len(mesh_parts) > 1:
        bpy.ops.object.join()
    joined = bpy.context.active_object
    joined.name = name

    # Apply transforms and scale uniformly to target_width_mm if requested
    apply_transforms([joined], location=True)
    mn, mx = combined_world_bbox_mm([joined])
    cur_w = mx.x - mn.x
    if cur_w <= 1e-6:
        raise RuntimeError(f"Imported SVG has zero width: {svg_path}")

    if target_width_mm is not None and target_width_mm > 0:
        scale_f = float(target_width_mm) / cur_w
        joined.scale = (scale_f, scale_f, 1.0)
        apply_transforms([joined], location=True)

    # Center XY and set Z=z_offset_mm before clean BMesh extrusion along +Z
    mn, mx = combined_world_bbox_mm([joined])
    cx = 0.5 * (mn.x + mx.x)
    cy = 0.5 * (mn.y + mx.y)
    bm = bmesh.new()
    bm.from_mesh(joined.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    for v in bm.verts:
        v.co.x -= cx
        v.co.y -= cy
        v.co.z = z_offset_mm

    # Extrude all faces upward by extrude_height_mm to create a closed solid
    bm.faces.ensure_lookup_table()
    ret = bmesh.ops.extrude_face_region(bm, geom=list(bm.faces))
    extruded_verts = [g for g in ret["geom"] if isinstance(g, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=extruded_verts, vec=Vector((0.0, 0.0, float(extrude_height_mm))))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    bm.to_mesh(joined.data)
    bm.free()
    joined.data.update()
    clean_mesh(joined)
    return joined


def save_blend(blend_path: Path) -> None:
    """Save the current Blender scene cleanly to blend_path."""
    blend_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))


def add_corner_brace(obj, *, foot_xy, top_z, width, reach_xy, rise, embed=0.4):
    """Union an inward flaring support between a square post and a slab.

    The foot is centered inside the post. Signed XY reaches specify which
    edges grow towards the span. A rise >= each reach limits slopes to 45°.
    """
    dx, dy = reach_xy
    x, y = foot_xy
    if not (0 < max(abs(dx), abs(dy)) <= rise and 0 < embed < rise and width > 0):
        raise ValueError("Expected positive dimensions and a slope of at most 45 degrees")
    bm = bmesh.new()
    half = width / 2
    rings = []
    for z, u, v in [(top_z + embed - rise, 0, 0), (top_z + embed, dx, dy)]:
        left, right = x - half + min(u, 0), x + half + max(u, 0)
        front, back = y - half + min(v, 0), y + half + max(v, 0)
        ring = [bm.verts.new((a, b, z)) for a, b in
                [(left, front), (right, front), (right, back), (left, back)]]
        rings.append(ring)
        bm.faces.new(ring)
    lo, hi = rings
    for i in range(4):
        bm.faces.new((lo[i-1], lo[i], hi[i], hi[i-1]))
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    return boolean_op(obj, create_mesh_object("_Brace", bm), operation="UNION", solver="EXACT")
