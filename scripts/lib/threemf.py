"""Minimal standards-compliant geometry and optional RGB 3MF exporter & verifier (Python stdlib only).

Implements the 3MF Core Specification (http://schemas.microsoft.com/3dmanufacturing/core/2015/02)
in millimeter units using only zipfile and xml.etree.ElementTree.

Scope boundary:
- Exports evaluated, triangulated mesh geometry for one or more distinct objects/parts.
- Does NOT embed Bambu Studio slicing profiles, G-code, or AMS filament configuration.
"""

from __future__ import annotations

import math
import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple


NS_3MF_CORE = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
NS_MATERIAL = "http://schemas.microsoft.com/3dmanufacturing/material/2015/02"
NS_CONTENT_TYPES = "http://schemas.openxmlformats.org/package/2006/content-types"
NS_RELS = "http://schemas.openxmlformats.org/package/2006/relationships"
REL_TYPE_3DMODEL = "http://schemas.microsoft.com/3dmanufacturing/2010/06/3dmodel"

CONTENT_TYPES_XML = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
</Types>
"""

RELS_XML = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2010/06/3dmodel"/>
</Relationships>
"""


def _fmt_coord(value: float) -> str:
    if not math.isfinite(value):
        raise ValueError(f"Non-finite coordinate in 3MF export: {value!r}")
    if abs(value) < 1e-9:
        value = 0.0
    text = f"{value:.6f}".rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def validate_colors(obj, palette):
    indices = obj.get("color_indices", [])
    if not indices or len(indices) != len(obj["triangles"]):
        raise ValueError("Expected one color index per triangle")
    if any(type(i) is not int or not 0 <= i < len(palette) for i in indices):
        raise ValueError("Out-of-range face color")


def write_3mf(
    output_path: Path,
    objects: Sequence[Dict[str, Any]],
    *,
    palette: Sequence[str] = (),
    title: str = "INUT 3D Studio Model",
    description: str = "Geometry-only 3MF in millimeters. Does not include Bambu Studio slicing settings or AMS configuration.",
) -> Dict[str, Any]:
    """Write a millimeter 3MF file from evaluated triangulated mesh data.

    Each item in `objects` must be a dict with:
      - `name`: str
      - `vertices`: Sequence[Tuple[float, float, float]] in world millimeters
      - `triangles`: Sequence[Tuple[int, int, int]] (0-based vertex indices)
    """
    if not objects:
        raise ValueError("Cannot write 3MF with zero mesh objects.")

    ET.register_namespace("", NS_3MF_CORE)
    model_el = ET.Element(
        f"{{{NS_3MF_CORE}}}model",
        {
            "unit": "millimeter",
            "{http://www.w3.org/XML/1998/namespace}lang": "en-US",
        },
    )

    group_id = str(len(objects) + 1)
    if palette:
        if not all(re.fullmatch("#[0-9A-Fa-f]{6}", c) for c in palette):
            raise ValueError("Expected #RRGGBB palette entries")
        ET.register_namespace("m", NS_MATERIAL)
        model_el.set("requiredextensions", "m")
        description = "RGB face colors in millimeters. No slicer presets or AMS mapping."
    meta_items = [
        ("Title", title),
        ("Application", "INUT 3D Studio"),
        ("Description", description),
    ]
    for m_name, m_val in meta_items:
        m_el = ET.SubElement(model_el, f"{{{NS_3MF_CORE}}}metadata", {"name": m_name})
        m_el.text = m_val

    resources_el = ET.SubElement(model_el, f"{{{NS_3MF_CORE}}}resources")
    build_el = ET.SubElement(model_el, f"{{{NS_3MF_CORE}}}build")

    if palette:
        group = ET.SubElement(resources_el, f"{{{NS_MATERIAL}}}colorgroup", id=group_id)
        for color in palette:
            ET.SubElement(group, f"{{{NS_MATERIAL}}}color", color=color)
    total_verts = 0
    total_tris = 0
    exported_objects: List[Dict[str, Any]] = []

    for idx, obj in enumerate(objects, start=1):
        name = str(obj.get("name") or f"Object_{idx}")
        verts = obj.get("vertices") or []
        tris = obj.get("triangles") or []
        if not verts or not tris:
            raise ValueError(f"3MF object '{name}' has empty vertices or triangles.")

        obj_el = ET.SubElement(
            resources_el,
            f"{{{NS_3MF_CORE}}}object",
            {"id": str(idx), "name": name, "type": "model"},
        )
        if palette:
            validate_colors(obj, palette)
            obj_el.attrib.update(pid=group_id, pindex=str(obj["color_indices"][0]))
        mesh_el = ET.SubElement(obj_el, f"{{{NS_3MF_CORE}}}mesh")
        verts_el = ET.SubElement(mesh_el, f"{{{NS_3MF_CORE}}}vertices")

        for x, y, z in verts:
            ET.SubElement(
                verts_el,
                f"{{{NS_3MF_CORE}}}vertex",
                {"x": _fmt_coord(float(x)), "y": _fmt_coord(float(y)), "z": _fmt_coord(float(z))},
            )

        tris_el = ET.SubElement(mesh_el, f"{{{NS_3MF_CORE}}}triangles")
        n_verts = len(verts)
        for face, (v1, v2, v3) in enumerate(tris):
            i1, i2, i3 = int(v1), int(v2), int(v3)
            if not (0 <= i1 < n_verts and 0 <= i2 < n_verts and 0 <= i3 < n_verts):
                raise ValueError(f"Triangle index out of bounds in object '{name}': {(i1, i2, i3)} / {n_verts}")
            if i1 == i2 or i2 == i3 or i1 == i3:
                raise ValueError(f"Degenerate triangle index tuple in object '{name}': {(i1, i2, i3)}")
            tri = ET.SubElement(
                tris_el,
                f"{{{NS_3MF_CORE}}}triangle",
                {"v1": str(i1), "v2": str(i2), "v3": str(i3)},
            )

            if palette:
                slot = str(obj["color_indices"][face])
                tri.attrib.update(pid=group_id, p1=slot, p2=slot, p3=slot)

        ET.SubElement(build_el, f"{{{NS_3MF_CORE}}}item", {"objectid": str(idx)})
        total_verts += len(verts)
        total_tris += len(tris)
        exported_objects.append({"id": idx, "name": name, "vertices": len(verts), "triangles": len(tris)})

    xml_bytes = ET.tostring(model_el, encoding="utf-8", xml_declaration=True)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", CONTENT_TYPES_XML.encode("utf-8"))
        zf.writestr("_rels/.rels", RELS_XML.encode("utf-8"))
        zf.writestr("3D/3dmodel.model", xml_bytes)

    return {
        "path": str(output_path),
        "unit": "millimeter",
        "object_count": len(exported_objects),
        "total_vertices": total_verts,
        "total_triangles": total_tris,
        "objects": exported_objects,
        "size_bytes": output_path.stat().st_size,
        "geometry_only": not palette,
        "bambu_slicer_or_ams_metadata": False,
    }


