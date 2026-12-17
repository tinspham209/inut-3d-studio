---
name: mesh-printability-validation
description: Validate generated Blender geometry and exported STL/3MF files against the Bambu Lab A1 PETG manufacturing profile with strict deterministic vs approximate reporting.
---

# Skill: Mesh and Printability Validation

Inherits all shared rules from [AGENTS.md](../../../AGENTS.md).

## Trigger
Use on every generated model, every re-iteration after script repair, and in `--validate-only` mode.

## Constraints
- Load all numeric thresholds from the active profile (`profiles/bambu_a1_petg.json` by default). Never hardcode relaxed thresholds or auto-relax failing criteria.
- Strictly tag every validation check with `category`: `"deterministic"`, `"approximate"`, or `"not_performed"`.
- Approximate checks (`wall_thickness_raycast`, `minimum_feature_size`, `overhang_risk`) MUST set `"guarantee": false` and MUST NEVER be reported as guaranteed printability passes.
- Exported `model.stl` and `model.3mf` MUST be re-imported/parsed and checked against evaluated source dimensions within `export_roundtrip_tolerance_mm` (`0.05 mm`).

## Execution Workflow
1. Evaluate all printable mesh objects from the dependency graph (`evaluated_depsgraph_get()`), triangulated in world millimeter coordinates.
2. Run all **deterministic** checks:
   - Physical dimensions vs `specification.json` target dimensions.
   - Build volume fit (`256 x 256 x 256 mm` for Bambu Lab A1).
   - Applied transforms (`rotation == 0`, `scale == 1`) and build-plate grounding (`min_z ≈ 0`).
   - Watertightness and manifold edges (zero boundary, wire, or non-manifold edges/vertices).
   - Face normals and positive signed volume.
   - Degenerate faces (`area < 1e-6 mm^2`) and zero-length edges.
   - Duplicate vertices (`distance < 1e-5 mm`).
   - Self-intersection via BVHTree triangle-triangle overlap (excluding shared-vertex/edge neighbors).
   - Connected components count per object.
   - Multi-part / multi-color object separation & inter-part overlap check.
   - Export round-trip verification (STL re-import in fresh Blender scene + 3MF ZIP/XML verification). For multicolor jobs verify RGB and A1 paint against each source face and check the material array lengths.
3. Run **approximate** checks:
   - Wall thickness via inward raycast sampling (`BVHTree.ray_cast`).
   - Minimum feature size heuristic from local edge/bounding extents. For reliefs inspect the short vertical-face samples and their XYZ locations separately from whole-mesh percentiles.
   - Overhang angle area ratio (`> 45 deg` / `> 55 deg` excluding bed-contact faces) and bed-contact area.
4. Record explicit **not_performed** checks (slicer toolpath simulation, PETG thermal warping, physical fit verification).
5. Write `<job_dir>/validation.json` and return honest aggregate status (`PASS`, `NEEDS_REVIEW`, or `FAIL`).

## Acceptance Criteria
- `<job_dir>/validation.json` contains all deterministic, approximate, and not_performed checks with measured values and thresholds.
- Any invalid mesh (open shell, inverted normals, unapplied transforms, self-intersection, build-volume overflow, or export scale mismatch) causes overall status `FAIL` and nonzero exit code.
- Any warning in approximate checks or draft mode prevents silent `PASS` and surfaces `NEEDS_REVIEW` with actionable slicer guidance.

## Related workflow
Review [orientation candidates](../print-orientation/SKILL.md) before suggesting support changes.
