---
name: bambu-slice-preflight
description: Verify the final A1 project with a local Bambu Studio trial slice and diagnose missing toolpaths, settings or slicer errors.
---

Inherits [AGENTS.md](../../../AGENTS.md). Use when the harness checks the final A1 project or a standalone trial is requested.

1. Read geometry validation and confirm the job produced `model-bambu-a1.3mf`.
2. Run Studio directly on that project with its settings and plate placement.
   Compare the effective settings and inspect Studio warnings and material use
   by project color slot. See the [command](../../../README.md#optional-bambu-studio-trial-slice).
3. The integrated job records `logs/studio.json`. A standalone check prints its
   JSON to stdout. Exit 2 means the project still needs review. Diagnose preset,
   geometry and toolpath evidence before changing source.
4. For a geometry issue, revise the generator in a new job and compare results
   with the same presets. Preserve the original verdict. Confirm the final
   project in Studio. No device access, upload, AMS assignment or print start.

## Related workflow
For system names or estimates see [preset resolution](../bambu-profile-resolver/SKILL.md). The generator accepts `--studio-config` for a separate single-material STL experiment.
