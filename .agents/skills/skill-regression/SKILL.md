---
name: skill-regression
description: Evaluate a proposed skill or generator change on frozen reference jobs and flag lost validation checks.
---

Follow [AGENTS.md](../../../AGENTS.md). See [source provenance](../../../vendor/skills.lock.json).

1. Retain the old job and its retro. Pick one failure and change one helper,
   route or skill. Re-run with the same source, dimensions, agent, view,
   resolution, palette and profile. Save both job IDs and the source commit.
2. Run `python3 scripts/regression.py BEFORE AFTER`. Investigate each lost check,
   worse job status or decrease in silhouette IoU. A changed target is incomparable.
3. Compare landmark findings and hidden geometry manually. Repeat with a second
   held-out product and run ./tests/run_benchmarks.sh. Keep failed attempts.
4. Record outcomes and physical sample observations in the PR. A non-regression
   on one example cannot authorize a global threshold change or production run.
