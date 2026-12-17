---
name: retro
description: Run automatically after every 3D model generation job to produce a structured retrospective covering what went well (Làm tốt), issues/blockers (Chưa tốt / Vướng), and concrete source-level improvement actions (Action: Sửa gì ở đâu trong source hiện tại).
---

# Skill: Post-Job Retrospective (`retro`)

Inherits all shared rules from [AGENTS.md](../../../AGENTS.md).

## Trigger
Trigger **automatically after every model generation, iteration, or validation job completes** (regardless of whether the final job status is `PASS`, `NEEDS_REVIEW`, or `FAIL`), right after `<job_dir>/validation.json`, `<job_dir>/report.md`, and 6-view previews are produced.

## Constraints
- Ground every point in observed evidence from the completed job (`specification.json`, `generate.py`, `validation.json`, `previews/*.png`, and `logs/*`). Do not write generic filler.
- Every item under **Action** MUST specify the **exact file/location in the current repository** (for example: `scripts/lib/blender_common.py`, `scripts/lib/validate_mesh.py`, `scripts/lib/render_views.py`, `scripts/orchestrate.py`, `.agents/skills/<skill>/SKILL.md`, `profiles/bambu_a1_petg.json`, or `prompt.md`) and **exactly what to change**.
- Respect `AGENTS.md` §7:
  - **NEVER automatically relax manufacturing acceptance thresholds** in `profiles/bambu_a1_petg.json`.
  - Clearly label each action as either:
    - `safe-fix` (deterministic bug fix, helper improvement, prompt clarification), OR
    - `proposal-needs-regression` (changes to skills or manufacturing thresholds — must be proposed, reviewed, and verified with `./tests/run_benchmarks.sh` before adoption).

## Execution Workflow
1. Read the completed job artifacts:
   - `<job_dir>/specification.json`
   - `<job_dir>/generate.py`
   - `<job_dir>/validation.json`
   - `<job_dir>/report.md`
   - `<job_dir>/logs/*` (Blender logs, iteration logs, visual recheck findings)
2. Evaluate the run across three mandatory sections:
   - **1. Làm tốt (What Went Well)**:
     - Dimensions accuracy, clean mesh topology, STL/3MF round-trip pass, render clarity, fast runtime, reusable geometry helpers/patterns that worked cleanly.
   - **2. Chưa tốt / Vướng (What Didn't Go Well / Blockers)**:
     - Deterministic failures, approximate manufacturing warnings (overhangs, thin walls, bed contact), visual recheck discrepancies, extra iterations required, missing input info, or script/tooling friction — always include the **root cause**.
   - **3. Action: Sửa gì ở đâu trong source hiện tại (Concrete Repo Actions)**:
     - Provide an actionable table pointing to exact files/functions in the current repo, what to add/fix, why it improves future jobs, and whether it is `safe-fix` or `proposal-needs-regression`.
3. Write (or update) `<job_dir>/retro.md` with the structured output below AND present the concise 3-part summary in the final response to the user.

## Required Output Template (`<job_dir>/retro.md`)

```markdown
# Retro — `<job_name>` (`<final_status>`)

- **Job Directory**: `<job_dir>`
- **Workflow**: `<workflow_type>` | **Status**: `<PASS / NEEDS_REVIEW / FAIL>` | **Iterations**: `<N>` | **Wall Time**: `<seconds>s`

## 1. Làm tốt
- <Điểm làm tốt cụ thể kèm số liệu / bằng chứng từ job>

## 2. Chưa tốt / Vướng
- <Lỗi, cảnh báo, bước bị vướng, hoặc điểm chưa giống ảnh gốc — kèm nguyên nhân gốc (root cause)>

## 3. Action: Sửa gì ở đâu trong source hiện tại
| Mức độ | File / Vị trí trong source | Sửa gì | Lý do / Kết quả kỳ vọng | Phân loại |
| --- | --- | --- | --- | --- |
| P0/P1/P2 | `<path/to/file.py>` (`<function/section>`) | `<Mô tả cụ thể thay đổi>` | `<Giúp lần chạy sau tránh lỗi gì / nhanh hơn thế nào>` | `safe-fix` / `proposal-needs-regression` |
```

## Acceptance Criteria
- `<job_dir>/retro.md` exists and contains all three required sections: **Làm tốt**, **Chưa tốt / Vướng**, and **Action: Sửa gì ở đâu trong source hiện tại**.
- Every action references a real file path in the current repository and concrete edit intent.
- No manufacturing threshold in `profiles/*.json` was silently weakened.
- If the user approves any action from the retro, apply the edit and run `./tests/run_benchmarks.sh` to verify zero regressions.

## Related workflow
For a proposed change use [skill regression](../skill-regression/SKILL.md) to compare frozen jobs before adoption.
