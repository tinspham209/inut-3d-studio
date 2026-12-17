"""Measure closed XY cavity contours on evaluated meshes in world millimeters."""

from collections import defaultdict
import math


def _section_loops(bm, z_mm):
    # Take the limit from above at an exact vertex height. Cut points on an
    # existing vertex share its identity across all incident edges.
    cuts = {}
    points = {}
    for edge in bm.edges:
        a, b = sorted(edge.verts, key=lambda vert: vert.co.z)
        if a.co.z <= z_mm < b.co.z:
            fraction = (z_mm - a.co.z) / (b.co.z - a.co.z)
            node = a if fraction == 0 else edge
            cuts[edge] = node
            points[node] = tuple(a.co[i] + (b.co[i] - a.co[i]) * fraction for i in (0, 1))

    segments = set()
    for face in bm.faces:
        ends = frozenset(cuts[edge] for edge in face.edges if edge in cuts)
        if len(ends) == 2:
            # Two coincident segments at a tangent edge cancel in the limit.
            segments.symmetric_difference_update((ends,))

    neighbors = defaultdict(list)
    for a, b in segments:
        neighbors[a].append(b)
        neighbors[b].append(a)
    if any(len(nodes) != 2 for nodes in neighbors.values()):
        raise ValueError("Section has open or branching contours. Choose a nearby Z plane on a closed mesh.")

    loops = []
    remaining = set(neighbors)
    while remaining:
        start = remaining.pop()
        loop = [points[start]]
        prev, current = start, neighbors[start][0]
        while current != start:
            remaining.remove(current)
            loop.append(points[current])
            a, b = neighbors[current]
            prev, current = current, b if a == prev else a
        loops.append(loop)
    return loops


def _cavity_loop(loops, center):
    """Select the innermost enclosing void using nesting parity."""
    x, y = center
    enclosing = []
    epsilon = 1e-6  # Geometric boundary tolerance in mm.
    for loop in loops:
        inside = False
        area = 0.0
        for (ax, ay), (bx, by) in zip(loop, loop[1:] + loop[:1]):
            dx, dy = bx - ax, by - ay
            area += ax * by - ay * bx
            if (min(ax, bx) - epsilon <= x <= max(ax, bx) + epsilon
                    and min(ay, by) - epsilon <= y <= max(ay, by) + epsilon
                    and abs(dx * (y - ay) - dy * (x - ax)) <= epsilon * math.hypot(dx, dy)):
                raise ValueError("The reference point is on a section boundary. Choose a point inside the cavity.")
            if (ay > y) != (by > y) and x < ax + dx * (y - ay) / dy:
                inside = not inside
        if inside:
            enclosing.append((abs(area), loop))
    if enclosing and len(enclosing) % 2 == 0:
        return min(enclosing, key=lambda entry: entry[0])[1]
    return None


def _finite_number(value):
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        return False


def _xy_pair(value):
    return isinstance(value, list) and len(value) == 2 and all(map(_finite_number, value))


def _measure_section(bmeshes, section, default_tolerance_mm):
    if not isinstance(section, dict):
        raise ValueError("Each cavity section must be an object.")
    name = section.get("object")
    if not isinstance(name, str) or name not in bmeshes:
        raise ValueError(f"Printable object {name!r} was not found.")
    z_mm = section.get("z_mm")
    center = section.get("center_xy_mm")
    if not _finite_number(z_mm) or not _xy_pair(center):
        raise ValueError("Provide a finite z_mm and center_xy_mm as two finite numbers.")
    expected = section.get("expected_xy_mm")
    if "expected_xy_mm" in section and (not _xy_pair(expected) or min(expected) <= 0):
        raise ValueError("expected_xy_mm must contain two positive dimensions.")
    tolerance = section.get("tolerance_mm", default_tolerance_mm)
    if not _finite_number(tolerance) or tolerance < 0:
        raise ValueError("tolerance_mm must be finite and nonnegative.")

    measured = {"object": name, "z_mm": z_mm, "center_xy_mm": center}
    try:
        loop = _cavity_loop(_section_loops(bmeshes[name], z_mm), center)
    except ValueError as exc:
        return dict(measured, status="NEEDS_REVIEW", details=str(exc))
    if loop is None:
        return dict(measured, status="FAIL", details="No closed cavity encloses the reference point.")

    xs, ys = zip(*loop)
    spans = [max(xs) - min(xs), max(ys) - min(ys)]
    measured.update(
        status="PASS", dimensions_xy_mm=[round(span, 5) for span in spans],
        min_xy_mm=[round(min(axis), 5) for axis in (xs, ys)],
        max_xy_mm=[round(max(axis), 5) for axis in (xs, ys)],
    )
    if expected is not None:
        deviations = [actual - target for actual, target in zip(spans, expected)]
        measured.update(expected_xy_mm=expected, tolerance_mm=tolerance,
                        deviation_xy_mm=[round(delta, 5) for delta in deviations])
        if any(abs(delta) > tolerance for delta in deviations):
            measured.update(status="FAIL", details="Cavity dimensions differ from the target beyond tolerance.")
    return measured


def validate_cavity_sections(bmeshes, sections, default_tolerance_mm):
    if sections == []:
        return None
    measured = []
    if not isinstance(sections, list):
        measured.append({"status": "FAIL", "details": "cavity_sections must be a list."})
    else:
        for index, section in enumerate(sections):
            try:
                result = _measure_section(bmeshes, section, default_tolerance_mm)
            except ValueError as exc:
                result = {"status": "FAIL", "details": str(exc)}
            measured.append(dict(result, index=index))

    statuses = {result["status"] for result in measured}
    status = next(status for status in ("FAIL", "NEEDS_REVIEW", "PASS") if status in statuses)
    issues = [result for result in measured if result["status"] != "PASS"]
    details = "Measured closed XY cavity sections at the requested Z heights."
    if issues:
        details = f"{len(issues)} of {len(measured)} cavity sections require attention. {issues[0]['details']}"
    return {"id": "cavity_sections", "category": "deterministic", "guarantee": True,
            "status": status, "measured": measured, "threshold": {"default_tolerance_mm": default_tolerance_mm},
            "details": details}
