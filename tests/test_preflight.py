import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from bambu_preflight import probe, probe_project
from lib.bambu_color import project_settings
from lib.studio import A1_PROJECT_NAME, A1_SETTINGS_ENTRY
from orchestrate import _visual_evidence


class EvidenceTests(unittest.TestCase):
    def test_requires_complete_inspection(self):
        data = dict(verdict="PASS", confidence="high", reference_images_inspected=True,
                    findings=["Front outline matches"], inspected_views=[
                        "front", "back", "left", "right", "top", "perspective"])
        self.assertEqual(_visual_evidence(data)["status"], "PASS")
        for change in (dict(confidence="low"), dict(inspected_views=["front"]),
                       dict(reference_images_inspected="false"), dict(findings=[])):
            self.assertEqual(_visual_evidence({**data, **change})["status"], "NEEDS_REVIEW")
        self.assertFalse(_visual_evidence({"verdict": "PASS"})["performed"])


class SliceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.job = Path(tmp.name)
        (self.job / "model.stl").write_bytes(b"fixture")
        (self.job / "validation.json").write_text('{"overall_status":"PASS","job_status":"NEEDS_REVIEW"}')
        self.profiles = [self.job / name for name in ("machine.json", "process.json", "filament.json")]
        for path, settings in zip(self.profiles, [
            dict(printer_model="Bambu Lab A1", nozzle_diameter=["0.4"]),
            dict(layer_height="0.2"), dict(filament_type=["PETG"])
        ]):
            path.write_text(json.dumps(settings))

    def run_probe(self):
        return probe(self.job, self.profiles, "studio", "Textured PEI Plate")

    @patch("bambu_preflight.subprocess.run")
    def test_reject_wrong_and_inherited_presets(self, run):
        for raw in ('{"filament_type":["PLA"]}', '{"inherits":"base","filament_type":["PETG"]}'):
            self.profiles[2].write_text(raw)
            with self.assertRaises(ValueError):
                self.run_probe()
        run.assert_not_called()

    @patch("bambu_preflight.subprocess.run")
    def test_require_slice_output_and_preserve_job(self, run):
        def simulate(cmd, cwd, **kwargs):
            self.assertEqual(cmd[2], f"{self.profiles[0]};{self.profiles[1]}")
            with zipfile.ZipFile(Path(cwd) / cmd[cmd.index("--export-3mf") + 1], "w") as z:
                z.writestr("Metadata/plate_1.gcode", content)
            return subprocess.CompletedProcess(cmd, 0)
        run.side_effect = simulate
        content = b""
        with self.assertRaises(ValueError):
            self.run_probe()
        content = b"G1 X10"
        result = self.run_probe()
        self.assertEqual(result["job_status"], "NEEDS_REVIEW")
        self.assertFalse(result["production_approved"])
        self.assertFalse(Path(run.call_args.kwargs["cwd"]).exists())

    @patch("bambu_preflight.subprocess.run")
    def test_project_checks_embedded_preset_and_actual_color_use(self, run):
        settings = project_settings(["#D05577", "#002288"])
        with zipfile.ZipFile(self.job / A1_PROJECT_NAME, "w") as archive:
            archive.writestr(A1_SETTINGS_ENTRY, json.dumps(settings))

        actual = settings.copy()
        used = [{"id": 1, "main_used_g": "0.25"}]

        def simulate(cmd, cwd, **kwargs):
            self.assertEqual(Path(cmd[-1]).name, A1_PROJECT_NAME)
            self.assertNotIn("--load-filaments", cmd)
            self.assertNotIn("--load-settings", cmd)
            scratch = Path(cwd)
            (scratch / "result.json").write_text(json.dumps({
                "return_code": 0, "sliced_plates": [{"filaments": used, "warning_message": ""}],
            }))
            with zipfile.ZipFile(scratch / cmd[cmd.index("--export-3mf") + 1], "w") as archive:
                archive.writestr(A1_SETTINGS_ENTRY, json.dumps(actual))
                archive.writestr("Metadata/plate_1.gcode", "G1 X10")
            return subprocess.CompletedProcess(cmd, 0)

        run.side_effect = simulate
        result = probe_project(self.job, "studio")
        self.assertEqual(result["effective_settings"], "MATCH")
        self.assertEqual(result["used_project_color_slots"], [1])
        self.assertTrue(result["warnings"])
        used.append({"id": 2, "main_used_g": "0.11"})
        self.assertFalse(probe_project(self.job, "studio")["warnings"])
        actual["nozzle_temperature"] = ["200", "200"]
        with self.assertRaisesRegex(ValueError, "nozzle_temperature"):
            probe_project(self.job, "studio")
