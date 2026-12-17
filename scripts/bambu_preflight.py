"""Optional offline slice probe of an existing job's single-material STL."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile


def first(value):
    return value[0] if isinstance(value, list) and value else value


def check_profiles(machine, process, filament):
    if any(not isinstance(p, dict) or not p or "inherits" in p or "include" in p
           for p in (machine, process, filament)):
        raise ValueError("Provide full resolved machine, process and filament JSON presets")
    if machine.get("printer_model") != "Bambu Lab A1" or float(first(machine.get("nozzle_diameter"))) != 0.4:
        raise ValueError("Expected Bambu Lab A1 with 0.4 mm nozzle")
    if first(filament.get("filament_type")) != "PETG":
        raise ValueError("Expected PETG")
    if not 0 < float(process.get("layer_height")) < 0.4:
        raise ValueError("Check process layer height")


def probe(job, profiles, binary, bed):
    validation = json.loads((job / "validation.json").read_text())
    if validation.get("overall_status") not in ("PASS", "NEEDS_REVIEW") or validation.get("job_status") == "FAIL":
        raise ValueError("Missing or failed geometry validation")
    model = job / "model.stl"
    if not model.stat().st_size or any(";" in str(p) for p in profiles):
        raise ValueError("Empty STL or ambiguous preset path")
    check_profiles(*(json.loads(p.read_text()) for p in profiles))
    machine, process, filament = profiles
    with tempfile.TemporaryDirectory(prefix="inut-slice-") as tmp:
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
                    "production_approved": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    for key in ("machine", "process", "filament"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--bed", required=True)
    args = parser.parse_args()
    binary = os.getenv("BAMBU_CLI") or shutil.which("bambu-studio") or "/Applications/BambuStudio.app/Contents/MacOS/BambuStudio"
    try:
        profiles = [p.resolve() for p in (args.machine, args.process, args.filament)]
        print(json.dumps(probe(args.job.resolve(), profiles, binary, args.bed)))
        return 0
    except (OSError, ValueError, TypeError, AttributeError, zipfile.BadZipFile, subprocess.TimeoutExpired) as exc:
        print(json.dumps({"slice": "UNVERIFIED", "reason": str(exc), "production_approved": False}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
