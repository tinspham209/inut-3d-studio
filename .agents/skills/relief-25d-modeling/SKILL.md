---
name: relief-25d-modeling
description: Generate reproducible Blender Python scripts for 2.5D reliefs, layered plaques, logos, signage, and keychains from SVG contours or 2D references.
---

# Skill: Relief and Layered 2.5D Modeling

Inherits all shared rules from [AGENTS.md](../../../AGENTS.md).

## Trigger
Use when `specification.json` classifies the job as `relief_25d` (SVG inputs, logos, badges, layered keychains, plaques, raised text/emblems).

## Constraints
- For SVG inputs, prioritize accurate closed contours imported via `bpy.ops.import_curve.svg` rather than arbitrary primitive approximations.
- Ensure every extruded contour is closed, manifold, outward-oriented, and rests solidly on a continuous base plate (or is explicitly separated for multi-color 3MF export without unintended floating islands).
- Keep raised layer steps clear and printable for a `0.4 mm` nozzle / `0.2 mm` layer height (prefer Z step heights in multiples of `0.2 mm`, e.g., `0.6 mm` to `1.2 mm` relief height on a `>= 2.0 mm` base).
- Ensure keyring holes or mounting holes have diameter `>= 2.0 mm` and edge wall margin `>= 1.6 mm` for PETG strength.

## Execution Workflow
1. Read `<job_dir>/specification.json` and `profiles/bambu_a1_petg.json`.
2. Initialize a clean millimeter scene via `scripts/lib/blender_common.py` (`setup_mm_scene()`).
3. Build the base layer:
   - If an SVG contour defines the outer silhouette, import via `import_svg_curves()`, verify closed splines, convert to mesh, fill cleanly (`2D` curve fill mode `BOTH`), extrude/solidify to base thickness, and normalize to the exact requested outer width/depth in mm.
   - Otherwise, construct the parameterized base plate with smooth rounded perimeter corners and clean topology.
4. Build raised relief layers:
   - Import inner SVG contours or build precise layered contours aligned to `Z = base_thickness` (or slightly overlapped by `0.05 mm` before exact boolean union if single-body, or cleanly touching/separated as distinct objects for multi-color 3MF).
   - Avoid razor-thin strokes `< 0.8 mm` wide; thicken or report unavoidable fine details in `specification.json` uncertainties.
5. Add through-holes (e.g., keyring hole) using clean `bmesh` or exact boolean difference with verified manifold output.
6. Ground the assembly at `Z = 0.0`, center in XY, apply all transforms (`apply_all_transforms()`), and save `<job_dir>/model.blend`.

## Acceptance Criteria
- `<job_dir>/generate.py` runs deterministically in headless Blender with exit code `0`.
- All exported parts are watertight, manifold, positively oriented, and match requested width/depth/thickness within profile tolerance.
- SVG contour geometry preserves the intended closed silhouette without degenerate spikes or open boundaries.
- Through-holes (if specified) cleanly penetrate the full base thickness with zero internal self-intersections.

## Related workflow
For transparent artwork compare the top projection using [silhouette comparison](../silhouette-comparison/SKILL.md). Verify holes separately.
