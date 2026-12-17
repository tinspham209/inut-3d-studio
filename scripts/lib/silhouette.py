"""Approximate orthographic outline comparison. No external image packages."""
from array import array
from hashlib import sha256
from pathlib import Path

SIZE = 160


def normalize(alpha, width, height):
    """Center the tight foreground box and fit uniformly, preserving aspect."""
    mask = bytes(a >= 0.5 for a in alpha)
    if not any(mask) or all(mask):
        raise ValueError("Need a nonempty foreground and transparent background")
    left, right = width, -1
    bottom, top = mask.index(1) // width, mask.rindex(1) // width
    for y in range(bottom, top + 1):
        row = mask[y * width:(y + 1) * width]
        if 1 in row:
            left, right = min(left, row.index(1)), max(right, row.rindex(1))
    w, h = right - left + 1, top - bottom + 1
    scale = max(w, h) / SIZE
    pixels = set()
    for y in range(SIZE):
        sy = (y + .5 - SIZE / 2) * scale + h / 2
        if not 0 <= sy < h:
            continue
        for x in range(SIZE):
            sx = (x + .5 - SIZE / 2) * scale + w / 2
            if 0 <= sx < w and mask[(bottom + int(sy)) * width + left + int(sx)]:
                pixels.add((x, y))
    if not pixels:
        raise ValueError("Foreground too thin to sample")
    return pixels


def load_mask(path):
    import bpy
    image = bpy.data.images.load(str(path), check_existing=False)
    try:
        w, h = image.size
        if not w or not h or w * h > 16_777_216 or image.channels != 4:
            raise ValueError("Expected an RGBA image up to 16 megapixels")
        pixels = array("f", [0]) * (w * h * 4)
        image.pixels.foreach_get(pixels)
        return normalize(pixels[3::4], w, h)
    finally:
        bpy.data.images.remove(image)


def compare(reference, preview, view, minimum):
    result = dict(view=view, minimum_iou=minimum, category="approximate", guarantee=False)
    try:
        result["reference_sha256"] = sha256(Path(reference).read_bytes()).hexdigest()
        target, render = load_mask(reference), load_mask(preview)
        iou = len(target & render) / len(target | render)
        # Signed foreground occupancy difference per horizontal band, top first.
        bands = [0] * 10
        for points, sign in ((render - target, 1), (target - render, -1)):
            for _, y in points:
                bands[9 - y * 10 // SIZE] += sign
        return dict(result, status="PASS" if iou >= minimum else "WARN",
                    iou=round(iou, 5), band_delta=[round(n * 10 / SIZE**2, 4) for n in bands],
                    details=f"{view} silhouette IoU {iou:.4f}, requested minimum {minimum}")
    except (ValueError, RuntimeError, OSError) as exc:
        return dict(result, status="NOT_PERFORMED", category="not_performed", details=str(exc))
