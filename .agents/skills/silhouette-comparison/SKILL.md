---
name: silhouette-comparison
description: Compare a transparent orthographic PNG with its matching Workbench projection and diagnose weak silhouette overlap.
---

Follow [AGENTS.md](../../../AGENTS.md). See [source provenance](../../../vendor/skills.lock.json).

Enable with `--silhouette-view top` for flat artwork, or specify the matching
orthographic view of a cutout as the first PNG. Exclude shadows, extra objects,
perspective photos and contact sheets. Only this preview uses a transparent film.

Read validation.json → silhouette. The two alpha masks are cropped independently,
centered, scaled uniformly to 160 pixels and compared using intersection / union.
Read band_delta from top to bottom. A positive band has excess foreground, a
negative band is missing mass. Inspect the image too, as opposite errors cancel.
For low overlap compare the largest difference to the calibrated landmark,
correct the blockout and rebuild. Keep the reference, camera and threshold fixed.

A high score cannot verify scale, thickness, face paint, occluded features or
actual inspection. An opaque reference yields NOT_PERFORMED. Compare runs with
`python3 scripts/regression.py BEFORE AFTER` before accepting a skill change.
