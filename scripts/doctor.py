#!/usr/bin/env python3
"""Phase 1 — Multi-Agent Doctor & Smoke Test Suite for INUT 3D Studio.

Verifies local Apple Silicon host, Blender LTS background execution, Python API
compatibility, nonzero exit code propagation, STL export/re-import unit fidelity,
Workbench rendering, SVG import, and ALL locally installed AI coding agent CLIs
(Codex, Claude Code, OpenCode, Antigravity, Gemini, or custom/none).
"""

from __future__ import annotations

import argparse
import json
import platform
import struct
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
sys.path.insert(0, str(SCRIPT_DIR))

from lib.agent_adapters import (  # noqa: E402
    SUPPORTED_AGENTS,
    detect_all_agents,
    get_agent_version,
    resolve_agent,
    run_agent,
)
from lib.common import (  # noqa: E402
    discover_blender,
    run_subprocess,
    save_json,
    utc_now_iso,
    write_minimal_png,
)


def _sysctl(key: str) -> str:
    try:
        r = subprocess.run(["sysctl", "-n", key], capture_output=True, text=True, timeout=5)
        if r.returncode == 0:
            return r.stdout.strip()
    except Exception:
        pass
    return ""


def check_host() -> Dict[str, Any]:
    arch = platform.machine()
    cpu = _sysctl("machdep.cpu.brand_string") or platform.processor()
    mem_raw = _sysctl("hw.memsize")
    mem_gb = round(int(mem_raw) / (1024**3), 2) if mem_raw.isdigit() else None
    is_arm64 = arch.lower() in ("arm64", "aarch64")
    return {
        "name": "apple_silicon_host",
        "status": "PASS" if is_arm64 else "WARN",
        "details": {
            "os": platform.platform(),
            "architecture": arch,
            "cpu_brand": cpu,
            "memory_gb": mem_gb,
            "host_python": sys.version.split()[0],
        },
    }


def check_blender_discovery() -> Dict[str, Any]:
    blender_bin = discover_blender()
    if not blender_bin:
        return {
            "name": "blender_discovery",
            "status": "FAIL",
            "details": {"error": "Blender executable not found in PATH or /Applications."},
        }
    proc = run_subprocess([blender_bin, "--version"], timeout=30)
    first_line = (proc.stdout or "").splitlines()[0] if proc.stdout else ""
    return {
        "name": "blender_discovery",
        "status": "PASS" if proc.returncode == 0 else "FAIL",
        "details": {
            "executable": blender_bin,
            "version_line": first_line,
            "exit_code": proc.returncode,
        },
    }


def check_blender_api_and_background(blender_bin: str) -> Dict[str, Any]:
    expr = """
import bpy, sys, json, bmesh, mathutils
scene = bpy.context.scene
engines = {}
for e in ('BLENDER_WORKBENCH', 'BLENDER_EEVEE', 'CYCLES'):
    try:
        scene.render.engine = e
        engines[e] = True
    except Exception as ex:
        engines[e] = str(ex)
out = {
    'blender_version': bpy.app.version_string,
    'blender_python': sys.version.split()[0],
    'has_wm_stl_export': hasattr(bpy.ops.wm, 'stl_export'),
    'has_wm_stl_import': hasattr(bpy.ops.wm, 'stl_import'),
    'has_import_curve_svg': hasattr(bpy.ops, 'import_curve') and hasattr(bpy.ops.import_curve, 'svg'),
    'has_bmesh': True,
    'has_mathutils': True,
    'engines': engines,
}
print('INUT_JSON:' + json.dumps(out))
"""
    proc = run_subprocess(
        [blender_bin, "--background", "--factory-startup", "--python-exit-code", "1", "--python-expr", expr],
        timeout=60,
    )
    parsed: Dict[str, Any] = {}
    for line in (proc.stdout or "").splitlines():
        if line.startswith("INUT_JSON:"):
            parsed = json.loads(line[len("INUT_JSON:") :])
            break
    ok = (
        proc.returncode == 0
        and bool(parsed.get("has_wm_stl_export"))
        and bool(parsed.get("has_wm_stl_import"))
        and parsed.get("engines", {}).get("BLENDER_WORKBENCH") is True
    )
    return {
        "name": "blender_background_and_api",
        "status": "PASS" if ok else "FAIL",
        "details": {
            "exit_code": proc.returncode,
            "capabilities": parsed,
            "stderr_tail": (proc.stderr or "")[-400:],
        },
    }


