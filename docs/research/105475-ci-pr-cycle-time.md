# Research Gate run 105475

**Decision it informs:** how client-a-platform's merge gate is restructured so batches of 15 to 20 PRs stop re-running one another (session_tasks plan 5182efb6, subtasks 1 to 4).
**What the design does with it:** no study measures changelog fragments, mutation testing cost or per-PR gate checks [7], so those choices rest on our own measurement.
**Our measurement:** 70 CI runs for 17 PRs on 2026-11-09, almost all forced by two shared files (CHANGELOG.md and tools/mutation_check.py).
**The rest of the design:** fragments and per-PR mutation files remove the shared edit. The merge queue follows GitHub's documented contract: checks must also run on merge_group [2], and the queue validates each PR against main plus the PRs ahead of it [1]. Runner sizing follows the documented queueing rules [3][4], measured before and after.

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **105475**, run 2026-11-10
- Verdict **FLAGGED**, MEDIUM confidence, panel approval 75, revised once
- Evidence file: `docs/research/105475.evidence.json` (the 8 items this record cites)

## Question as researched

What do peer-reviewed studies and official documentation show about reducing pull-request cycle time in CI pipelines with many concurrent PRs across the following dimensions: merge queues and their throughput characteristics; changelog fragment strategies versus a single shared changelog file and their effect on merge conflicts and pipeline latency; regression test selection and change-impact analysis methods and their measured effect on test suite execution time and defect escape rate; the computational cost and CI latency of mutation testing; self-hosted runner queueing, scheduling, and parallelism strategies; and per-PR documentation or review gate checks and their effect on pipeline throughput? Include study designs, sample sizes, and effect sizes where they exist. Report findings that contradict common advice. State plainly where evidence is weak, contested, or absent. Prioritize peer-reviewed and empirical sources, then official documentation, then practitioner sources labeled as such.

## Panel and engine flags

- The draft's "next 20 PRs" baseline sample and "30%" mutation budget are the author's heuristics, not evidence. Not used.
- Items [9] to [21] are abstract-level hits the draft did not read. Not used.

## What the evidence says

- The merge queue validates each PR combined with main and the PRs ahead of it, first in, first out [1] (official docs).
- Required checks must also trigger on merge_group, or the merge fails [2] (official docs).
- A self-hosted job waits for an idle runner whose labels match; it fails after 24 hours queued [3], and labels must all match [4] (official docs).
- A study of 162,653 pull requests from 87 GitHub projects found CI can shorten delivery of merged pull requests [5]; a peer-reviewed replication found only about half of projects got faster, with small effect sizes [6]. That contradicts the common advice that more CI is always faster.
- A systematic review of 97 build-optimization studies exposes no effect sizes for merge queues, changelog fragments, mutation testing or documentation gates [7].
- Uber's SubmitQueue reported 53% lower CI resource usage and 37% lower P95 waiting times [8] (practitioner case study, far larger scale).

## Where the evidence is weak or absent

Changelog fragments, mutation testing placement and per-PR summary checks have no published measurement [7]. The design treats them as our own experiment and records the median PR run before and after.
