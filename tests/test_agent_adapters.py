#!/usr/bin/env python3
"""Unit and end-to-end integration tests for the multi-agent adapter layer."""

from __future__ import annotations

import json
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from lib.agent_adapters import AgentInfo, build_agent_command, resolve_agent  # noqa: E402
from lib.common import load_json, write_minimal_png  # noqa: E402


MOCK_AGENT_SCRIPT = r"""
import json, os, sys
from pathlib import Path

prompt_file = Path(os.environ["INUT_PROMPT_FILE"])
job_dir = Path(os.environ["INUT_JOB_DIR"])
images = [p for p in os.environ.get("INUT_IMAGES", "").splitlines() if p.strip()]
stage = prompt_file.name

if stage.startswith("01_spec"):
    spec_path = job_dir / "specification.json"
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    spec["workflow_type"] = "parametric"
    spec["classification_reason"] = "Mock custom agent classified parametric 30x30x10mm block."
    spec["observed_features"] = ["square front profile"]
    spec["inferred_features"] = ["flat rear and bottom faces"]
    spec["visible_geometry"] = ["front face"]
    spec["hidden_geometry"] = ["back face", "bottom face"]
    spec_path.write_text(json.dumps(spec, indent=2), encoding="utf-8")
    print("Mock spec complete.")
elif stage.startswith("02_generate"):
    gen_path = job_dir / "generate.py"
    gen_path.write_text('''
import bmesh
from lib.blender_common import assign_color_material, center_and_ground, clean_mesh, create_mesh_object, setup_mm_scene
setup_mm_scene()
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0)
bmesh.ops.scale(bm, verts=bm.verts, vec=(30.0, 30.0, 10.0))
obj = create_mesh_object("MockAgentBlock", bm)
clean_mesh(obj)
center_and_ground([obj])
assign_color_material(obj, "PETG_MockBlue", (0.25, 0.55, 0.85, 1.0))
''', encoding="utf-8")
    print("Mock generate.py complete.")
elif stage.startswith("03_visual_recheck"):
    # Expect reference image + 6 rendered Workbench previews = 7 images
    assert len(images) >= 7, f"Expected >= 7 images (1 ref + 6 previews), got {len(images)}"
    for img in images:
        assert Path(img).is_file() and Path(img).stat().st_size > 0, f"Missing image: {img}"
    rev_path = job_dir / "logs" / stage.replace("03_visual_recheck", "visual_review").replace(".md", ".json")
    rev_path.write_text(json.dumps({
        "verdict": "PASS",
        "confidence": "high",
        "reference_images_inspected": True,
        "inspected_views": ["front", "back", "left", "right", "top", "perspective"],
        "findings": ["Silhouette and 30x30x10mm proportions match mock specification."],
        "script_fixes": []
    }, indent=2), encoding="utf-8")
    print("PASS")
else:
    sys.stderr.write(f"Unknown stage: {stage}\n")
    sys.exit(1)
"""


