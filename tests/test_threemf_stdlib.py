#!/usr/bin/env python3
"""Unit tests for pure Python stdlib 3MF writer/verifier and CLI input validation."""

from __future__ import annotations

import json
import math
import subprocess
import zipfile
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from lib import bambu_color
from lib.threemf import verify_3mf, write_3mf  # noqa: E402


def _unit_cube(offset_x: float = 0.0, size: float = 10.0):
    verts = [
        (offset_x, 0.0, 0.0),
        (offset_x + size, 0.0, 0.0),
        (offset_x + size, size, 0.0),
        (offset_x, size, 0.0),
        (offset_x, 0.0, size),
        (offset_x + size, 0.0, size),
        (offset_x + size, size, size),
        (offset_x, size, size),
    ]
    tris = [
        (0, 2, 1), (0, 3, 2),
        (4, 5, 6), (4, 6, 7),
        (0, 1, 5), (0, 5, 4),
        (2, 3, 7), (2, 7, 6),
        (1, 2, 6), (1, 6, 5),
        (3, 0, 4), (3, 4, 7),
    ]
    return verts, tris


class TestThreeMFStdlib(unittest.TestCase):
    def test_multipart_3mf_roundtrip(self) -> None:
        v1, t1 = _unit_cube(0.0, 20.0)
        v2, t2 = _unit_cube(25.0, 10.0)
        with tempfile.TemporaryDirectory(prefix="inut_3mf_test_") as tmp:
            out = Path(tmp) / "multi.3mf"
            info = write_3mf(
                out,
                [
                    {"name": "CubeA", "vertices": v1, "triangles": t1},
                    {"name": "CubeB", "vertices": v2, "triangles": t2},
                ],
                title="MultiTest",
            )
            self.assertEqual(info["unit"], "millimeter")
            self.assertEqual(info["object_count"], 2)
            self.assertFalse(info["bambu_slicer_or_ams_metadata"])

            ver = verify_3mf(out)
            self.assertTrue(ver["valid"], msg=f"Errors: {ver['errors']}")
            self.assertEqual(ver["unit"], "millimeter")
            self.assertEqual(ver["object_count"], 2)
            self.assertEqual(ver["build_item_count"], 2)
            self.assertEqual(ver["total_triangles"], 24)
            self.assertEqual(ver["dimensions_mm"], [35.0, 20.0, 20.0])

    def test_color_roundtrip_and_rejection(self):
        verts, tris = _unit_cube()
        colors = [f"#{k:06X}" for k in range(9)]
        slots = [i % 9 for i in range(len(tris))]
        obj = dict(name="Cube", vertices=verts, triangles=tris, color_indices=slots)
        with tempfile.TemporaryDirectory() as tmp:
            rgb = Path(tmp) / "rgb.3mf"
            a1 = Path(tmp) / "a1.3mf"
            write_3mf(rgb, [obj], palette=colors)
            check = verify_3mf(rgb, palette=colors, objects=[obj])
            self.assertTrue(check["valid"], check["errors"])
            self.assertEqual(check["colored_triangles"], len(tris))
            bambu_color.write_project(a1, [obj], colors, "Color test")
            self.assertEqual(bambu_color.verify_project(a1, [obj], colors)["colored_triangles"], len(tris))
            with zipfile.ZipFile(a1) as z:
                settings = json.loads(z.read(bambu_color.SETTINGS))
            self.assertEqual(settings["nozzle_diameter"], ["0.4"])
            self.assertEqual([bambu_color.paint(i) for i in range(9)],
                             ["4", "8", "0C", "1C", "2C", "3C", "4C", "5C", "6C"])
            settings["filament_is_support"].pop()
            with self.assertRaisesRegex(ValueError, "filament_is_support"):
                bambu_color.check_settings(settings)
            slots.reverse()
            self.assertFalse(verify_3mf(rgb, palette=colors, objects=[obj])["valid"])
            with self.assertRaisesRegex(ValueError, "paint"):
                bambu_color.verify_project(a1, [obj], colors)
            slots.pop()
            with self.assertRaises(ValueError):
                write_3mf(rgb, [obj], palette=colors)

    def test_rejects_out_of_bounds_triangle_index(self) -> None:
        with tempfile.TemporaryDirectory(prefix="inut_3mf_bad_") as tmp:
            out = Path(tmp) / "bad.3mf"
            with self.assertRaises(ValueError):
                write_3mf(
                    out,
                    [{"name": "Bad", "vertices": [(0, 0, 0), (1, 0, 0), (0, 1, 0)], "triangles": [(0, 1, 9)]}],
                )

    def test_source_verification_catches_unchanged_bounds_with_changed_faces_or_placement(self):
        verts, tris = _unit_cube()
        obj = dict(name="Cube", vertices=verts, triangles=tris)
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "cube.3mf"
            write_3mf(archive, [obj])
            self.assertTrue(verify_3mf(archive, objects=[obj])["valid"])
            changed = dict(obj, triangles=[tris[0][::-1], *tris[1:]])
            self.assertFalse(verify_3mf(archive, objects=[changed])["valid"])
            with zipfile.ZipFile(archive) as package:
                entries = {name: package.read(name) for name in package.namelist()}
            model = "3D/3dmodel.model"
            entries[model] = entries[model].replace(
                b'<item objectid="1"', b'<item transform="1 0 0 0 1 0 0 0 1 1 0 0" objectid="1"')
            with zipfile.ZipFile(archive, "w") as package:
                for name, content in entries.items():
                    package.writestr(name, content)
            self.assertFalse(verify_3mf(archive, objects=[obj])["valid"])

    def test_cli_rejects_bad_inputs_and_oversize_dimensions(self) -> None:
        gen_sh = PROJECT_ROOT / "scripts" / "generate.sh"
        # Missing file -> exit 64
        r1 = subprocess.run([str(gen_sh), "nonexistent_file.png"], capture_output=True, text=True)
        self.assertEqual(r1.returncode, 64)

        # Oversize dimension (>256 mm build volume) -> exit 64
        r2 = subprocess.run(
            [str(gen_sh), "--script", str(PROJECT_ROOT / "tests/fixtures/bench_01_calibration_cube.py"), "--width", "300"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(r2.returncode, 64)

    def test_dimension_targets_must_be_finite_and_positive(self):
        gen_sh = PROJECT_ROOT / "scripts/generate.sh"
        fixture = PROJECT_ROOT / "tests/fixtures/bench_01_calibration_cube.py"
        for value in (math.nan, math.inf, -2, True):
            with self.subTest(value=value), tempfile.TemporaryDirectory() as tmp:
                spec = Path(tmp) / "spec.json"
                spec.write_text(json.dumps({"requested_dimensions_mm": {"width": value}}))
                proc = subprocess.run([str(gen_sh), "--script", str(fixture), "--spec", str(spec),
                                       "--output-dir", tmp, "--agent", "none"], capture_output=True, text=True)
                self.assertEqual(proc.returncode, 64, proc.stdout + proc.stderr)
                self.assertIn("finite positive number", proc.stderr)

        proc = subprocess.run([str(gen_sh), "--script", str(fixture), "--width", "nan"],
                              capture_output=True, text=True)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("Dimension must be", proc.stderr)


if __name__ == "__main__":
    unittest.main()
