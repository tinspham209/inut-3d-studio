"""Shared Python standard-library utilities for INUT 3D Studio.

No third-party packages are used. Safe for both host Python 3 and Blender bundled Python.
"""

from __future__ import annotations

import datetime as _dt
import json
import math
import os
import re
import secrets
import shutil
import struct
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PROFILE_PATH = PROJECT_ROOT / "profiles" / "bambu_a1_petg.json"
SUPPORTED_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".svg"}
SUPPORTED_WORKFLOW_TYPES = ("auto", "relief_25d", "hard_surface", "organic", "parametric")

# Exit codes for CLI scripts
EXIT_PASS = 0
EXIT_FAIL = 1
EXIT_NEEDS_REVIEW = 2
EXIT_USAGE_ERROR = 64


def utc_now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat()


def local_timestamp_slug() -> str:
    return _dt.datetime.now().strftime("%Y%m%d_%H%M%S")


def sanitize_slug(value: str, default: str = "job", max_len: int = 48) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "_", (value or "").strip()).strip("_-").lower()
    if not cleaned:
        cleaned = default
    return cleaned[:max_len]


def discover_blender() -> Optional[str]:
    """Discover Blender executable on macOS/POSIX without modifying environment."""
    candidates: List[str] = []
    env_bin = os.environ.get("INUT_BLENDER_BIN")
    if env_bin:
        candidates.append(env_bin)
    which_bin = shutil.which("blender")
    if which_bin:
        candidates.append(which_bin)
    candidates.extend(
        [
            "/opt/homebrew/bin/blender",
            "/usr/local/bin/blender",
            "/Applications/Blender.app/Contents/MacOS/Blender",
        ]
    )
    seen = set()
    for cand in candidates:
        if not cand or cand in seen:
            continue
        seen.add(cand)
        p = Path(cand)
        if p.is_file() and os.access(p, os.X_OK):
            return str(p)
    return None


def discover_codex() -> Optional[str]:
    """Discover Codex CLI executable."""
    env_bin = os.environ.get("INUT_CODEX_BIN")
    if env_bin and Path(env_bin).is_file() and os.access(env_bin, os.X_OK):
        return env_bin
    found = shutil.which("codex")
    if found:
        return found
    for cand in ("/opt/homebrew/bin/codex", "/usr/local/bin/codex"):
        if Path(cand).is_file() and os.access(cand, os.X_OK):
            return cand
    return None


def create_unique_job_dir(output_root: Path, name: str) -> Path:
    """Create a guaranteed-unique job directory under output_root. Never overwrites."""
    output_root.mkdir(parents=True, exist_ok=True)
    slug = sanitize_slug(name, default="model")
    for _ in range(32):
        ts = local_timestamp_slug()
        suffix = secrets.token_hex(2)
        candidate = output_root / f"{ts}_{slug}_{suffix}"
        try:
            candidate.mkdir(parents=False, exist_ok=False)
            (candidate / "previews").mkdir(exist_ok=True)
            (candidate / "logs").mkdir(exist_ok=True)
            return candidate
        except FileExistsError:
            continue
    raise RuntimeError(f"Unable to allocate unique job directory under {output_root}")


def load_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with tmp_path.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, sort_keys=False)
        fh.write("\n")
    tmp_path.replace(path)


def load_profile(profile_path: Optional[Path] = None) -> Dict[str, Any]:
    path = Path(profile_path) if profile_path else DEFAULT_PROFILE_PATH
    if not path.is_file():
        raise FileNotFoundError(f"Manufacturing profile not found: {path}")
    return load_json(path)


