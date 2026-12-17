# INUT 3D Studio — Project Retrospective (Phase 9)

- **Date**: `2026-12-17`
- **Environment**: macOS 27.2.1 (`arm64`), Apple M5, 16 GB unified memory, Blender 5.2.6 LTS (bundled Python 3.13.13), `codex-cli 0.178.0`, host Python 3.14.6.
- **Target Manufacturing Profile**: Bambu Lab A1 (`256 × 256 × 256 mm`), PETG, `0.4 mm` nozzle (`profiles/bambu_a1_petg.json`).

---

## 1. Real Failures Encountered & Root Causes

| # | Failure Observed | Root Cause | Fix Applied |
| --- | --- | --- | --- |
| 1 | `codex exec -i <img.png> "prompt"` failed with `No prompt provided.` | In `codex-cli 0.178.0`, `-i, --image <FILE>...` is a variadic option that greedily consumes subsequent positional arguments. | Updated `scripts/doctor.py` and `scripts/orchestrate.py` to pass prompts over `stdin` using `-` after all `-i` flags. |
| 2 | `blender --python-expr` in Doctor failed on compound `for` statement after `;`. | Python grammar forbids compound statements (`for`) after a semicolon on the same line. | Replaced the one-liner with a clean multi-line expression in `scripts/doctor.py`; verified exit code `0`. |
| 3 | `bpy.ops.wm.stl_export(..., use_scene_unit=True)` exported a 20 mm cube as `0.020` instead of `20.0`. | In Blender 5.2, when `scale_length = 0.001` (1 BU = 1 mm), `use_scene_unit=True` multiplies coordinates by `0.001` (converting mm to meters), causing a 1000× shrinkage bug in slicers. | Standardized on `mm_factor = scene.unit_settings.scale_length * 1000.0` with `global_scale=mm_factor, use_scene_unit=False`. Locked this down permanently with Benchmark 7 (1-meter scene → 20.0 mm STL & 3MF regression test). |
| 4 | Benchmark 2 (`bench_02_relief_keychain.py`) failed with `FileNotFoundError` when locating `keychain_emblem.svg`. | When `orchestrate.py` copied the fixture into `output/benchmarks/<job_id>/generate.py` (nested 3 levels deep), `Path(__file__).resolve().parents[2]` resolved to `output/` instead of the repo root. | Injected `INUT_PROJECT_ROOT` into `runpy.run_path(..., init_globals=...)` in `scripts/run_pipeline_blender.py` and updated the fixture to resolve via `INUT_PROJECT_ROOT`. |
| 5 | CLI `--validate-only output/.../model.blend` returned exit `2` (`NEEDS_REVIEW`) instead of `0` (`PASS`). | Opening a `.blend` directly without `--spec` created a draft spec with no target dimensions (`draft_mode: true`), even though a sibling `specification.json` existed in the same job directory. | Updated `scripts/orchestrate.py` to automatically load a sibling `specification.json` when `--validate-only` targets a `.blend` inside a job directory. |
| 6 | Live Codex vision smoke test returned `NEEDS_REVIEW` (`Error: Not logged in. Run codex login or set CODEX_API_KEY.`). | No Codex credentials exist in `~/.codex/auth.json` or environment variables in this shell. | Preserved global `~/.codex` untouched per hard constraints. Doctor, CLI reports, and benchmark reports honestly distinguish deterministic Blender readiness (`PASS`) from live Codex vision readiness (`NEEDS_REVIEW` until authenticated). |

---

## 2. Resource & Execution Constraints Observed (Apple M5, 16 GB)

- **Headless Blender Pipeline Speed**: Full build + 6-view `640×640` Workbench render + exact validation + binary STL + stdlib 3MF + STL/3MF round-trip verification ran in **1.1 s – 2.2 s per model**.
- **Full 8-Case Benchmark Suite**: Completed all 8 benchmarks + stdlib 3MF unit tests + CLI `--validate-only` and `--plan-only` checks in **13.83 s total**.
- **Triangle & Memory Discipline**: Voxel remeshing in Benchmark 4 (`voxel_size = 0.85 mm`) kept the organic mascot smooth and watertight while staying well below the `40,000`-triangle budget for exact BVH self-intersection checks (`validation_limits.max_triangles_exact_self_intersection`).
- **Render Engine Efficiency**: `BLENDER_WORKBENCH` studio/cavity rendering produced crisp, diagnostic 6-view previews without Cycles/EEVEE GPU overhead.

---

## 3. Reusable Geometry Patterns Verified

1. **Canonical Millimeter Wrapper (`setup_mm_scene()` + `center_and_ground()`)**: Guarantees `1 BU = 1 mm`, `+Z` up, `min_z = 0.0`, XY centered, and applied world transforms across all workflows.
2. **Closed SVG Contour Extrusion (`import_svg_extruded()`)**: Uses `bpy.ops.import_curve.svg` with `2D` + `fill_mode='BOTH'` + cyclic splines + BMesh face-region extrusion + exact aspect-preserving width normalization (`bench_02` hit `[50.0, 28.0, 4.2] mm` exactly).
3. **Oversized Exact Boolean Cutters**: Using `depth = thickness + 6.0 mm` with `solver='EXACT'` eliminated coplanar Z-fighting on through-holes (`bench_02` keyring hole and `bench_05` 12 mm bore).
4. **Organic Flat-Base Bisection**: Applying a `Z < 0` exact Boolean difference after Voxel Remesh produced a flat, high-adhesion PETG bed contact surface (`bench_04`).
5. **Unit-Safe Dual Export**: Computing `mm_factor = scene.unit_settings.scale_length * 1000.0` allowed both canonical millimeter scenes (`0.001`) and standard Blender meter scenes (`1.0`) to export identically to millimeter STL and geometry-only 3MF (`bench_01` & `bench_07`).

