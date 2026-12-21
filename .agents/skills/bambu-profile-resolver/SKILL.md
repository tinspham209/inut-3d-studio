---
name: bambu-profile-resolver
description: Resolve trusted local BBL machine, process and PETG presets for an A1 trial slice and interpret per-plate estimates.
---

Follow [AGENTS.md](../../../AGENTS.md). See [source provenance](../../../vendor/skills.lock.json).

Use a profiles directory containing BBL.json and its BBL subtree. The A1
writer resolves the stock machine, 0.20 mm Standard process and Generic PETG
for the project. The installed profile directory is detected relative to the
Studio binary and can be set with `BAMBU_PROFILES_ROOT`. For a separate STL
experiment use `--profiles-root` or `profiles_root` in `--studio-config`.

Resolve each chain parent first, then includes in order, then the selected
preset. Verify the nozzle, material, bed and process settings before slicing.
Missing parents, cycles and incompatible printer restrictions require review.
For custom user presets use complete resolved JSON paths instead.

Read logs/studio.json → estimates. Match each plate by index. time_s is the
slicer's prediction in seconds. weight_g comes from plate metadata or the sum
of available filament masses when every row is known. Missing data is null.
Inspect actual Studio settings and preview before using estimates for pricing.
