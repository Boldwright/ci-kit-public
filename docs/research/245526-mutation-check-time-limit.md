# Research Gate run 245526

**Decision it informs:** whether ci-kit's mutation-check job gets a higher time limit for the full set of entries, or runs less work per run (scoped entries, sharding, more workers), after the full set of 834 went past 45 minutes on main at 6e4baa4.
**What the design does with it:** scoping a run changes which mutants it judges, and the changes are systematic rather than random [1], so the full set stays the proof on pushes to main and on edits to the runner, and its time limit rises instead. The evidence says a job time limit is a hard stop, not a detector of hung work [4], so each entry's own pytest timeout stays the hang guard. Scoping table-only edits of `scripts/mutation_check.py` is left for a separate change, measured in wall-clock time, not entry counts [2].
**Our measurement:** the full set took 31 minutes on main at 3b22794 (run 45534389635) and went past 45 on main at 6e4baa4 (run 45721285405) and on #135 (runs 45721584829, 45732444605), with no entry added. Locally the 834 entries need 33.5 minutes of pytest in total, 17 minutes on 2 workers.

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **245526**, run 2026-11-26
- Verdict **FLAGGED**, MEDIUM confidence, panel approval 100, revised once
- Evidence file: `docs/research/245526.evidence.json` (the 5 items this record cites)

## Question as researched

What does peer-reviewed and empirical research show, across study designs and sample sizes where reported, about strategies for managing CI job run-time growth caused by expanding test or mutation-testing suites — specifically: raising job time limits versus reducing work per run through selective or change-scoped mutation testing, sharding, or parallel workers? What do controlled studies, large-scale observational data, and grey literature (labeled as such) show about how job time limits interact with detection of hung or stalled runs and with cost on ephemeral self-hosted runners? What findings contradict common practitioner advice on these strategies, and where is the evidence weak, contested, or absent? Prioritize peer-reviewed and empirical sources first, then official documentation, then practitioner sources labeled as such.

## Panel and engine flags

- The panel flagged the 19%–91% range as cited to the wrong item. Here it is cited to the cost-measures study [2] only.
- Most retrieved papers were abstract-level CI/CD surveys with no comparison. Not used.

## What the evidence says

- In an empirical study of 10 open-source projects, CI acceleration left 0.11%–23.50% of mutants with a different outcome, and 69% of those differences had deterministic causes [1] (peer-reviewed).
- Mutant count is a poor proxy for cost: estimates from it differed from true execution time by 19%–91%, averaging 44% [2] (peer-reviewed). Time savings must be measured in wall-clock time.
- Runtime-aware sharding cut one company's slowest shard by about 55% [3] (practitioner case study, not controlled).
- Self-hosted runners are not billed by GitHub; their cost is the runner infrastructure's [5] (official docs).
- GitHub documents platform limits (72-hour run, 24-hour queue), not how a job time limit detects stalled work [4] (official docs).
- No retrieved study compares raising a limit against sharding on the same suite. That choice rests on our own measurements.