---

## 4. Proposed Improvements (Proposal Only — Not Auto-Adopted)

Per `AGENTS.md`, manufacturing thresholds in `profiles/bambu_a1_petg.json` were **never relaxed**, and the proposals below must be reviewed and regression-tested before adoption:

1. **SVG Reference Auto-Copy into Job Directory**: When a job uses an SVG reference, copy the SVG into `<job_dir>/inputs/` (read-only archive) so `generate.py` remains 100% self-contained even if the original file in `input/` is later moved or deleted.
2. **Optional Contact-Sheet Generator (Pure Blender Compositor/Image API)**: Combine the 6 individual `preview_*.png` views into a single labeled `previews/contact_sheet.png` for quicker human review while keeping all 6 full-res views for Codex vision inspection.
3. **Overhang Bridge vs Cantilever Distinction**: Enhance `validate_mesh.py`'s approximate overhang estimator to distinguish short PETG-printable bridges (`<= 12 mm` span supported on both ends) from unsupported cantilevers, while keeping the check explicitly tagged `category: "approximate", guarantee: false`.
4. **Live Codex End-to-End Image Benchmark**: Once `codex login` or `CODEX_API_KEY` is configured on this workstation, add a dedicated live integration test in `tests/` that supplies a real PNG reference and verifies the full Codex spec → `generate.py` → 6-view visual recheck loop (with honest `image_fidelity_tested: true`).

## 5. BIC J23 — thông số lòng case dùng lại khi chuyển size

**Vùng ôm thân phôi rộng 22,50 mm, dày 11,80 mm.** Dùng [đường bao 169 điểm](bic-j23-cavity.json) trong trường `contour_mm` để dựng lòng case. Người dùng đã thử vừa phôi J23 với case VENOM. Các số đo lấy từ lòng case đó. Chưa đo trực tiếp thân và đầu bật lửa.

### Mốc đo trên VENOM

| Thông số | Giá trị |
| --- | --- |
| Nguồn | `input/VENOM-BIC-J23-FIN.3mf`, lưới `3D/Objects/object_41.model` trước khi đặt lên bàn |
| Mặt tỳ đáy phôi | Z = −29,024 mm trong lưới nguồn |
| Mặt cắt kín dùng làm chuẩn | Z = −28 mm, cao 1,024 mm so với mặt tỳ |
| Tiết diện rộng × dày | 22,49695 × 11,79892 mm |
| Tâm đường bao theo thứ tự Y, X | (−0,747105, 0,001920) mm |
| Miệng VENOM tính từ mặt tỳ | Khoảng 57,3 mm ở phía thấp và 64,07 mm ở đỉnh cao nhất |

### Cách chuyển case khác về J23

1. Đọc từng cặp `[rộng, dày]` đã đưa về tâm (0, 0), giữ thứ tự và nối điểm cuối về điểm đầu. Trong hệ trục Nokia, đặt `X = rộng`, `Y = −dày` rồi dịch tới tâm lòng mới. Dùng chiều cao từ mặt tỳ đến miệng theo +Z.
2. Dựng lại lòng theo đường bao trên. Chọn chiều sâu, dáng miệng và độ dày vỏ theo từng case. Tránh thu toàn bộ mẫu theo một hệ số hoặc cộng thêm độ hở lần nữa vào vùng ôm khi chưa thử.
3. Đo lại các lát cắt trên file xuất và kiểm tra đường đưa phôi từ miệng tới mặt tỳ. Thử vòng cao 9 mm ở tỉ lệ 100% với cùng vật liệu và thiết lập in. Khi thử cả case, kiểm tra lực giữ và khoảng hở nút gas.

### Ví dụ Nokia 3310, chưa thử phôi thật

| Cao từ mặt tỳ | Thiết kế lòng Nokia |
| --- | --- |
| 0–6 mm và 45–51 mm | Hai dải giữ theo đúng đường bao VENOM |
| 6–9 mm và 42–45 mm | Chuyển dần giữa dải giữ và đoạn giữa |
| 9–42 mm | Nới 0,12 mm mỗi bên theo hai trục, đạt khoảng 22,74 × 12,04 mm |
| 51 mm tới miệng | Loe dần, điểm cao nhất cách mặt tỳ 57 mm |

Lỗ đẩy đáy Nokia khoảng 7,2 mm. Độ sâu 57 mm và hai dải giữ là lựa chọn riêng cho bản này. Sai lệch bán kính dưới 0,003 mm tại các hướng lấy mẫu ở dải giữ chỉ phản ánh độ khớp giữa hai mô hình số.
