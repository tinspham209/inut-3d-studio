# INUT 3D Studio — Acceptance Benchmark Report

- **Timestamp (UTC)**: `2026-12-17T07:24:46+00:00`
- **Overall Suite Result**: **PASS** (8/8 benchmarks + unit tests + CLI modes)
- **Total Wall Time**: `12.17 s`
- **Image-Based Visual Fidelity Tested**: `False` — All 8 benchmarks verify geometry generation, SVG closed contours, mesh/printability validation, STL/3MF unit conversion & multi-part export, exit codes, and 6-view Workbench preview rendering. Live multimodal AI reference-image fidelity is tested only when an authenticated AI coding agent runs with real reference images.

## 8-Case Manufacturing Benchmark Matrix

| ID | Benchmark | Suite Result | Exit Code | Validation Status | Measured Dims (mm) | Time (s) |
| --- | --- | --- | --- | --- | --- | --- |
| `bench_01` | 20mm Calibration Cube | **PASS** | `0` | `PASS` | `[20.0, 20.0, 20.0]` | `1.01` |
| `bench_02` | 50mm Layered Relief Keychain (SVG Closed Contour) | **PASS** | `0` | `PASS` | `[50.0, 28.0, 4.2]` | `1.19` |
| `bench_03` | Hard-Surface Miniature Chair | **PASS** | `2` | `NEEDS_REVIEW` | `[32.0, 32.0, 56.0]` | `1.23` |
| `bench_04` | Simple Organic Mascot | **PASS** | `0` | `PASS` | `[34.8217, 32.3117, 52.0542]` | `1.44` |
| `bench_05` | Parametric Plate with Through-Hole (60x40x4mm, 12mm bore) | **PASS** | `0` | `PASS` | `[60.0, 40.0, 4.0]` | `1.12` |
| `bench_06` | Invalid Mesh Rejection Test | **PASS** | `1` | `FAIL` | `[57.0, 20.0, 25.0]` | `1.04` |
| `bench_07` | Export Unit-Conversion Regression (Meter Scene -> 20mm STL/3MF) | **PASS** | `0` | `PASS` | `[20.0, 20.0, 20.0]` | `1.09` |
| `bench_08` | Multi-Part 3MF Export Test (2 Distinct Objects) | **PASS** | `0` | `PASS` | `[68.0, 28.0, 4.0]` | `0.98` |

## CLI Mode & Unit Test Checks

- `test_threemf_stdlib.py` (3MF ZIP/XML writer/verifier & CLI arg validation): **PASS**
- `cli_validate_only_mode`: **PASS** (exit `0`) — Validated existing model.blend into a new non-overwriting job directory.
- `cli_plan_only_mode`: **PASS** (exit `2`) — Executed --plan-only --agent none on SVG input, generating specification.json and portable IDE/CLI prompt pack.

## Per-Benchmark Assertions

### `bench_01` — 20mm Calibration Cube
- Job directory: `/Users/tin.phamv/work/personal/inut-3d-studio/output/benchmarks/20261217_142436_bench01_cube20_ab96`
- OK: exit_code=0 in [0]
- OK: All 14 required artifacts + 6 PNG previews present
- OK: deterministic_failures == 0
- OK: No approximate check marked as guaranteed PASS
- OK: dimensions_mm=[20.0, 20.0, 20.0] matches target [20.0, 20.0, 20.0]
- OK: 3MF verified (unit=millimeter, objects=1, dims=[20.0, 20.0, 20.0])

### `bench_02` — 50mm Layered Relief Keychain (SVG Closed Contour)
- Job directory: `/Users/tin.phamv/work/personal/inut-3d-studio/output/benchmarks/20261217_142437_bench02_keychain50_8812`
- OK: exit_code=0 in [0]
- OK: All 14 required artifacts + 6 PNG previews present
- OK: deterministic_failures == 0
- OK: No approximate check marked as guaranteed PASS
- OK: dimensions_mm=[50.0, 28.0, 4.2] matches target [50.0, 28.0, 4.2]
- OK: 3MF verified (unit=millimeter, objects=1, dims=[50.0, 28.0, 4.2])

