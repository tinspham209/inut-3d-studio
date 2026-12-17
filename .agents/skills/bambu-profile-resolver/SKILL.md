---
name: bambu-profile-resolver
description: Resolve trusted local BBL machine, process and PETG presets for an A1 trial slice and interpret per-plate estimates.
---

Follow [AGENTS.md](../../../AGENTS.md). See [source provenance](../../../vendor/skills.lock.json).

Use a profiles directory containing BBL.json and its BBL subtree. Select exact
names from machine_list, process_list and filament_list. Do not guess a nearby
printer or substitute PLA. Use --profiles-root with scripts/bambu_preflight.py,
or profiles_root in a trusted --studio-config JSON file.

Resolve each chain parent first, then includes in order, then the selected
preset. Verify the nozzle, material, bed and process settings before slicing.
Missing parents, cycles and incompatible printer restrictions require review.
For custom user presets use complete resolved JSON paths instead.

Read logs/studio.json → estimates. Match each plate by index. time_s is the
slicer's prediction in seconds. weight_g comes from plate metadata or the sum
of available filament masses when every row is known. Missing data is null.
Inspect actual Studio settings and preview before using estimates for pricing.
