"""Phase 6 — STL & Geometry-Only 3MF Exporter + Round-Trip Verification (Blender Python).

Exports evaluated, triangulated meshes in world millimeter coordinates to:
- model.stl (via Blender's bpy.ops.wm.stl_export with explicit mm scale factor)
- model.3mf (via Python stdlib ZIP + XML writer in scripts/lib/threemf.py)

Then re-imports model.stl in a clean Blender scene and parses model.3mf via stdlib
to deterministically verify unit conversion and geometry consistency.
"""

from __future__ import annotations

import math
import struct
from pathlib import Path
from typing import Any, Dict, List, Tuple

import bmesh
import bpy

from lib.blender_common import get_mm_scale_factor, get_printable_mesh_objects
from lib import bambu_color, palette
from lib.threemf import verify_3mf, write_3mf


def _display_rgb(material):
    if not material:
        return "#FFFFFF"
    return "#%02X%02X%02X" % tuple(
        round(min(1, max(0, value * 12.92 if value <= .0031308 else 1.055 * value**(1/2.4) - .055)) * 255)
        for value in material.diffuse_color[:3]
    )


def apply_palette(scene, selected):
    """Apply confirmed colors before saving the blend, rendering or exporting."""
    if not selected:
        return
    for obj in get_printable_mesh_objects(scene):
        if not obj.material_slots:
            obj.data.materials.append(None)
        for slot in obj.material_slots:
            code = palette.nearest(_display_rgb(slot.material), selected)
            if not slot.material:
                slot.material = bpy.data.materials.new("Print base")
            slot.material.diffuse_color = (*[linear(v / 255) for v in palette.rgb(code)], 1.0)


def linear(value):
    return value / 12.92 if value <= .04045 else ((value + .055) / 1.055)**2.4


