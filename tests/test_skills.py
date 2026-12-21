import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from lib.studio import resolve_preset
from bambu_preflight import effective_settings
from orchestrate import _trial_slice, _generate_prompt, _spec_prompt, _validation_repair_feedback
from regression import compare
from sync_skills import verify


class Skills(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "logs").mkdir()
        (self.root / "BBL").mkdir()
        self.index = {}
        self.add("machine", "A1", printer_model="Bambu Lab A1", nozzle_diameter=["0.4"])
        self.add("process", "standard", layer_height="0.2")
        self.add("filament", "parent", filament_type=["PETG"], a=1, b=2)
        self.add("filament", "other", a=2, b=3, setting_id="wrong")
        self.add("filament", "petg", inherits="parent", include=["other"], b=4)

    def add(self, kind, name, **values):
        self.index.setdefault(kind + "_list", []).append(dict(name=name, sub_path=name+".json"))
        (self.root / "BBL.json").write_text(json.dumps(self.index))
        (self.root / "BBL" / (name + ".json")).write_text(json.dumps(values))

    def test_lock_and_prompts(self):
        self.assertGreaterEqual(verify(), 10)
        self.assertIn("reference-calibration", _spec_prompt(self.root, {}, []))
        self.assertIn("lib.modeling", _generate_prompt(self.root, {}, [], 1))
        for path in (ROOT / ".agents/skills").glob("*/SKILL.md"):
            self.assertIn("name: " + path.parent.name + "\n", path.read_text())

    def test_cycles_unknown_and_escaping_paths(self):
        self.add("filament", "cycle", inherits="cycle")
        for name in ("cycle", "missing"):
            with self.assertRaises(ValueError):
                resolve_preset(self.root, "filament", name)
        self.index["filament_list"][0]["sub_path"] = "../BBL.json"
        (self.root / "BBL.json").write_text(json.dumps(self.index))
        with self.assertRaises(ValueError):
            resolve_preset(self.root, "filament", "petg")

    def test_budget_skip_requests_repair_but_approximate_warning_does_not(self):
        warning = {"id": "wall_thickness_raycast", "category": "approximate", "status": "WARN"}
        self.assertIsNone(_validation_repair_feedback(self.root, {"checks": [warning]}))
        skipped = {"id": "self_intersection", "category": "not_performed", "status": "NOT_PERFORMED",
                   "details": "Main case exceeds the configured triangle budget."}
        feedback = _validation_repair_feedback(self.root, {"checks": [warning, skipped]})
        self.assertIn(skipped["details"], feedback)
        self.assertIn("preserving its profile, holes and clearances", feedback)

    @patch("bambu_preflight.subprocess.run")
    def test_resolved_cli_and_estimates(self, run):
        def fake(cmd, cwd, **kwargs):
            config = json.loads(Path(cmd[cmd.index("--load-filaments")+1]).read_text())
            self.assertEqual((config["a"], config["b"]), (2, 4))
            self.assertFalse(set(config) & {"include", "inherits", "setting_id"})
            with zipfile.ZipFile(Path(cwd) / "probe.3mf", "w") as archive:
                for i in range(1, 4):
                    archive.writestr(f"Metadata/plate_{i}.gcode", "G1 X1")
                archive.writestr("Metadata/slice_info.config", """
                <config><plate><metadata key="index" value="2"/><filament used_g="2.5"/>
                <filament used_g="1.0"/></plate><plate><metadata key="index" value="1"/>
                <metadata key="prediction" value="123"/><metadata key="weight" value="9.5"/>
                </plate></config>""")
            return subprocess.CompletedProcess(cmd, 0)
        run.side_effect = fake
        config = self.root / "studio.json"
        config.write_text(json.dumps(dict(profiles_root=".", machine="A1", process="standard",
                                          filament="petg", bed="Textured PEI Plate")))
        val = dict(overall_status="PASS")
        (self.root / "validation.json").write_text(json.dumps(val))
        (self.root / "model.stl").write_bytes(b"fixture")
        self.assertEqual(_trial_slice(config, self.root, val, "NEEDS_REVIEW", []), "NEEDS_REVIEW")
        estimates = val["studio_custom"]["estimates"]
        self.assertEqual(estimates[0], dict(plate="1", time_s=123, weight_g=9.5))
        self.assertEqual(estimates[1]["weight_g"], 3.5)
        self.assertIsNone(estimates[2]["time_s"])
        self.assertIsNone(estimates[2]["weight_g"])
        run.side_effect = FileNotFoundError("studio")
        self.assertEqual(_trial_slice(config, self.root, val, "PASS", []), "NEEDS_REVIEW")
        self.assertEqual(_trial_slice(config, self.root, val, "FAIL", []), "FAIL")
        self.assertEqual(run.call_count, 2)

    def test_effective_settings(self):
        settings = dict(printer_model="Bambu Lab A1", filament_type=["PETG"], nozzle_diameter=["0.4"],
                        layer_height="0.2", curr_bed_type="Textured PEI Plate")
        with zipfile.ZipFile(self.root / "studio.zip", "w") as archive:
            archive.writestr("Metadata/project_settings.config", json.dumps(settings))
            self.assertEqual(effective_settings(archive, settings, settings["curr_bed_type"]), "MATCH")
            with self.assertRaises(ValueError):
                effective_settings(archive, settings, "Cool Plate")

    def test_fixed_target(self):
        def case(name, score, digest="abc"):
            folder = self.root / name
            folder.mkdir()
            (folder / "specification.json").write_text('{"requested_dimensions_mm":{"width":20}}')
            val = dict(profile_sha256="profile", preview_resolution=640, job_status="PASS", checks=[],
                       silhouette=dict(reference_sha256=digest, iou=score, minimum_iou=.85, view="front"))
            (folder / "validation.json").write_text(json.dumps(val))
            return folder
        a, b = case("a", .95), case("b", .92)
        self.assertEqual(compare(a, b)["verdict"], "REGRESSION")
        self.assertEqual(compare(b, a)["verdict"], "NO_REGRESSION")
        with self.assertRaises(ValueError):
            compare(a, case("c", .99, "different"))
