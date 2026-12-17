"""Approximate print palette proposals. Decisions belong to the user."""
from collections import Counter
import colorsys
from functools import lru_cache
import re
import xml.etree.ElementTree as ET


@lru_cache(maxsize=8192)
def rgb(code):
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", code):
        raise ValueError(f"Invalid RGB color {code!r}")
    return tuple(bytes.fromhex(code[1:]))


def distance(a, b):
    return sum((x-y)**2 for x, y in zip(rgb(a), rgb(b)))


def nearest(color, palette):
    return min(palette, key=lambda other: distance(color, other))


def name(code):
    r, g, b = rgb(code)
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    if v < 55:
        return "đen"
    if s < .20:
        return "trắng" if v > 205 else "xám"
    names = ("đỏ", "cam", "vàng", "xanh lá", "xanh ngọc", "xanh dương", "tím", "hồng", "đỏ")
    return names[sum(h*360 > t for t in (17, 42, 70, 160, 195, 255, 315, 345))]


def proposal(counts):
    """Group nearby shades. Favor large regions, then contrast and coverage."""
    groups = Counter()
    for color, count in counts.most_common():
        other = nearest(color, groups) if groups else None
        groups[other if other and distance(color, other) <= 58**2 else color] += count
    threshold = sum(groups.values()) * .005
    main = [c for c, n in groups.most_common() if n >= threshold]
    chosen = main[:1]
    while len(chosen) < min(4, len(main)):
        chosen.append(max((c for c in main if c not in chosen),
                          key=lambda c: groups[c]**.65 * distance(c, nearest(c, chosen))))
    return {"main": main, "recommended": chosen, "approximate": True,
            "merge": {c: nearest(c, chosen) for c in main if c not in chosen}}


def question(plan):
    def label(c):
        return f"{name(c)} {c}"
    keep = ", ".join(map(label, plan["recommended"]))
    merge = ", ".join(f"{label(c)} → {label(d)}" for c, d in plan["merge"].items())
    return (f"Ảnh có khoảng {len(plan['main'])} màu chính. Nên dùng 4 màu để giảm số lần "
            f"đổi nhựa và giữ tương phản. Đề xuất giữ {keep}. Gộp {merge}. "
            "Chữ, viền hoặc biểu tượng có thể mất tương phản khi gộp màu. "
            "Bạn chọn 4 màu đề xuất (--palette four), giữ toàn bộ (--palette original) "
            "hay tự chọn 4 mã HEX (--palette '#RRGGBB,...')?")


def choose(plan, choice):
    if choice == "original":
        selected = []
    elif choice == "four":
        selected = plan.get("recommended", [])
        if not selected:
            raise ValueError("No color proposal available. Supply four RGB hex colors or original.")
    elif choice:
        selected = [c.strip().upper() for c in choice.split(",")]
        if len(set(selected)) != 4 or len(selected) != 4:
            raise ValueError("Provide four distinct #RRGGBB colors.")
        for c in selected:
            rgb(c)
    else:
        selected = []
    pending = not choice and (len(plan.get("main", [])) > 4 or bool(plan.get("unavailable")))
    return {**plan, "choice": choice, "selected": selected, "pending": pending}


def svg_counts(path):
    """Static SVG paint values only. Never resolve external styles or URLs."""
    raw = path.read_text(encoding="utf-8")
    if "<!ENTITY" in raw.upper():
        raise ValueError("SVG entities are unsupported")
    named = dict(black="000000", white="FFFFFF", gray="808080", grey="808080",
                 red="FF0000", green="008000", blue="0000FF", yellow="FFFF00",
                 cyan="00FFFF", magenta="FF00FF", orange="FFA500", purple="800080",
                 pink="FFC0CB", lime="00FF00", brown="A52A2A")
    counts = Counter()
    for el in ET.fromstring(raw).iter():
        attrs = dict(el.attrib)
        for pair in attrs.get("style", "").split(";"):
            if ":" in pair:
                k, v = pair.split(":", 1)
                attrs[k.strip()] = v.strip()
        for key in ("fill", "stroke", "stop-color"):
            val = attrs.get(key, "").strip().lower()
            if not val or val in ("none", "transparent") or val.startswith("url("):
                continue
            if val in named:
                val = "#" + named[val]
            if re.fullmatch("#[0-9a-f]{3}", val):
                val = "#" + "".join(c*2 for c in val[1:])
            if re.fullmatch(r"rgb\(\s*\d+\s*,\s*\d+\s*,\s*\d+\s*\)", val):
                val = "#" + bytes(map(int, val[4:-1].split(","))).hex()
            rgb(val)
            counts[val.upper()] += 1
    return counts


def raster_counts(path):
    """Use Blender's decoder and a bounded grid of opaque pixels in sRGB."""
    import bpy
    from array import array
    img = bpy.data.images.load(str(path), check_existing=False)
    try:
        img.colorspace_settings.name = "Non-Color"
        w, h = img.size
        if not w or not h or w*h > 32_000_000:
            raise ValueError("Image too large or unreadable")
        pixels = array("f", [0]) * (w*h*4)
        img.pixels.foreach_get(pixels)
        counts = Counter()
        flat = Counter()
        for y in range(0, h, max(1, h//240)):
            for x in range(0, w, max(1, w//320)):
                i = (y*w+x)*4
                if pixels[i+3] >= .5:
                    # Quantize before clustering to bound work on photographs.
                    code = "#%02X%02X%02X" % tuple(round(v*15)*17 for v in pixels[i:i+3])
                    counts[code] += 1
                    if x+1 < w and y+1 < h and all(
                        abs(pixels[i+k] - pixels[i+k+offset]) < .075
                        for offset in (4, 4*w) for k in range(3)
                    ):
                        flat[code] += 1
        return flat if sum(flat.values()) > .5*sum(counts.values()) else counts
    finally:
        bpy.data.images.remove(img)


def analyze(paths):
    counts = Counter()
    for path in paths:
        local = svg_counts(path) if path.suffix.lower() == ".svg" else raster_counts(path)
        if not local:
            raise ValueError(f"No visible color samples for {path.name}")
        total = sum(local.values())
        for c, n in local.items():
            counts[c] += n/total
    return proposal(counts)


if __name__ == "__main__":
    import json
    from pathlib import Path
    import sys
    out, *files = sys.argv[sys.argv.index("--")+1:]
    Path(out).write_text(json.dumps(analyze(map(Path, files))), encoding="utf-8")
