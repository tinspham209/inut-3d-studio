---
name: multiview-visual-recheck
description: Render six Workbench views of the generated 3D model, compare them against original reference images, and iterate fixes on generate.py up to 3 times.
---

# Skill: Multi-View Rendering and Visual Recheck

Inherits all shared rules from [AGENTS.md](../../../AGENTS.md).

## Trigger
Use automatically after headless Blender builds `model.blend`, validates geometry, and renders multi-view previews (`front`, `back`, `left`, `right`, `top`, `perspective`).

## Constraints
- Start with fast, inexpensive `BLENDER_WORKBENCH` studio/cavity renders (`640x640` default) before considering heavier engines.
- Always compare rendered previews against the original reference inputs AND `specification.json`.
- If a visual defect is found, fix `<job_dir>/generate.py` and re-run Blender. NEVER manually edit `model.stl` or `model-bambu-a1.3mf`.
- Enforce the iteration cap (`max_iterations = 3` by default).
- If multimodal visual inspection via the active AI coding agent is unavailable, unauthenticated, or confidence is insufficient (or if no reference images were supplied), return `NEEDS_REVIEW` honestly — NEVER fabricate a visual pass.

## Execution Workflow
1. Confirm all 6 preview PNGs exist in `<job_dir>/previews/`:
   - `preview_front.png`
   - `preview_back.png`
   - `preview_left.png`
   - `preview_right.png`
   - `preview_top.png`
   - `preview_perspective.png`
2. Inspect the original reference image(s) alongside all 6 rendered previews using the active AI coding agent's native image input or file-reading capability (e.g., via `scripts/lib/agent_adapters.py` for Codex, Claude Code, OpenCode, Antigravity, Gemini CLI, custom CLI agents, or directly in an interactive IDE agent session).
3. Inspect five explicit criteria:
   - **Silhouette**: Overall outline matches reference from primary view(s).
   - **Proportions**: Width/depth/height ratios and feature sizing match reference and `specification.json`.
   - **Missing Features**: Holes, reliefs, limbs, rails, or secondary details are present and properly located.
   - **Orientation**: Model stands upright (`+Z`) with flat printable base on `Z = 0`.
   - **Geometric Artifacts**: No stray spikes, inverted shading, floating parts, clipped bevels, or collapsed boolean remnants.
4. Output structured JSON verdict: `PASS`, `FIX_REQUIRED` (with concrete script-level edits for `generate.py`), or `NEEDS_REVIEW`.
5. If `FIX_REQUIRED` and `iteration < max_iterations`, apply fixes to `<job_dir>/generate.py`, re-run the Blender pipeline, and repeat from Step 1.

## Acceptance Criteria
- All 6 multi-view PNGs exist and are non-empty.
- Every visual review iteration is logged in `<job_dir>/logs/` and summarized in `<job_dir>/report.md`.
- Final visual status is honestly recorded as `PASS`, `NEEDS_REVIEW`, or `FAIL` (or `SKIPPED_NO_REFERENCE` for geometry-only tests without reference images).

## Evidence for the orchestrator
Return `reference_images_inspected` (boolean), `inspected_views` (only the view
names actually inspected, e.g. `front`), `confidence` and nonempty `findings`.
Compare landmarks at a matching camera angle and separate inferred geometry
from observed features. An incomplete view set, low confidence or missing
evidence requires NEEDS_REVIEW. Include all fields again after each repair.

## Related workflow
Consult [silhouette comparison](../silhouette-comparison/SKILL.md) when metrics exist. Reject improvements obtained by changing the camera or moving the reference.
