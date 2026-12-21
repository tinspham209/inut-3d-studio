"""Phase 6 — STL & Bambu A1 Project Exporter + Round-Trip Verification (Blender Python).

Exports evaluated, triangulated meshes in world millimeter coordinates to:
- model.stl (binary STL written from the same millimeter triangles as 3MF)
- model-bambu-a1.3mf (via the Bambu A1 project writer)

Then re-imports model.stl in a clean Blender scene and parses model-bambu-a1.3mf via stdlib
to deterministically verify unit conversion and geometry consistency.
"""

from __future__ import annotations

import math
import struct
from pathlib import Path
from typing import Any, Dict, List, Tuple

import bpy
from mathutils import Vector

from lib.blender_common import evaluated_tri_bmesh_mm, get_mm_scale_factor, get_printable_mesh_objects
from lib import bambu_color, palette
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile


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
        bm = evaluated_tri_bmesh_mm(eval_obj, mm_factor)
        try:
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


_STL_RECORD = struct.Struct("<12fH")


def _triangle_points(objects):
    for obj in objects:
        vertices = obj["vertices"]
        for a, b, c in obj["triangles"]:
            yield vertices[a], vertices[b], vertices[c]


def _write_binary_stl(path, objects, triangle_count):
    with path.open("wb") as stream:
        stream.write(b"INUT millimeter STL".ljust(80, b"\0"))
        stream.write(struct.pack("<I", triangle_count))
        for a, b, c in _triangle_points(objects):
            va, vb, vc = Vector(a), Vector(b), Vector(c)
            normal = (vb - va).cross(vc - va).normalized()
            stream.write(_STL_RECORD.pack(*normal, *a, *b, *c, 0))


def _parse_binary_stl_stats(stl_path: Path, objects) -> Dict[str, Any]:
    raw = stl_path.read_bytes()
    if len(raw) < 84:
        return {"valid": False, "error": "STL file shorter than 84-byte binary header."}
    tri_count = struct.unpack_from("<I", raw, 80)[0]
    expected_len = 84 + tri_count * _STL_RECORD.size
    if len(raw) != expected_len:
        return {
            "valid": False,
            "error": f"Binary STL byte length mismatch: actual {len(raw)} vs expected {expected_len}",
        }
    if tri_count != sum(len(obj["triangles"]) for obj in objects) or not tri_count:
        return {"valid": False, "error": f"Binary STL has unexpected triangle count {tri_count}."}
    for index, (record, (a, b, c)) in enumerate(zip(
        _STL_RECORD.iter_unpack(memoryview(raw)[84:]), _triangle_points(objects)
    )):
        if record[3:12] != (*a, *b, *c):
            return {"valid": False, "error": f"Binary STL triangle {index} does not match source positions or winding."}
    return {"valid": True, "triangles": tri_count, "size_bytes": len(raw)}


def export_stl_and_3mf(
    stl_path: Path,
    threemf_path: Path,
    *,
    title: str = "INUT 3D Studio Model",
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Export one STL and one Bambu A1 project from evaluated world-mm meshes."""
    extracted, source_summary = _extract_evaluated_meshes_mm(bpy.context.scene)
    stl_path.parent.mkdir(parents=True, exist_ok=True)
    _write_binary_stl(stl_path, extracted, source_summary["total_triangles"])
    settings = bambu_color.write_project(threemf_path, extracted, source_summary["palette"], title)
    return source_summary, {"stl_path": str(stl_path), "threemf": {"path": str(threemf_path), "settings": settings},
                            "meshes": extracted}


def verify_exports_roundtrip(
    stl_path: Path,
    threemf_path: Path,
    source_summary: Dict[str, Any],
    tolerance_mm: float = 0.05,
    *,
    objects: List[Dict[str, Any]] | None = None,
    expected_settings: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    """Re-import STL into a fresh empty Blender scene and verify 3MF ZIP/XML against source_summary.

    NOTE: This resets the Blender scene cleanly, so call AFTER saving model.blend and rendering previews.
    """
    src_dims = source_summary["dimensions_mm"]
    src_tris = source_summary["total_triangles"]
    if objects is None:
        objects, _ = _extract_evaluated_meshes_mm(bpy.context.scene)

    # 1. Binary STL raw check + fresh Blender STL re-import
    stl_bin = _parse_binary_stl_stats(stl_path, objects)
    imp_objs = []
    if stl_bin["valid"]:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.wm.stl_import(filepath=str(stl_path), global_scale=1.0, use_scene_unit=False)
        imp_objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    stl_reimport_dims = None
    stl_reimport_tris = 0
    stl_reimport_bounds = None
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
        stl_reimport_bounds = ([round(x, 4) for x in g_min], [round(x, 4) for x in g_max])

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
        for bound, actual in zip(("min", "max"), stl_reimport_bounds):
            expected = source_summary[f"bbox_{bound}_mm"]
            if any(abs(value - target) > tolerance_mm for value, target in zip(actual, expected)):
                stl_errors.append(f"STL re-import {bound} bounds {actual} mm differ from source {expected} mm.")
    if stl_reimport_tris != src_tris:
        stl_errors.append(f"STL re-import triangle count {stl_reimport_tris} != source {src_tris}")

    # Read the same A1 project even when verifying an export in a separate caller.
    tmf_errors = []
    tmf = None
    try:
        tmf = bambu_color.verify_project(threemf_path, objects, source_summary["palette"],
                                         expected_settings=expected_settings)
    except (OSError, ValueError, KeyError, TypeError, BadZipFile, ParseError) as exc:
        tmf_errors.append(str(exc))

    stl_passed = len(stl_errors) == 0
    tmf_passed = len(tmf_errors) == 0
    if tmf_passed:
        source_summary["color_exports"] = {"bambu_a1": tmf}
    return {
        "all_passed": stl_passed and tmf_passed,
        "tolerance_mm": tolerance_mm,
        "source_mm": source_summary,
        "stl": {
            "passed": stl_passed,
            "binary_stats": stl_bin,
            "reimported_dimensions_mm": stl_reimport_dims,
            "reimported_triangles": stl_reimport_tris,
            "reimported_bounds_mm": stl_reimport_bounds,
            "errors": stl_errors,
        },
        "threemf": {
            "passed": tmf_passed,
            "verified": tmf,
            "errors": tmf_errors,
        },
    }
