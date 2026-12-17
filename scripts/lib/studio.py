"""Local BBL preset resolution and read-only slice metadata, see vendor/skills.lock.json."""
import json
import math
import re
from xml.etree import ElementTree as ET

KINDS = ("machine", "process", "filament")


def resolve_preset(root, kind, name):
    """Resolve only explicit names in Studio's BBL.json. Never search user directories."""
    root = root.resolve()
    base = (root / "BBL").resolve()
    index = json.loads((root / "BBL.json").read_text(encoding="utf-8-sig"))
    entries = {}
    for item in index[kind + "_list"]:
        if item["name"] in entries:
            raise ValueError(f"Ambiguous {kind} preset: {item['name']}")
        entries[item["name"]] = item["sub_path"]
    cache = {}

    def resolve(key, chain):
        if key in chain or len(chain) >= 64:
            raise ValueError(f"Invalid {kind} inheritance: {chain} -> {key}")
        if key in cache:
            return cache[key].copy()
        if key not in entries:
            raise ValueError(f"Unknown {kind} preset: {key}")
        path = (base / entries[key]).resolve()
        if base not in path.parents or path.suffix != ".json":
            raise ValueError("Preset must be inside BBL/")
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if data.get("type", kind) != kind or data.get("name", key) != key:
            raise ValueError(f"Index mismatch: {key}")
        parent = data.pop("inherits", None)
        merged = resolve(parent, chain + [key]) if parent else {}
        includes = data.pop("include", [])
        if isinstance(includes, str):
            includes = [includes] if includes else []
        if not isinstance(includes, list):
            raise ValueError("Invalid include list")
        for inc in includes:
            merged.update({k: v for k, v in resolve(inc, chain + [key]).items()
                           if k not in ("name", "type", "from", "setting_id")})
        merged.update(data)
        cache[key] = merged.copy()
        return merged

    result = resolve(name, [])
    result.pop("instantiation", None)
    result.update({"from": "system", "name": name, "type": kind})
    return result


def estimates(archive, plates):
    """Never infer unknown time/weight from zero or another plate."""
    def number(raw):
        try:
            value = float(raw)
            return value if math.isfinite(value) and value > 0 else None
        except (TypeError, ValueError):
            return None

    info = {}
    key = "Metadata/slice_info.config"
    if key in archive.namelist():
        if archive.getinfo(key).file_size > 4_000_000:
            raise ValueError("Oversized slice metadata")
        for plate in ET.fromstring(archive.read(key)).iter("plate"):
            values = {m.get("key"): m.get("value") for m in plate.findall("metadata")}
            index = values.get("index")
            grams = number(values.get("weight"))
            if grams is None:
                parts = [number(f.get("used_g")) for f in plate.findall("filament")]
                if parts and all(parts):
                    grams = sum(parts)
            if index in info:
                raise ValueError("Duplicate plate metadata")
            info[index] = (number(values.get("prediction")), grams)
    rows = []
    for plate in plates:
        match = re.fullmatch(r"Metadata/plate_(\d+)\.gcode", plate.filename)
        if not match:
            raise ValueError("Unexpected plate name")
        index = match.group(1)
        seconds, grams = info.get(index, (None, None))
        rows.append(dict(plate=index, time_s=seconds, weight_g=grams))
    return rows
