---
name: blender-headless-tools
description: Use pinned Blender Python tools for applied bevels, sculpt blockouts and safe evaluated geometry in headless jobs.
---

Follow [AGENTS.md](../../../AGENTS.md). See [source provenance](../../../vendor/skills.lock.json).

## Generator API
Import `from lib.modeling import bevel, sculpt` within generate.py.
The adapter uses the locked EL4CTEO tools in vendor/upstream/blender.
Use explicit Blender-unit values in this project's mm scene. Ignore upstream
metre examples and never run the upstream CLI as a replacement pipeline.

- Hard surface: finish real booleans, remove cutters, apply scale. On a clean
  body call `bevel(body, width_mm=0.4, segments=2)` when edge clearance allows.
  Recheck the bore, corner clearance and contact patches. Skip bevels on seats
  that must stay flat. Never use shading as a substitute for raised geometry.
- Organic: join overlapping blockout masses into one object, apply scale and
  update the view layer. Try `sculpt(body, voxel_mm=0.5, smooth=2)` for a 40 mm
  body. Remesh erases fine detail and can shrink the envelope. Refit bounds
  and add holes, keyed joints and colored faces afterwards. Keep separate
  moving parts separate. Never enter interactive Sculpt mode.
- For generated arrays use the blender-geometry-nodes skill. For output,
  call clean_mesh and center_and_ground after finalizing geometry.

## Acceptance
Run tests/fixtures/tool_smoke.py through Blender after an upstream change.
Inspect evaluated triangles, signed volume and dimensions, then six previews.
If a Blender API is unavailable record the operation and version, then use
the equivalent bmesh construction in the source generator.
