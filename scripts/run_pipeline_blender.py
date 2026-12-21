#!/usr/bin/env python3
"""Headless Blender pipeline runner for INUT 3D Studio.

Invoked inside Blender:
  blender --background --factory-startup --python-exit-code 1 \
    --python scripts/run_pipeline_blender.py -- \
    --job-dir <dir> --profile <profile.json> [--script <generate.py> | --blend <model.blend>]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import runpy
import sys
from pathlib import Path
from typing import Any, Dict, Optional

import bpy

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from lib.blender_common import save_blend  # noqa: E402
from lib.common import load_json, load_profile, missing_dimension_axes, save_json  # noqa: E402
from lib.export_artifacts import apply_palette, export_stl_and_3mf, verify_exports_roundtrip  # noqa: E402
from lib.studio import A1_PROJECT_NAME
from lib.render_views import render_multiview_previews  # noqa: E402
from lib.validate_mesh import validate_scene  # noqa: E402


def _parse_blender_args(argv: list[str]) -> argparse.Namespace:
    if "--" in argv:
        user_args = argv[argv.index("--") + 1 :]
    else:
        user_args = []
    parser = argparse.ArgumentParser(description="INUT 3D Studio headless Blender pipeline.")
    parser.add_argument("--job-dir", type=Path, required=True)
    parser.add_argument("--profile", type=Path, required=True)
    parser.add_argument("--script", type=Path, default=None, help="Blender Python generate.py script to execute.")
    parser.add_argument("--blend", type=Path, default=None, help="Existing .blend file to open (for validate-only).")
    parser.add_argument("--spec", type=Path, default=None, help="Path to specification.json.")
    parser.add_argument("--resolution", type=int, default=640, help="Workbench preview resolution (square px).")
    parser.add_argument("--skip-render", action="store_true", help="Skip 6-view Workbench rendering.")
    parser.add_argument("--skip-export", action="store_true", help="Skip STL/3MF export.")
    return parser.parse_args(user_args)


def main() -> int:
    args = _parse_blender_args(sys.argv)
    job_dir = args.job_dir.resolve()
    job_dir.mkdir(parents=True, exist_ok=True)
    profile = load_profile(args.profile.resolve())

    spec: Optional[Dict[str, Any]] = None
    spec_path = args.spec.resolve() if args.spec else (job_dir / "specification.json")
    if spec_path.is_file():
        spec = load_json(spec_path)

    spec = spec or {}
    try:
        if missing_dimension_axes(spec):
            spec["draft_mode"] = True
    except ValueError:
        spec["draft_mode"] = True  # validate_scene reports the invalid target as a deterministic failure.

    blend_out = job_dir / "model.blend"
    stl_out = job_dir / "model.stl"
    tmf_out = job_dir / A1_PROJECT_NAME
    previews_dir = job_dir / "previews"
    validation_out = job_dir / "validation.json"

    if args.script:
        script_path = args.script.resolve()
        if not script_path.is_file():
            raise FileNotFoundError(f"Generator script not found: {script_path}")
        # Execute generator script cleanly with job context available via sys.argv & globals
        runpy.run_path(
            str(script_path),
            init_globals={
                "INUT_PROJECT_ROOT": str(SCRIPT_DIR.parent),
                "INUT_JOB_DIR": str(job_dir),
                "INUT_SPEC": spec or {},
                "INUT_PROFILE": profile,
            },
            run_name="__main__",
        )
    elif args.blend:
        blend_in = args.blend.resolve()
        if not blend_in.is_file():
            raise FileNotFoundError(f"Blend file not found: {blend_in}")
        bpy.ops.wm.open_mainfile(filepath=str(blend_in))
    else:
        raise ValueError("Either --script or --blend must be provided.")

    apply_palette(bpy.context.scene, ((spec or {}).get("print_palette") or {}).get("selected"))
    if args.script or blend_in != blend_out:
        save_blend(blend_out)
    rendered_views: Dict[str, str] = {}
    outline = (spec or {}).get("silhouette") or {}
    if not args.skip_render:
        rendered_views = render_multiview_previews(
            previews_dir, resolution=args.resolution, transparent_view=outline.get("view"))

    # Validate geometry while live scene is loaded
    validation = validate_scene(profile, specification=spec)
    validation["mesh_status"] = validation["overall_status"]

    # Export STL & 3MF while live scene is loaded, then run round-trip verification (which resets scene)
    export_verification: Optional[Dict[str, Any]] = None
    if not args.skip_export and validation["summary"]["object_count"] > 0:
        title = (spec or {}).get("job_name") or job_dir.name
        if (spec or {}).get("draft_mode"):
            title = f"DRAFT {title}"
        tol_mm = float(profile["tolerances"]["export_roundtrip_tolerance_mm"])
        try:
            source_summary, export_info = export_stl_and_3mf(stl_out, tmf_out, title=title)
            export_verification = verify_exports_roundtrip(
                stl_out, tmf_out, source_summary, tol_mm, objects=export_info["meshes"],
                expected_settings=export_info["threemf"]["settings"])
            if colors := source_summary.get("color_exports"):
                validation["checks"].append({
                    "id": "face_color_roundtrip", "category": "deterministic", "guarantee": True,
                    "status": "PASS", "measured": colors,
                    "threshold": {"face_mismatches": 0},
                    "details": "A1 paint, geometry and embedded settings match the written project.",
                })
        except (OSError, RuntimeError, ValueError) as exc:
            export_verification = {"all_passed": False, "error": str(exc)}

        if not export_verification["all_passed"]:
            rejected = job_dir / "logs" / "rejected_exports"
            rejected.mkdir(parents=True, exist_ok=True)
            for path in (stl_out, tmf_out):
                if path.is_file():
                    path.rename(rejected / path.name)
        exp_ok = bool(export_verification.get("all_passed"))
        validation["checks"].append(
            {
                "id": "export_roundtrip_consistency",
                "category": "deterministic",
                "guarantee": True,
                "status": "PASS" if exp_ok else "FAIL",
                "measured": export_verification,
                "threshold": {"tolerance_mm": tol_mm},
                "details": "Exported STL and A1 project match evaluated source geometry in millimeters."
                if exp_ok
                else "Export round-trip verification failed.",
            }
        )
        if not exp_ok:
            validation["summary"]["deterministic_failures"] += 1
            validation["overall_status"] = "FAIL"

    validation["profile_sha256"] = hashlib.sha256(args.profile.read_bytes()).hexdigest()
    validation["preview_resolution"] = args.resolution
    validation["draft_mode"] = bool((spec or {}).get("draft_mode"))
    if validation["overall_status"] == "PASS" and (validation["draft_mode"] or args.skip_export):
        validation["overall_status"] = "NEEDS_REVIEW"
    if outline:
        from lib.silhouette import compare
        view = outline["view"]
        metric = compare(outline["reference"], rendered_views.get(view, ""), view, outline["minimum_iou"])
        validation["silhouette"] = metric
        validation["checks"].append(dict(metric, id="reference_silhouette"))
        if metric["status"] != "PASS":
            counter = "not_performed_count" if metric["status"] == "NOT_PERFORMED" else "approximate_warnings"
            validation["summary"][counter] += 1
            if validation["overall_status"] == "PASS":
                validation["overall_status"] = "NEEDS_REVIEW"
    validation["rendered_previews"] = rendered_views
    save_json(validation_out, validation)

    print(
        "INUT_PIPELINE_RESULT:"
        + json.dumps(
            {
                "overall_status": validation["overall_status"],
                "object_count": validation["summary"]["object_count"],
                "deterministic_failures": validation["summary"]["deterministic_failures"],
                "approximate_warnings": validation["summary"]["approximate_warnings"],
                "previews": len(rendered_views),
                "export_ok": (export_verification or {}).get("all_passed"),
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
