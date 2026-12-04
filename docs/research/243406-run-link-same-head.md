# Research Gate run 243406

**Decision it informs:** which run pr-summary's own run link names when one commit has several runs (ci-kit #129: the link stayed on a run a description edit had cancelled).
**What the design does with it:** proof is tied to the head commit, not to a link written once [1]; a re-run keeps its run ID [2] and a commit can carry several executions [4]. So ci-kit's own line is rewritten to the run doing the check whenever it names another run, and merge-gate judges that run's jobs in the same run. A link an author writes by hand is still looked up and must have tested the head commit and passed.
**Our measurement:** #129 failed pr-summary on two runs of `c657dea` because the line named cancelled run 45534215108; every other job passed.

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **243406**, run 2026-11-25
- Verdict **FLAGGED**, MEDIUM confidence, panel approval 50, not revised
- Evidence file: `docs/research/243406.evidence.json` (the 5 items this record cites)

## Question as researched

What do official GitHub Actions documentation (run, check-suite, and attempt semantics; commit status APIs) and empirical or peer-reviewed studies show about how a merge-gate check should identify which CI workflow run constitutes valid proof that the current pull-request head commit was tested, when multiple runs exist for that commit due to concurrency-group cancellation, manual re-runs, or supersession? Cover three candidate strategies—pinning a run ID in the PR description, resolving the latest run per head SHA, and treating the currently executing run as authoritative—and document the known failure modes of each (stale or cancelled run links, race conditions between run creation and status reporting, re-run attempts reusing the parent run ID). Report findings that contradict common advice, and state plainly where evidence is weak, contested, or absent. Prioritise peer-reviewed and empirical studies naming study designs and sample sizes where they exist, then official GitHub documentation, with practitioner sources last and labelled as such.

## Panel and engine flags

- The draft called some inferences "explicit" in the docs (a SHA "recommendation", a warning against "latest"). Not used: only what the docs state is cited here.
- The draft's advice to infer state from retained job outputs. Not used: the gate reads each linked run's head SHA and conclusion.
- [5] is a search note, not a source. Used only for "no study measures this".

## What the evidence says

- A check suite belongs to one head commit [1] (official docs).
- A re-run keeps its workflow run ID, and earlier attempts stay on the run [2] (official docs).
- One commit can carry several executions, since suites can be rerequested with no new push [4], and check-run status is separate from the workflow run [3] (official docs).
- No retrieved study measures stale links, race windows or run-resolution failures [5]. The choice rests on the documented model and our own #129 failure.
