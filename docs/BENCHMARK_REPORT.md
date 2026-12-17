# INUT 3D Studio — Acceptance Benchmark Report

- **Timestamp (UTC)**: `2026-12-17T10:47:24+00:00`
- **Overall Suite Result**: **PASS** (8/8 benchmarks + unit tests + CLI modes)
- **Total Wall Time**: `19.04 s`
- **Image-Based Visual Fidelity Tested**: `False` — All 8 benchmarks verify geometry generation, SVG closed contours, mesh/printability validation, STL/3MF unit conversion & multi-part export, exit codes, and 6-view Workbench preview rendering. Live multimodal AI reference-image fidelity is tested only when an authenticated AI coding agent runs with real reference images.

## 8-Case Manufacturing Benchmark Matrix

| ID | Benchmark | Suite Result | Exit Code | Validation Status | Measured Dims (mm) | Time (s) |
| --- | --- | --- | --- | --- | --- | --- |
| `bench_01` | 20mm Calibration Cube | **PASS** | `0` | `PASS` | `[20.0, 20.0, 20.0]` | `1.11` |
| `bench_02` | 50mm Layered Relief Keychain (SVG Closed Contour) | **PASS** | `0` | `PASS` | `[50.0, 28.0, 4.2]` | `1.23` |
| `bench_03` | Hard-Surface Miniature Chair | **PASS** | `2` | `NEEDS_REVIEW` | `[32.0, 32.0, 56.0]` | `1.09` |
| `bench_04` | Simple Organic Mascot | **PASS** | `2` | `NEEDS_REVIEW` | `[34.8217, 32.3117, 52.0542]` | `1.54` |
| `bench_05` | Parametric Plate with Through-Hole (60x40x4mm, 12mm bore) | **PASS** | `0` | `PASS` | `[60.0, 40.0, 4.0]` | `1.04` |
| `bench_06` | Invalid Mesh Rejection Test | **PASS** | `1` | `FAIL` | `[57.0, 20.0, 25.0]` | `0.99` |
| `bench_07` | Export Unit-Conversion Regression (Meter Scene -> 20mm STL/3MF) | **PASS** | `0` | `PASS` | `[20.0, 20.0, 20.0]` | `1.02` |
| `bench_08` | Multi-Part 3MF Export Test (2 Distinct Objects) | **PASS** | `0` | `PASS` | `[68.0, 28.0, 4.0]` | `1.11` |

## CLI Mode & Unit Test Checks

- `test_*.py` (3MF, palette, agent adapters and CLI): **PASS**
- `chair_braced`: **PASS** (exit `0`) — Same size with reduced overhangs.
- `cli_validate_only_mode`: **PASS** (exit `0`) — Validated existing model.blend into a new non-overwriting job directory.
- `cli_plan_only_mode`: **PASS** (exit `2`) — Executed --plan-only --agent none on SVG input, generating specification.json and portable IDE/CLI prompt pack.

## Per-Benchmark Assertions

### `bench_01` — 20mm Calibration Cube
- Job directory: `/Users/tin.phamv/work/personal/inut-3d-studio/output/benchmarks/20261217_174712_bench01_cube20_0aaf`
- OK: exit_code=0 in [0]
- OK: All 14 required artifacts + 6 PNG previews present
- OK: deterministic_failures == 0
- OK: No approximate check marked as guaranteed PASS
- OK: dimensions_mm=[20.0, 20.0, 20.0] matches target [20.0, 20.0, 20.0]
- OK: 3MF verified (unit=millimeter, objects=1, dims=[20.0, 20.0, 20.0])

### `bench_02` — 50mm Layered Relief Keychain (SVG Closed Contour)
- Job directory: `/Users/tin.phamv/work/personal/inut-3d-studio/output/benchmarks/20261217_174713_bench02_keychain50_1c97`
- OK: exit_code=0 in [0]
- OK: All 14 required artifacts + 6 PNG previews present
- OK: deterministic_failures == 0
- OK: No approximate check marked as guaranteed PASS
- OK: dimensions_mm=[50.0, 28.0, 4.2] matches target [50.0, 28.0, 4.2]
- OK: 3MF verified (unit=millimeter, objects=1, dims=[50.0, 28.0, 4.2])