def check_blender_nonzero_exit(blender_bin: str) -> Dict[str, Any]:
    proc = run_subprocess(
        [
            blender_bin,
            "--background",
            "--factory-startup",
            "--python-exit-code",
            "42",
            "--python-expr",
            "raise RuntimeError('doctor intentional exception')",
        ],
        timeout=30,
    )
    return {
        "name": "blender_nonzero_exit_on_exception",
        "status": "PASS" if proc.returncode == 42 else "FAIL",
        "details": {
            "expected_exit_code": 42,
            "actual_exit_code": proc.returncode,
        },
    }


def check_blender_stl_and_workbench_smoke(blender_bin: str) -> Dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="inut_doctor_") as tmpdir:
        tmp = Path(tmpdir)
        stl_path = tmp / "cube_20mm.stl"
        png_path = tmp / "cube_workbench.png"
        script = f"""
import bpy, json
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 0.001
scene.unit_settings.length_unit = 'MILLIMETERS'
bpy.ops.mesh.primitive_cube_add(size=20.0, location=(0.0, 0.0, 10.0))
cube = bpy.context.active_object
cube.name = 'DoctorCube'
bpy.ops.wm.stl_export(filepath={str(stl_path)!r}, global_scale=1.0, use_scene_unit=False, apply_modifiers=True)

cam_data = bpy.data.cameras.new('DocCam')
cam_obj = bpy.data.objects.new('DocCam', cam_data)
scene.collection.objects.link(cam_obj)
cam_obj.location = (45.0, -45.0, 38.0)
direction = (cube.location - cam_obj.location).normalized()
cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
scene.camera = cam_obj
scene.render.engine = 'BLENDER_WORKBENCH'
scene.render.resolution_x = 320
scene.render.resolution_y = 240
scene.render.image_settings.file_format = 'PNG'
scene.render.filepath = {str(png_path)!r}
bpy.ops.render.render(write_still=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.stl_import(filepath={str(stl_path)!r}, global_scale=1.0, use_scene_unit=False)
imp = bpy.context.active_object
print('INUT_SMOKE:' + json.dumps({{'reimported_dims': [round(d, 4) for d in imp.dimensions]}}))
"""
        proc = run_subprocess(
            [blender_bin, "--background", "--factory-startup", "--python-exit-code", "1", "--python-expr", script],
            timeout=90,
        )
        reimported_dims = None
        for line in (proc.stdout or "").splitlines():
            if line.startswith("INUT_SMOKE:"):
                reimported_dims = json.loads(line[len("INUT_SMOKE:") :]).get("reimported_dims")

        stl_span = None
        stl_triangles = 0
        if stl_path.is_file():
            raw = stl_path.read_bytes()
            if len(raw) >= 84:
                stl_triangles = struct.unpack("<I", raw[80:84])[0]
                xs, ys, zs = [], [], []
                offset = 84
                for _ in range(stl_triangles):
                    rec = struct.unpack("<12fH", raw[offset : offset + 50])
                    offset += 50
                    xs.extend([rec[3], rec[6], rec[9]])
                    ys.extend([rec[4], rec[7], rec[10]])
                    zs.extend([rec[5], rec[8], rec[11]])
                if xs:
                    stl_span = [
                        round(max(xs) - min(xs), 4),
                        round(max(ys) - min(ys), 4),
                        round(max(zs) - min(zs), 4),
                    ]
        png_bytes = png_path.stat().st_size if png_path.is_file() else 0
        dims_ok = stl_span == [20.0, 20.0, 20.0] and reimported_dims == [20.0, 20.0, 20.0]
        ok = proc.returncode == 0 and dims_ok and stl_triangles == 12 and png_bytes > 500
        return {
            "name": "blender_stl_and_workbench_smoke",
            "status": "PASS" if ok else "FAIL",
            "details": {
                "exit_code": proc.returncode,
                "stl_triangles": stl_triangles,
                "stl_binary_span_mm": stl_span,
                "stl_reimported_dims_mm": reimported_dims,
                "workbench_png_bytes": png_bytes,
            },
        }


