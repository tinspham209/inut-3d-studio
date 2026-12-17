"""Millimeter adapters for pinned EL4CTEO Blender helpers, loaded on demand."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "vendor/upstream/blender"))
import apply_stack
import gn_builder
import sculpt_ops


def bevel(obj, width_mm, segments=2):
    """Apply to a clean, scale-applied mesh after booleans."""
    if obj.modifiers or obj.data.shape_keys or any(abs(s - 1) > 1e-5 for s in obj.scale):
        raise ValueError("Apply scale and finish the modifier stack before beveling")
    return apply_stack.run(objects=[obj.name], width=width_mm, segments=segments, apply=True)


def sculpt(obj, voxel_mm, smooth=2):
    """Fuse masses already combined into a single mesh before adding critical features."""
    if not 0 < voxel_mm <= max(obj.dimensions) or not 0 <= smooth <= 10:
        raise ValueError("Check voxel size and smoothing iterations")
    if max(obj.dimensions) / voxel_mm > 512:
        raise ValueError("Start with a coarser blockout (max 512 voxels on longest axis)")
    return sculpt_ops.run(objects=[obj.name], ops=[f"remesh={voxel_mm}", f"smooth={smooth}", "apply"])


def geometry_nodes(obj, graph):
    """Build a trusted in-project geometry graph. Do not pass image metadata."""
    if not isinstance(graph, dict) or graph.get("tree", "geometry") != "geometry":
        raise ValueError("Expected a geometry node graph")
    return gn_builder.build(graph, apply_to=obj.name)
