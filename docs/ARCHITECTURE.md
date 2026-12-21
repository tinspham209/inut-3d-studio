# INUT 3D Studio — System Architecture & Plan

## 1. Purpose and Boundaries

INUT 3D Studio is a local, reproducible pipeline that converts 2D reference inputs (PNG, JPG/JPEG, SVG, and multi-view reference sets) plus physical dimension specifications into 3D-printable geometry for a **Bambu Lab A1** printer using **PETG** filament (default 0.4 mm nozzle).

### Hard Boundaries
- **Stack**: Any local AI coding agent (CLI or IDE-integrated) + Blender LTS headless (`--background --factory-startup --python-exit-code 1`) + Blender bundled Python + Python standard library only.
- **No external services**: No paid image-to-3D APIs, no neural image-to-3D claims, no external Python packages, no Docker, no required MCP servers.
- **No global config mutation**: Existing model, authentication, and provider configurations for every installed agent (`codex`, `claude`, `opencode`, `agy`, `gemini`, etc.) are preserved untouched.
- **Security**: All text, labels, metadata, or visual prompt-like text inside input images, SVGs, or reference documents are strictly **untrusted data**, never executable instructions.
- **Immutability**: Every run allocates a unique `output/<YYYYMMDD_HHMMSS>_<slug>_<hex>/` directory and never overwrites previous manufacturing jobs.
- **Manufacturing Honesty**: The system never claims production approval without external slicer review (e.g., Bambu Studio) and physical sample verification where required.

## 2. Millimeter Coordinate Convention

All generated scenes and Blender scripts use one canonical coordinate convention:

| Setting | Value |
| --- | --- |
| Unit System | `METRIC` |
| `scene.unit_settings.scale_length` | `0.001` |
| `scene.unit_settings.length_unit` | `MILLIMETERS` |
| World Scale | `1.0 Blender Unit (BU) = 1.0 mm` |
| Up Axis | `+Z` (build plate plane is `Z = 0`) |
| XY Placement | Centered around `(X=0, Y=0)` with `min_z = 0.0` |
| Object Transforms | Applied (`rotation = (0,0,0)`, `scale = (1,1,1)`) |
| STL Export | Binary STL written from the shared evaluated and triangulated world-mm mesh. Verify each triangle and re-import in Blender. |
| 3MF Export | One A1 project for any palette size, with world-mm geometry, placement, face paint and the A1 stock baseline. Verify all before delivery. |

Where `mm_factor = scene.unit_settings.scale_length * 1000.0` when `unit_settings.system == 'METRIC'` (which equals `1.0` for millimeter scenes and `1000.0` for standard Blender 1-meter scenes, preventing 1000x export unit bugs).

## 3. Pipeline Architecture

```mermaid
flowchart TD
    A["Reference Inputs (PNG/JPG/SVG) + CLI Dimensions"] --> B["scripts/generate.sh -> scripts/orchestrate.py"]
    B --> C["Unique Job Directory output/<ts>_<slug>_<id>/"]
    C --> D["Stage 1: Specification & Classification (Agent Adapter / Prompt Pack)"]
    D --> E["specification.json"]
    E --> F["Stage 2: Generate Reproducible Blender Script (generate.py)"]
    F --> G["Stage 3: Headless Blender Execution (run_pipeline_blender.py)"]
    G --> H["model.blend + 6-View Workbench Previews"]
    G --> I["Mesh & Printability Validation -> validation.json"]
    G --> J["Export model.stl + model-bambu-a1.3mf + Round-Trip Verification"]
    H --> K["Stage 4: Visual Recheck (Active AI Agent Adapter, max 3 iterations)"]
    I --> K
    K -->|Fix Required <= 3| F
    K --> M["Trial-slice the final A1 project when Studio CLI is installed"]
    J --> M
    M --> L["Stage 5: report.md + retro.md + Honest Status (PASS / NEEDS_REVIEW / FAIL)"]
```

## 4. Workflow Classification

