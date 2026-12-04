# Research Gate run 67929

**Decision it informs:** Where tenant and trace identifiers may go (spans, logs, metrics) at about 1,000 tenants, and how a CI check can test telemetry (requirement D7 and the proof method).
**What the PR did with it:** D7 refuses bw.tenant.id, bw.client and trace or span ids as metric attributes, and the tag standard moves bw.client off metrics. The test method is the existing ci-kit one: a named test that must pass and fail under a break.

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **67929**, 2026-10-30 02:27 UTC, engine 28f2fa09 (first run on this engine version, its smoke test)
- Verdict **FLAGGED**, confidence MEDIUM, panel approval 50, cost $0.04403, not revised
- Engine integrity: ok, parse_error false
- Evidence: 27 items, 18 HIGH (5 web retrieval, 22 academic, abstract level). Full items in `67929.evidence.json`.

## Question as asked

What do peer-reviewed studies, then official OpenTelemetry specification and Google Cloud documentation (Cloud Logging structured logs, Cloud Trace, Error Reporting), then practitioner sources (labelled), show about automatically testing that a service's telemetry is complete and correct? Cover: (1) trace-based or observability testing in CI, where a test triggers a fault and asserts on the exported spans, logs and attributes, and published evaluations of such tests and their failure modes; (2) the fields Google Cloud uses to join a log entry to a trace and to source code (trace, spanId, sourceLocation, stack traces needed by Error Reporting) and how OpenTelemetry exporters populate them; (3) the OpenTelemetry metrics SDK cardinality limit and overflow behaviour, and guidance on where request-scoped or tenant-scoped identifiers belong (span and log attributes versus metric attributes, baggage); (4) the runtime cost of capturing code location and stack traces. Include findings that contradict common advice. Say plainly where evidence is weak, contested, or absent.

## Question as researched (neutral and scholarly framing)

What do peer-reviewed studies, then the official OpenTelemetry specification and Google Cloud documentation (Cloud Logging structured logs, Cloud Trace, Error Reporting), then practitioner sources (labelled as such), show about automatically testing that a service's telemetry is complete and correct? Cover: (1) what study designs and sample sizes exist for trace-based or observability testing in CI—where a test triggers a fault and asserts on exported spans, logs and attributes—and what published evaluations reveal about such tests and their failure modes, including findings that contradict common advice; (2) what fields Google Cloud uses to join a log entry to a trace and to source code (trace, spanId, sourceLocation, stack traces required by Error Reporting), how OpenTelemetry exporters populate those fields, and where evidence is weak or absent; (3) what the OpenTelemetry metrics SDK cardinality limit and overflow behaviour are per specification, and what empirical or official guidance exists on where request-scoped or tenant-scoped identifiers belong (span attributes, log attributes, metric attributes, baggage)—including contested positions; (4) what empirical measurements exist for the runtime cost of capturing code location and stack traces, across languages and runtimes, and where evidence is weak. Ask for findings that contradict common advice and say plainly where evidence is weak, contested, or absent.

## What the evidence says (paraphrased, item numbers are evidence positions)

- [1] The OpenTelemetry Metrics SDK recommends a default limit of 2000 per metric stream when no view or reader limit is configured.
- [2] Past the limit, measurements go to an overflow point marked otel.metric.overflow=true, and the attributes of the overflowed combinations are lost.
- [3] OpenTelemetry guidance warns against TraceId or SpanId as metric attributes and recommends exemplars for metric-to-trace correlation.

## Where the evidence is weak or absent

- [4] No published, evaluated method exists for CI tests that inject a fault and assert on exported telemetry. Item 4 is a search-step note, not a source.
- [5] No figure exists for the runtime cost of capturing stack traces or code location. Item 5 is a search-step note.
- Google Cloud's log-to-trace fields came from the Google pages read directly (cited in the design doc), not from this run.

## Panel and engine flags

- [usefulness] Opening gives a clear best-supported answer and names what is absent, and evidence strength is labelled (peer-reviewed vs practitioner). However, it over-relies on quoting the search-step notes [4]/[5] instead of synthesizing, and the request/tenant identifier placement question (part 3) is under-answered relative to how central it was to the ask.
- [risk] Actionable advice (measure overhead yourself, avoid trace/span ID as metric attributes, retrieve Google Cloud docs directly) is sound and low-risk. Minor risk: presenting search-step absence notes as literature findings could lead the executive to believe a literature review was done when the search simply did not surface sources; wording should be softened to 'not found in this search.'
- [retrieval_notes] The draft cites [4], [5], notes written by the search step (absence or summary statements), not sources.
