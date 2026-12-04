# Research Gate run 67924

**Decision it informs:** Which telemetry fields a blocking ci-kit check requires so a failure can be traced from telemetry alone to its host, tenant and source line (requirements D1 to D6).
**What the PR did with it:** D1 to D4 follow the OpenTelemetry pages this run retrieved: an exception event on an ERROR span, code attributes, and exception logs tied to the span context. The check proves each with a named, break-proven test instead of trusting the repo.

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **67924**, 2026-10-30 02:25 UTC, engine 50886a9c
- Verdict **FLAGGED**, confidence MEDIUM, panel approval 25, cost $0.044, not revised
- Engine integrity: ok, parse_error false
- Evidence: 18 items, 12 HIGH (8 web retrieval, 10 academic, abstract level). Full items in `67924.evidence.json`.

## Question as asked

What do peer-reviewed empirical studies (report design and sample size), then official OpenTelemetry semantic conventions and Google Cloud documentation, then practitioner sources (labelled), show about making production failures diagnosable from telemetry alone, for a platform of many services serving about 1,000 customer organisations? Cover: (1) which attributes let an engineer go from an alert to the failing host and source line: OpenTelemetry code.* attributes (file path, line number, function), host.*, cloud.* and container resource attributes, exception events with stack traces, and log records carrying trace and span ids, including their stability status and runtime cost; (2) evidence on whether this context measurably shortens diagnosis or improves automated root cause analysis; (3) how to verify it automatically in CI, for example fault-injection or chaos tests that assert the emitted telemetry identifies the injected fault's location, and the known limits of such tests; (4) carrying a tenant identifier on traces and logs versus metrics at 1,000 tenants, including SDK cardinality limits and cost. Include findings that contradict common advice. Say plainly where the evidence is weak, contested, or absent.

## Question as researched (neutral and scholarly framing)

What do peer-reviewed empirical studies (reporting design and sample size), then official OpenTelemetry semantic conventions and Google Cloud documentation, then practitioner sources (labelled) show about making production failures diagnosable from telemetry alone in a multi-service platform serving approximately 1,000 customer organisations? Specifically: (1) which attributes enable navigation from an alert to a failing host and source line — covering OpenTelemetry code.* attributes (file path, line number, function), host.*, cloud.*, and container resource attributes, exception events with stack traces, and log records carrying trace and span IDs, including their stability status and runtime instrumentation cost; (2) whether carrying this context measurably shortens time-to-diagnosis or improves automated root-cause analysis, and what findings contradict the common advice to instrument everything; (3) how to verify telemetry completeness automatically in CI, including fault-injection and chaos-based approaches that assert emitted telemetry identifies the injected fault's location, and the known limits of such tests; (4) how to carry a tenant identifier on traces and logs versus metrics at 1,000 tenants, including SDK cardinality limits and cost implications. Report findings that contradict common advice. State plainly where evidence is weak, contested, or absent.

## What the evidence says (paraphrased, item numbers are evidence positions)

- [3] An exception event is named `exception` and carries exception.type, exception.message and exception.stacktrace, recorded when an unhandled exception ends a span with ERROR status (OpenTelemetry spec).
- [4] On exception log records, exception.message and exception.type are conditionally required and exception.stacktrace recommended, and the record should carry the span context.
- [2] code.function.name, code.line.number, code.file.path and code.stacktrace are defined attributes; the excerpt did not give a stability level.
- [5] Trace semantic conventions overall are marked Mixed, so the check names the attributes it requires instead of assuming every convention is stable.

## Where the evidence is weak or absent

- [6], [7] No study or spec page measures time to diagnosis, root-cause accuracy or the runtime cost of these fields. The check rests on the specification, not on a measured benefit.
- [8] This run found no Google Cloud figure for tenant id cardinality or SDK limits. The next run (named in the PR) supplies the SDK limit.
- The draft's operational thresholds and its advice to add tenant ids only if diagnosis does not improve are not in any item and are not used.

## Panel and engine flags

- [table_fidelity] All [n] attributions match the evidence items and no figure is misattributed to the wrong source. However, the draft introduces unsourced numbers in its recommendations (5% CPU, 10 ms p99, 3–5 services, 5–10% canary) that appear in no evidence item, and [11] is not labelled as practitioner/vendor as the task requires.
- [direction_and_arithmetic] No reversed comparisons; the draft correctly reports absences rather than asserting trends. But the recommendation 'Only add tenant IDs if diagnosis time does not improve' states a conditional direction that is logically inverted and unsupported by any evidence item.
- [risk] No catastrophic risk. The invented 5%/10 ms thresholds could be mistaken for evidence-based budgets, and the inverted tenant-ID condition could lead to skipping tenant tagging that is actually needed for multi-tenant navigation; both warrant a note before delivery.
