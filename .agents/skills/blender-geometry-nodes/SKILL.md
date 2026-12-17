---
name: blender-geometry-nodes
description: Build reusable parametric Geometry Nodes graphs for repeating printable details in Blender background mode.
---

Follow [AGENTS.md](../../../AGENTS.md). See [source provenance](../../../vendor/skills.lock.json).

Use for patterned ribs, repeatable raised motifs or arrays where the count
changes with dimensions. Prefer direct bmesh for a single primitive.

1. Start from a named, applied-scale mesh. Set a unique graph name per design.
2. Call `from lib.modeling import geometry_nodes` and build an in-code graph.
   This minimal graph passes through geometry and is exercised by the smoke test.

```python
geometry_nodes(body, {
    "name": "Ribs", "inputs": [["Geometry", "GEOMETRY"]],
    "outputs": [["Geometry", "GEOMETRY"]], "nodes": {},
    "links": [["in.Geometry", "out.Geometry"]]
})
```

3. Replace the pass-through with named node/socket links and explicit units.
   Use Realize Instances before the output of any instancer. For a single
   watertight body fuse overlapping geometry with a mesh boolean union.
   Inspect the minimum and maximum repeat counts for clipped end features.
4. Apply the final modifier on the printable copy. Check each part's component
   count, bounds and feature pitch against the profile before approving export.