### `bench_03` — Hard-Surface Miniature Chair
- Job directory: `/Users/tin.phamv/work/personal/inut-3d-studio/output/benchmarks/20261217_142438_bench03_chair_7844`
- OK: exit_code=2 in [0, 2]
- OK: All 14 required artifacts + 6 PNG previews present
- OK: deterministic_failures == 0
- OK: Approximate overhang warning honestly surfaced (`guarantee: false`)
- OK: No approximate check marked as guaranteed PASS
- OK: dimensions_mm=[32.0, 32.0, 56.0] matches target [32.0, 32.0, 56.0]
- OK: 3MF verified (unit=millimeter, objects=1, dims=[32.0, 32.0, 56.0])

### `bench_04` — Simple Organic Mascot
- Job directory: `/Users/tin.phamv/work/personal/inut-3d-studio/output/benchmarks/20261217_142439_bench04_mascot_55f8`
- OK: exit_code=0 in [0, 2]
- OK: All 14 required artifacts + 6 PNG previews present
- OK: deterministic_failures == 0
- OK: No approximate check marked as guaranteed PASS
- OK: 3MF verified (unit=millimeter, objects=1, dims=[34.8217, 32.3117, 52.0542])

### `bench_05` — Parametric Plate with Through-Hole (60x40x4mm, 12mm bore)
- Job directory: `/Users/tin.phamv/work/personal/inut-3d-studio/output/benchmarks/20261217_142441_bench05_plate_hole_fda7`
- OK: exit_code=0 in [0]
- OK: All 14 required artifacts + 6 PNG previews present
- OK: deterministic_failures == 0
- OK: No approximate check marked as guaranteed PASS
- OK: dimensions_mm=[60.0, 40.0, 4.0] matches target [60.0, 40.0, 4.0]
- OK: 3MF verified (unit=millimeter, objects=1, dims=[60.0, 40.0, 4.0])

### `bench_06` — Invalid Mesh Rejection Test
- Job directory: `/Users/tin.phamv/work/personal/inut-3d-studio/output/benchmarks/20261217_142442_bench06_invalid_mesh_11df`
- OK: exit_code=1 in [1]
- OK: All 14 required artifacts + 6 PNG previews present
- OK: deterministic_failures == 4 (>= 3 as expected)
- OK: check `watertight_manifold` correctly returned FAIL
- OK: check `applied_transforms_and_grounding` correctly returned FAIL
- OK: check `disconnected_components` correctly returned FAIL
- OK: No approximate check marked as guaranteed PASS
- OK: 3MF verified (unit=millimeter, objects=1, dims=[57.0, 20.0, 25.0])

### `bench_07` — Export Unit-Conversion Regression (Meter Scene -> 20mm STL/3MF)
- Job directory: `/Users/tin.phamv/work/personal/inut-3d-studio/output/benchmarks/20261217_142443_bench07_unit_regression_b505`
- OK: exit_code=0 in [0]
- OK: All 14 required artifacts + 6 PNG previews present
- OK: deterministic_failures == 0
- OK: No approximate check marked as guaranteed PASS
- OK: dimensions_mm=[20.0, 20.0, 20.0] matches target [20.0, 20.0, 20.0]
- OK: 3MF verified (unit=millimeter, objects=1, dims=[20.0, 20.0, 20.0])

### `bench_08` — Multi-Part 3MF Export Test (2 Distinct Objects)
- Job directory: `/Users/tin.phamv/work/personal/inut-3d-studio/output/benchmarks/20261217_142444_bench08_multipart_3mf_fdac`
- OK: exit_code=0 in [0]
- OK: All 14 required artifacts + 6 PNG previews present
- OK: deterministic_failures == 0
- OK: No approximate check marked as guaranteed PASS
- OK: dimensions_mm=[68.0, 28.0, 4.0] matches target [68.0, 28.0, 4.0]
- OK: 3MF verified (unit=millimeter, objects=2, dims=[68.0, 28.0, 4.0])
