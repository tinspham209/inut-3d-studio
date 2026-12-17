"""Optional offline slice probe of an existing job's single-material STL."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile
from xml.etree.ElementTree import ParseError

from lib.studio import KINDS, estimates, resolve_preset


def first(value):
    return value[0] if isinstance(value, list) and value else value


def check_profiles(machine, process, filament):
    if any(not isinstance(p, dict) or not p or "inherits" in p or "include" in p
           for p in (machine, process, filament)):
        raise ValueError("Provide full resolved machine, process and filament JSON presets")
    for preset in (machine, process, filament):
        if preset.get("post_process") not in (None, "", [], [""]):
            raise ValueError("Preset post-processing is not allowed")
    for preset in (process, filament):
        allowed = preset.get("compatible_printers")
        if allowed and (not isinstance(allowed, list) or machine.get("name") not in allowed):
            raise ValueError("Preset does not match the selected machine")
    if machine.get("printer_model") != "Bambu Lab A1" or float(first(machine.get("nozzle_diameter"))) != 0.4:
        raise ValueError("Expected Bambu Lab A1 with 0.4 mm nozzle")
    if first(filament.get("filament_type")) != "PETG":
        raise ValueError("Expected PETG")
    if not 0 < float(process.get("layer_height")) < 0.4:
        raise ValueError("Check process layer height")


def effective_settings(archive, process, bed):
    key = "Metadata/project_settings.config"
    if key not in archive.namelist():
        return "NOT_PERFORMED"
    actual = json.loads(archive.read(key))
    expected = {"printer_model": "Bambu Lab A1", "filament_type": "PETG",
                "nozzle_diameter": 0.4, "layer_height": float(process["layer_height"]),
                "curr_bed_type": bed}
    for field, wanted in expected.items():
        if field not in actual:
            continue
        value = first(actual[field])
        if (float(value) if isinstance(wanted, float) else value) != wanted:
            raise ValueError(f"Studio output differs from requested {field}")
    return "MATCH" if expected.keys() <= actual.keys() else "INCOMPLETE"


def probe(job, profiles, binary, bed, profiles_root=None):
    validation = json.loads((job / "validation.json").read_text())
    if validation.get("overall_status") not in ("PASS", "NEEDS_REVIEW") or validation.get("job_status") == "FAIL":
        raise ValueError("Missing or failed geometry validation")
    model = job / "model.stl"
    if not model.stat().st_size or any(";" in str(p) for p in profiles):
        raise ValueError("Empty STL or ambiguous preset path")
    if len(profiles) != 3 or not bed.strip():
        raise ValueError("Need machine, process, filament and actual bed type")
    if profiles_root:
        settings = [resolve_preset(profiles_root, k, name) for k, name in zip(KINDS, profiles)]
    else:
        settings = [json.loads(p.read_text(encoding="utf-8-sig")) for p in profiles]
    check_profiles(*settings)
    with tempfile.TemporaryDirectory(prefix="inut-slice-") as tmp:
        if profiles_root:
            paths = []
            for kind, values in zip(KINDS, settings):
                path = Path(tmp) / (kind + ".json")
                path.write_text(json.dumps(values), encoding="utf-8")
                paths.append(path)
            machine, process, filament = paths
        else:
            machine, process, filament = profiles
        output = Path(tmp) / "probe.3mf"
        cmd = [binary, "--load-settings", f"{machine};{process}", "--load-filaments", str(filament),
               "--curr-bed-type", bed, "--arrange", "1", "--slice", "0", "--outputdir", tmp,
               "--export-3mf", output.name, str(model)]
        result = subprocess.run(cmd, cwd=tmp, capture_output=True, timeout=300)
        if result.returncode:
            raise ValueError(f"Studio exit {result.returncode}: {result.stderr[-500:].decode(errors='replace')}")
        metadata = Path(tmp) / "result.json"
        if metadata.exists() and json.loads(metadata.read_text()).get("return_code") not in (0, "0"):
            raise ValueError("Studio result.json did not confirm success")
        with zipfile.ZipFile(output) as archive:
            plates = [p for p in archive.infolist() if p.filename.startswith("Metadata/plate_")
                      and p.filename.endswith(".gcode") and p.file_size]
            if not plates or archive.testzip():
                raise ValueError("Missing plate toolpath or invalid archive")
            return {"slice": "COMPLETED", "plates": len(plates), "source": str(model),
                    "job_status": validation.get("job_status"), "scope": "STL geometry only",
                    "effective_settings": effective_settings(archive, settings[1], bed),
                    "estimates": estimates(archive, plates), "bed": bed,
                    "requested_presets": [p.get("name") for p in settings],
                    "production_approved": False}


def run_config(job, config_path):
    """Optional orchestrator hook. Only user CLI flags may select this file."""
    try:
        config = json.loads(config_path.read_text())
        root = config.get("profiles_root")
        profiles = [config[key] for key in KINDS]
        if not root:
            profiles = [(config_path.parent / p).resolve() for p in profiles]
        else:
            root = (config_path.parent / root).resolve()
        return probe(job, profiles, studio_binary(), config["bed"], root)
    except (OSError, ValueError, KeyError, ParseError, TypeError, AttributeError,
            zipfile.BadZipFile, subprocess.TimeoutExpired) as exc:
        return {"slice": "UNVERIFIED", "reason": str(exc), "production_approved": False}


def studio_binary():
    return (os.getenv("BAMBU_CLI") or shutil.which("bambu-studio")
            or "/Applications/BambuStudio.app/Contents/MacOS/BambuStudio")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument("--profiles-root", type=Path, help="Directory containing BBL.json. Use preset names instead of file paths.")
    for key in KINDS:
        parser.add_argument("--" + key, required=True)
    parser.add_argument("--bed", required=True)
    args = parser.parse_args()
    binary = studio_binary()
    try:
        profiles = [args.machine, args.process, args.filament]
        if not args.profiles_root:
            profiles = [Path(p).resolve() for p in profiles]
        print(json.dumps(probe(args.job.resolve(), profiles, binary, args.bed, args.profiles_root)))
        return 0
    except (OSError, ValueError, KeyError, ParseError, TypeError, AttributeError, zipfile.BadZipFile, subprocess.TimeoutExpired) as exc:
        print(json.dumps({"slice": "UNVERIFIED", "reason": str(exc), "production_approved": False}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
