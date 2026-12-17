# INUT 3D Studio — GitHub Copilot Instructions

This repository is agent-agnostic. Follow all shared engineering rules, millimeter coordinate conventions, untrusted-input policies, and Bambu Lab A1 PETG standards defined in [AGENTS.md](../AGENTS.md) and the project skills in `.agents/skills/*/SKILL.md`.

Use `./scripts/generate.sh --agent none` to scaffold jobs and prompt packs for interactive sessions, then execute `./scripts/generate.sh --script <job_dir>/generate.py` or `--validate-only <job_dir>` to run deterministic headless Blender validation, 6-view rendering, and STL/3MF export.