class TestAgentAdapters(unittest.TestCase):
    def test_command_builders_use_safe_flags_without_permission_bypass(self) -> None:
        with tempfile.TemporaryDirectory(prefix="inut_cmd_test_") as tmpdir:
            tmp = Path(tmpdir)
            img = tmp / "ref.png"
            img.write_bytes(b"fake")
            prompt_file = tmp / "prompt.md"
            out_msg = tmp / "last.txt"

            cases = [
                ("codex", "/usr/bin/codex", ["exec", "--sandbox", "workspace-write", "-i", str(img), "-"]),
                ("claude", "/usr/bin/claude", ["-p", "--permission-mode", "acceptEdits"]),
                ("opencode", "/usr/bin/opencode", ["run", "--dir", str(PROJECT_ROOT), "-f", str(img)]),
                ("agy", "/usr/bin/agy", ["-p", "--mode", "accept-edits"]),
                ("gemini", "/usr/bin/gemini", ["-p"]),
            ]
            forbidden = ("--dangerously-bypass-approvals-and-sandbox", "--dangerously-skip-permissions", "bypassPermissions", "danger-full-access")

            for name, exe, expected_tokens in cases:
                info = AgentInfo(name=name, executable=exe, installed=True, native_image_flag=name in ("codex", "opencode"), mode="cli")
                cmd, _stdin, _env = build_agent_command(
                    info,
                    prompt="Build model",
                    prompt_file=prompt_file,
                    project_root=PROJECT_ROOT,
                    job_dir=tmp,
                    images=[img],
                    output_last_msg=out_msg,
                    model="test-model",
                    read_only=False,
                )
                for tok in expected_tokens:
                    self.assertIn(tok, cmd, msg=f"{name} missing expected token {tok} in {cmd}")
                for bad in forbidden:
                    self.assertNotIn(bad, cmd, msg=f"{name} emitted forbidden bypass flag {bad}")

    def test_none_mode_interactive_handoff_writes_prompts(self) -> None:
        with tempfile.TemporaryDirectory(prefix="inut_none_mode_") as tmpdir:
            tmp = Path(tmpdir)
            ref_png = tmp / "ref.png"
            write_minimal_png(ref_png, 32, 32)
            out_root = tmp / "out"
            proc = subprocess.run(
                [
                    str(PROJECT_ROOT / "scripts" / "generate.sh"),
                    str(ref_png),
                    "--name", "ide_handoff_test",
                    "--width", "20",
                    "--agent", "none",
                    "--output-dir", str(out_root),
                ],
                cwd=str(PROJECT_ROOT),
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(proc.returncode, 2, msg=proc.stdout + proc.stderr)
            job_dirs = [p for p in out_root.iterdir() if p.is_dir()]
            self.assertEqual(len(job_dirs), 1)
            jdir = job_dirs[0].resolve()
            self.assertTrue((jdir / "specification.json").is_file())
            self.assertTrue((jdir / "prompts" / "01_spec.md").is_file())
            self.assertTrue((jdir / "prompts" / "02_generate_iter1.md").is_file())
            self.assertTrue((jdir / "report.md").is_file())
            self.assertTrue((jdir / "retro.md").is_file())
            prompt = (jdir / "prompts" / "02_generate_iter1.md").read_text()
            self.assertIn("mesh-printability-validation", prompt)
            command = shlex.split(prompt.split("run the written generator with: ", 1)[1].strip())
            self.assertEqual(command[1:3], ["--script", str(jdir / "generate.py")])
            self.assertEqual(command[3:5], ["--spec", str(jdir / "specification.json")])
            (jdir / "generate.py").write_bytes((PROJECT_ROOT / "tests/fixtures/bench_01_calibration_cube.py").read_bytes())
            (jdir / "model.blend").write_text("Stale artifact that the script handoff must never open.")
            run = subprocess.run(command, cwd=PROJECT_ROOT, capture_output=True, text=True, timeout=30)
            self.assertEqual(run.returncode, 2, run.stdout + run.stderr)
            candidate = Path(run.stdout.split("job_dir=")[-1].strip())
            self.assertNotEqual(candidate, jdir)
            self.assertEqual(load_json(candidate / "validation.json")["overall_bbox_mm"]["dimensions"], [20, 20, 20])
            self.assertTrue((candidate / "prompts/03_visual_recheck_iter1.md").is_file())

    def test_end_to_end_custom_agent_loop_with_blender_and_visual_recheck(self) -> None:
        with tempfile.TemporaryDirectory(prefix="inut_custom_e2e_") as tmpdir:
            tmp = Path(tmpdir)
            ref_png = tmp / "ref_block.png"
            write_minimal_png(ref_png, 32, 32)
            mock_py = tmp / "mock_agent.py"
            mock_py.write_text(MOCK_AGENT_SCRIPT.replace(
                '    print("Mock generate.py complete.")',
                '''
    if stage == "02_generate_iter1.md":
        gen_path.write_text(gen_path.read_text().replace("vec=(30.0, 30.0, 10.0)", "vec=(27.0, 30.0, 10.0)"))
    else:
        prompt = prompt_file.read_text()
        assert "Deterministic checks to resolve" in prompt
        assert "physical_dimensions" in prompt
        assert "validation.json" in prompt
'''), encoding="utf-8")
            out_root = tmp / "out"

            proc = subprocess.run(
                [
                    str(PROJECT_ROOT / "scripts" / "generate.sh"),
                    str(ref_png),
                    "--name", "custom_e2e_block",
                    "--width", "30",
                    "--depth", "30",
                    "--height", "10",
                    "--agent", "custom",
                    "--agent-cmd", f"{sys.executable} {mock_py}",
                    "--output-dir", str(out_root),
                ],
                cwd=str(PROJECT_ROOT),
                capture_output=True,
                text=True,
                timeout=120,
            )
            self.assertEqual(proc.returncode, 0, msg=f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}")
            job_dirs = [p for p in out_root.iterdir() if p.is_dir()]
            self.assertEqual(len(job_dirs), 1)
            jdir = job_dirs[0]
            val = load_json(jdir / "validation.json")
            first = load_json(jdir / "logs" / "iteration_1" / "validation.json")
            self.assertEqual(first["overall_status"], "FAIL")
            self.assertEqual(first["overall_bbox_mm"]["dimensions"], [27.0, 30.0, 10.0])
            self.assertEqual(val["visual_review"]["iteration"], 2)
            self.assertEqual(val["overall_status"], "PASS")
            self.assertEqual(val["overall_bbox_mm"]["dimensions"], [30.0, 30.0, 10.0])
            self.assertTrue((jdir / "model.stl").is_file())
            self.assertEqual([path.name for path in jdir.glob("*.3mf")], ["model-bambu-a1.3mf"])
            self.assertEqual(len(list((jdir / "previews").glob("preview_*.png"))), 6)

    def test_resolve_agent_none_and_custom_validation(self) -> None:
        self.assertEqual(resolve_agent("none").mode, "none")
        self.assertFalse(resolve_agent("custom", custom_cmd=None).installed)
        self.assertTrue(resolve_agent("custom", custom_cmd="echo hi").installed)


if __name__ == "__main__":
    unittest.main()