def inspect_image_metadata(path: Path) -> Dict[str, Any]:
    """Read basic image/SVG metadata using Python stdlib only.

    Treats file content as untrusted data; only extracts passive geometric metadata.
    """
    info: Dict[str, Any] = {
        "path": str(path),
        "filename": path.name,
        "extension": path.suffix.lower(),
        "size_bytes": path.stat().st_size,
        "width_px": None,
        "height_px": None,
        "aspect_ratio": None,
        "svg_viewbox": None,
        "svg_width": None,
        "svg_height": None,
    }
    ext = info["extension"]
    try:
        if ext == ".png":
            with path.open("rb") as fh:
                header = fh.read(24)
            if len(header) >= 24 and header[:8] == b"\x89PNG\r\n\x1a\n" and header[12:16] == b"IHDR":
                w, h = struct.unpack(">II", header[16:24])
                info["width_px"] = w
                info["height_px"] = h
                if h:
                    info["aspect_ratio"] = round(w / h, 4)
        elif ext in (".jpg", ".jpeg"):
            with path.open("rb") as fh:
                data = fh.read(65536)
            if data.startswith(b"\xff\xd8"):
                idx = 2
                while idx + 9 < len(data):
                    if data[idx] != 0xFF:
                        idx += 1
                        continue
                    marker = data[idx + 1]
                    if marker in (0xC0, 0xC1, 0xC2, 0xC3):
                        h, w = struct.unpack(">HH", data[idx + 5 : idx + 9])
                        info["width_px"] = w
                        info["height_px"] = h
                        if h:
                            info["aspect_ratio"] = round(w / h, 4)
                        break
                    if marker in (0xD8, 0xD9, 0x01) or (0xD0 <= marker <= 0xD7):
                        idx += 2
                        continue
                    if idx + 4 > len(data):
                        break
                    seg_len = struct.unpack(">H", data[idx + 2 : idx + 4])[0]
                    if seg_len < 2:
                        break
                    idx += 2 + seg_len
        elif ext == ".svg":
            # Parse root element attributes only (do not resolve external entities)
            raw = path.read_text(encoding="utf-8", errors="replace")
            if "<!ENTITY" in raw.upper():
                info["warning"] = "SVG contains DTD ENTITY declaration; skipped XML metadata parsing."
            else:
                root = ET.fromstring(raw)
                info["svg_viewbox"] = root.attrib.get("viewBox")
                info["svg_width"] = root.attrib.get("width")
                info["svg_height"] = root.attrib.get("height")
                vb = info["svg_viewbox"]
                if vb:
                    parts = [float(p) for p in re.split(r"[\s,]+", vb.strip()) if p]
                    if len(parts) == 4 and parts[3] > 0:
                        info["aspect_ratio"] = round(parts[2] / parts[3], 4)
    except Exception as exc:
        info["metadata_error"] = str(exc)
    return info


def validate_input_files(paths: Iterable[Path], max_size_mb: float = 25.0) -> Tuple[List[Path], List[str]]:
    """Validate user-supplied reference image/SVG paths."""
    resolved: List[Path] = []
    errors: List[str] = []
    max_bytes = int(max_size_mb * 1024 * 1024)
    for raw_p in paths:
        p = raw_p.expanduser().resolve()
        if not p.exists():
            errors.append(f"Input file does not exist: {raw_p}")
            continue
        if not p.is_file():
            errors.append(f"Input path is not a regular file: {raw_p}")
            continue
        ext = p.suffix.lower()
        if ext not in SUPPORTED_IMAGE_EXTS:
            errors.append(
                f"Unsupported input extension '{ext}' for {raw_p}. Supported: {sorted(SUPPORTED_IMAGE_EXTS)}"
            )
            continue
        size = p.stat().st_size
        if size == 0:
            errors.append(f"Input file is empty: {raw_p}")
            continue
        if size > max_bytes:
            errors.append(f"Input file exceeds {max_size_mb:.1f} MB limit: {raw_p}")
            continue
        resolved.append(p)
    return resolved, errors


def run_subprocess(
    cmd: List[str],
    *,
    cwd: Optional[Path] = None,
    stdin_text: Optional[str] = None,
    timeout: Optional[int] = 300,
    log_path: Optional[Path] = None,
) -> subprocess.CompletedProcess:
    """Run a subprocess safely with optional logging."""
    proc = subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        input=stdin_text,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if log_path is not None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("w", encoding="utf-8") as fh:
            fh.write(f"$ {' '.join(cmd)}\n")
            fh.write(f"exit_code={proc.returncode}\n")
            fh.write("\n--- STDOUT ---\n")
            fh.write(proc.stdout or "")
            fh.write("\n--- STDERR ---\n")
            fh.write(proc.stderr or "")
    return proc


DIMENSION_AXES = ("width", "depth", "height")


def requested_dimensions(spec):
    """Read optional target axes, rejecting values that cannot constrain a measurement."""
    dims = spec.get("requested_dimensions_mm")
    if dims is None:
        return {}
    if not isinstance(dims, dict):
        raise ValueError("requested_dimensions_mm must be an object")
    for axis in DIMENSION_AXES:
        value = dims.get(axis)
        if value is None:
            continue
        try:
            valid = type(value) in (int, float) and math.isfinite(value) and value > 0
        except OverflowError:
            valid = False
        if not valid:
            raise ValueError(f"requested_dimensions_mm.{axis} must be a finite positive number in mm")
    return dims


def missing_dimension_axes(spec):
    dims = requested_dimensions(spec)
    return [axis for axis in DIMENSION_AXES if dims.get(axis) is None]


def write_minimal_png(path: Path, width: int = 16, height: int = 16, rgb: Tuple[int, int, int] = (200, 60, 40)) -> None:
    """Create a valid uncompressed-style RGB PNG using only Python stdlib."""
    import zlib

    def _chunk(tag: bytes, payload: bytes) -> bytes:
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)

    raw_rows = bytearray()
    pixel = bytes(rgb)
    for _ in range(height):
        raw_rows.append(0)  # filter type 0
        raw_rows.extend(pixel * width)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png_bytes = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(bytes(raw_rows)))
        + _chunk(b"IEND", b"")
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png_bytes)