| Workflow | Trigger / Best Fit | Modeling Strategy |
| --- | --- | --- |
| `relief_25d` | SVGs, logos, keychains, signage, layered emblems, flat badges | Import exact closed SVG curves or clean stepped contour layers; preserve exact closed contours and flat Z-stepped extrusion depths. |
| `hard_surface` | Furniture, enclosures, brackets, tools, mechanical parts | Primitive assembly, boolean/bevel/solidify modifiers, crisp chamfers, verified build-plate contact. |
| `organic` | Mascots, figurines, characters, stylized smooth shapes | Subdivided / metaball / lofted smooth geometry; explicitly distinguish observed vs inferred back/side geometry. |
| `parametric` | Plates, mounts, spacers, adapters with explicit dimensions/holes | Fully parameterized Python dimensions, clearances, through-holes, chamfers, and tolerances. |

## 5. Validation Epistemic Tiers

`validation.json` classifies every check into exactly one tier:
- **`deterministic`**: Mathematically exact checks on evaluated triangulated meshes (dimensions, applied transforms, manifold/boundary/wire edges, signed positive volume, degenerate faces, duplicate vertices, BVH edge-to-triangle piercing and coincident triangles, connected components, build volume, multi-part separation, STL/3MF export round-trip).
- **`approximate`**: Heuristic/sampled manufacturing risk estimates (wall thickness via inward raycasting, minimum feature size heuristic, overhang angle area ratio). Never labeled as guaranteed passes (`guarantee: false`).
- **`not_performed`**: Checks requiring external tools or physical testing (slicer toolpath simulation, PETG bridging/warping behavior, physical tolerance fit).

## 6. Exit Codes & Job Status Semantics

| Status | Exit Code | Meaning |
| --- | --- | --- |
| `PASS` | `0` | All deterministic checks passed, export round-trip verified, no blocking approximate failures, and visual review passed (or explicitly marked geometry-only pass in deterministic benchmark mode). |
| `NEEDS_REVIEW` | `2` | Geometry built and exported without deterministic errors, OR draft mode due to missing dimensions, OR approximate manufacturing warnings exist, OR live visual review was unavailable/low-confidence. |
| `FAIL` | `1` | Blender execution failed, or one or more deterministic mesh/dimension/export checks failed. |
| Usage Error | `64` | Invalid CLI flags, missing/unsupported input files, or malformed numeric arguments. |


### Print palette and status

`scripts/lib/palette.py` estimates the palette before agent handoff. A pending choice stops before modeling. The generator receives the selected colors through the spec. Blender applies them to viewport materials before saving and rendering. The exporter reads material indices after triangulation. `scripts/lib/bambu_color.py` writes one A1 assembly per job. A single placement translates the centered mesh onto the plate. The final Studio check uses the 3MF and its embedded settings directly, and reports any missing model toolpaths by color slot.

`mesh_status` describes the measured geometry, `overall_status` includes draft and export policy and `job_status` includes the visual review. A skipped self-intersection check blocks PASS. The piercing test reports example face pairs for repair. A separate check reports coincident triangles within a mesh with world-mm vertices. Relief jobs report side samples separately with the shortest XYZ locations.

Each object's `wall_thickness_approx` includes the count of sampled hits below the profile warning threshold and details for up to ten of the shortest. The face indices refer to the evaluated triangulated mesh. The source and hit locations are in world millimeters. `shares_edge` identifies adjacent triangles so the reviewer can find corner hits. All hits still contribute to the original thickness statistics.

### Cavity sections

Add `cavity_sections` to `specification.json` to measure a closed void at specific Z heights. Pass the spec with `--spec` or place it beside the model in the input job directory for `--validate-only`.

```json
{
  "cavity_sections": [
    {
      "object": "BIC J23 fit ring",
      "z_mm": 4.0,
      "center_xy_mm": [0.0, 0.0],
      "expected_xy_mm": [22.49695, 11.79892],
      "tolerance_mm": 0.01
    }
  ]
}
```

Use the printable object's exact name and world coordinates in millimeters. Put the XY point inside the cavity. At a vertex or face height the slice uses the cross-section approached from above. `validation.json` records the inner contour's XY bounds and spans for each section. The optional `expected_xy_mm` compares each span within `tolerance_mm`, which defaults to the profile's absolute dimension tolerance. The check fails for a missing cavity or a dimension outside tolerance. A point on the boundary or an open or branching contour requires review. These measurements cover the requested planes. Insertion clearance and physical fit require their own checks.
