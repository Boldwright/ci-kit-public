# Research Gate run 124467

**Decision it informs:** Whether the performance check should add an absolute minimum effect for very short operations, and whether Client A's database spans should time the query on an open connection instead of a `psql` launch (Client A #823, after #789 and #790 failed on code they do not touch).
**What the PR did with it:** The kit's performance check gates a slowdown only when it passes the A/A noise margin and also moved the median by at least 1 ms; counts stay exact. In client-a-platform, the cloud-costs and grant-check queries run in-process, with the connection on its own span.

No source gives one threshold that holds in general; a published regression dataset says the size cannot be answered in general [1]. Production and practitioner checks combine a relative threshold with an absolute duration threshold [7]. For operations below 1 ms, a handful of repeats is inconclusive because noise can dominate [2]. Benchmarking guidance warms up and separates connection setup from query timing [3][4], and warns that process and network overhead add noise [5]. One vendor deliberately measures cold start too, as a different latency question [6].

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **124467**, run 2026-11-13, $0.042
- Verdict **FLAGGED**, MEDIUM confidence, panel approval 50, not revised
- Engine integrity: ok; citation check aligned; two illustrative figures in the draft's action list are in no source (see flags)
- Sources: practitioner and vendor guidance (MEDIUM), one repository document (LOW); the peer-reviewed microbenchmark papers it found do not address the threshold choice
- Evidence file: `docs/research/124467.evidence.json` (the seven web-retrieval items, verbatim)

## Question as asked

What do peer-reviewed studies first, then official documentation and labeled practitioner sources, show about detecting performance regressions in CI from per-operation timings: relative (percentage) thresholds compared with absolute minimum-effect thresholds for operations that take under a millisecond, and how timing a database query that includes launching a client process and opening a new connection affects the noise and validity of the measurement compared with timing the query on an open connection? Include findings that contradict common advice. Say plainly where the evidence is weak, contested or absent.

## Question as researched (neutral and scholarly framing)

What do peer-reviewed studies first, then official documentation and labeled practitioner sources, show about detecting performance regressions in CI from per-operation timings: how do relative (percentage) thresholds compare with absolute minimum-effect thresholds for operations that take under a millisecond, and how does timing a database query that includes client-process launch and new-connection overhead affect measurement noise and validity compared with timing the query on an already-open connection? Include findings that contradict common advice, and state plainly where evidence is weak, contested, or absent.

Context sent: Informs the design of a CI performance check that compares base and head timings from tracing spans; output is a short evidence summary cited in a pull request.

## What the evidence says, for this decision

- Combine the relative margin with an absolute minimum effect [7]; the size is the team's own call [1].
- The kit sets the minimum effect at 1 ms, the line below which the source says noise can dominate [2].
- Client A's own case, from #789's performance job: `copy_clients.build` moved 0.34 to 0.43 ms, past a 23% margin, in code #789 does not touch.
- Counts are not timings and stay an exact gate, so a short operation that runs more often still fails.
- A database span should time the query on an open connection, with setup measured separately [3][4][5].
- Client A's own case, from #790's performance job: the `INSERT ops.cloud_costs` span timed a `psql` launch of about 40 ms.
- Cold start is a valid separate question [6]: the connection keeps its own span, so a slower connect is still visible.
- Absent: no study compares false-positive or false-negative rates of relative and absolute thresholds on the same workload.

## Panel and engine flags

- figure_check: the draft's action list gave example thresholds that appear in no source. This record does not use them; the 1 ms line is the source's own, not an example.
- risk: a floor copied as if it were evidence-backed for every workload. It is a Client A policy choice resting on one practitioner source, and the report prints every gated-out slowdown so it stays visible.
- The connection-time figures [4][5] come from different environments and are not a like-for-like comparison.