def _extract_evaluated_meshes_mm(scene: bpy.types.Scene) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Extract evaluated, triangulated world-millimeter mesh buffers for all printable objects."""
    mm_factor = get_mm_scale_factor(scene)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    objs = get_printable_mesh_objects(scene)
    if not objs:
        raise RuntimeError("Cannot export: no printable mesh objects in scene.")

    extracted: List[Dict[str, Any]] = []
    g_min = [math.inf, math.inf, math.inf]
    g_max = [-math.inf, -math.inf, -math.inf]
    total_tris = 0
    color_ids = {}

    for obj in objs:
        eval_obj = obj.evaluated_get(depsgraph)
        mesh = eval_obj.to_mesh()
        bm = bmesh.new()
        try:
            bm.from_mesh(mesh)
            mat = eval_obj.matrix_world
            for v in bm.verts:
                v.co = (mat @ v.co) * mm_factor
            bmesh.ops.triangulate(bm, faces=bm.faces)
            bm.verts.ensure_lookup_table()
            bm.faces.ensure_lookup_table()

            verts = [(float(v.co.x), float(v.co.y), float(v.co.z)) for v in bm.verts]
            tris = [(int(f.verts[0].index), int(f.verts[1].index), int(f.verts[2].index)) for f in bm.faces]
            for vx, vy, vz in verts:
                g_min[0] = min(g_min[0], vx)
                g_min[1] = min(g_min[1], vy)
                g_min[2] = min(g_min[2], vz)
                g_max[0] = max(g_max[0], vx)
                g_max[1] = max(g_max[1], vy)
                g_max[2] = max(g_max[2], vz)
            total_tris += len(tris)
            swatches = [_display_rgb(slot.material) for slot in eval_obj.material_slots]
            slots = []
            for face in bm.faces:
                color = swatches[face.material_index] if face.material_index < len(swatches) else "#FFFFFF"
                slots.append(color_ids.setdefault(color, len(color_ids)))
            extracted.append({"name": obj.name, "vertices": verts, "triangles": tris, "color_indices": slots})
        finally:
            bm.free()
            eval_obj.to_mesh_clear()

    source_summary = {
        "mm_scale_factor": mm_factor,
        "object_count": len(extracted),
        "palette": list(color_ids),
        "total_triangles": total_tris,
        "dimensions_mm": [round(g_max[i] - g_min[i], 4) for i in range(3)],
        "bbox_min_mm": [round(v, 4) for v in g_min],
        "bbox_max_mm": [round(v, 4) for v in g_max],
    }
    return extracted, source_summary


def _parse_binary_stl_stats(stl_path: Path) -> Dict[str, Any]:
    raw = stl_path.read_bytes()
    if len(raw) < 84:
        return {"valid": False, "error": "STL file shorter than 84-byte binary header."}
    tri_count = struct.unpack("<I", raw[80:84])[0]
    expected_len = 84 + tri_count * 50
    if len(raw) != expected_len:
        return {
            "valid": False,
            "error": f"Binary STL byte length mismatch: actual {len(raw)} vs expected {expected_len}",
        }
    g_min = [math.inf, math.inf, math.inf]
    g_max = [-math.inf, -math.inf, -math.inf]
    offset = 84
    for _ in range(tri_count):
        rec = struct.unpack("<12fH", raw[offset : offset + 50])
        offset += 50
        for vi in (3, 6, 9):
            x, y, z = rec[vi], rec[vi + 1], rec[vi + 2]
            g_min[0] = min(g_min[0], x)
            g_min[1] = min(g_min[1], y)
            g_min[2] = min(g_min[2], z)
            g_max[0] = max(g_max[0], x)
            g_max[1] = max(g_max[1], y)
            g_max[2] = max(g_max[2], z)
    dims = [round(g_max[i] - g_min[i], 4) for i in range(3)] if tri_count > 0 else [0.0, 0.0, 0.0]
    return {
        "valid": tri_count > 0,
        "triangles": tri_count,
        "dimensions_mm": dims,
        "size_bytes": len(raw),
    }


def export_stl_and_3mf(
    stl_path: Path,
    threemf_path: Path,
    *,
    title: str = "INUT 3D Studio Model",
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Export active scene printable meshes to STL and geometry-only 3MF in millimeters."""
    scene = bpy.context.scene
    objs = get_printable_mesh_objects(scene)
    if not objs:
        raise RuntimeError("Cannot export: no printable mesh objects found.")

    extracted, source_summary = _extract_evaluated_meshes_mm(scene)
    mm_factor = source_summary["mm_scale_factor"]

    # Export STL for printable objects only, explicitly in millimeter coordinates
    stl_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objs:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.wm.stl_export(
        filepath=str(stl_path),
        export_selected_objects=True,
        global_scale=mm_factor,
        use_scene_unit=False,
        apply_modifiers=True,
        ascii_format=False,
    )

    # Export standards-compliant geometry-only 3MF via Python stdlib
    threemf_info = write_3mf(threemf_path, extracted, title=title)
    colors = source_summary["palette"]
    if len(colors) > 1:
        standard = threemf_path.with_name("model-color.3mf")
        native = threemf_path.with_name("model-bambu-a1.3mf")
        write_3mf(standard, extracted, palette=colors, title=title)
        check = verify_3mf(standard, palette=colors, objects=extracted)
        if not check["valid"]:
            raise ValueError(f"Standard RGB round-trip failed: {check['errors']}")
        bambu_color.write_project(native, extracted, colors, title)
        source_summary["color_exports"] = {
            "standard": check, "bambu_a1": bambu_color.verify_project(native, extracted, colors)
        }
    return source_summary, {"stl_path": str(stl_path), "threemf": threemf_info}


