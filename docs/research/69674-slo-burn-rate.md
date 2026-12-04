# Research Gate run 69674

**Decision it informs:** How ci-kit-fork requires service level objectives (Client A #15): what an SLO declaration must hold, which multi-window burn-rate alerts are required as code in Azure Monitor, and whether CI should prove the SLI metric those alerts read is actually emitted.
**What the PR did with it:** Every entrypoint that runs on its own declares an SLO in otel-contract.toml: the SLI counter and its good filter, an objective above 0 and below 100 percent, a window of 1 to 90 days, at least two multi-window burn-rate alerts, and the file of Azure Monitor alert rules that implements them. Each burn alert's short window must be about a twelfth of its long one, as the SRE Workbook suggests, and its rate must exceed 1. The check proves from the tests' capture that the service's own code emitted the SLI metric with the good filter's attribute key, because an alert on a metric nobody emits never fires. The run found no empirical comparison of burn-rate alerts with raw thresholds and no validation of the Workbook's window and rate combinations, so the alert shapes follow Google's guidance and Client A should measure its own precision and recall against its incidents.

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **69674**, 2026-10-30 19:29 UTC
- Verdict **APPROVED**, HIGH confidence, panel approval 75, cost $0.0394, not revised
- Engine integrity: ok; citation check aligned (21 evidence items, 14 cited, 0 out of range, 15 of 15 figures supported)
- Sources: 8 from web retrieval (search snippets; 5 HIGH, 1 MEDIUM, 2 LOW), 13 academic (abstract level only; none read in full)
- Evidence file: `docs/research/69674.evidence.json` (items 1 to 8 verbatim; academic items 9 to 21 as title)

## Question as asked

What does peer-reviewed and empirical research, and official guidance (Google SRE workbook, Azure Monitor documentation), show about service level objectives and multi-window multi-burn-rate alerting: how well burn-rate alerts on SLOs detect real incidents compared with threshold alerts on raw metrics, which window and burn-rate combinations balance detection time, precision and recall, how SLOs and alert rules should be defined as code and tested, and whether requiring the SLI metric to be proven emitted in CI prevents broken alerts? Include findings that contradict common advice and say plainly where the evidence is weak, contested or absent.

Context sent: informs a CI check in a shared CI kit that requires each service that runs on its own to declare SLOs with multi-window burn-rate alerts as code (Azure Monitor), and proves from test telemetry that the SLI metric the alert reads is actually emitted.

## Question as researched (neutral and scholarly framing)

What does peer-reviewed and empirical research show, across study designs and sample sizes where reported, about service level objectives and multi-window multi-burn-rate alerting: how burn-rate alerts on SLOs compare with threshold alerts on raw metrics for incident detection (sensitivity, specificity, time-to-detect); which window lengths and burn-rate multiplier combinations have been empirically evaluated for detection latency, precision and recall; how SLOs and alert rules defined as code are validated and tested; and whether CI-enforced proof of SLI metric emission reduces broken-alert rates? Include findings that contradict common advice, and state plainly where evidence is weak, contested or absent. Consult peer-reviewed and empirical literature first (naming study designs and sample sizes), then official documentation (Google SRE Workbook, Azure Monitor), with practitioner sources last and labeled as such.

## What the evidence says, for this decision

- The Workbook's illustrative configuration pages at 14.4x over 1 hour plus 5 minutes and at 6x over 6 hours plus 30 minutes, and tickets at 1x over 3 days plus 6 hours [2].
- The short window should be approximately one-twelfth the long window, so it confirms the burn is still ongoing [3].
- A 35x strategy can have good precision and fast detection but low recall [4]: higher rates are not uniformly better.
- No item compares burn-rate alerts with raw-metric thresholds, validates the Workbook's combinations, or measures whether proving SLI emission in CI reduces broken alerts. The run says so plainly.

## Panel and engine flags

- [risk] FLAGGED: the advice to prove SLI emission is practitioner judgment, presented as necessary without evidence; the run says no study measures it.
- [retrieval_notes] items 5, 6 and 8 are the search step's absence notes, not sources.
- [table_fidelity] APPROVED. [direction_and_arithmetic] APPROVED. [usefulness] APPROVED.

## Evidence from web retrieval

| # | Source | Confidence | What it reports |
|---|---|---|---|
| 1 | Google SRE Workbook: Alerting on SLOs ([link](https://sre.google/workbook/alerting-on-slos/)) | HIGH | Precision, recall, detection and reset time defined |
| 2 | Same | HIGH | The three-tier multi-window configuration |
| 3 | Same | HIGH | Long window for budget spent, short window for burn ongoing |
| 4 | Same | HIGH | A very high rate trades recall for precision |
| 5 | Search absence note | LOW | No head-to-head study found |
| 6 | Google SRE Workbook | HIGH | The combinations are not empirically evaluated |
| 7 | Azure Monitor Alerts ([link](https://sre.azure.com/docs/capabilities/azure-monitor-alerts)) | MEDIUM | Scheduled-query alerting, no performance study |
| 8 | Search absence note | LOW | No study of CI-proven SLI emission |

## Academic search results (abstract level; HIGH means a named non-preprint venue, not that it was read)

9 error budgets in financial SRE (2026) · 10 SRE-Llama (2025) · 11 predictive incident management (2025) · 12 error budget management at scale (2025) · 13 automated incident management survey (2025) · 14 reducing alert fatigue (2026 preprint) · 15 SRE for enterprise data platforms (2026) · 16 SRE in legacy retail (2025) · 17 SRE bridging dev and ops (2025) · 18 effective alerts for distributed systems (2025) · 19 SRE for large-scale cloud services (2026) · 20 ML-optimized SLO enforcement (2024) · 21 ML for real-time SLO alerting, a review (2025)

None of 9 to 21 reports a measured comparison of alerting strategies.

## Draft as the engine returned it (verbatim; [n] is evidence item n above)

# Research Brief: SLO Burn-Rate Alerting—Evidence, Gaps, and Contradictions

## Summary

**No peer-reviewed or empirical controlled studies directly compare burn-rate alerts on SLOs with threshold alerts on raw metrics, nor do any report sensitivity, specificity, precision, recall, or time-to-detect measurements for this comparison.** [5] The Google SRE Workbook provides design rationale and illustrative configurations but does not report measurements from controlled studies. Evidence on specific parameter combinations, CI-enforced metric validation, and broken-alert reduction is similarly absent or preprint-only. The briefest reliable guidance comes from official documentation; peer-reviewed evidence on SLO alerting is minimal.

---

## What Peer-Reviewed and Empirical Research Shows

**Search across peer-reviewed venues yields no controlled studies on burn-rate versus threshold alerting.** [5] The retrieved peer-reviewed and preprint literature addresses SRE maturity, error-budget philosophy, and reliability frameworks (sources [9], [12], [13], [19]) but does not provide comparative incident-detection measurements, study designs, or sample sizes for the alerting mechanisms your question asks about.

One preprint addresses "Machine Learning Approaches for Real-Time Alerting in Service Level Objective Monitoring" [21], framed as a review of ML approaches for SLO alerting in systems "increasingly under formal service level agreements," but does not publish sensitivity, specificity, false-positive rate, false-negative rate, or time-to-detect figures. Another preprint, "Autonomous Observability: ML-Optimized SLO/SLA Enforcement" [20], identifies observability operability at scale as a problem but does not present empirical measurements of alert performance.

**Across all retrieved sources, no study reports sample size, window length, burn-rate multiplier, detection latency, precision, recall, or broken-alert percentage for any SLO configuration tested.**

---

## What Vendor and Official Documentation Claims

**The Google SRE Workbook defines precision and recall [1] but does not measure them empirically.** It states that precision is "the proportion of detected events that are significant" and recall is "the proportion of significant events detected," and it adds detection time and reset time as evaluation dimensions—but provides no measurements from a controlled experiment. [1]

**The Workbook prescribes a multi-window, multi-burn-rate strategy** using three tiers: page alerts at 14.4× over 1 hour plus 5 minutes, page alerts at 6× over 6 hours plus 30 minutes, and ticket alerts at 1× over 3 days plus 6 hours, with budget-consumption thresholds of 2%, 5%, and 10%, respectively. [2] The design rationale is that "the long window establishes that enough error budget has been consumed to matter, while the short window confirms that the burn is ongoing," and the Workbook suggests "a short window approximately one-twelfth the long window." [3]

**However, the Workbook itself documents a critical trade-off that contradicts advice to simply raise burn-rate multipliers.** It notes that "a 35× burn-rate strategy can have good precision and fast detection characteristics but low recall because some significant events may not persist in the required pattern." [4] This shows that higher burn-rate thresholds do not uniformly improve alert quality; they can sacrifice detection of real incidents.

**No empirical evaluation of the recommended combinations exists.** The Workbook does not report whether the 14.4×/1-hour/5-minute, 6×/6-hour/30-minute, or 1×/3-day/6-hour configurations achieve any stated precision, recall, or detection-time target. [6]

**Azure Monitor supports scheduled-query and telemetry-based alerting** [7] but published documentation does not report sensitivity, specificity, false-positive rate, false-negative rate, or broken-alert measurements for SLO burn-rate rules.

---

## What You Cannot Yet Know from This Evidence

- **Sensitivity and specificity of burn-rate alerts versus raw-metric alerts.** No head-to-head controlled trial with a defined set of significant incidents exists. [5]

- **Which window and burn-rate combinations minimize detection latency and false-positive rate simultaneously.** The Google Workbook examples are illustrative, not empirically validated. [6]

- **Whether CI-enforced proof that an SLI metric is emitted reduces broken-alert rates.** No study reports a baseline broken-alert percentage, a before-and-after comparison, a study design, or a sample size. [8]

- **How to validate SLO and alert rules defined as code during CI.** The topic is not addressed in the retrieved peer-reviewed, preprint, or official sources. Best practice may exist in practitioner blogs or vendor tool documentation, but it is not in this set.

- **Whether the Google design principles transfer to systems outside Google's scale or workload.** The Workbook is prescriptive but based on Google's context; no independent replication study exists.

---

## Findings That Contradict Common Advice

The single most important finding is **an explicit contradiction within the Google Workbook itself:** [4] many operators assume that raising the burn-rate multiplier improves alert quality, but the Workbook warns that a 35× strategy "can have good precision and fast detection characteristics but low recall because some significant events may not persist in the required pattern." [4] In other words, chasing speed and precision by raising the burn-rate threshold causes you to miss real incidents—a direct trade-off that common practice often ignores.

---

## What You Can Do Now

1. **Adopt the Google SRE Workbook's three-tier multi-window structure [2][3] as a starting point for your CI-enforced alert rules,** but record your own organization's false-positive and false-negative rates over time. The Workbook provides no baseline; you must measure against your own incidents to know whether the 14.4× and 6× multipliers suit your workload.

2. **Implement the CI check that proves your SLI metric is emitted [8],** because even though no study measures the broken-alert reduction, a metric that is never sent cannot trigger an alert. This is a necessary but not sufficient condition. Document how many alerts fail to fire (if any) before and after the check is live.

3. **Test the burn-rate alert strategy against at least one documented incident from your own systems.** Did it page the on-call in time? Did it page too many times? Record precision and recall informally; no peer-reviewed method exists, so your own incident log is the only benchmark. This will reveal whether the 35× precision-recall trade-off mentioned in the Workbook [4] affects your system.
