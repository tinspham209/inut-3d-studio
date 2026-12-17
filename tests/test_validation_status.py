"""Regression checks for incomplete validation and narrow relief features."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ValidationTests(unittest.TestCase):
    def run_validation(self, tmp, script, width, *extra):
        proc = subprocess.run([str(ROOT / "scripts/generate.sh"), "--validate-only", str(script),
                               "--type", "relief_25d", "--agent", "none", "--output-dir", tmp,
                               "--width", str(width), "--height", "20", "--depth", "20", *extra],
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        job = Path(proc.stdout.split("job_dir=")[-1].strip())
        val = json.loads((job / "validation.json").read_text())
        self.assertEqual(val["job_status"], "NEEDS_REVIEW")
        self.assertEqual(val["summary"]["deterministic_failures"], 0)
        return {c["id"]: c for c in val["checks"]}

    def test_skipped_intersection_requires_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            profile = json.loads((ROOT / "profiles/bambu_a1_petg.json").read_text())
            profile["validation_limits"]["max_triangles_exact_self_intersection"] = 10
            path = Path(tmp) / "limited.json"
            path.write_text(json.dumps(profile))
            cube = next((ROOT / "tests/fixtures").glob("bench_01_*.py"))
            checks = self.run_validation(tmp, cube, 20, "--profile", str(path))
            self.assertEqual(checks["self_intersection"]["status"], "NOT_PERFORMED")

    def test_short_vertical_samples_include_positions(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "narrow.py"
            script.write_text("""
import bpy
from lib.blender_common import setup_mm_scene
setup_mm_scene()
bpy.ops.mesh.primitive_cube_add(size=20, location=(0, 0, 10))
bpy.context.object.scale.x = .03
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
""")
            checks = self.run_validation(tmp, script, .6)
            side = checks["relief_vertical_features"]
            self.assertEqual(side["status"], "WARN")
            sample = next(iter(side["measured"].values()))["shortest"][0]
            self.assertAlmostEqual(sample["width_mm"], .6, places=3)
            self.assertEqual(len(sample["xyz_mm"]), 3)
