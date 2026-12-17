---
name: hard-surface-modeling
description: Generate reproducible Blender Python scripts for rectilinear, structural, architectural, and mechanical hard-surface 3D printable models.
---

# Skill: Hard Surface Modeling

Inherits all shared rules from [AGENTS.md](../../../AGENTS.md).

## Trigger
Use when `specification.json` classifies the job as `hard_surface` (miniature furniture, enclosures, stands, brackets, stylized vehicles, geometric props).

## Constraints
- Prefer clean constructive solid geometry (CSG) with Blender's exact Boolean solver (`solver='EXACT'`), solid `bmesh` extrusion, and controlled bevels that never create overlapping/inverted faces.
- Enforce PETG printability: minimum structural cross-section `>= 1.2 mm` (prefer `>= 2.0 mm` for legs/posts), self-supporting chamfers (`<= 45 deg`) under horizontal spans where feasible, and flat build-plate contact at `Z = 0.0`.
- All contacting structural members in a single-piece print must overlap cleanly prior to union (e.g., `0.2 mm` embed) so no zero-thickness kissing edges or disconnected islands remain.

## Execution Workflow
For a wide seat or rail, compare print orientation and use `add_corner_brace` from `scripts/lib/blender_common.py` where the shape permits. Embed the foot in the post and the top in the slab. Set rise at least as large as each horizontal reach for a slope of 45° or less. Compare both overhang ratios, dimensions and contact area after the union. Flag any residual horizontal spans for slicer review.

1. Read `<job_dir>/specification.json` and extract overall bounding dimensions plus sub-component proportions.
2. Define all structural dimensions as named millimeter constants at the top of `<job_dir>/generate.py`.
3. Construct major sub-assemblies cleanly (e.g., legs, frame rails, seat/body, backrest/housing) using `bmesh` or primitive builders with applied transforms.
4. Combine single-body assemblies using exact Boolean union (or keep deliberately separated printable sub-parts for multi-part assemblies with documented mating clearance `>= 0.25 mm`).
5. Clean up mesh topology: remove doubles within `1e-5 mm`, verify outward normals (`recalc_face_normals`), verify single connected component per solid part, and verify zero self-intersections.
6. Orient for lowest overhang risk and stable bed contact on `Z = 0.0`, center in XY, apply all transforms, and save `<job_dir>/model.blend`.

## Acceptance Criteria
- `<job_dir>/generate.py` is readable, parameterized, and executes cleanly headless.
- Every printed part is manifold, positive-volume, free of self-intersections and disconnected fragments, and sits flat on `Z = 0.0`.
- Overall dimensions match `specification.json` within profile tolerance (`±0.2 mm` or `0.5%`).
- Overhang risks (such as underside horizontal rails or seats) are either chamfered/mitigated or explicitly documented in `validation.json` and `report.md` for slicer support review.

## Related workflow
Use [headless tools](../blender-headless-tools/SKILL.md) for applied bevels. Inspect contact after beveling, especially around legs and mounting bosses.
