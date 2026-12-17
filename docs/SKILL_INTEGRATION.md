# INUT workflow and upstream provenance

The project skills route specific tasks to local scripts. The original agent
adapters still work. No new Python packages, network services or global skill
installation are required. Only selected Blender helper code is vendored.

| Stage | Skills | Evidence |
| --- | --- | --- |
| Intake | image-analysis-spec, reference-calibration | Primary projection, landmarks, observed vs inferred geometry |
| Design | relief-25d-modeling, hard-surface-modeling, organic-approximation, parametric-modeling | Per-job generate.py and specification.json |
| Construction | blender-headless-tools, blender-geometry-nodes | lib.modeling adapters and tests/fixtures/tool_smoke.py |
| Review | multiview-visual-recheck, silhouette-comparison | Six views, agent findings and optional alpha overlap |
| Manufacturing | mesh-printability-validation, print-orientation | Mesh checks and six per-object orientations in validation.json |
| Slicing | bambu-profile-resolver, bambu-slice-preflight | Optional Studio probe and plate predictions |
| Feedback | retro, skill-regression | Job retro, archived retries, pairwise comparison |

## What is imported

See [the lockfile](../vendor/skills.lock.json) for all nine source URLs, inspected
commits, licenses, integration decisions and file digests. The four unmodified
EL4CTEO scripts share one copy of _bpyx. They target Blender 5.2+ upstream.
The smoke test exercises only our chosen calls. Use the project adapters
to keep world units and existing export checks consistent.

The outline comparison uses Blender pixel access and Python arrays in place
of the Pillow workflow in blender-game-skills. The review process adapts the
fixed-target method from blender-agent-skills. The assembly rules follow
blender-claude-skill. The Studio resolver and per-plate estimates use the
preset precedence and metadata layout documented in voska/bambu and
john-automates/bbl. The corresponding notices are in vendor/licenses.
bpy_skill, blender-expert-skills and tkoenig/agent-skills are references only.
No socket bridge, proprietary assets, LAN controls or third-party installers
are included.

## Local maintenance

```bash
python3 scripts/sync_skills.py
python3 scripts/sync_skills.py --checkouts ../sources --stage ../fresh-snapshot
./tests/run_benchmarks.sh
```

For staging, place local Git repositories under ../sources using each lock
key as the directory name. The staging folder must be new. Only pinned Git
objects are read. For an upgrade review the diff, license and hashes first,
then propose new pins and copies in a branch. Never auto-update from HEAD.

## Evaluate a change

Run the same product twice with unchanged reference, workflow, dimensions,
camera, resolution, threshold, agent and palette. Compare immutable jobs
using scripts/regression.py. Exit 0 indicates no tracked regression on a
passing candidate. Exit 1 flags lost checks, a lower score or a worse job
status. Exit 2 means review or incomparable data. Keep the JSON output with
the PR. Resolve differences in physical dimensions, strength, feature
visibility and actual sample quality independently. The comparison checks
the first reference hash only. Keep supplemental images fixed manually.

For repeatable tests, tests/test_reference.py uses analytic masks and real
Workbench renders. A scripted agent deliberately starts with a cylinder and
then supplies a box after a top-view mismatch. This measures feedback routing
and outline detection. It cannot measure an AI model's ability to reconstruct
a customer's object. For a live comparison use held-out product references
with known dimensions, including a keychain with a bore and a miniature chair.
Record failed trials as well as successful ones and inspect physical samples.

## Studio boundaries

The BBL resolver loads named presets within each kind. Parents are merged
first, then ordered includes without identity fields, then the leaf. Studio
only receives temporary resolved presets or explicitly provided full files.
The geometry-only probe keeps the original orientation, asks Studio to
arrange, and checks the archive and nonempty plate files. When present, output
settings are checked for printer, nozzle, filament, layer height and plate.
A partial settings record is inconclusive even when a slice completed.
No toolpath is delivered. Check actual Studio preview, support, colors and
plate before printing. Local BBL releases can differ from the example.
