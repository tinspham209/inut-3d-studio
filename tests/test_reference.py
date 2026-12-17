"""Real Workbench and source geometry against analytically defined target masks."""
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from lib.common import discover_blender


def write_target(path, half_width):
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
    raw = b"".join(b"\0" + b"".join(bytes([200, 10, 20, 255 if 32-half_width <= x < 32+half_width
                                          and 8 <= y < 56 else 0]) for x in range(64)) for y in range(64))
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 64, 64, 8, 6, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


@unittest.skipUnless(discover_blender(), "Blender unavailable")
class ReferenceTests(unittest.TestCase):
    def test_vendor_tools(self):
        run = subprocess.run([discover_blender(), "-b", "--factory-startup", "--python-exit-code",
                              "1", "-P", str(ROOT / "tests/fixtures/tool_smoke.py")],
                             capture_output=True, text=True, timeout=120)
        self.assertIn("INUT_TOOLS_OK", run.stdout, run.stdout + run.stderr)
        self.assertEqual(run.returncode, 0)

    def test_same_and_different_outline(self):
        with tempfile.TemporaryDirectory() as tmp:
            for half_width, expected, status in [(24, 1, "PASS"), (12, .5, "WARN")]:
                ref = Path(tmp) / f"mask-{half_width}.png"
                write_target(ref, half_width)
                result = subprocess.run([str(ROOT / "scripts/generate.sh"), str(ref), "--script",
                                         str(ROOT / "tests/fixtures/bench_01_calibration_cube.py"),
                                         "--width", "20", "--height", "20", "--depth", "20",
                                         "--silhouette-view", "front", "--agent", "none",
                                         "--resolution", "160", "--output-dir", tmp],
                                        capture_output=True, text=True, timeout=120)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                job = Path(result.stdout.split("job_dir=")[-1].strip())
                val = json.loads((job / "validation.json").read_text())
                self.assertEqual(val["job_status"], "NEEDS_REVIEW")
                score = val["silhouette"]
                self.assertEqual(score["status"], status, score)
                self.assertAlmostEqual(score["iou"], expected, delta=.03)
                candidates = val["objects"][0]["orientations_approx"]
                self.assertEqual(len(candidates), 6)
                self.assertEqual(candidates[0]["contact_mm2"], 400)
                self.assertEqual(candidates[0]["steep_mm2"], 0)

    def test_corrective_loop_and_missing_studio(self):
        # Scripted adapter deliberately produces an round silhouette first.
        from test_agent_adapters import MOCK_AGENT_SCRIPT
        with tempfile.TemporaryDirectory() as tmp:
            ref = Path(tmp) / "mask.png"
            write_target(ref, 24)
            mock = Path(tmp) / "agent.py"
            mock.write_text(MOCK_AGENT_SCRIPT.replace(
                '    print("Mock generate.py complete.")', '''
    if "iter1" in stage:
        gen_path.write_text(gen_path.read_text().replace("create_cube(bm, size=1.0)",
            "create_cone(bm, cap_ends=True, segments=32, radius1=0.5, radius2=0.5, depth=1.0)"))
    else:
        assert "band_delta" in prompt_file.read_text()
''').replace("visual_review_iter1.json", "visual_review_iter2.json"))
            result = subprocess.run([str(ROOT / "scripts/generate.sh"), str(ref), "--agent", "custom",
                                     "--agent-cmd", f"{sys.executable} {mock}", "--width", "30",
                                     "--depth", "30", "--height", "10", "--resolution", "160",
                                     "--silhouette-view", "top", "--max-iterations", "2",
                                     "--studio-config", str(Path(tmp) / "missing.json"), "--output-dir", tmp],
                                    capture_output=True, text=True, timeout=120)
            self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
            job = Path(result.stdout.split("job_dir=")[-1].strip())
            first = json.loads((job / "logs/iteration_1/validation.json").read_text())
            final = json.loads((job / "validation.json").read_text())
            self.assertEqual(first["silhouette"]["status"], "WARN")
            self.assertEqual(final["silhouette"]["status"], "PASS")
            self.assertEqual(final["visual_review"]["status"], "PASS")
            self.assertEqual(final["studio"]["slice"], "UNVERIFIED")
            self.assertEqual(final["job_status"], "NEEDS_REVIEW")
