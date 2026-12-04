# CI performance and accuracy gate: research and design (2026-10-28)

**Copied** from client-a/ci-kit-fork 5864225 for Boldwright/ci-kit #10 (which ports Client A's performance check), otherwise unchanged; the decision and PR lines below describe Client A's change, and what Boldwright took from it is in `docs/research/README.md`.

Copied from the AI Consulting project doc `claude/ci-performance-accuracy-gate-research-2026-10-28.md` so the
rules in `scripts/perf_compare.py` stay next to their evidence. Research Gate runs 64170 (tools), 64171 (noise:
strongest), 64172 (accuracy tools), 64181 (trace-based testing); vendor prices checked on their own pages.

**Goal (Thor):** every PR compares speed and accuracy before and after the change, fails if either got worse,
and shows a before / after / change table. Trace-driven, with the same tags as production.

## Evidence on measurement noise
- CodSpeed (vendor report, run 64171): 2.66% coefficient of variation over 100 runs on GitHub-hosted runners,
  which implies a 45% false-positive chance for a fixed 2% gate. Its lower-noise setup averaged 0.56%.
- Peass study (arXiv 2303.14256): a default two-sided t-test at 99% detected only 3.2% of introduced regressions.
- Hunter (ICPE 2023): change-point detection on cloud runs gave mixed sensitivity.
- actions/setup-java-benchmarks (GitHub): between-runner variance cannot be averaged away with more independent
  jobs; use same-runner differencing, mirrored ABBA order and an A/A noise floor; hosted-runner setup timing is
  only accurate to about ±500 ms.
- Instruction counts (Microsoft oxidizer, rustc perf suite, Rustls #1385, Valgrind docs): stable run to run, but
  blind to I/O, contention and scheduling; one 20% instruction change was 2% in wall time.
- arXiv 2411.05491: changes down to 4.41% were detectable on GitHub Actions for sequential workloads.
- No tool found compares PR traces against the base commit with statistics, so ci-kit builds it.

## Design, and where it is implemented
| Design point | ci-kit |
|---|---|
| Base and head in the same job, interleaved ABBA, in-memory OTel | `performance` step: base, head, head, base under `otel_capture` |
| Counts (DB calls, HTTP calls, rows, tokens): exact gate | `perf_compare.compare`: the head may not run an operation more often than a deterministic base |
| Wall time: medians, margin from an A/A noise floor per benchmark, never picked by hand | margin = 3 x max(A/A difference, within-run spread); gated only with at least 5 samples per run |
| Instruction counts (CodSpeed or Valgrind) | not yet: open decision (CodSpeed signup vs in-house Valgrind) |
| Accuracy attributes must be equal or better | not yet: Client A accuracy runs on the client's runner VM (client data stays in the client's tenant) |
| Before / after / change table on the run page and in the PR | `perf_compare.report` to the job summary |
| Intentional changes need a reasoned exemption, printed at the top | `perf-exemptions.toml`: reason, approver, expiry; stale or expired fails |
| After deploy, production traces confirm the shipped version is no slower | not yet |
