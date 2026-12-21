"""Phase 4 — Mesh and Printability Validation Engine (Blender Python).

Strictly distinguishes:
- `deterministic`: Exact geometric / topological / export checks.
- `approximate`: Sampled/heuristic manufacturing estimates (`guarantee: false`, never marked guaranteed PASS).
- `not_performed`: Checks requiring external slicer simulation or physical sample testing.
"""

from __future__ import annotations

import math
from collections import deque
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

import bmesh
import bpy
from mathutils import Vector, geometry, kdtree
from mathutils.bvhtree import BVHTree

from lib.blender_common import evaluated_tri_bmesh_mm, get_mm_scale_factor, get_printable_mesh_objects
from lib.cavity_sections import validate_cavity_sections
from lib.common import DIMENSION_AXES, requested_dimensions


def _tri_intersects_tri_exact(
    a0: Vector, a1: Vector, a2: Vector, b0: Vector, b1: Vector, b2: Vector, eps: float = 1e-6
) -> bool:
    """Exact segment-piercing check between two non-adjacent 3D triangles."""
    for source, target in (((a0, a1, a2), (b0, b1, b2)), ((b0, b1, b2), (a0, a1, a2))):
        for p0, p1 in zip(source, source[1:] + source[:1]):
            segment = p1 - p0
            if segment.length_squared <= eps * eps:
                continue
            hit = geometry.intersect_ray_tri(*target, segment, p0, True)
            if hit is not None:
                fraction = (hit - p0).dot(segment) / segment.length_squared
                if eps < fraction < 1.0 - eps:
                    return True
    return False


def _count_connected_components(bm: bmesh.types.BMesh) -> int:
    visited: Set[int] = set()
    components = 0
    for f in bm.faces:
        if f.index in visited:
            continue
        components += 1
        q: deque = deque([f])
        visited.add(f.index)
        while q:
            cur = q.popleft()
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf.index not in visited:
                        visited.add(nf.index)
                        q.append(nf)
    return components


def _count_inconsistent_winding_edges(bm: bmesh.types.BMesh) -> int:
    """Count manifold edges where the two adjacent faces have conflicting winding directions."""
    bad = 0
    for e in bm.edges:
        if len(e.link_faces) != 2:
            continue
        l0, l1 = e.link_loops[0], e.link_loops[1]
        # Consistent winding requires adjacent faces to traverse the shared edge in opposite directions
        if l0.vert == l1.vert:
            bad += 1
    return bad


def _count_duplicate_vertices(bm: bmesh.types.BMesh, eps: float) -> int:
    n = len(bm.verts)
    if n < 2:
        return 0
    kd = kdtree.KDTree(n)
    for idx, v in enumerate(bm.verts):
        kd.insert(v.co, idx)
    kd.balance()
    dup_pairs = 0
    for idx, v in enumerate(bm.verts):
        for _, other_idx, _ in kd.find_range(v.co, eps):
            if other_idx > idx:
                dup_pairs += 1
    return dup_pairs


def _check_self_intersections(
    bm: bmesh.types.BMesh, bvh: BVHTree, max_tris: int
) -> Tuple[str, int, str, list]:
    """Count segment crossings and retain a few locations for repair."""
    n_faces = len(bm.faces)
    if n_faces > max_tris:
        return (
            "not_performed",
            0,
            f"Skipped self-intersection check because triangle count ({n_faces}) exceeds limit ({max_tris}).",
            [],
        )
    overlaps = bvh.overlap(bvh)
    intersecting = 0
    samples = []
    checked_pairs: Set[Tuple[int, int]] = set()
    for i, j in overlaps:
        if i >= j:
            continue
        pair = (i, j)
        if pair in checked_pairs:
            continue
        checked_pairs.add(pair)
        fi = bm.faces[i]
        fj = bm.faces[j]
        vi = {v.index for v in fi.verts}
        vj = {v.index for v in fj.verts}
        if vi & vj:
            # Share vertex or edge — not a piercing self-intersection
            continue
        if _tri_intersects_tri_exact(
            fi.verts[0].co,
            fi.verts[1].co,
            fi.verts[2].co,
            fj.verts[0].co,
            fj.verts[1].co,
            fj.verts[2].co,
        ):
            intersecting += 1
            if len(samples) < 10:
                samples.append({
                    "face_indices": [i, j],
                    "centers_xyz_mm": [list(face.calc_center_median()) for face in (fi, fj)],
                })
    return ("deterministic", intersecting,
            "Checked non-adjacent BVH candidates for edge-to-triangle piercing.", samples)


def _coincident_triangles(bm: bmesh.types.BMesh) -> Dict[str, Any]:
    """Find triangles covering exactly the same evaluated world-mm points."""
    first_faces = {}
    samples = []
    duplicates = 0
    opposite_winding = 0
    for face in bm.faces:
        points = tuple(tuple(vertex.co) for vertex in face.verts)
        ordered = tuple(sorted(points))
        first = first_faces.get(ordered)
        if first is None:
            first_faces[ordered] = (face.index, points)
            continue
        first_index, first_points = first
        opposite = points not in (first_points, first_points[1:] + first_points[:1],
                                  first_points[2:] + first_points[:2])
        duplicates += 1
        opposite_winding += opposite
        if len(samples) < 10:
            samples.append({"face_indices": [first_index, face.index],
                            "vertices_xyz_mm": points, "opposite_winding": opposite})
    return {"duplicate_faces": duplicates, "opposite_winding_faces": opposite_winding,
            "samples": samples}


