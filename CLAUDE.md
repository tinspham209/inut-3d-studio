# INUT 3D Studio — Claude Code Bridge

This repository is agent-agnostic. All shared engineering rules, millimeter conventions, security policies, and manufacturing standards live in [AGENTS.md](AGENTS.md).

- Read and follow [AGENTS.md](AGENTS.md) before modifying files or generating 3D scripts.
- Project skills live under `.agents/skills/*/SKILL.md` (read the relevant `SKILL.md` for image analysis, modeling workflow, visual recheck, and mesh validation).
- Run `./scripts/doctor.sh` to check local Blender and agent CLI readiness, and `./scripts/generate.sh --agent claude ...` (or `--agent none` for interactive sessions).