def verify_3mf(path: Path, *, palette=(), objects=()) -> Dict[str, Any]:
    """Re-open and validate a 3MF ZIP/XML archive using Python stdlib only."""
    result: Dict[str, Any] = {
        "valid": False,
        "path": str(path),
        "errors": [],
        "unit": None,
        "object_count": 0,
        "build_item_count": 0,
        "total_vertices": 0,
        "total_triangles": 0,
        "objects": [],
        "bbox_min_mm": None,
        "bbox_max_mm": None,
        "dimensions_mm": None,
    }
    if not path.is_file():
        result["errors"].append(f"3MF file does not exist: {path}")
        return result

    try:
        with zipfile.ZipFile(path, "r") as zf:
            bad = zf.testzip()
            if bad is not None:
                result["errors"].append(f"Corrupt ZIP entry: {bad}")
                return result
            names = set(zf.namelist())
            required = {"[Content_Types].xml", "_rels/.rels", "3D/3dmodel.model"}
            missing = sorted(required - names)
            if missing:
                result["errors"].append(f"Missing required 3MF archive entries: {missing}")
                return result

            # Parse Content Types and rels to verify well-formed XML
            ET.fromstring(zf.read("[Content_Types].xml"))
            rels_root = ET.fromstring(zf.read("_rels/.rels"))
            rel_ok = any(
                el.attrib.get("Target", "").lstrip("/") == "3D/3dmodel.model"
                and el.attrib.get("Type") == REL_TYPE_3DMODEL
                for el in rels_root
            )
            if not rel_ok:
                result["errors"].append("_rels/.rels does not reference /3D/3dmodel.model with 3MF core relationship type.")

            model_root = ET.fromstring(zf.read("3D/3dmodel.model"))
    except Exception as exc:
        result["errors"].append(f"Failed to read/parse 3MF archive: {exc}")
        return result

    unit = model_root.attrib.get("unit")
    result["unit"] = unit
    if unit != "millimeter":
        result["errors"].append(f"Expected 3MF unit='millimeter', found {unit!r}")

    ns = {"m": NS_3MF_CORE}
    resources_el = model_root.find("m:resources", ns)
    build_el = model_root.find("m:build", ns)
    if resources_el is None or build_el is None:
        result["errors"].append("3D/3dmodel.model missing <resources> or <build> element.")
        return result

    group = resources_el.find(f"{{{NS_MATERIAL}}}colorgroup")
    colors = [] if group is None else [e.get("color", "") for e in group.findall(f"{{{NS_MATERIAL}}}color")]
    gid = group.get("id") if group is not None else None
    if group is not None and (not gid or not colors or not all(re.fullmatch("#[0-9A-Fa-f]{6}", c) for c in colors)):
        result["errors"].append("Invalid RGB color group")
    if palette and list(palette) != colors:
        result["errors"].append("Palette changed on round-trip")
    result["palette"] = colors
    result["colored_triangles"] = 0
    obj_ids = set()
    g_min = [math.inf, math.inf, math.inf]
    g_max = [-math.inf, -math.inf, -math.inf]

    for obj_el in resources_el.findall("m:object", ns):
        oid = obj_el.attrib.get("id")
        oname = obj_el.attrib.get("name", f"id_{oid}")
        if not oid:
            result["errors"].append("Found <object> without id attribute.")
            continue
        if oid in obj_ids:
            result["errors"].append(f"Duplicate object id={oid}.")
        obj_ids.add(oid)
        mesh_el = obj_el.find("m:mesh", ns)
        if mesh_el is None:
            result["errors"].append(f"Object id={oid} missing <mesh>.")
            continue
        verts_el = mesh_el.find("m:vertices", ns)
        tris_el = mesh_el.find("m:triangles", ns)
        if verts_el is None or tris_el is None:
            result["errors"].append(f"Object id={oid} missing <vertices> or <triangles>.")
            continue

        verts = []
        o_min = [math.inf, math.inf, math.inf]
        o_max = [-math.inf, -math.inf, -math.inf]
        for v_el in verts_el.findall("m:vertex", ns):
            vx = float(v_el.attrib["x"])
            vy = float(v_el.attrib["y"])
            vz = float(v_el.attrib["z"])
            if not (math.isfinite(vx) and math.isfinite(vy) and math.isfinite(vz)):
                result["errors"].append(f"Non-finite vertex in object id={oid}.")
                continue
            verts.append((vx, vy, vz))
            for ax, val in enumerate((vx, vy, vz)):
                if val < o_min[ax]:
                    o_min[ax] = val
                if val > o_max[ax]:
                    o_max[ax] = val
                if val < g_min[ax]:
                    g_min[ax] = val
                if val > g_max[ax]:
                    g_max[ax] = val

        n_verts = len(verts)
        tri_count = 0
        indices = []
        faces = []
        for t_el in tris_el.findall("m:triangle", ns):
            v1 = int(t_el.attrib["v1"])
            v2 = int(t_el.attrib["v2"])
            v3 = int(t_el.attrib["v3"])
            if not (0 <= v1 < n_verts and 0 <= v2 < n_verts and 0 <= v3 < n_verts):
                result["errors"].append(f"Out-of-range triangle index in object id={oid}: {(v1, v2, v3)}")
            if objects:
                faces.append((v1,v2,v3))
            if colors or "pid" in t_el.attrib:
                refs = [t_el.get(k) for k in ("p1", "p2", "p3")]
                if (t_el.get("pid") != gid or not gid or len(set(refs)) != 1 or
                        not re.fullmatch("[0-9]+", refs[0] or "") or int(refs[0]) >= len(colors)):
                    result["errors"].append(f"Invalid face color in object {oid}, triangle {tri_count}")
                else:
                    indices.append(int(refs[0]))
                    result["colored_triangles"] += 1
            tri_count += 1

        if objects:
            k = len(result["objects"])
            if k < len(objects) and verts != [tuple(float(_fmt_coord(v)) for v in point)
                                              for point in objects[k]["vertices"]]:
                result["errors"].append(f"Coordinate mismatch in object {oid}")
            if k >= len(objects) or faces != list(map(tuple, objects[k]["triangles"])):
                result["errors"].append(f"Face order or winding mismatch in object {oid}")
            if k < len(objects) and palette and indices != list(objects[k]["color_indices"]):
                result["errors"].append(f"Face paint mismatch in object {oid}")

        o_dims = [round(o_max[i] - o_min[i], 4) for i in range(3)] if verts else [0.0, 0.0, 0.0]
        result["objects"].append(
            {
                "id": oid,
                "name": oname,
                "vertices": n_verts,
                "triangles": tri_count,
                "dimensions_mm": o_dims,
            }
        )
        result["total_vertices"] += n_verts
        result["total_triangles"] += tri_count

    build_items = build_el.findall("m:item", ns)
    result["object_count"] = len(result["objects"])
    result["build_item_count"] = len(build_items)

    for item in build_items:
        ref_id = item.attrib.get("objectid")
        if ref_id not in obj_ids:
            result["errors"].append(f"<build><item objectid='{ref_id}'> references missing object.")

    if objects and len(objects) != result["object_count"]:
        result["errors"].append("Source object count changed on round-trip.")
    if objects and (len(build_items) != len(obj_ids)
                    or {item.get("objectid") for item in build_items} != obj_ids
                    or any("transform" in item.attrib for item in build_items)):
        result["errors"].append("Build items must reference each source object once with unchanged world coordinates.")
    if result["object_count"] == 0 or result["build_item_count"] == 0:
        result["errors"].append("3MF contains zero objects or zero build items.")

    if all(math.isfinite(x) for x in g_min + g_max):
        result["bbox_min_mm"] = [round(v, 4) for v in g_min]
        result["bbox_max_mm"] = [round(v, 4) for v in g_max]
        result["dimensions_mm"] = [round(g_max[i] - g_min[i], 4) for i in range(3)]

    result["valid"] = len(result["errors"]) == 0
    return result