def _estimate_wall_thickness_raycast(
    bm: bmesh.types.BMesh, bvh: BVHTree, max_samples: int, warn_mm: float
) -> Dict[str, Any]:
    """Approximate wall thickness via inward raycast from sampled face centroids."""
    faces = list(bm.faces)
    step = max(1, len(faces) // max_samples)
    distances: List[float] = []
    short_hits = []
    attempted = 0
    for f in faces[::step]:
        if f.calc_area() < 1e-5:
            continue
        n = f.normal
        if n.length < 1e-6:
            continue
        attempted += 1
        center = f.calc_center_median()
        origin = center - n * 1e-3
        direction = -n
        hit_loc, _hit_n, hit_idx, hit_dist = bvh.ray_cast(origin, direction)
        if hit_loc is not None and hit_idx != f.index and hit_dist is not None and hit_dist > 1e-4:
            distance = float(hit_dist) + 1e-3
            distances.append(distance)
            if distance < warn_mm:
                short_hits.append((distance, f, hit_idx, center, hit_loc))
    distances.sort()
    shortest = []
    for distance, face, hit_index, center, hit_location in sorted(short_hits, key=lambda hit: hit[0])[:10]:
        hit_face = bm.faces[hit_index]
        shortest.append({
            "distance_mm": round(distance, 4),
            "source_face_index": face.index,
            "hit_face_index": hit_index,
            "source_xyz_mm": [round(c, 4) for c in center],
            "hit_xyz_mm": [round(c, 4) for c in hit_location],
            "shares_edge": any(edge in hit_face.edges for edge in face.edges),
        })
    return {
        "samples_attempted": attempted,
        "samples_hit": len(distances),
        "min_mm": round(distances[0], 4) if distances else None,
        "p05_mm": round(distances[int(0.05 * len(distances))], 4) if distances else None,
        "median_mm": round(distances[len(distances) // 2], 4) if distances else None,
        "below_warn": len(short_hits),
        "shortest": shortest,
    }


def _relief_side_samples(bm, bvh, warn_mm, min_face_area):
    """Probe vertical triangle centroids separately so broad top faces cannot mask fine strokes."""
    distances = []
    attempted = 0
    for face in bm.faces:
        if abs(face.normal.z) > 1e-5 or face.calc_area() < min_face_area:
            continue
        attempted += 1
        center = face.calc_center_median()
        direction = -face.normal
        hit, _, index, distance = bvh.ray_cast(center + .001 * direction, direction)
        if hit is not None and index != face.index and distance > .0001:
            distances.append((distance + .001, tuple(round(x, 4) for x in center)))
    distances.sort()
    short = [(d, point) for d, point in distances if d < warn_mm]
    return {"samples_attempted": attempted, "samples_hit": len(distances),
            "minimum_mm": round(distances[0][0], 4) if distances else None,
            "below_warn": len(short),
            "shortest": [{"width_mm": round(d, 4), "xyz_mm": xyz} for d, xyz in short[:10]]}


def _estimate_overhangs_and_bed_contact(
    bm: bmesh.types.BMesh,
    global_min_z: float,
    warn_angle_deg: float,
    high_risk_angle_deg: float,
) -> Dict[str, Any]:
    """Approximate overhang area ratio and build-plate contact area."""
    total_area = 0.0
    bed_contact_area = 0.0
    warn_overhang_area = 0.0
    high_risk_overhang_area = 0.0
    max_overhang_deg = 0.0

    for f in bm.faces:
        area = float(f.calc_area())
        if area <= 1e-9:
            continue
        total_area += area
        nz = float(f.normal.z)
        vert_zs = [v.co.z for v in f.verts]
        on_bed = max(vert_zs) <= global_min_z + 0.15 and nz < -0.95
        if on_bed:
            bed_contact_area += area
            continue
        if nz < -1e-4:
            # Angle from vertical: 0 deg = vertical wall, 90 deg = flat horizontal overhang
            angle_deg = math.degrees(math.asin(max(0.0, min(1.0, -nz))))
            if angle_deg > max_overhang_deg:
                max_overhang_deg = angle_deg
            if angle_deg > warn_angle_deg:
                warn_overhang_area += area
            if angle_deg > high_risk_angle_deg:
                high_risk_overhang_area += area

    non_bed_area = max(1e-9, total_area - bed_contact_area)
    return {
        "total_surface_area_mm2": round(total_area, 3),
        "bed_contact_area_mm2": round(bed_contact_area, 3),
        "max_overhang_angle_deg": round(max_overhang_deg, 2),
        "overhang_gt_warn_area_mm2": round(warn_overhang_area, 3),
        "overhang_gt_warn_ratio": round(warn_overhang_area / non_bed_area, 4),
        "overhang_gt_high_risk_area_mm2": round(high_risk_overhang_area, 3),
        "overhang_gt_high_risk_ratio": round(high_risk_overhang_area / non_bed_area, 4),
    }


def _orientation_candidates(bm, low, high, warn_deg):
    """Rank six axis-aligned orientations per part without transforming the scene."""
    candidates = []
    limit = math.sin(math.radians(warn_deg))
    for axis in range(3):
        for sign in (1, -1):
            contact = exposed = 0.0
            floor = low[axis] if sign == 1 else -high[axis]
            for face in bm.faces:
                down = -sign * face.normal[axis]
                if down <= 0:
                    continue
                if down > .95 and all(sign * v.co[axis] <= floor + .15 for v in face.verts):
                    contact += face.calc_area()
                elif down > limit:
                    exposed += face.calc_area()
            candidates.append(dict(up=("+" if sign == 1 else "-") + "XYZ"[axis],
                                   contact_mm2=round(contact, 3), steep_mm2=round(exposed, 3)))
    return sorted(candidates, key=lambda c: (not c["contact_mm2"], c["steep_mm2"], -c["contact_mm2"]))


def validate_scene(
    profile: Dict[str, Any],
    specification: Optional[Dict[str, Any]] = None,
    export_verification: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Validate all printable mesh objects in the active Blender scene."""
    scene = bpy.context.scene
    mm_factor = get_mm_scale_factor(scene)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    objs = get_printable_mesh_objects(scene)

    tol = profile["tolerances"]
    thresh = profile["printability_thresholds"]
    limits = profile["validation_limits"]
    bv = profile["printer"]["build_volume_mm"]

    checks: List[Dict[str, Any]] = []
    object_reports: List[Dict[str, Any]] = []

    if not objs:
        checks.append(
            {
                "id": "printable_objects_present",
                "category": "deterministic",
                "guarantee": True,
                "status": "FAIL",
                "measured": 0,
                "threshold": ">= 1",
                "details": "No printable MESH objects found in Blender scene.",
            }
        )
        return {
            "overall_status": "FAIL",
            "profile_id": profile.get("profile_id"),
            "coordinate_convention": {
                "unit_system": scene.unit_settings.system,
                "scale_length": scene.unit_settings.scale_length,
                "mm_scale_factor": mm_factor,
            },
            "summary": {"object_count": 0, "deterministic_failures": 1, "approximate_warnings": 0},
            "objects": [],
            "checks": checks,
        }

    # Pre-evaluate BMesh + BVHTree for each object
    bmeshes: Dict[str, bmesh.types.BMesh] = {}
    bvhs: Dict[str, BVHTree] = {}
    obj_bboxes: Dict[str, Tuple[List[float], List[float]]] = {}

    g_min = [math.inf, math.inf, math.inf]
    g_max = [-math.inf, -math.inf, -math.inf]

    try:
        for obj in objs:
            bm = evaluated_tri_bmesh_mm(obj.evaluated_get(depsgraph), mm_factor)
            bmeshes[obj.name] = bm
            bvhs[obj.name] = BVHTree.FromBMesh(bm, epsilon=0.0)
            if len(bm.verts) > 0:
                xs = [v.co.x for v in bm.verts]
                ys = [v.co.y for v in bm.verts]
                zs = [v.co.z for v in bm.verts]
                omn = [min(xs), min(ys), min(zs)]
                omx = [max(xs), max(ys), max(zs)]
                obj_bboxes[obj.name] = (omn, omx)
                for i in range(3):
                    g_min[i] = min(g_min[i], omn[i])
                    g_max[i] = max(g_max[i], omx[i])
            else:
                obj_bboxes[obj.name] = ([0.0, 0.0, 0.0], [0.0, 0.0, 0.0])

        overall_dims = [round(g_max[i] - g_min[i], 4) for i in range(3)]

        # Accumulators across objects
        unapplied_transforms = []
        boundary_edges_total = 0
        non_manifold_edges_total = 0
        wire_edges_total = 0
        non_manifold_verts_total = 0
        negative_volume_objs = []
        inconsistent_winding_total = 0
        degenerate_faces_total = 0
        degenerate_edges_total = 0
        duplicate_verts_total = 0
        coincident_faces = {}
        self_intersections_total = 0
        self_int_category = "deterministic"
        self_int_notes: List[str] = []
        self_int_samples = {}
        disconnected_issues = []

        relief_samples = {}
        min_wall_p05: Optional[float] = None
        min_wall_abs: Optional[float] = None
        min_bbox_extent: Optional[float] = None
        total_bed_contact_area = 0.0
        max_overhang_deg = 0.0
        max_overhang_warn_ratio = 0.0
        max_overhang_high_ratio = 0.0

        spec_expected_components: Dict[str, int] = {}
        if specification and isinstance(specification.get("parts"), list):
            for p in specification["parts"]:
                if isinstance(p, dict) and p.get("name") and p.get("expected_components"):
                    spec_expected_components[str(p["name"])] = int(p["expected_components"])

        for obj in objs:
            bm = bmeshes[obj.name]
            bvh = bvhs[obj.name]
            omn, omx = obj_bboxes[obj.name]
            odims = [round(omx[i] - omn[i], 4) for i in range(3)]
            pos_extents = [d for d in odims if d > 0]
            if pos_extents:
                lo = min(pos_extents)
                min_bbox_extent = lo if min_bbox_extent is None else min(min_bbox_extent, lo)

            # Transforms check (rotation == 0, scale == 1)
            eps_t = float(tol["transform_epsilon"])
            rot_bad = any(abs(r) > eps_t for r in obj.rotation_euler)
            scl_bad = any(abs(s - 1.0) > eps_t for s in obj.scale)
            if rot_bad or scl_bad:
                unapplied_transforms.append(
                    {
                        "object": obj.name,
                        "rotation_rad": [round(float(r), 6) for r in obj.rotation_euler],
                        "scale": [round(float(s), 6) for s in obj.scale],
                    }
                )

            # Manifoldness
            b_edges = sum(1 for e in bm.edges if len(e.link_faces) == 1)
            nm_edges = sum(1 for e in bm.edges if len(e.link_faces) > 2)
            w_edges = sum(1 for e in bm.edges if len(e.link_faces) == 0)
            nm_verts = sum(1 for v in bm.verts if not v.is_manifold)
            boundary_edges_total += b_edges
            non_manifold_edges_total += nm_edges
            wire_edges_total += w_edges
            non_manifold_verts_total += nm_verts

            # Normals & signed volume
            signed_vol = float(bm.calc_volume(signed=True)) if len(bm.faces) > 0 else 0.0
            inconsistent_edges = _count_inconsistent_winding_edges(bm)
            inconsistent_winding_total += inconsistent_edges
            if signed_vol <= 0.0:
                negative_volume_objs.append({"object": obj.name, "signed_volume_mm3": round(signed_vol, 4)})

            # Degenerate faces & edges
            deg_faces = sum(1 for f in bm.faces if f.calc_area() < float(tol["degenerate_face_area_mm2"]))
            deg_edges = sum(1 for e in bm.edges if e.calc_length() < float(tol["degenerate_edge_length_mm"]))
            degenerate_faces_total += deg_faces
            degenerate_edges_total += deg_edges

            # Duplicate vertices
            dup_v = _count_duplicate_vertices(bm, float(tol["duplicate_vertex_epsilon_mm"]))
            duplicate_verts_total += dup_v

            coincident = _coincident_triangles(bm)
            if coincident["duplicate_faces"]:
                coincident_faces[obj.name] = coincident

            # Self-intersections
            si_cat, si_cnt, si_note, si_samples = _check_self_intersections(
                bm, bvh, int(limits["max_triangles_exact_self_intersection"])
            )
            if si_cat != "deterministic":
                self_int_category = si_cat
            self_intersections_total += si_cnt
            self_int_notes.append(f"{obj.name}: {si_note}")
            if si_samples:
                self_int_samples[obj.name] = si_samples

            # Connected components
            comp_cnt = _count_connected_components(bm)
            expected_comp = spec_expected_components.get(obj.name, 1)
            if comp_cnt != expected_comp:
                disconnected_issues.append(
                    {"object": obj.name, "components": comp_cnt, "expected": expected_comp}
                )

            # Approximate wall thickness
            wt = _estimate_wall_thickness_raycast(
                bm, bvh, int(limits["wall_thickness_ray_samples_per_object"]),
                float(thresh["min_wall_thickness_warn_mm"]),
            )
            if (specification or {}).get("workflow_type") == "relief_25d":
                relief_samples[obj.name] = _relief_side_samples(
                    bm, bvh, float(thresh["min_feature_size_warn_mm"]), float(tol["degenerate_face_area_mm2"]))
            if wt["p05_mm"] is not None:
                min_wall_p05 = wt["p05_mm"] if min_wall_p05 is None else min(min_wall_p05, wt["p05_mm"])
            if wt["min_mm"] is not None:
                min_wall_abs = wt["min_mm"] if min_wall_abs is None else min(min_wall_abs, wt["min_mm"])

            # Approximate overhang & bed contact
            ov = _estimate_overhangs_and_bed_contact(
                bm,
                g_min[2],
                float(thresh["overhang_warn_angle_deg"]),
                float(thresh["overhang_high_risk_angle_deg"]),
            )
            total_bed_contact_area += ov["bed_contact_area_mm2"]
            max_overhang_deg = max(max_overhang_deg, ov["max_overhang_angle_deg"])
            max_overhang_warn_ratio = max(max_overhang_warn_ratio, ov["overhang_gt_warn_ratio"])
            max_overhang_high_ratio = max(max_overhang_high_ratio, ov["overhang_gt_high_risk_ratio"])

            mat_names = [m.name for m in obj.data.materials if m is not None]
            object_reports.append(
                {
                    "name": obj.name,
                    "vertices": len(bm.verts),
                    "triangles": len(bm.faces),
                    "dimensions_mm": odims,
                    "bbox_min_mm": [round(v, 4) for v in omn],
                    "bbox_max_mm": [round(v, 4) for v in omx],
                    "signed_volume_mm3": round(signed_vol, 4),
                    "boundary_edges": b_edges,
                    "non_manifold_edges": nm_edges,
                    "wire_edges": w_edges,
                    "non_manifold_vertices": nm_verts,
                    "inconsistent_winding_edges": inconsistent_edges,
                    "degenerate_faces": deg_faces,
                    "degenerate_edges": deg_edges,
                    "duplicate_vertex_pairs": dup_v,
                    "self_intersecting_pairs": si_cnt,
                    "connected_components": comp_cnt,
                    "materials": mat_names,
                    "wall_thickness_approx": wt,
                    "overhang_approx": ov,
                    "orientations_approx": _orientation_candidates(
                        bm, omn, omx, float(thresh["overhang_warn_angle_deg"])),
                }
            )

        # ---- Check 1: Physical dimensions (deterministic) ----
        dim_errors = []
        try:
            req_dims = requested_dimensions(specification or {})
        except ValueError as exc:
            req_dims = {}
            dim_errors.append(str(exc))
        axis_map = enumerate(DIMENSION_AXES)
        checked_axes = {}
        for ax, key in axis_map:
            target = req_dims.get(key)
            if target is not None:
                target_f = float(target)
                actual_f = g_max[ax] - g_min[ax]
                allowed = max(float(tol["dimension_tolerance_mm"]), target_f * float(tol["dimension_tolerance_ratio"]))
                diff = abs(actual_f - target_f)
                checked_axes[key] = {"target_mm": target_f, "actual_mm": round(actual_f, 4), "diff_mm": round(diff, 4), "tolerance_mm": round(allowed, 4)}
                if diff > allowed:
                    dim_errors.append(f"{key}: actual {actual_f}mm vs target {target_f}mm (diff {diff:.3f}mm > {allowed:.3f}mm)")
        if dim_errors:
            dim_status = "FAIL"
            dim_detail = "; ".join(dim_errors)
        elif checked_axes:
            dim_status = "PASS"
            dim_detail = "All requested physical dimensions match evaluated world millimeter bounds within tolerance."
        else:
            dim_status = "NEEDS_REVIEW"
            dim_detail = "No explicit target dimensions provided; measured evaluated world millimeter bounds recorded."
        checks.append(
            {
                "id": "physical_dimensions",
                "category": "deterministic",
                "guarantee": True,
                "status": dim_status,
                "measured": {"overall_mm": overall_dims, "checked_axes": checked_axes},
                "threshold": {"abs_mm": tol["dimension_tolerance_mm"], "ratio": tol["dimension_tolerance_ratio"]},
                "details": dim_detail,
            }
        )
        if specification and "cavity_sections" in specification:
            cavity_check = validate_cavity_sections(
                bmeshes, specification["cavity_sections"], float(tol["dimension_tolerance_mm"]),
            )
            if cavity_check:
                checks.append(cavity_check)

        # ---- Check 2: Build volume (deterministic) ----
        fits_bv = all(g_max[i] - g_min[i] <= bv[axis] for i, axis in enumerate("xyz"))
        checks.append(
            {
                "id": "build_volume",
                "category": "deterministic",
                "guarantee": True,
                "status": "PASS" if fits_bv else "FAIL",
                "measured": {"x_mm": overall_dims[0], "y_mm": overall_dims[1], "z_mm": overall_dims[2]},
                "threshold": bv,
                "details": "Fits Bambu Lab A1 build volume (256x256x256 mm)." if fits_bv else "Exceeds Bambu Lab A1 build volume.",
            }
        )

        # ---- Check 3: Applied transforms & build-plate Z grounding (deterministic) ----
        z_grounded = abs(g_min[2]) <= float(tol["build_plate_z_tolerance_mm"])
        tf_ok = (len(unapplied_transforms) == 0) and z_grounded
        tf_details = []
        if unapplied_transforms:
            tf_details.append(f"Unapplied rotation/scale on {len(unapplied_transforms)} object(s).")
        if not z_grounded:
            tf_details.append(f"Model min_z={g_min[2]:.4f}mm is not resting on build plate Z=0.0mm.")
        checks.append(
            {
                "id": "applied_transforms_and_grounding",
                "category": "deterministic",
                "guarantee": True,
                "status": "PASS" if tf_ok else "FAIL",
                "measured": {"unapplied_objects": unapplied_transforms, "min_z_mm": round(g_min[2], 4)},
                "threshold": {"transform_epsilon": tol["transform_epsilon"], "min_z_tol_mm": tol["build_plate_z_tolerance_mm"]},
                "details": "All object transforms applied and resting on Z=0." if tf_ok else " ".join(tf_details),
            }
        )

        # ---- Check 4: Watertightness and manifold edges (deterministic) ----
        manifold_ok = (
            boundary_edges_total == 0
            and non_manifold_edges_total == 0
            and wire_edges_total == 0
            and non_manifold_verts_total == 0
        )
        checks.append(
            {
                "id": "watertight_manifold",
                "category": "deterministic",
                "guarantee": True,
                "status": "PASS" if manifold_ok else "FAIL",
                "measured": {
                    "boundary_edges": boundary_edges_total,
                    "non_manifold_edges": non_manifold_edges_total,
                    "wire_edges": wire_edges_total,
                    "non_manifold_vertices": non_manifold_verts_total,
                },
                "threshold": "All counts == 0",
                "details": "Mesh is closed, watertight, and manifold." if manifold_ok else "Mesh has open boundaries or non-manifold geometry.",
            }
        )

        # ---- Check 5: Face normals and positive volume (deterministic) ----
        vol_ok = len(negative_volume_objs) == 0 and inconsistent_winding_total == 0
        checks.append(
            {
                "id": "normals_and_positive_volume",
                "category": "deterministic",
                "guarantee": True,
                "status": "PASS" if vol_ok else "FAIL",
                "measured": {
                    "non_positive_volume_objects": negative_volume_objs,
                    "inconsistent_winding_edges": inconsistent_winding_total,
                },
                "threshold": "signed_volume > 0 and inconsistent_winding_edges == 0",
                "details": "All objects have consistent outward normals and positive signed volume."
                if vol_ok
                else "Detected inverted/non-positive volume or inconsistent face winding.",
            }
        )

        # ---- Check 6: Degenerate faces and zero-length edges (deterministic) ----
        deg_ok = degenerate_faces_total == 0 and degenerate_edges_total == 0
        checks.append(
            {
                "id": "degenerate_faces",
                "category": "deterministic",
                "guarantee": True,
                "status": "PASS" if deg_ok else "FAIL",
                "measured": {"degenerate_faces": degenerate_faces_total, "degenerate_edges": degenerate_edges_total},
                "threshold": {
                    "min_face_area_mm2": tol["degenerate_face_area_mm2"],
                    "min_edge_length_mm": tol["degenerate_edge_length_mm"],
                },
                "details": "No degenerate faces or zero-length edges detected." if deg_ok else "Detected degenerate faces or edges.",
            }
        )

        # ---- Check 7: Duplicate vertices (deterministic) ----
        dup_ok = duplicate_verts_total == 0
        checks.append(
            {
                "id": "duplicate_vertices",
                "category": "deterministic",
                "guarantee": True,
                "status": "PASS" if dup_ok else "FAIL",
                "measured": {"duplicate_vertex_pairs": duplicate_verts_total},
                "threshold": {"epsilon_mm": tol["duplicate_vertex_epsilon_mm"], "max_pairs": 0},
                "details": "No coincident duplicate vertices found." if dup_ok else "Coincident duplicate vertices detected.",
            }
        )

        checks.append({
            "id": "coincident_triangles", "category": "deterministic", "guarantee": True,
            "status": "FAIL" if coincident_faces else "PASS",
            "measured": coincident_faces,
            "threshold": "0 coincident triangles per printable object",
            "details": "Coincident faces found. See affected objects, face indices and vertices in world mm."
            if coincident_faces else "No coincident triangles within any printable object.",
        })

        # ---- Check 8: Self-intersection (deterministic when within triangle budget) ----
        if self_intersections_total or self_int_category == "deterministic":
            self_int_category = "deterministic"
            si_status = "PASS" if self_intersections_total == 0 else "FAIL"
            si_guar = True
        else:
            si_status = "NOT_PERFORMED"
            si_guar = False
        checks.append(
            {
                "id": "self_intersection",
                "category": self_int_category,
                "guarantee": si_guar,
                "status": si_status,
                "measured": {"self_intersecting_triangle_pairs": self_intersections_total, "samples": self_int_samples},
                "threshold": {"max_pairs": 0, "max_triangles_exact": limits["max_triangles_exact_self_intersection"]},
                "details": "; ".join(self_int_notes),
            }
        )

        # ---- Check 9: Unexpected disconnected components (deterministic) ----
        comp_ok = len(disconnected_issues) == 0
        checks.append(
            {
                "id": "disconnected_components",
                "category": "deterministic",
                "guarantee": True,
                "status": "PASS" if comp_ok else "FAIL",
                "measured": {"unexpected_components": disconnected_issues},
                "threshold": "1 connected component per mesh object unless specified",
                "details": "Every mesh object has the expected connected component count."
                if comp_ok
                else "Unexpected disconnected mesh shells detected.",
            }
        )

        # ---- Check 10: Multi-part and multi-color object separation (deterministic) ----
        inter_part_overlaps = []
        for i in range(len(objs)):
            for j in range(i + 1, len(objs)):
                o1, o2 = objs[i], objs[j]
                pairs = bvhs[o1.name].overlap(bvhs[o2.name])
                if pairs:
                    # Verify whether triangles actually pierce vs merely touch on a shared plane
                    bm1, bm2 = bmeshes[o1.name], bmeshes[o2.name]
                    piercing = 0
                    for fi_idx, fj_idx in pairs:
                        f1 = bm1.faces[fi_idx]
                        f2 = bm2.faces[fj_idx]
                        if _tri_intersects_tri_exact(
                            f1.verts[0].co, f1.verts[1].co, f1.verts[2].co,
                            f2.verts[0].co, f2.verts[1].co, f2.verts[2].co,
                        ):
                            piercing += 1
                            break
                    inter_part_overlaps.append(
                        {"part_a": o1.name, "part_b": o2.name, "bvh_overlap_pairs": len(pairs), "piercing_detected": piercing > 0}
                    )

        expected_parts_count = len((specification or {}).get("parts") or [])
        multi_part_expected = bool((specification or {}).get("multi_part")) or expected_parts_count > 1
        piercing_parts = [ov for ov in inter_part_overlaps if ov["piercing_detected"]]
        if multi_part_expected and len(objs) < 2:
            mp_status = "FAIL"
            mp_detail = f"Specification expects multi-part separation ({expected_parts_count} parts), but scene has only {len(objs)} object."
        elif piercing_parts:
            mp_status = "FAIL"
            mp_detail = f"Multi-part objects exhibit piercing geometric overlap: {piercing_parts}"
        else:
            mp_status = "PASS"
            mp_detail = (
                f"{len(objs)} printable mesh object(s) verified with clean separation."
                if len(objs) > 1
                else "Single printable mesh object."
            )
        checks.append(
            {
                "id": "multipart_multicolor_separation",
                "category": "deterministic",
                "guarantee": True,
                "status": mp_status,
                "measured": {
                    "object_count": len(objs),
                    "distinct_materials": sorted({m.name for o in objs for m in o.data.materials if m is not None}),
                    "inter_part_contacts": inter_part_overlaps,
                },
                "threshold": "Distinct non-piercing objects when multi-part/multi-color is specified",
                "details": mp_detail,
            }
        )

        # ---- Check 11: Minimum feature size (APPROXIMATE — NEVER guaranteed PASS) ----
        est_min_feature = min_bbox_extent
        if min_wall_p05 is not None:
            est_min_feature = min(est_min_feature, min_wall_p05) if est_min_feature is not None else min_wall_p05
        if est_min_feature is None:
            mf_status = "NEEDS_REVIEW"
            mf_detail = "Approximate minimum feature size could not be measured."
        elif est_min_feature < float(thresh["min_feature_size_fail_mm"]):
            mf_status = "WARN"
            mf_detail = (
                f"Approximate minimum feature extent ({est_min_feature:.3f} mm) is below recommended "
                f"{thresh['min_feature_size_fail_mm']} mm floor for 0.4 mm nozzle. Review thin features in slicer."
            )
        elif est_min_feature < float(thresh["min_feature_size_warn_mm"]):
            mf_status = "WARN"
            mf_detail = (
                f"Approximate minimum feature extent ({est_min_feature:.3f} mm) is below "
                f"{thresh['min_feature_size_warn_mm']} mm (2x nozzle). Verify line generation in slicer."
            )
        else:
            mf_status = "APPROXIMATE_OK"
            mf_detail = (
                f"Approximate heuristic feature extent ({est_min_feature:.3f} mm) exceeds "
                f"{thresh['min_feature_size_warn_mm']} mm. Not a guaranteed check; inspect fine details in slicer."
            )
        checks.append(
            {
                "id": "minimum_feature_size",
                "category": "approximate",
                "guarantee": False,
                "status": mf_status,
                "measured": {"estimated_min_extent_mm": round(est_min_feature, 4) if est_min_feature is not None else None},
                "threshold": {
                    "warn_mm": thresh["min_feature_size_warn_mm"],
                    "floor_mm": thresh["min_feature_size_fail_mm"],
                },
                "details": mf_detail,
            }
        )

        # ---- Check 12: Wall thickness via raycast (APPROXIMATE — NEVER guaranteed PASS) ----
        if min_wall_p05 is None:
            wt_status = "NEEDS_REVIEW"
            wt_detail = "Inward raycast could not measure opposing wall distances."
        elif min_wall_p05 < float(thresh["min_wall_thickness_fail_mm"]):
            wt_status = "WARN"
            wt_detail = (
                f"Approximate 5th-percentile wall thickness ({min_wall_p05:.3f} mm) is below "
                f"{thresh['min_wall_thickness_fail_mm']} mm (2 perimeters). Inspect thin walls in slicer."
            )
        elif min_wall_p05 < float(thresh["min_wall_thickness_warn_mm"]):
            wt_status = "WARN"
            wt_detail = (
                f"Approximate 5th-percentile wall thickness ({min_wall_p05:.3f} mm) is below "
                f"{thresh['min_wall_thickness_warn_mm']} mm (3 PETG perimeters). Review strength in slicer."
            )
        else:
            wt_status = "APPROXIMATE_OK"
            wt_detail = (
                f"Approximate 5th-percentile wall thickness ({min_wall_p05:.3f} mm) meets "
                f"{thresh['min_wall_thickness_warn_mm']} mm target. Sampled raycast is approximate, not guaranteed."
            )
        checks.append(
            {
                "id": "wall_thickness_raycast",
                "category": "approximate",
                "guarantee": False,
                "status": wt_status,
                "measured": {"min_p05_mm": min_wall_p05, "min_sample_mm": min_wall_abs},
                "threshold": {
                    "warn_mm": thresh["min_wall_thickness_warn_mm"],
                    "floor_mm": thresh["min_wall_thickness_fail_mm"],
                },
                "details": wt_detail,
            }
        )

        if relief_samples:
            short = sum(o["below_warn"] for o in relief_samples.values())
            missing = any(not o["samples_hit"] for o in relief_samples.values())
            checks.append({
                "id": "relief_vertical_features", "category": "approximate", "guarantee": False,
                "status": "WARN" if short else ("NEEDS_REVIEW" if missing else "APPROXIMATE_OK"),
                "threshold": {"warn_mm": thresh["min_feature_size_warn_mm"]},
                "measured": relief_samples,
                "details": f"{short} short side samples. Check raised tips and lettering in the slicer."
            })

        # ---- Check 13: Overhang risk and print orientation (APPROXIMATE — NEVER guaranteed PASS) ----
        low_bed_contact = total_bed_contact_area < float(thresh["min_bed_contact_area_mm2"])
        high_overhang = max_overhang_high_ratio > float(thresh["overhang_high_risk_area_ratio"])
        mod_overhang = max_overhang_warn_ratio > float(thresh["overhang_warn_area_ratio"])
        if low_bed_contact or high_overhang or mod_overhang:
            ov_status = "WARN"
            reasons = []
            if low_bed_contact:
                reasons.append(f"low build-plate contact area ({total_bed_contact_area:.1f} mm^2 < {thresh['min_bed_contact_area_mm2']} mm^2)")
            if high_overhang:
                reasons.append(f"steep overhangs >{thresh['overhang_high_risk_angle_deg']} deg cover {max_overhang_high_ratio*100:.1f}% of non-bed surface (supports likely needed for PETG)")
            elif mod_overhang:
                reasons.append(f"overhangs >{thresh['overhang_warn_angle_deg']} deg cover {max_overhang_warn_ratio*100:.1f}% of non-bed surface")
            ov_detail = "Approximate orientation/overhang warning: " + "; ".join(reasons) + "."
        else:
            ov_status = "APPROXIMATE_OK"
            ov_detail = (
                f"Approximate overhang exposure is low (max angle {max_overhang_deg:.1f} deg, "
                f"bed contact {total_bed_contact_area:.1f} mm^2). Confirm support needs in Bambu Studio."
            )
        checks.append(
            {
                "id": "overhang_risk_and_orientation",
                "category": "approximate",
                "guarantee": False,
                "status": ov_status,
                "measured": {
                    "bed_contact_area_mm2": round(total_bed_contact_area, 3),
                    "max_overhang_angle_deg": round(max_overhang_deg, 2),
                    "overhang_gt_warn_ratio": round(max_overhang_warn_ratio, 4),
                    "overhang_gt_high_risk_ratio": round(max_overhang_high_ratio, 4),
                },
                "threshold": {
                    "min_bed_contact_area_mm2": thresh["min_bed_contact_area_mm2"],
                    "warn_angle_deg": thresh["overhang_warn_angle_deg"],
                    "high_risk_angle_deg": thresh["overhang_high_risk_angle_deg"],
                },
                "details": ov_detail,
            }
        )

        # ---- Export round-trip check if provided ----
        if export_verification is not None:
            exp_ok = bool(export_verification.get("all_passed"))
            checks.append(
                {
                    "id": "export_roundtrip_consistency",
                    "category": "deterministic",
                    "guarantee": True,
                    "status": "PASS" if exp_ok else "FAIL",
                    "measured": export_verification,
                    "threshold": {"tolerance_mm": tol["export_roundtrip_tolerance_mm"]},
                    "details": "Exported STL and 3MF match evaluated source geometry in millimeters."
                    if exp_ok
                    else "Export round-trip verification failed.",
                }
            )

        # ---- Explicit NOT PERFORMED checks ----
        checks.extend(
            [
                {
                    "id": "slicer_toolpath_simulation",
                    "category": "not_performed",
                    "guarantee": False,
                    "status": "NOT_PERFORMED",
                    "measured": None,
                    "threshold": "External slicer (Bambu Studio)",
                    "details": "Toolpath, seam placement, support interface, and PETG cooling must be reviewed in Bambu Studio before printing.",
                },
                {
                    "id": "physical_sample_verification",
                    "category": "not_performed",
                    "guarantee": False,
                    "status": "NOT_PERFORMED",
                    "measured": None,
                    "threshold": "Physical Bambu Lab A1 PETG sample",
                    "details": "Not production-approved until slicer review and physical fit/strength sample verification where required.",
                },
            ]
        )

        det_fails = sum(1 for c in checks if c["category"] == "deterministic" and c["status"] == "FAIL")
        det_review = sum(1 for c in checks if c["category"] == "deterministic" and c["status"] == "NEEDS_REVIEW")
        approx_warns = sum(1 for c in checks if c["category"] == "approximate" and c["status"] in ("WARN", "NEEDS_REVIEW", "FAIL"))

        if det_fails > 0:
            overall = "FAIL"
        elif det_review > 0 or approx_warns > 0 or self_int_category != "deterministic":
            overall = "NEEDS_REVIEW"
        else:
            overall = "PASS"

        return {
            "overall_status": overall,
            "profile_id": profile.get("profile_id"),
            "coordinate_convention": {
                "unit_system": scene.unit_settings.system,
                "scale_length": scene.unit_settings.scale_length,
                "length_unit": scene.unit_settings.length_unit,
                "mm_scale_factor": mm_factor,
            },
            "overall_bbox_mm": {
                "min": [round(v, 4) for v in g_min],
                "max": [round(v, 4) for v in g_max],
                "dimensions": overall_dims,
            },
            "summary": {
                "object_count": len(objs),
                "total_vertices": sum(o["vertices"] for o in object_reports),
                "total_triangles": sum(o["triangles"] for o in object_reports),
                "deterministic_failures": det_fails,
                "deterministic_needs_review": det_review,
                "approximate_warnings": approx_warns,
                "not_performed_count": sum(1 for c in checks if c["category"] == "not_performed"),
            },
            "objects": object_reports,
            "checks": checks,
        }
    finally:
        for bm in bmeshes.values():
            bm.free()
