---
name: organic-approximation
description: Generate reproducible Blender Python scripts for smooth, stylized organic shapes and mascots while explicitly distinguishing observed from inferred geometry.
---

# Skill: Organic Approximation

Inherits all shared rules from [AGENTS.md](../../../AGENTS.md).

## Trigger
Use when `specification.json` classifies the job as `organic` (mascots, figurines, toys, rounded characters, stylized biological forms).

## Constraints
- Clearly document observed vs inferred geometry in `specification.json` and `generate.py` comments (e.g., front silhouette observed from reference; rear curvature, tail/back thickness, and flat printable base inferred).
- Do NOT claim photorealistic or neural 3D reconstruction; construct clean, reproducible procedural/subdivision geometry.
- Ensure the bottom of the figurine has a flat printable contact pad on `Z = 0.0` (slice or flatten base) to prevent rolling or bed adhesion failure on the Bambu Lab A1 with PETG.
- Avoid thin dangling appendages (`< 1.6 mm` diameter) and severe unsupported horizontal overhangs (`> 50 deg`) where smooth tapered transitions can keep the form printable.

## Execution Workflow
1. Read `<job_dir>/specification.json` and review `observed_features` vs `inferred_features`.
2. Block out primary volumes (torso, head, ears/limbs/accessories) in millimeters using smooth primitives, subdivision-surface cages, or lofted `bmesh` profiles.
3. Ensure overlapping sub-volumes fuse cleanly into a single watertight solid using exact Boolean union or Voxel Remesh (`voxel_size` tuned to detail vs triangle budget, e.g., `0.4 mm`–`0.6 mm` to keep memory well within Apple Silicon 16 GB limits and triangle count under `40,000` for exact self-intersection checks).
4. Flatten the bottom contact surface cleanly at `Z = 0.0` (e.g., boolean intersect/bisect with `Z >= 0` half-space) so bed adhesion area is adequate (`>= 16 mm^2`).
5. Apply modifiers, clean duplicate vertices, recalculate outward normals, verify single manifold component, apply transforms, and save `<job_dir>/model.blend`.

## Acceptance Criteria
- `<job_dir>/generate.py` executes cleanly in headless Blender with bounded memory and triangle count.
- Output mesh is watertight, manifold, single-component (unless intentionally multi-part), positive-volume, and rests flat on `Z = 0.0`.
- `specification.json` and `report.md` explicitly distinguish observed features from inferred geometry.
- Any organic overhangs exceeding `45 deg` are honestly reported for slicer support review.

## Related workflow
Use [headless tools](../blender-headless-tools/SKILL.md) for a coarse voxel pass on joined masses before cutting dimension-critical features.