def check_ai_agents(
    blender_bin: str | None,
    *,
    requested_agent: str,
    custom_cmd: str | None,
    skip_live_probe: bool,
) -> tuple[List[Dict[str, Any]], List[str], str, bool]:
    checks: List[Dict[str, Any]] = []
    discovered = detect_all_agents()
    inventory: List[Dict[str, Any]] = []
    installed_names: List[str] = []

    for info in discovered:
        entry: Dict[str, Any] = {
            "name": info.name,
            "installed": info.installed,
            "executable": info.executable,
            "native_image_flag": info.native_image_flag,
            "version": get_agent_version(info) if info.installed else None,
        }
        inventory.append(entry)
        if info.installed:
            installed_names.append(info.name)

    selected = resolve_agent(requested_agent, custom_cmd=custom_cmd)
    checks.append(
        {
            "name": "ai_coding_agents_discovery",
            "status": "PASS" if (installed_names or selected.mode in ("custom", "none")) else "NEEDS_REVIEW",
            "details": {
                "requested_agent": requested_agent,
                "selected_agent": selected.name,
                "installed_agents": installed_names,
                "interactive_handoff_supported": True,
                "custom_adapter_supported": True,
                "agents": inventory,
            },
        }
    )

    live_ready = False
    if skip_live_probe or selected.mode == "none" or not selected.installed:
        checks.append(
            {
                "name": "ai_agent_live_image_inspection",
                "status": "NEEDS_REVIEW",
                "details": {
                    "selected_agent": selected.name,
                    "note": (
                        "Live image inspection probe skipped via --skip-live-agent."
                        if skip_live_probe
                        else f"Selected agent '{selected.name}' runs in interactive/manual mode or is not installed."
                    ),
                },
            }
        )
        return checks, installed_names, selected.name, live_ready

    # Live read-only image inspection smoke test on the selected agent
    with tempfile.TemporaryDirectory(prefix="inut_agent_smoke_") as tmpdir:
        tmp = Path(tmpdir)
        img_path = tmp / "doctor_render.png"
        if blender_bin:
            render_expr = (
                "import bpy; bpy.ops.wm.read_factory_settings(use_empty=True); "
                "s=bpy.context.scene; s.render.engine='BLENDER_WORKBENCH'; "
                "bpy.ops.mesh.primitive_cube_add(size=2); "
                "c=bpy.data.cameras.new('C'); co=bpy.data.objects.new('C', c); "
                "s.collection.objects.link(co); co.location=(4,-4,3); "
                "co.rotation_euler=(co.location*-1).normalized().to_track_quat('-Z','Y').to_euler(); "
                "s.camera=co; s.render.resolution_x=256; s.render.resolution_y=256; "
                f"s.render.filepath={str(img_path)!r}; bpy.ops.render.render(write_still=True)"
            )
            r_b = run_subprocess(
                [blender_bin, "--background", "--factory-startup", "--python-exit-code", "1", "--python-expr", render_expr],
                timeout=60,
            )
            if r_b.returncode != 0 or not img_path.is_file():
                write_minimal_png(img_path, 32, 32)
        else:
            write_minimal_png(img_path, 32, 32)

        try:
            res = run_agent(
                selected,
                prompt=f"Inspect the rendered image at `{img_path}`. Reply in one short line naming the geometric shape visible.",
                prompt_file=tmp / "prompt.md",
                project_root=PROJECT_ROOT,
                job_dir=tmp,
                images=[img_path],
                output_last_msg=tmp / "last.txt",
                log_path=tmp / "agent.log",
                read_only=True,
                custom_cmd=custom_cmd,
                timeout=35,
            )
            if res.returncode == 0 and res.message:
                status = "PASS"
                live_ready = True
                note = f"Live image inspection succeeded using agent '{selected.name}'."
            elif res.auth_issue:
                status = "NEEDS_REVIEW"
                note = (
                    f"Agent '{selected.name}' is installed, but not authenticated in this shell. "
                    f"Authenticate '{selected.name}', switch agents via `--agent <{'|'.join(installed_names) or 'custom'}>`, "
                    "or use `--agent none` for interactive IDE sessions."
                )
            else:
                status = "NEEDS_REVIEW"
                note = f"Agent '{selected.name}' exited with code {res.returncode} during live image smoke test."
            checks.append(
                {
                    "name": "ai_agent_live_image_inspection",
                    "status": status,
                    "details": {
                        "selected_agent": selected.name,
                        "exit_code": res.returncode,
                        "note": note,
                        "stdout_excerpt": res.message[:300],
                        "stderr_excerpt": res.stderr[:400],
                    },
                }
            )
        except subprocess.TimeoutExpired:
            checks.append(
                {
                    "name": "ai_agent_live_image_inspection",
                    "status": "NEEDS_REVIEW",
                    "details": {
                        "selected_agent": selected.name,
                        "note": f"Agent '{selected.name}' timed out after 35s during live smoke test.",
                    },
                }
            )

    return checks, installed_names, selected.name, live_ready


