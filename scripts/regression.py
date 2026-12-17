"""Compare two immutable silhouette jobs. Emit JSON for the retro ledger."""
import argparse
import json
from pathlib import Path


def compare(before, after):
    def read(job):
        spec = json.loads((job / "specification.json").read_text())
        val = json.loads((job / "validation.json").read_text())
        shape = val.get("silhouette", {})
        if not shape.get("reference_sha256") or "iou" not in shape:
            raise ValueError("Both jobs need measured silhouettes")
        key = (shape["reference_sha256"], shape["view"], shape["minimum_iou"],
               spec["requested_dimensions_mm"], val["profile_sha256"], val["preview_resolution"],
               spec.get("workflow_type"), spec.get("print_palette", {}).get("selected"))
        return key, val

    old_key, old = read(before)
    new_key, new = read(after)
    if old_key != new_key:
        raise ValueError("Reference, view, threshold, size, profile, resolution, workflow or palette changed")
    rank = {"FAIL": 0, "NEEDS_REVIEW": 1, "PASS": 2}
    lost = sorted({c["id"] for c in old["checks"] if c["status"] == "PASS"} -
                  {c["id"] for c in new["checks"] if c["status"] == "PASS"})
    delta = round(new["silhouette"]["iou"] - old["silhouette"]["iou"], 5)
    if old.get("studio", {}).get("effective_settings") == "MATCH" and new.get("studio", {}).get("effective_settings") != "MATCH":
        lost.append("studio_effective_settings")
    worse = delta < 0 or lost or rank[new["job_status"]] < rank[old["job_status"]]
    verdict = "REGRESSION" if worse else ("REVIEW" if new["job_status"] != "PASS" else "NO_REGRESSION")
    return dict(before=str(before), after=str(after), delta_iou=delta, lost_checks=lost,
                verdict=verdict, candidate_status=new["job_status"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args()
    try:
        result = compare(args.before, args.after)
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    raise SystemExit({"REGRESSION": 1, "REVIEW": 2, "NO_REGRESSION": 0}[result["verdict"]])
