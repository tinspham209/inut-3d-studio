---
name: reference-calibration
description: Classify camera views, measure landmarks and prepare a scale-aware image blockout before code generation.
---

Follow [AGENTS.md](../../../AGENTS.md). See [source provenance](../../../vendor/skills.lock.json).

## Before modeling
1. Label each source front/back/left/right/top, perspective or unknown. Select one primary view.
   For flat printed relief use top (+Z). Treat a foreshortened photo as perspective.
2. Mark the tight foreground box, then record normalized landmark coordinates from
   its top left. Include holes, contact points, widest sections and any asymmetry.
   Use explicit dimensions to scale only axes actually visible in this view.
3. In specification.json write reference_calibration, for example
   `{"primary":0,"view":"top","landmarks":[{"feature":"ring","xy":[0.5,0.11]}],"scale_source":"user width","unknown":["back"]}`.
   Report approximate locations as estimates. Cross-check shared landmarks from other views.
4. Build named masses to the known bounds first. For a cup compare rim/body/base
   widths, for a chair check seat height and leg spread. Keep hidden surfaces
   separate in inferred_features. Preserve requested dimensions through all retries.

## Acceptance
Trace observed proportions to their source view. If the projection or handedness
is ambiguous record the uncertainty and skip automated silhouette claims.
