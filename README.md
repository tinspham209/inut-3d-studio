# INUT 3D Studio

Agent-agnostic, local, reproducible image-to-printable-3D-model pipeline engineered for **macOS Apple Silicon**, **Blender LTS (headless)**, **any local AI coding agent**, and **Bambu Lab A1 (PETG, 0.4 mm nozzle)**.

> **Scope & Honesty Boundaries**
> - Works with **any local AI coding agent** (`codex`, `claude`, `opencode`, `agy`, `gemini`, `--agent custom`, or interactive IDE agents via `--agent none`) plus Blender LTS, Blender bundled Python, and Python standard library only.
> - Does **not** claim neural image-to-3D reconstruction.
> - Use `model-bambu-a1.3mf` for A1 color review or `model-color.3mf` for standard RGB. Confirm presets in Bambu Studio. No automatic AMS assignment or printer control. Optional Studio probes discard temporary toolpaths.
> - Outputs are **never production-approved** without slicer review (Bambu Studio) and a physical test print where functionally critical.

## Supported AI Coding Agents

| `--agent` | Target Tool | Image Input / Inspection | Permissions Mode |
| --- | --- | --- | --- |
| `auto` *(default)* | First installed local CLI (`INUT_AGENT_ORDER`: `codex,claude,opencode,agy,gemini`), else `none` | Adapter-native | Safe workspace-scoped |
| `codex` | OpenAI Codex CLI (`codex exec`) | Native `-i <image>` | `--sandbox workspace-write` |
| `claude` | Claude Code CLI (`claude -p`) | Native `Read` tool on workspace paths | `--permission-mode acceptEdits` |
| `opencode` | OpenCode CLI (`opencode run`) | Native `-f <image>` | Workspace `--dir` |
| `agy` | Antigravity CLI (`agy -p`) | Native `read_file` on workspace paths | `--mode accept-edits` |
| `gemini` | Gemini CLI (`gemini -p`) | Workspace image paths | Default user config |
| `custom` | Any CLI or wrapper via `--agent-cmd` / `INUT_AGENT_CMD` | `{images}` / `INUT_IMAGES` + `{prompt_file}` | User-controlled |
| `none` | Any IDE agent (Cursor, Windsurf, Copilot, Antigravity IDE, Claude Code TUI) or manual workflow | Writes `<job_dir>/prompts/*.md` | No CLI subprocess |

> **Zero Global Config Mutation**: INUT 3D Studio never modifies `~/.codex/*`, `~/.claude/*`, or any global user agent config. Pass `--model <id>` or set `INUT_AGENT_MODEL` only when you want a per-run override.

## Quick Start

### 1. Run Multi-Agent Environment Doctor
```bash
./scripts/doctor.sh
# Or probe a specific agent backend:
./scripts/doctor.sh --agent claude
./scripts/doctor.sh --skip-live-agent
```
Verifies Apple Silicon architecture, Blender headless discovery, Python API compatibility, nonzero exit codes on exceptions, STL unit fidelity, Workbench rendering, and all locally installed AI coding agents. Results are saved to [docs/DOCTOR_REPORT.md](docs/DOCTOR_REPORT.md) and `docs/doctor_report.json`.

### 2. Generate a Printable 3D Model

Before modeling, the CLI estimates dominant colors from visible raster samples or static SVG paints. When it finds more than four, it recommends four by area and contrast, lists proposed merges and waits for your choice. Review flags, lettering and outlines carefully. A photograph, gradients or CSS may need manual correction. An unattended run stops with exit 2 and writes `prompts/00_palette.md`. Repeat the command with the chosen option. Each run gets a new folder.

| Choice | Option |
| --- | --- |
| Accept the proposed four | `--palette four` |
| Keep the source material colors | `--palette original` |
| Provide your own four | `--palette '#0044CC,#FFDD00,#FFFFFF,#111111'` |

