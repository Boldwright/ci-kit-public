# Research Gate 230344: slow or stalling Lighthouse CLI runs in CI

**Decision it informs:** how `site_gate.py lighthouse` times, bounds and isolates each run (consumer-repo #98: the site-gate step sat silent for 18.5 minutes).
**Run:** n8n execution 230344, 2026-11-24 02:30Z, verdict APPROVED, confidence HIGH, panel 75%, revised once, USD 0.05.

## Question as researched
What does peer-reviewed and empirical research, official documentation, and labeled practitioner sources show about the causes of slow or silently stalling Lighthouse CLI runs in GitHub Actions CI environments, specifically when dozens of serial runs each launch their own headless Chrome process, including whether OpenTelemetry exporters or other telemetry layers in Node.js or Chrome tooling introduce per-run delay or hangs when no collector endpoint is reachable? What fixes and CI-level checks are documented for detecting, attributing, and bounding such delays, including per-run timeouts, Chrome instance reuse, Lighthouse CI configuration, and explicit telemetry disabling? What findings contradict common advice? Where is the evidence weak, contested, or absent?

## Evidence (the run's items, numbered as in the run)
| [n] | Confidence | Source | Claim | URL |
|---|---|---|---|---|
| [1] | HIGH | OpenTelemetry Protocol Exporter specification | An OTLP batch export may take up to 10 s, request attempts and retry waits included; transient failures back off with jitter and stop when that time is used. | https://opentelemetry.io/docs/specs/otel/protocol/exporter/ |
| [3] | MEDIUM | opentelemetry-js issue #6220 | Node OTLP exporters retry up to 5 times, 1 s initial and 5 s maximum backoff, then drop the batch. An issue report, not normative documentation. | https://github.com/open-telemetry/opentelemetry-js/issues/6220 |
| [5] | MEDIUM | Unlighthouse guides (practitioner) | Do not run concurrent Lighthouse audits on one machine: resource contention skews results. | https://unlighthouse.dev/learn-lighthouse/lighthouse-ci/configuration |
| [6] | LOW | Unlighthouse troubleshooting (practitioner) | Chrome hangs in GitHub Actions show as PROTOCOL_TIMEOUT; set an explicit job timeout. | https://unlighthouse.dev/learn-lighthouse/lighthouse-ci/troubleshooting |
| [7] | MEDIUM | arXiv 2411.05491 | GitHub Actions timing is noisy: it detects performance changes down to 4.41% for sequential workloads, with more variance than bare metal. | http://arxiv.org/pdf/2411.05491.pdf |

## What the sources support
- A telemetry exporter with no collector can block up to 10 s per export [1], [3]. No source measures this inside Lighthouse, so it is a hypothesis to rule out, not a finding.
- Serial runs are the accepted practice [5]; a stall needs its own bound, since a job timeout alone hides which run stalled [6].
- No source measures per-run Chrome start cost in GitHub Actions; ours is measured instead (each run is now timed).
- Runner timing is noisy [7]: a cached baseline from another runner adds variance a same-job base measurement avoids.

## What we built from it
- Every run is timed (stderr per run; total and slowest in the summary; per-run seconds in the output JSON).
- Every run gets `OTEL_SDK_DISABLED=true` and no other `OTEL_*` variable, which removes the exporter hypothesis by construction.
- A run over `--run-timeout` (60 s) is killed with its process group, named, and fails the command.
- What the 18.5 minutes was: 96 serial runs (8 pages, 3 runs, mobile and desktop, base and head builds), about 11.6 s each. Measured per run from now on.