def render_markdown(report: Dict[str, Any]) -> str:
    lines = [
        "# INUT 3D Studio — Multi-Agent Doctor Report",
        "",
        f"- **Timestamp (UTC)**: `{report['timestamp_utc']}`",
        f"- **Overall Status**: `{report['overall_status']}`",
        f"- **Deterministic Blender Stack Ready**: `{report['blender_stack_ready']}`",
        f"- **Installed AI Coding Agents**: `{report['installed_agents']}`",
        f"- **Selected Agent**: `{report['selected_agent']}`",
        f"- **Selected Agent Live Vision Ready**: `{report['agent_live_vision_ready']}`",
        "",
        "## Check Summary",
        "",
        "| Check | Status | Key Observation |",
        "| --- | --- | --- |",
    ]
    for chk in report["checks"]:
        det = chk["details"]
        summary_bits = []
        for k in (
            "architecture",
            "cpu_brand",
            "memory_gb",
            "version_line",
            "actual_exit_code",
            "stl_binary_span_mm",
            "installed_agents",
            "selected_agent",
            "note",
            "error",
        ):
            if k in det and det[k] not in (None, ""):
                summary_bits.append(f"{k}={det[k]}")
        obs = "; ".join(summary_bits[:3]) if summary_bits else json.dumps(det)[:120]
        lines.append(f"| `{chk['name']}` | **{chk['status']}** | {obs} |")

    lines.extend(["", "## Detailed Findings", "", "```json", json.dumps(report["checks"], indent=2), "```", ""])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run INUT 3D Studio Phase 1 Doctor checks.")
    parser.add_argument("--agent", choices=SUPPORTED_AGENTS, default="auto", help="Agent backend to probe (default: auto).")
    parser.add_argument("--agent-cmd", default=None, help="Custom agent command template when --agent custom.")
    parser.add_argument("--skip-live-agent", action="store_true", help="Skip live LLM image probe (inventory check only).")
    parser.add_argument("--json-out", type=Path, default=PROJECT_ROOT / "docs" / "doctor_report.json")
    parser.add_argument("--md-out", type=Path, default=PROJECT_ROOT / "docs" / "DOCTOR_REPORT.md")
    args = parser.parse_args()

    checks: List[Dict[str, Any]] = []
    checks.append(check_host())
    b_disc = check_blender_discovery()
    checks.append(b_disc)
    blender_bin = b_disc["details"].get("executable") if b_disc["status"] == "PASS" else None

    if blender_bin:
        checks.append(check_blender_api_and_background(blender_bin))
        checks.append(check_blender_nonzero_exit(blender_bin))
        checks.append(check_blender_stl_and_workbench_smoke(blender_bin))

    agent_checks, installed_agents, selected_agent, live_ready = check_ai_agents(
        blender_bin,
        requested_agent=args.agent,
        custom_cmd=args.agent_cmd,
        skip_live_probe=args.skip_live_agent,
    )
    checks.extend(agent_checks)

    statuses = [c["status"] for c in checks]
    if "FAIL" in statuses:
        overall = "FAIL"
    elif "NEEDS_REVIEW" in statuses or "WARN" in statuses:
        overall = "NEEDS_REVIEW"
    else:
        overall = "PASS"

    blender_checks = [c for c in checks if c["name"].startswith("blender_")]
    blender_ready = bool(blender_checks) and all(c["status"] == "PASS" for c in blender_checks)

    report = {
        "timestamp_utc": utc_now_iso(),
        "overall_status": overall,
        "blender_stack_ready": blender_ready,
        "installed_agents": installed_agents,
        "selected_agent": selected_agent,
        "agent_live_vision_ready": live_ready,
        "checks": checks,
    }
    save_json(args.json_out, report)
    args.md_out.parent.mkdir(parents=True, exist_ok=True)
    args.md_out.write_text(render_markdown(report), encoding="utf-8")

    print(
        f"[DOCTOR] overall_status={overall} blender_ready={blender_ready} "
        f"installed_agents={installed_agents} selected_agent={selected_agent} live_vision={live_ready}"
    )
    for c in checks:
        print(f"  - {c['name']}: {c['status']}")
    print(f"[DOCTOR] Saved: {args.json_out} and {args.md_out}")

    return 1 if overall == "FAIL" else 0


if __name__ == "__main__":
    raise SystemExit(main())
