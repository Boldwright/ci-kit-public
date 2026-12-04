# Research Gate run 69693

**Decision it informs:** Which infrastructure and application metrics ci-kit-fork requires of every service and scheduled job (Client A #16), how CI proves them, and how Client A checks platform metrics such as CPU, memory and instances, including on virtual machines like the client's runner VM.
**What the PR did with it:** Every entrypoint's tests must emit, from its own code, a duration histogram with unit "s" and an outcome counter, plus connection-pool metrics when it uses a pooled database client and a queue-depth metric when it uses a message queue. Seconds follow the OpenTelemetry convention the run found; a histogram is required because percentiles cannot be computed from an average, not because a study showed histograms detect failures better, which the run found no evidence for either way. CPU, memory and instance count are platform metrics, so each service names its Azure resource and a scheduled review checks that each one actually reports them. For a virtual machine the review names Percentage CPU and Available Memory Bytes, and points at the Azure Monitor agent when memory is missing, because Microsoft's pages say guest memory counters are not in the host view. No item measures how well any metric set catches incidents compared with logs or traces, so the required set is Client A policy built from conventions.

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **69693**, 2026-10-30 19:32 UTC
- Verdict **FLAGGED**, MEDIUM confidence, panel approval 50, cost $0.0410, not revised
- Engine integrity: ok; citation check aligned (26 evidence items, 14 cited, 0 out of range, 0 of 3 figures supported: the draft's own suggestions, flagged by the panel)
- Sources: 7 from web retrieval (search snippets; 6 HIGH, 1 LOW), 19 academic (abstract level only; none read in full)
- Evidence file: `docs/research/69693.evidence.json` (items 1 to 7 verbatim; academic items 8 to 26 as title)

## Question as asked

What does peer-reviewed and empirical research and official guidance (OpenTelemetry semantic conventions, Google SRE golden signals, USE and RED methods, Azure Monitor platform metrics) show about which infrastructure and application metrics each service should emit to detect and diagnose failures: CPU, memory, instance count, startup time, request rate, latency histograms, error rate, database connection pool usage, queue depth and batch job duration; how well these signal sets catch incidents compared with logs or traces alone; whether histograms rather than averages are needed for latency; and how platform metrics for virtual machines should be collected? Include findings that contradict common advice and say plainly where the evidence is weak, contested or absent.

Context sent: informs a CI check in a shared CI kit that requires each service or scheduled job to emit duration histograms, outcome counters, and pool or queue metrics where it uses them, proven from test telemetry, plus a scheduled review that Azure platform metrics (CPU, memory, instances) exist for every declared resource including virtual machines.

## Question as researched (neutral and scholarly framing)

What do peer-reviewed and empirical research, OpenTelemetry semantic conventions, Google SRE golden signals, USE and RED methods, and Azure Monitor platform metrics guidance show about which infrastructure and application metrics each service should emit to detect and diagnose failures across CPU, memory, instance count, startup time, request rate, latency histograms, error rate, database connection pool usage, queue depth, and batch job duration; how well these metric signal sets detect and diagnose incidents compared with logs or traces alone; whether latency histograms are more effective than averages for failure detection; and how platform metrics for virtual machines should be collected? Include findings that contradict common advice and state plainly where evidence is weak, contested, or absent.

## What the evidence says, for this decision

- OpenTelemetry requires durations in seconds, with the unit in metadata rather than the metric name [1].
- Azure's VM reference lists Percentage CPU and Available Memory Bytes as platform metrics at one-minute availability [2].
- Guest CPU and memory need an agent such as the Azure Monitor agent [3], and guest memory counters are not in the host view [5], which contradicts assuming platform metrics cover memory.
- No item compares histograms with averages, or any metric set with logs or traces, for catching or diagnosing incidents. The run says so plainly.

## Panel and engine flags

- [figure_check] 3 figures in the engine draft are its own suggestions (a 10 to 20 incident audit, 10-second granularity), not in any item.
- [table_fidelity] FLAGGED for the same figures. [risk] FLAGGED: label those suggestions as such.
- [retrieval_notes] items 6 and 7 are the search step's notes, not sources.
- [direction_and_arithmetic] APPROVED. [usefulness] APPROVED.

## Evidence from web retrieval

| # | Source | Confidence | What it reports |
|---|---|---|---|
| 1 | OpenTelemetry Metrics Semantic Conventions ([link](https://opentelemetry.opendocs.io/docs/specs/semconv/general/metrics/)) | HIGH | Metric families; durations in seconds |
| 2 | Microsoft Learn: Monitoring data reference for Azure VMs ([link](https://learn.microsoft.com/en-us/Azure/virtual-machines/monitor-vm-reference)) | HIGH | VM platform metrics and their availability |
| 3 | Microsoft Learn: Monitor VMs, collect data ([link](https://docs.azure.cn/en-us/azure-monitor/vm/monitor-virtual-machine-data-collection)) | HIGH | Host metrics automatic, guest metrics need an agent |
| 4 | Microsoft Learn: Autoscale common metrics ([link](https://docs.azure.cn/en-us/azure-monitor/autoscale/autoscale-common-metrics)) | HIGH | Diagnostics add guest counters |
| 5 | Microsoft Learn: Analyze VMs ([link](https://docs.azure.cn/en-us/azure-monitor/vm/monitor-virtual-machine-analyze)) | HIGH | Guest memory not in the host view |
| 6 | OpenTelemetry-related studies (search note) | LOW | No comparative detection result |
| 7 | Source set (search note) | HIGH | No figures for the asked metrics |

## Academic search results (abstract level; HIGH means a named non-preprint venue, not that it was read)

8 predictive failure detection (2024) · 9 enhancing SRE observability (2025) · 10 IoT telemetry reliability (2024) · 11 temporal alignment of observability signals (2026) · 12 self-healing data pipelines (2024) · 13 AI-augmented observability pipelines (2025) · 14 observability-driven DevOps (2026) · 15 LLM incident triage over logs, metrics and traces (2023) · 16 SRE playbook (2023) · 17 future of SRE and observability (2023) · 18 database reliability via observability (2019) · 19 legacy-to-cloud observability (2025) · 20 metrics that matter (2022) · 21 anomaly detection with Prometheus (2025) · 22 unified metrics, logs and traces (2022) · 23 observability design decisions (2024) · 24 deployment and exception tracking patterns · 25 multi-source data for failure diagnosis (2025) · 26 data fusion of observability signals (2025)

None of 8 to 26 reports a measured comparison of signal sets.