def verify_exports_roundtrip(
    stl_path: Path,
    threemf_path: Path,
    source_summary: Dict[str, Any],
    tolerance_mm: float = 0.05,
) -> Dict[str, Any]:
    """Re-import STL into a fresh empty Blender scene and verify 3MF ZIP/XML against source_summary.

    NOTE: This resets the Blender scene cleanly, so call AFTER saving model.blend and rendering previews.
    """
    src_dims = source_summary["dimensions_mm"]
    src_tris = source_summary["total_triangles"]
    src_objs = source_summary["object_count"]

    # 1. Binary STL raw check + fresh Blender STL re-import
    stl_bin = _parse_binary_stl_stats(stl_path)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.stl_import(filepath=str(stl_path), global_scale=1.0, use_scene_unit=False)
    imp_objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    stl_reimport_dims = None
    stl_reimport_tris = 0
    if imp_objs:
        g_min = [math.inf, math.inf, math.inf]
        g_max = [-math.inf, -math.inf, -math.inf]
        for o in imp_objs:
            o.data.calc_loop_triangles()
            stl_reimport_tris += len(o.data.loop_triangles)
            mat = o.matrix_world
            for v in o.data.vertices:
                p = mat @ v.co
                g_min[0] = min(g_min[0], p.x)
                g_min[1] = min(g_min[1], p.y)
                g_min[2] = min(g_min[2], p.z)
                g_max[0] = max(g_max[0], p.x)
                g_max[1] = max(g_max[1], p.y)
                g_max[2] = max(g_max[2], p.z)
        stl_reimport_dims = [round(g_max[i] - g_min[i], 4) for i in range(3)]

    stl_errors: List[str] = []
    if not stl_bin.get("valid"):
        stl_errors.append(stl_bin.get("error", "Invalid binary STL"))
    if stl_reimport_dims is None:
        stl_errors.append("Failed to re-import STL into Blender.")
    else:
        for ax, label in enumerate(("X", "Y", "Z")):
            if abs(stl_reimport_dims[ax] - src_dims[ax]) > tolerance_mm:
                stl_errors.append(
                    f"STL re-import {label} mismatch: {stl_reimport_dims[ax]}mm vs source {src_dims[ax]}mm"
                )
            if stl_bin.get("valid") and abs(stl_bin["dimensions_mm"][ax] - src_dims[ax]) > tolerance_mm:
                stl_errors.append(
                    f"STL binary {label} mismatch: {stl_bin['dimensions_mm'][ax]}mm vs source {src_dims[ax]}mm"
                )
    if stl_reimport_tris != src_tris:
        stl_errors.append(f"STL re-import triangle count {stl_reimport_tris} != source {src_tris}")

    # 2. 3MF ZIP/XML stdlib verification
    tmf = verify_3mf(threemf_path)
    tmf_errors = list(tmf.get("errors") or [])
    if tmf.get("dimensions_mm") is not None:
        for ax, label in enumerate(("X", "Y", "Z")):
            if abs(tmf["dimensions_mm"][ax] - src_dims[ax]) > tolerance_mm:
                tmf_errors.append(
                    f"3MF {label} mismatch: {tmf['dimensions_mm'][ax]}mm vs source {src_dims[ax]}mm"
                )
    if tmf.get("object_count") != src_objs:
        tmf_errors.append(f"3MF object count {tmf.get('object_count')} != source {src_objs}")
    if tmf.get("total_triangles") != src_tris:
        tmf_errors.append(f"3MF triangle count {tmf.get('total_triangles')} != source {src_tris}")

    stl_passed = len(stl_errors) == 0
    tmf_passed = len(tmf_errors) == 0
    return {
        "all_passed": stl_passed and tmf_passed,
        "tolerance_mm": tolerance_mm,
        "source_mm": source_summary,
        "stl": {
            "passed": stl_passed,
            "binary_stats": stl_bin,
            "reimported_dimensions_mm": stl_reimport_dims,
            "reimported_triangles": stl_reimport_tris,
            "errors": stl_errors,
        },
        "threemf": {
            "passed": tmf_passed,
            "verified": tmf,
            "errors": tmf_errors,
        },
    }
