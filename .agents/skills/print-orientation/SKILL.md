---
name: print-orientation
description: Compare six axis-aligned print orientations per mesh for PETG support exposure and bed contact.
---

Follow [AGENTS.md](../../../AGENTS.md). See [source provenance](../../../vendor/skills.lock.json).

Read validation.json → objects[].orientations_approx. Each row names the original
axis to point upward. +Z preserves orientation. -Z flips the part upside down.
Rows with contact are sorted by least steep area then greatest contact.

Review the top candidates against hole quality, visible face texture, stress
direction and assembly alignment. The estimate ignores bridging, toolpaths,
support interfaces and stability. A narrow contact strip can still tip over.
Do not independently rotate pieces of a registered multicolor assembly.
If changing the orientation, create a new generator job, ground the new pose,
update the camera mapping and requested bounds explicitly and inspect it in Studio.
