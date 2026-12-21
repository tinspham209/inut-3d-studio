#!/usr/bin/env python3
"""Phase 8 — Acceptance Benchmark Suite for INUT 3D Studio.

Runs all 8 required acceptance benchmarks through the real `./scripts/generate.sh` CLI,
verifies dimensions, mesh integrity, output artifacts, process exit codes, STL/3MF
round-trip consistency, and rendered 6-view Workbench PNG previews.

Honesty constraint:
- Explicitly marks `image_fidelity_tested: false` when live multimodal reference-image
  comparison via an authenticated AI coding agent was not performed.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from zipfile import ZipFile
from pathlib import Path
from typing import Any, Dict, List

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FIXTURES_DIR = PROJECT_ROOT / "tests" / "fixtures"
GENERATE_SH = PROJECT_ROOT / "scripts" / "generate.sh"
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from lib.common import load_json, save_json, utc_now_iso  # noqa: E402
from lib.bambu_color import check_settings, SETTINGS, TARGET  # noqa: E402
from lib.studio import A1_PROJECT_NAME  # noqa: E402


EXPECTED_ARTIFACTS = [
    "specification.json",
    "generate.py",
    "model.blend",
    "model.stl",
    A1_PROJECT_NAME,
    "validation.json",
    "report.md",
    "retro.md",
    "previews/preview_front.png",
    "previews/preview_back.png",
    "previews/preview_left.png",
    "previews/preview_right.png",
    "previews/preview_top.png",
    "previews/preview_perspective.png",
]


def _extract_job_dir(stdout: str) -> Path | None:
    for line in (stdout or "").splitlines():
        if "job_dir=" in line:
            part = line.split("job_dir=", 1)[1].strip().split()[0]
            p = Path(part)
            if p.is_dir():
                return p
    return None


def _run_case(
    case_id: str,
    title: str,
    cmd: List[str],
    *,
    expect_exit_codes: List[int],
    expect_det_failures: int,
    expect_dims_mm: List[float] | None = None,
    dim_tol_mm: float = 0.25,
    expect_3mf_objects: int = 1,
    must_fail_checks: List[str] | None = None,
    expect_overhang_warn: bool = False,
) -> Dict[str, Any]:
    t0 = time.monotonic()
    proc = subprocess.run(cmd, cwd=str(PROJECT_ROOT), capture_output=True, text=True, timeout=300)
    elapsed = round(time.monotonic() - t0, 2)
    job_dir = _extract_job_dir(proc.stdout)

    assertions: List[str] = []
    failures: List[str] = []

    if proc.returncode in expect_exit_codes:
        assertions.append(f"exit_code={proc.returncode} in {expect_exit_codes}")
    else:
        failures.append(f"Unexpected exit_code={proc.returncode} (expected {expect_exit_codes})")

    if job_dir is None:
        failures.append("Could not locate job_dir from CLI output.")
        return {
            "id": case_id,
            "title": title,
            "passed": False,
            "exit_code": proc.returncode,
            "elapsed_sec": elapsed,
            "job_dir": None,
            "image_fidelity_tested": False,
            "assertions": assertions,
            "failures": failures,
            "stderr_tail": (proc.stderr or "")[-400:],
        }

    # Check all artifacts exist and are non-empty
    missing_artifacts = []
    for rel in EXPECTED_ARTIFACTS:
        p = job_dir / rel
        if not p.is_file() or p.stat().st_size == 0:
            missing_artifacts.append(rel)
    if missing_artifacts:
        failures.append(f"Missing or empty artifacts: {missing_artifacts}")
    else:
        assertions.append(f"All {len(EXPECTED_ARTIFACTS)} required artifacts + 6 PNG previews present")

    val_path = job_dir / "validation.json"
    validation = load_json(val_path) if val_path.is_file() else None
    if validation is None:
        failures.append("validation.json missing")
    else:
        det_fails = int(validation["summary"].get("deterministic_failures", -1))
        if expect_det_failures == 0:
            if det_fails == 0:
                assertions.append("deterministic_failures == 0")
            else:
                failed_ids = [c["id"] for c in validation["checks"] if c["category"] == "deterministic" and c["status"] == "FAIL"]
                failures.append(f"Expected 0 deterministic failures, got {det_fails}: {failed_ids}")
        else:
            if det_fails >= expect_det_failures:
                assertions.append(f"deterministic_failures == {det_fails} (>= {expect_det_failures} as expected)")
            else:
                failures.append(f"Expected >= {expect_det_failures} deterministic failures, got {det_fails}")

        if must_fail_checks:
            by_id = {c["id"]: c["status"] for c in validation["checks"]}
            for cid in must_fail_checks:
                if by_id.get(cid) == "FAIL":
                    assertions.append(f"check `{cid}` correctly returned FAIL")
                else:
                    failures.append(f"Expected check `{cid}` to FAIL, got {by_id.get(cid)!r}")

        colored = next((c for c in validation["checks"] if c["id"] == "face_color_roundtrip"), {})
        if colored.get("status") != "PASS":
            failures.append("Missing A1 project round-trip verification")
        else:
            assertions.append("A1 project verified against source faces and settings")
        if expect_overhang_warn:
            by_id = {c["id"]: c for c in validation["checks"]}
            ov = by_id.get("overhang_risk_and_orientation", {})
            if ov.get("category") == "approximate" and ov.get("guarantee") is False and ov.get("status") == "WARN":
                assertions.append("Approximate overhang warning honestly surfaced (`guarantee: false`)")
            else:
                failures.append(f"Expected approximate overhang WARN, got {ov}")

        # Verify no approximate check ever claims guarantee=True or status=="PASS"
        bad_approx = [
            c["id"]
            for c in validation["checks"]
            if c["category"] == "approximate" and (c.get("guarantee") is True or c.get("status") == "PASS")
        ]
        if bad_approx:
            failures.append(f"Approximate checks falsely marked guaranteed PASS: {bad_approx}")
        else:
            assertions.append("No approximate check marked as guaranteed PASS")

        dims = (validation.get("overall_bbox_mm") or {}).get("dimensions")
        if expect_dims_mm is not None and dims is not None:
            for ax, (actual, expected) in enumerate(zip(dims, expect_dims_mm)):
                if expected is None:
                    continue
                if abs(actual - expected) > dim_tol_mm:
                    failures.append(f"Axis {ax} dim {actual}mm != expected {expected}mm (±{dim_tol_mm}mm)")
            if not any("Axis " in f for f in failures):
                assertions.append(f"dimensions_mm={dims} matches target {expect_dims_mm}")

    # Independently read the sole A1 archive and count its parts inside the build assembly.
    if sorted(path.name for path in job_dir.glob("*.3mf")) != [A1_PROJECT_NAME]:
        failures.append(f"Expected one 3MF project named {A1_PROJECT_NAME}")
    elif (job_dir / A1_PROJECT_NAME).is_file():
        with ZipFile(job_dir / A1_PROJECT_NAME) as archive:
            root = ET.fromstring(archive.read("3D/3dmodel.model"))
            parts = ET.fromstring(archive.read(TARGET[1:]))
            check_settings(json.loads(archive.read(SETTINGS)))
        count = len(parts.findall("./{*}resources/{*}object"))
        links = len(root.findall("./{*}resources/{*}object/{*}components/{*}component"))
        build = len(root.findall("./{*}build/{*}item"))
        if (root.get("unit"), count, links, build) != ("millimeter", expect_3mf_objects, expect_3mf_objects, 1):
            failures.append(f"A1 build needs one assembly with {expect_3mf_objects} parts, found {count}/{links}/{build}")
        else:
            assertions.append(f"Single A1 project verified (unit=millimeter, parts={count})")

    return {
        "id": case_id,
        "title": title,
        "passed": len(failures) == 0,
        "exit_code": proc.returncode,
        "elapsed_sec": elapsed,
        "job_dir": str(job_dir),
        "overall_validation_status": (validation or {}).get("overall_status"),
        "measured_dims_mm": ((validation or {}).get("overall_bbox_mm") or {}).get("dimensions"),
        "image_fidelity_tested": False,
        "assertions": assertions,
        "failures": failures,
    }


def main() -> int:
    t_all = time.monotonic()
    out_root = PROJECT_ROOT / "output" / "benchmarks"
    out_root.mkdir(parents=True, exist_ok=True)

    # Allow for real Workbench renders and repair-loop integration tests
    unit_proc = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", str(PROJECT_ROOT / "tests"), "-p", "test_*.py", "-v"],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        timeout=240,
    )
    unit_passed = unit_proc.returncode == 0
    print(f"[UNIT] unittest discover passed={unit_passed}")
    if not unit_passed:
        print(unit_proc.stderr, file=sys.stderr)

    results: List[Dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="inut_bench_specs_") as tmpdir:
        tmp = Path(tmpdir)

        # Spec for organic mascot explicitly distinguishing observed vs inferred geometry
        organic_spec = tmp / "organic_spec.json"
        save_json(
            organic_spec,
            {
                "job_name": "bench_04_organic_mascot",
                "workflow_type": "organic",
                "draft_mode": False,
                "requested_dimensions_mm": {"width": None, "depth": None, "height": None},
                "observed_features": ["rounded body silhouette", "large round head", "two upright rounded ears", "front snout"],
                "inferred_features": ["rear spherical back curvature", "smooth neck blend", "flattened Z=0 build-plate contact pad"],
                "visible_geometry": ["front torso", "head", "ears", "snout"],
                "hidden_geometry": ["rear torso", "underside flat contact base"],
                "assumptions": ["Solid PETG print with flat bottom contact pad"],
                "uncertainties": ["Rear silhouette inferred because only conceptual front proportions were provided"],
                "multi_part": False,
                "parts": [{"name": "Organic_Mascot_Figure", "role": "primary_body", "expected_components": 1}],
            },
        )

        # Spec for multi-part 3MF benchmark
        multipart_spec = tmp / "multipart_spec.json"
        save_json(
            multipart_spec,
            {
                "job_name": "bench_08_multipart_3mf",
                "workflow_type": "parametric",
                "draft_mode": False,
                "requested_dimensions_mm": {"width": 68.0, "depth": 28.0, "height": 4.0},
                "multi_part": True,
                "parts": [
                    {"name": "PartA_BaseTray", "role": "base", "color_group": "Charcoal", "expected_components": 1},
                    {"name": "PartB_AccentBadge", "role": "accent", "color_group": "Orange", "expected_components": 1},
                ],
            },
        )

        cases = [
            # 1. 20mm calibration cube
            (
                "bench_01",
                "20mm Calibration Cube",
                [
                    str(GENERATE_SH),
                    "--script", str(FIXTURES_DIR / "bench_01_calibration_cube.py"),
                    "--name", "bench01_cube20",
                    "--type", "parametric",
                    "--width", "20", "--depth", "20", "--height", "20",
                    "--output-dir", str(out_root),
                    "--no-visual-review",
                ],
                {"expect_exit_codes": [0], "expect_det_failures": 0, "expect_dims_mm": [20.0, 20.0, 20.0]},
            ),
            # 2. 50mm layered relief keychain (SVG contour)
            (
                "bench_02",
                "50mm Layered Relief Keychain (SVG Closed Contour)",
                [
                    str(GENERATE_SH),
                    "--script", str(FIXTURES_DIR / "bench_02_relief_keychain.py"),
                    "--name", "bench02_keychain50",
                    "--type", "relief_25d",
                    "--width", "50", "--depth", "28", "--thickness", "4.2",
                    "--output-dir", str(out_root),
                    "--no-visual-review",
                ],
                {"expect_exit_codes": [0], "expect_det_failures": 0, "expect_dims_mm": [50.0, 28.0, 4.2]},
            ),
            # 3. Hard-surface miniature chair (deterministic PASS + honest approximate overhang WARN -> NEEDS_REVIEW)
            (
                "bench_03",
                "Hard-Surface Miniature Chair",
                [
                    str(GENERATE_SH),
                    "--script", str(FIXTURES_DIR / "bench_03_miniature_chair.py"),
                    "--name", "bench03_chair",
                    "--type", "hard_surface",
                    "--width", "32", "--depth", "32", "--height", "56",
                    "--output-dir", str(out_root),
                    "--no-visual-review",
                ],
                {
                    "expect_exit_codes": [0, 2],
                    "expect_det_failures": 0,
                    "expect_dims_mm": [32.0, 32.0, 56.0],
                    "expect_overhang_warn": True,
                },
            ),
            # 4. Simple organic mascot (deterministic PASS; organic overhang may surface NEEDS_REVIEW)
            (
                "bench_04",
                "Simple Organic Mascot",
                [
                    str(GENERATE_SH),
                    "--script", str(FIXTURES_DIR / "bench_04_organic_mascot.py"),
                    "--spec", str(organic_spec),
                    "--name", "bench04_mascot",
                    "--type", "organic",
                    "--output-dir", str(out_root),
                    "--no-visual-review",
                ],
                {"expect_exit_codes": [0, 2], "expect_det_failures": 0, "expect_dims_mm": None},
            ),
            # 5. Parametric plate with through-hole
            (
                "bench_05",
                "Parametric Plate with Through-Hole (60x40x4mm, 12mm bore)",
                [
                    str(GENERATE_SH),
                    "--script", str(FIXTURES_DIR / "bench_05_parametric_plate.py"),
                    "--name", "bench05_plate_hole",
                    "--type", "parametric",
                    "--width", "60", "--depth", "40", "--height", "4",
                    "--output-dir", str(out_root),
                    "--no-visual-review",
                ],
                {"expect_exit_codes": [0], "expect_det_failures": 0, "expect_dims_mm": [60.0, 40.0, 4.0]},
            ),
            # 6. Invalid mesh that MUST FAIL validation
            (
                "bench_06",
                "Invalid Mesh Rejection Test",
                [
                    str(GENERATE_SH),
                    "--script", str(FIXTURES_DIR / "bench_06_invalid_mesh.py"),
                    "--name", "bench06_invalid_mesh",
                    "--type", "hard_surface",
                    "--width", "20",
                    "--output-dir", str(out_root),
                    "--no-visual-review",
                ],
                {
                    "expect_exit_codes": [1],
                    "expect_det_failures": 3,
                    "must_fail_checks": [
                        "watertight_manifold",
                        "applied_transforms_and_grounding",
                        "disconnected_components",
                    ],
                },
            ),
            # 7. Export unit-conversion regression test (1-meter Blender scene -> 20mm STL & 3MF)
            (
                "bench_07",
                "Export Unit-Conversion Regression (Meter Scene -> 20mm STL/3MF)",
                [
                    str(GENERATE_SH),
                    "--script", str(FIXTURES_DIR / "bench_07_unit_regression.py"),
                    "--name", "bench07_unit_regression",
                    "--type", "parametric",
                    "--width", "20", "--depth", "20", "--height", "20",
                    "--output-dir", str(out_root),
                    "--no-visual-review",
                ],
                {"expect_exit_codes": [0], "expect_det_failures": 0, "expect_dims_mm": [20.0, 20.0, 20.0], "dim_tol_mm": 0.05},
            ),
            # 8. Multi-part 3MF export test (2 distinct non-overlapping objects)
            (
                "bench_08",
                "Multi-Part 3MF Export Test (2 Distinct Objects)",
                [
                    str(GENERATE_SH),
                    "--script", str(FIXTURES_DIR / "bench_08_multipart_3mf.py"),
                    "--spec", str(multipart_spec),
                    "--name", "bench08_multipart_3mf",
                    "--type", "parametric",
                    "--output-dir", str(out_root),
                    "--no-visual-review",
                ],
                {
                    "expect_exit_codes": [0],
                    "expect_det_failures": 0,
                    "expect_dims_mm": [68.0, 28.0, 4.0],
                    "expect_3mf_objects": 2,
                },
            ),
        ]

        for cid, title, cmd, kwargs in cases:
            res = _run_case(cid, title, cmd, **kwargs)
            results.append(res)
            tag = "PASS" if res["passed"] else "FAIL"
            print(f"[{tag}] {cid} ({title}) -> rc={res['exit_code']} val={res.get('overall_validation_status')} dims={res.get('measured_dims_mm')} ({res['elapsed_sec']}s)")
            if res["failures"]:
                for f in res["failures"]:
                    print(f"       FAIL: {f}")

        # Keep the warning fixture and independently check the supported variant.
        braced = tmp / "chair_braced.json"
        save_json(braced, {"job_name": "chair_braced", "workflow_type": "hard_surface",
                            "requested_dimensions_mm": {"width": 32, "depth": 32, "height": 56},
                            "corner_braces": True, "draft_mode": False})
        chair = _run_case("chair_braced", "Chair with corner braces", [
            str(GENERATE_SH), "--script", str(FIXTURES_DIR / "bench_03_miniature_chair.py"),
            "--spec", str(braced), "--name", "chair_braced", "--output-dir", str(out_root)
        ], expect_exit_codes=[0], expect_det_failures=0, expect_dims_mm=[32, 32, 56])
        # Also test --validate-only and --plan-only CLI modes cleanly!
        cube_job = results[0].get("job_dir")
        cli_extras: List[Dict[str, Any]] = [dict(chair, name="chair_braced", note="Same size with reduced overhangs.")]
        if cube_job:
            r_val = subprocess.run(
                [str(GENERATE_SH), "--validate-only", str(Path(cube_job) / "model.blend"), "--name", "cli_validate_only", "--output-dir", str(out_root)],
                cwd=str(PROJECT_ROOT), capture_output=True, text=True, timeout=120,
            )
            val_job_dir = _extract_job_dir(r_val.stdout)
            cli_extras.append(
                {
                    "name": "cli_validate_only_mode",
                    "passed": r_val.returncode == 0 and val_job_dir is not None and str(val_job_dir) != str(cube_job),
                    "exit_code": r_val.returncode,
                    "job_dir": str(val_job_dir),
                    "note": "Validated existing model.blend into a new non-overwriting job directory.",
                }
            )
        r_plan = subprocess.run(
            [str(GENERATE_SH), str(FIXTURES_DIR / "keychain_emblem.svg"), "--name", "cli_plan_only", "--width", "50", "--agent", "none", "--plan-only", "--output-dir", str(out_root)],
            cwd=str(PROJECT_ROOT), capture_output=True, text=True, timeout=120,
        )
        plan_job_dir = _extract_job_dir(r_plan.stdout)
        cli_extras.append(
            {
                "name": "cli_plan_only_mode",
                "passed": r_plan.returncode in (0, 2) and plan_job_dir is not None and (plan_job_dir / "specification.json").is_file() and (plan_job_dir / "prompts" / "01_spec.md").is_file(),
                "exit_code": r_plan.returncode,
                "job_dir": str(plan_job_dir),
                "note": "Executed --plan-only --agent none on SVG input, generating specification.json and portable IDE/CLI prompt pack.",
            }
        )

    total_sec = round(time.monotonic() - t_all, 2)
    all_passed = unit_passed and all(r["passed"] for r in results) and all(c["passed"] for c in cli_extras)

    summary = {
        "timestamp_utc": utc_now_iso(),
        "all_passed": all_passed,
        "unit_tests_passed": unit_passed,
        "benchmarks_passed": sum(1 for r in results if r["passed"]),
        "benchmarks_total": len(results),
        "image_based_fidelity_tested": False,
        "image_based_fidelity_note": (
            "All 8 benchmarks verify geometry generation, SVG closed contours, mesh/printability validation, "
            "STL/3MF unit conversion & multi-part export, exit codes, and 6-view Workbench preview rendering. "
            "Live multimodal AI reference-image fidelity is tested only when an authenticated AI coding agent runs with real reference images."
        ),
        "total_elapsed_sec": total_sec,
        "benchmarks": results,
        "cli_mode_tests": cli_extras,
    }
    save_json(PROJECT_ROOT / "docs" / "benchmark_report.json", summary)

    # Render docs/BENCHMARK_REPORT.md
    md = [
        "# INUT 3D Studio — Acceptance Benchmark Report",
        "",
        f"- **Timestamp (UTC)**: `{summary['timestamp_utc']}`",
        f"- **Overall Suite Result**: **{'PASS' if all_passed else 'FAIL'}** ({summary['benchmarks_passed']}/{summary['benchmarks_total']} benchmarks + unit tests + CLI modes)",
        f"- **Total Wall Time**: `{total_sec:.2f} s`",
        f"- **Image-Based Visual Fidelity Tested**: `{summary['image_based_fidelity_tested']}` — {summary['image_based_fidelity_note']}",
        "",
        "## 8-Case Manufacturing Benchmark Matrix",
        "",
        "| ID | Benchmark | Suite Result | Exit Code | Validation Status | Measured Dims (mm) | Time (s) |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in results:
        md.append(
            f"| `{r['id']}` | {r['title']} | **{'PASS' if r['passed'] else 'FAIL'}** | `{r['exit_code']}` | `{r.get('overall_validation_status')}` | `{r.get('measured_dims_mm')}` | `{r['elapsed_sec']}` |"
        )

    md.extend(["", "## CLI Mode & Unit Test Checks", ""])
    md.append(f"- `test_*.py` (3MF, palette, agent adapters and CLI): **{'PASS' if unit_passed else 'FAIL'}**")
    for c in cli_extras:
        md.append(f"- `{c['name']}`: **{'PASS' if c['passed'] else 'FAIL'}** (exit `{c['exit_code']}`) — {c['note']}")

    md.extend(["", "## Per-Benchmark Assertions", ""])
    for r in results:
        md.append(f"### `{r['id']}` — {r['title']}")
        md.append(f"- Job directory: `{r['job_dir']}`")
        for a in r["assertions"]:
            md.append(f"- OK: {a}")
        for f in r["failures"]:
            md.append(f"- **FAIL**: {f}")
        md.append("")

    (PROJECT_ROOT / "docs" / "BENCHMARK_REPORT.md").write_text("\n".join(md), encoding="utf-8")
    print(f"[BENCHMARK] overall={'PASS' if all_passed else 'FAIL'} ({summary['benchmarks_passed']}/{summary['benchmarks_total']}) in {total_sec}s")
    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
