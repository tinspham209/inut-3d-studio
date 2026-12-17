"""Verify locked files offline or materialize pinned copies into a new staging directory."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def verify(checkouts=None, stage=None):
    entries = json.loads((ROOT / "vendor/skills.lock.json").read_text())
    if stage:
        stage.mkdir(parents=True, exist_ok=False)
    count = 0
    for name, repo in entries.items():
        for dest, item in repo["files"].items():
            if not dest.startswith("vendor/") or ".." in Path(dest).parts:
                raise ValueError(dest)
            if stage:
                data = subprocess.check_output(["git", "-C", str(checkouts / name), "show",
                                                repo["commit"] + ":" + item["source"]])
            else:
                data = (ROOT / dest).read_bytes()
            if hashlib.sha256(data).hexdigest() != item["sha256"]:
                raise ValueError("Unexpected content: " + dest)
            if stage:
                path = stage / dest
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_bytes(data)
            count += 1
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkouts", type=Path)
    parser.add_argument("--stage", type=Path)
    args = parser.parse_args()
    if bool(args.checkouts) != bool(args.stage):
        parser.error("Supply both --checkouts and --stage or neither")
    print(f"Verified {verify(args.checkouts, args.stage)} locked files")
