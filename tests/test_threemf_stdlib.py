#!/usr/bin/env python3
"""Unit tests for pure Python stdlib 3MF writer/verifier and CLI input validation."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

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

    def test_rejects_out_of_bounds_triangle_index(self) -> None:
        with tempfile.TemporaryDirectory(prefix="inut_3mf_bad_") as tmp:
            out = Path(tmp) / "bad.3mf"
            with self.assertRaises(ValueError):
                write_3mf(
                    out,
                    [{"name": "Bad", "vertices": [(0, 0, 0), (1, 0, 0), (0, 1, 0)], "triangles": [(0, 1, 9)]}],
                )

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


if __name__ == "__main__":
    unittest.main()
