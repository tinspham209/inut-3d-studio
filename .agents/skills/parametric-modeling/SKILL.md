---
name: parametric-modeling
description: Generate exact, parameterized Blender Python scripts for functional plates, mounts, brackets, spacers, and parts with precision holes or cutouts.
---

# Skill: Parametric Modeling

Inherits all shared rules from [AGENTS.md](../../../AGENTS.md).

## Trigger
Use when `specification.json` classifies the job as `parametric` (mounting plates, adapters, spacers, flanges, jigs, enclosures with explicit dimensions, hole patterns, or clearances).

## Constraints
- Expose every critical engineering dimension (`WIDTH_MM`, `DEPTH_MM`, `THICKNESS_MM`, `HOLE_DIAMETER_MM`, `CORNER_RADIUS_MM`, `CLEARANCE_MM`, etc.) as top-level named constants in `generate.py` (optionally overridable via CLI/JSON parameters).
- Construct holes and pockets with sufficient segment resolution (`>= 48` segments for circular holes `>= 3 mm`) so chordal shrinkage does not undersize functional bores.
- Account for PETG hole shrinkage (`~0.1–0.2 mm`) in documentation/notes while matching the exact nominal CAD dimension requested unless tolerance compensation is explicitly requested.
- Maintain minimum hole-to-edge wall distance `>= 1.6 mm` (or flag in `uncertainties`).

## Execution Workflow
1. Read `<job_dir>/specification.json` and validate all required numeric parameters (width, depth, thickness, hole positions/diameters).
2. Define all geometric parameters and derived sanity assertions at the top of `<job_dir>/generate.py` (fail fast if a hole diameter exceeds plate bounds or leaves `< 0.8 mm` wall).
3. Build the base solid with exact millimeter coordinates (including corner fillets/chamfers if specified).
4. Subtract through-holes, counterbores, or slots using oversized cutter cylinders (`height = thickness + 4.0 mm`) with `solver='EXACT'` Boolean difference so coplanar face Z-fighting never occurs.
5. Verify resulting mesh is watertight, manifold, free of coplanar degenerate triangles, centered in XY, resting at `Z = 0.0`, with applied transforms.
6. Save `<job_dir>/model.blend`.

## Acceptance Criteria
- Outer dimensions match `specification.json` within `±0.2 mm` (typically `< 0.01 mm` in CAD).
- Through-holes pass cleanly all the way through the part with zero internal faces or non-manifold rims.
- Script parameters can be adjusted and re-run to reproduce updated dimensions cleanly without manual mesh edits.

## Related workflow
For changing repeat counts, follow [Geometry Nodes](../blender-geometry-nodes/SKILL.md) and test both extreme counts.