### `bench_03` — Hard-Surface Miniature Chair
- Job directory: `/Users/tin.phamv/work/personal/inut-3d-studio/output/benchmarks/20261217_174715_bench03_chair_618c`
- OK: exit_code=2 in [0, 2]
- OK: All 14 required artifacts + 6 PNG previews present
- OK: deterministic_failures == 0
- OK: Approximate overhang warning honestly surfaced (`guarantee: false`)
- OK: No approximate check marked as guaranteed PASS
- OK: dimensions_mm=[32.0, 32.0, 56.0] matches target [32.0, 32.0, 56.0]
- OK: 3MF verified (unit=millimeter, objects=1, dims=[32.0, 32.0, 56.0])

### `bench_04` — Simple Organic Mascot
- Job directory: `/Users/tin.phamv/work/personal/inut-3d-studio/output/benchmarks/20261217_174716_bench04_mascot_c343`
- OK: exit_code=2 in [0, 2]
- OK: All 14 required artifacts + 6 PNG previews present
- OK: deterministic_failures == 0
- OK: No approximate check marked as guaranteed PASS
- OK: 3MF verified (unit=millimeter, objects=1, dims=[34.8217, 32.3117, 52.0542])

### `bench_05` — Parametric Plate with Through-Hole (60x40x4mm, 12mm bore)
- Job directory: `/Users/tin.phamv/work/personal/inut-3d-studio/output/benchmarks/20261217_174717_bench05_plate_hole_b4fb`
- OK: exit_code=0 in [0]
- OK: All 14 required artifacts + 6 PNG previews present
- OK: deterministic_failures == 0
- OK: No approximate check marked as guaranteed PASS
- OK: dimensions_mm=[60.0, 40.0, 4.0] matches target [60.0, 40.0, 4.0]
- OK: 3MF verified (unit=millimeter, objects=1, dims=[60.0, 40.0, 4.0])

### `bench_06` — Invalid Mesh Rejection Test
- Job directory: `/Users/tin.phamv/work/personal/inut-3d-studio/output/benchmarks/20261217_174718_bench06_invalid_mesh_1ec0`
- OK: exit_code=1 in [1]
- OK: All 14 required artifacts + 6 PNG previews present
- OK: deterministic_failures == 4 (>= 3 as expected)
- OK: check `watertight_manifold` correctly returned FAIL
- OK: check `applied_transforms_and_grounding` correctly returned FAIL
- OK: check `disconnected_components` correctly returned FAIL
- OK: No approximate check marked as guaranteed PASS
- OK: 3MF verified (unit=millimeter, objects=1, dims=[57.0, 20.0, 25.0])

### `bench_07` — Export Unit-Conversion Regression (Meter Scene -> 20mm STL/3MF)
- Job directory: `/Users/tin.phamv/work/personal/inut-3d-studio/output/benchmarks/20261217_174719_bench07_unit_regression_a738`
- OK: exit_code=0 in [0]
- OK: All 14 required artifacts + 6 PNG previews present
- OK: deterministic_failures == 0
- OK: No approximate check marked as guaranteed PASS
- OK: dimensions_mm=[20.0, 20.0, 20.0] matches target [20.0, 20.0, 20.0]
- OK: 3MF verified (unit=millimeter, objects=1, dims=[20.0, 20.0, 20.0])

### `bench_08` — Multi-Part 3MF Export Test (2 Distinct Objects)
- Job directory: `/Users/tin.phamv/work/personal/inut-3d-studio/output/benchmarks/20261217_174720_bench08_multipart_3mf_97d1`
- OK: exit_code=0 in [0]
- OK: All 14 required artifacts + 6 PNG previews present
- OK: deterministic_failures == 0
- OK: Both color archives verified against source faces
- OK: No approximate check marked as guaranteed PASS
- OK: dimensions_mm=[68.0, 28.0, 4.0] matches target [68.0, 28.0, 4.0]
- OK: 3MF verified (unit=millimeter, objects=2, dims=[68.0, 28.0, 4.0])