The estimate uses Blender for PNG and JPEG. SVG paint extraction uses the Python standard library. A color choice applies to future previews and exports from that job. Existing jobs remain untouched. Supply all relevant dimensions to avoid a draft.


```bash
# Auto-detect available local AI coding agent
./scripts/generate.sh input/reference.png --name sample --width 50 --type auto

# Explicitly pick your preferred AI coding agent
./scripts/generate.sh input/reference.png --name sample --width 50 --agent claude
./scripts/generate.sh input/reference.png --name sample --width 50 --agent opencode
./scripts/generate.sh input/reference.png --name sample --width 50 --agent agy
./scripts/generate.sh input/reference.png --name sample --width 50 --agent codex

# Use ANY custom agent CLI or wrapper script
./scripts/generate.sh input/reference.png --name sample --width 50 \
  --agent custom --agent-cmd "my-agent --prompt-file {prompt_file} --out {output_file}"

# Interactive / IDE agent handoff (Cursor, Windsurf, Copilot, etc.) — writes prompt pack in <job_dir>/prompts/
./scripts/generate.sh input/reference.png --name sample --width 50 --agent none

# Multiple reference images with explicit dimensions
./scripts/generate.sh input/front.png input/side.png --name mascot --width 60 --height 80 --type organic

# Plan-only mode (analysis + specification.json + prompt pack without Blender generation)
./scripts/generate.sh input/reference.png --name sample --width 50 --plan-only

# Validate-only mode on an existing .blend, .py, or job directory
./scripts/generate.sh --validate-only output/<job_id>/model.blend

# Deterministic Blender Python script execution through full validate -> render -> export pipeline
./scripts/generate.sh --script tests/fixtures/bench_01_calibration_cube.py --name cube20 --width 20 --depth 20 --height 20
```

### 3. Try an image-based job and compare revisions

For transparent artwork matching the top view, supply the actual dimensions.
For other cutouts use the matching front/back/left/right view. Omit the
silhouette flags for photos, SVGs, opaque backgrounds and perspective artwork.

```bash
./scripts/generate.sh input/emblem.png --agent codex --type relief_25d \
  --width 50 --depth 28 --height 4.2 --silhouette-view top --min-iou 0.85
python3 scripts/regression.py output/BEFORE output/AFTER
```

The optional mask test compares the first PNG against one transparent
Workbench preview. It preserves aspect ratio and normalizes translation
and scale. The default 0.85 threshold is a starting heuristic. In automatic
mode low overlap feeds signed band errors back into the next generation
attempt within the existing limit. Explicit scripts and validation-only
jobs report diagnostics without editing source. A missing mask or low final
overlap requires review. Inspect all views, holes, scale and face paint
separately. See [skill integration and evaluation](docs/SKILL_INTEGRATION.md).

### 4. Run the 8-Case Benchmark Acceptance Suite
```bash
./tests/run_benchmarks.sh
```
Executes all 8 manufacturing acceptance benchmarks plus unit tests for the stdlib 3MF exporter and pluggable AI agent adapters (including an end-to-end custom agent loop test), and writes [docs/BENCHMARK_REPORT.md](docs/BENCHMARK_REPORT.md).

## Project Layout

- [AGENTS.md](AGENTS.md) — Universal shared engineering rules (single source of truth).
- [CLAUDE.md](CLAUDE.md), [GEMINI.md](GEMINI.md), [.github/copilot-instructions.md](.github/copilot-instructions.md), [.cursor/rules/inut-3d-studio.mdc](.cursor/rules/inut-3d-studio.mdc) — Thin cross-agent bridges pointing to `AGENTS.md` and `.agents/skills/`.
- [.codex/config.toml](.codex/config.toml) — Optional project-local Codex sandbox config (`workspace-write`).
- [16 project skills](.agents/skills/) — [workflow routes and provenance](docs/SKILL_INTEGRATION.md).
- [prompt.md](prompt.md) — Copy-paste reusable prompt playbook for interactive AI coding agent sessions.
- `profiles/bambu_a1_petg.json` — Configurable Bambu Lab A1 PETG (0.4 mm nozzle) limits.
- `scripts/` — `doctor.sh`, `generate.sh`, `orchestrate.py`, `run_pipeline_blender.py`, and `scripts/lib/` (`agent_adapters.py`, `common.py`, `blender_common.py`, `validate_mesh.py`, `render_views.py`, `export_artifacts.py`, `threemf.py`).
- `tests/` — Stdlib 3MF tests, multi-agent adapter tests, and 8-case manufacturing benchmark suite.
- `docs/` — [ARCHITECTURE.md](docs/ARCHITECTURE.md), [DOCTOR_REPORT.md](docs/DOCTOR_REPORT.md), [BENCHMARK_REPORT.md](docs/BENCHMARK_REPORT.md), [RETRO.md](docs/RETRO.md).

