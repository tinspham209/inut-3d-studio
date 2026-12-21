"""Print color decisions, including the unattended boundary before generation."""
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import orchestrate
from lib import palette

COLORS = ["#0033DD", "#FFDD00", "#FFFFFF", "#111111", "#EE1111"]


class PaletteTests(unittest.TestCase):
    def test_group_close_shades_and_confirm_explicit_choices(self):
        four = palette.proposal(Counter(COLORS[:4] + ["#0034DD"]))
        self.assertFalse(palette.choose(four, None)["pending"])
        plan = palette.proposal(Counter(COLORS))
        self.assertTrue(palette.choose(plan, None)["pending"])
        self.assertEqual(len(plan["recommended"]), 4)
        self.assertEqual(len(plan["merge"]), 1)
        for code in COLORS:
            self.assertIn(code, palette.question(plan))
        self.assertEqual(palette.choose(plan, "four")["selected"], plan["recommended"])
        self.assertEqual(palette.choose(plan, "original")["selected"], [])
        self.assertEqual(palette.choose(plan, ",".join(COLORS[:4]))["selected"], COLORS[:4])
        for invalid in ["yes", "#123456", ",".join(COLORS), ",".join(["#FFFFFF"] * 4)]:
            with self.assertRaises(ValueError):
                palette.choose(plan, invalid)

    def test_interactive_choice(self):
        with patch("sys.stdin.isatty", return_value=True), patch("builtins.input", return_value="four") as answer:
            decision = orchestrate._palette_intake([], None, None, palette.proposal(Counter(COLORS)), None)
            answer.assert_called_once()
            self.assertFalse(decision["pending"])
            self.assertEqual(len(decision["selected"]), 4)

    def test_svg_handoff_and_unattended_stop(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "colors.svg"
            path.write_text('<svg xmlns="http://www.w3.org/2000/svg">' +
                            ''.join(f'<rect x="{i}" width="1" height="1" fill="{c}"/>'
                                    for i,c in enumerate(COLORS)) + '</svg>')
            for option in [[], ["--palette", "four"], ["--palette", "original"]]:
                proc = subprocess.run([str(ROOT / "scripts/generate.sh"), str(path), "--agent", "none",
                                       "--width", "100", "--output-dir", tmp, *option],
                                      stdin=subprocess.DEVNULL, capture_output=True, text=True)
                self.assertEqual(proc.returncode, 2, proc.stderr)
                job = Path(proc.stdout.split("job_dir=")[-1].strip())
                spec = json.loads((job / "specification.json").read_text())
                self.assertTrue(spec["draft_mode"])
                self.assertEqual(spec["print_palette"]["pending"], not option)
                self.assertEqual((job / "prompts/00_palette.md").exists(), not option)
                self.assertEqual((job / "prompts/02_generate_iter1.md").exists(), bool(option))
                self.assertTrue((job / "retro.md").is_file())
                self.assertFalse((job / "generate.py").exists())
                if not option:
                    self.assertIn("4 màu", proc.stdout)

    def test_missing_view_blocks_review(self):
        with patch.object(orchestrate, "run_agent") as runner:
            review = orchestrate._run_agent_visual_recheck(
                None, Path("."), [Path(__file__)], [], {}, model=None, custom_cmd=None, iteration=1)
            self.assertFalse(review["performed"])
            runner.assert_not_called()

    def test_confirmed_four_reaches_the_only_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "five.svg"
            path.write_text('<svg xmlns="http://www.w3.org/2000/svg">' +
                            ''.join(f'<rect x="{i}" width="1" height="1" fill="{c}"/>'
                                    for i, c in enumerate(COLORS)) + '</svg>')
            script = Path(tmp) / "cube.py"
            script.write_text(f"""
import bpy
from lib.blender_common import setup_mm_scene
from lib.export_artifacts import linear
setup_mm_scene()
bpy.ops.mesh.primitive_cube_add(size=20, location=(0, 0, 10))
obj = bpy.context.object
for color in {COLORS!r}:
    mat = bpy.data.materials.new(color)
    mat.diffuse_color = (*[linear(v / 255) for v in bytes.fromhex(color[1:])], 1)
    obj.data.materials.append(mat)
for i, face in enumerate(obj.data.polygons):
    face.material_index = i % 5
""")
            proc = subprocess.run([str(ROOT / "scripts/generate.sh"), str(path), "--agent", "none",
                                   "--width", "20", "--height", "20", "--depth", "20",
                                   "--script", str(script), "--palette", "four", "--no-visual-review",
                                   "--output-dir", tmp], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            job = Path(proc.stdout.split("job_dir=")[-1].strip())
            spec = json.loads((job / "specification.json").read_text())
            selected = spec["print_palette"]["selected"]
            self.assertEqual(len(selected), 4)
            validation = json.loads((job / "validation.json").read_text())
            check = next(c for c in validation["checks"] if c["id"] == "face_color_roundtrip")
            self.assertEqual([path.name for path in job.glob("*.3mf")], ["model-bambu-a1.3mf"])
            export = check["measured"]["bambu_a1"]
            self.assertCountEqual(export["palette"], selected)
            self.assertEqual(export["colored_triangles"], 12)
