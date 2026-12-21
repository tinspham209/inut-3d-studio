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
        return val

    def test_skipped_intersection_requires_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            profile = json.loads((ROOT / "profiles/bambu_a1_petg.json").read_text())
            profile["validation_limits"]["max_triangles_exact_self_intersection"] = 10
            path = Path(tmp) / "limited.json"
            path.write_text(json.dumps(profile))
            cube = next((ROOT / "tests/fixtures").glob("bench_01_*.py"))
            val = self.run_validation(tmp, cube, 20, "--profile", str(path))
            checks = {c["id"]: c for c in val["checks"]}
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
            val = self.run_validation(tmp, script, .6)
            checks = {c["id"]: c for c in val["checks"]}
            side = checks["relief_vertical_features"]
            self.assertEqual(side["status"], "WARN")
            sample = next(iter(side["measured"].values()))["shortest"][0]
            self.assertAlmostEqual(sample["width_mm"], .6, places=3)
            self.assertEqual(len(sample["xyz_mm"]), 3)
            wall = val["objects"][0]["wall_thickness_approx"]
            self.assertGreater(wall["below_warn"], 0)
            ray = wall["shortest"][0]
            self.assertAlmostEqual(ray["distance_mm"], .6, places=3)
            self.assertAlmostEqual(abs(ray["source_xyz_mm"][0] - ray["hit_xyz_mm"][0]), .6, places=3)
            self.assertNotEqual(ray["source_face_index"], ray["hit_face_index"])
            self.assertFalse(ray["shares_edge"])

    def test_cavity_section_distinguishes_hole_from_material_and_checks_targets(self):
        with tempfile.TemporaryDirectory() as tmp:
            plate = next((ROOT / "tests/fixtures").glob("bench_05_*.py"))
            section = {"object": "Parametric_Plate_With_Hole", "z_mm": 2, "center_xy_mm": [0, 0]}
            spec = Path(tmp) / "spec.json"
            spec.write_text(json.dumps({
                "workflow_type": "parametric",
                "requested_dimensions_mm": {"width": 60, "depth": 40, "height": 4},
                "cavity_sections": [
                    dict(section, expected_xy_mm=[12, 12]),
                    dict(section, z_mm=0, expected_xy_mm=[12, 12]),
                    dict(section, expected_xy_mm=[12.1, 12], tolerance_mm=.02),
                    dict(section, center_xy_mm=[15, 0]),
                    dict(section, center_xy_mm=[6, 0]),
                ],
            }))
            proc = subprocess.run([str(ROOT / "scripts/generate.sh"), "--validate-only", str(plate),
                                   "--spec", str(spec), "--agent", "none", "--output-dir", tmp],
                                  capture_output=True, text=True)
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            job = Path(proc.stdout.split("job_dir=")[-1].strip())
            val = json.loads((job / "validation.json").read_text())
            checks = {c["id"]: c for c in val["checks"]}
            cavity = checks["cavity_sections"]
            self.assertEqual(cavity["status"], "FAIL")
            self.assertEqual(val["summary"]["deterministic_failures"], 1)
            measured = cavity["measured"]
            self.assertEqual([s["status"] for s in measured], ["PASS", "PASS", "FAIL", "FAIL", "NEEDS_REVIEW"])
            self.assertEqual(measured[0]["dimensions_xy_mm"], [12, 12])
            self.assertEqual(measured[1]["dimensions_xy_mm"], [12, 12])
            self.assertNotIn("dimensions_xy_mm", measured[3])
            self.assertIn("12.0 × 12.0 mm", (job / "report.md").read_text())

    def test_reversed_coincident_faces_are_located_in_world_mm(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "overlaid.py"
            script.write_text("""
import bpy
from lib.blender_common import setup_mm_scene
scene = setup_mm_scene()
mesh = bpy.data.meshes.new("Overlaid")
# The shared vertex indices made this pair invisible to the piercing check.
mesh.from_pydata([(0, 0, 0), (10, 0, 0), (0, 10, 0)], [], [(0, 1, 2), (0, 2, 1)])
part = bpy.data.objects.new("Overlaid", mesh)
scene.collection.objects.link(part)
part.location.x = 2
""")
            proc = subprocess.run([str(ROOT / "scripts/generate.sh"), "--script", str(script),
                                   "--agent", "none", "--output-dir", tmp], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            job = Path(proc.stdout.split("job_dir=")[-1].strip())
            validation = json.loads((job / "validation.json").read_text())
            checks = {check["id"]: check for check in validation["checks"]}
            self.assertEqual(checks["coincident_triangles"]["status"], "FAIL")
            measured = checks["coincident_triangles"]["measured"]["Overlaid"]
            self.assertEqual(measured["opposite_winding_faces"], 1)
            self.assertEqual(measured["samples"][0]["face_indices"], [0, 1])
            self.assertIn([2, 0, 0], measured["samples"][0]["vertices_xyz_mm"])

    def test_script_handoff_preserves_dimension_targets_and_links_review_images(self):
        with tempfile.TemporaryDirectory() as tmp:
            cube = ROOT / "tests/fixtures/bench_01_calibration_cube.py"
            svg = ROOT / "tests/fixtures/keychain_emblem.svg"
            spec = Path(tmp) / "spec.json"
            spec.write_text(json.dumps({"requested_dimensions_mm": {"depth": 20, "height": 20}}))
            proc = subprocess.run([str(ROOT / "scripts/generate.sh"), "--script", str(cube), str(svg),
                                   "--spec", str(spec), "--width", "20", "--agent", "none", "--output-dir", tmp],
                                  capture_output=True, text=True)
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            job = Path(proc.stdout.split("job_dir=")[-1].strip())
            result = json.loads((job / "specification.json").read_text())
            self.assertEqual(result["requested_dimensions_mm"], {"width": 20, "depth": 20, "height": 20})
            self.assertFalse(result.get("draft_mode"))
            prompt = (job / "prompts/03_visual_recheck_iter1.md").read_text()
            self.assertIn(svg.name, prompt)
            for view in ("front", "back", "left", "right", "top", "perspective"):
                self.assertIn(f"preview_{view}.png", prompt)