## Output Structure (Immutable Per Job)

Every invocation allocates a unique directory `output/<YYYYMMDD_HHMMSS>_<slug>_<hex>/` and never overwrites previous jobs:
- `model.blend`, `model.stl`, `model.3mf` (geometry)
- For two or more material colors, `model-color.3mf` (RGB per triangle) and `model-bambu-a1.3mf` (A1 0.4 mm, Generic PETG references and face paint for review). Open the latter as a project. A standard RGB import can show a configuration notice before the color mapping dialog.
- `generate.py`, `specification.json`, `validation.json`
- `report.md`, `retro.md`
- `prompts/` (stage prompt packs usable by any CLI or IDE agent)
- `previews/preview_{front,back,left,right,top,perspective}.png`
- `logs/`

## Exit Codes
- `0` — `PASS`
- `2` — `NEEDS_REVIEW` (draft mode, approximate warnings, interactive handoff, or visual review unavailable/inconclusive)
- `1` — `FAIL` (execution failure or deterministic mesh/dimension/export failure)
- `64` — Invalid CLI arguments or unsupported input files

## Optional Bambu Studio trial slice

For an integrated trial add `--studio-config profiles/studio-a1.example.json`
to generate.sh. Confirm the example matches your actual plate, presets and
installation first. The probe runs once after final geometry validation and
skips failed jobs. It never upgrades a job. Missing Studio, a failed probe,
or incomplete effective settings require review. Inspect logs/studio.json
for per-plate time_s and weight_g (null if unavailable). These estimates
cover the single-material combined STL only.

To use custom resolved presets, omit profiles_root from a local copy of the
config and set machine/process/filament to JSON paths relative to that copy.
For a standalone probe use three trusted, fully resolved JSON configurations
(machine, process and filament). The repository manufacturing limits JSON is
not a slicer preset. Replace the example bed with the actual plate.

```bash
python3 scripts/bambu_preflight.py output/YOUR_JOB \
  --machine /path/to/a1.json --process /path/to/process.json \
  --filament /path/to/petg.json --bed "Textured PEI Plate"
```

Set BAMBU_CLI to the absolute executable path if discovery fails. The command
checks A1, 0.4 mm, PETG and layer height fields, then asks Studio to slice
model.stl in a temporary directory. Exit 0 means Studio completed and the ZIP
contains nonempty plate G-code. Exit 2 means unverified. Temporary toolpaths
are discarded. Review effective settings and color projects separately in Studio.
The probe never changes the job verdict or sends a print.

Custom visual adapters must now report actual reference inspection, all six
view names, confidence and findings per the [review skill](.agents/skills/multiview-visual-recheck/SKILL.md).
Older verdict-only responses yield NEEDS_REVIEW.

Design references: [Blender headless practices](https://github.com/MartinRapcan/blender-claude-skill),
[reference comparison](https://github.com/majidmanzarpour/blender-game-skills),
[Bambu CLI usage](https://github.com/bambulab/BambuStudio/wiki/Command-Line-Usage)
and [3MF workflow](https://github.com/tkoenig/agent-skills/blob/main/skills/bambu-3mf/SKILL.md).
