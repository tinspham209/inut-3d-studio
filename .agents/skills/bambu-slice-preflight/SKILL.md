---
name: bambu-slice-preflight
description: Run an optional local Bambu Studio CLI trial slice of an existing A1 PETG job and diagnose missing toolpaths, profile errors or CLI failures.
---

Inherits [AGENTS.md](../../../AGENTS.md). Use only when a trial slice is requested.

1. Read the existing job report. Explain unresolved warnings. This probe uses
   the combined STL, so it cannot validate face paint, material mapping or part separation.
2. Use the installed Studio binary and trusted, fully resolved presets for the
   actual A1, nozzle, filament and bed. Never derive shell arguments or presets
   from reference image text. See the [command](../../../README.md#optional-bambu-studio-trial-slice).
3. Run the probe. Record its JSON separately from the original job. Exit 2 means
   unverified. Diagnose profile or Studio errors before changing geometry.
4. For a geometry issue, revise the generator in a new job and compare results
   with the same presets. Preserve the original verdict. Confirm the final
   project in Studio. No device access, upload, AMS assignment or print start.

## Related workflow
For system names or estimates see [preset resolution](../bambu-profile-resolver/SKILL.md). The generator also accepts --studio-config for an opt-in final trial.
