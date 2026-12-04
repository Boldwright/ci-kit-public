# Research Gate run 69192

**Decision it informs:** How Client A's ci-kit should prove, from telemetry captured during tests, that spans, logs and metrics carry identifiers only and never client values (the wealth wall), and how the check avoids becoming a leak itself.
**What the PR did with it:** The capture scans every value the tests emitted before it redacts anything: span names and attributes, span event attributes such as exception.message, log bodies and attributes, and metric attribute values. It looks for four things: planted fake client values (canaries), SSN and EIN shapes, email addresses, and GenAI prompt or completion content. It records only where a hit was and what kind it was, never the value, so neither the capture artifact nor the run page carries client data. Repos that run code must list at least two canaries of 8 or more characters, each used in a test file. No study measures detection rate, false positives, missed types or detector leakage for any of these methods, so the design follows Microsoft's guidance (keep personal data and sensitive content out of span attributes before export) and the run's own suggestion of planted canaries plus failing on patterns. Pattern scanning cannot recognise names, addresses or amounts in general, which is why canaries carry those types. Redaction at the collector was not chosen: Client A exports straight from code with no Collector, and redaction after the fact still means the value left the process.

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **69192**, 2026-10-30 15:26 UTC
- Verdict **APPROVED**, HIGH confidence, panel approval 75, cost $0.0398, not revised
- Engine integrity: ok; citation check aligned (26 evidence items, 12 cited, 0 out of range, no figures to check); the draft cites item 6 as a search-step note (panel flag)
- Sources: 7 from web retrieval (search snippets; 5 HIGH, 1 MEDIUM, 1 LOW; 4 of them Microsoft documentation), 19 academic (abstract level only; none read in full; several off topic)
- Evidence file: `docs/research/69192.evidence.json` (items 1 to 7 verbatim; academic items 8 to 26 as title)

## Question as asked

What does peer-reviewed and empirical research show about automatically detecting and blocking sensitive personal or financial data (names, government identification numbers such as SSNs or EINs, email addresses, account numbers, monetary amounts, free-text prompt or completion content) in application telemetry (trace and span attributes, log bodies and attributes, metric labels) at CI time, using an allowlist of permitted attribute keys, pattern-based value scanning (regular expressions, checksums), planted canary values in test data, or combinations, compared with redaction at the collector or backend? Cover detection rates, false positives, which data types pattern scanning misses, the risk of the check itself leaking the values it finds, and developer friction. Include findings that contradict common advice and say plainly where the evidence is weak, contested or absent.

Context sent: informs the design of a CI check, in a shared CI kit for a tax-preparation firm whose telemetry goes to Azure Monitor, that proves from telemetry captured during tests that spans, logs and metrics carry identifiers only, never client values.

## Question as researched (neutral and scholarly framing)

What does peer-reviewed and empirical research show about automatically detecting sensitive personal and financial data (names, government identification numbers, email addresses, account numbers, monetary amounts, free-text content) in application telemetry (trace and span attributes, log bodies and attributes, metric labels) at CI time, using allowlists of permitted attribute keys, pattern-based value scanning (regular expressions, checksums), planted canary values in test data, or combinations of these, compared with redaction at the collector or backend? What are the measured detection rates, false-positive rates, which data types pattern scanning misses, the risk of the detection mechanism itself leaking the values it finds, and developer friction effects? What findings contradict common advice, and where is the evidence weak, contested, or absent? Prioritize peer-reviewed and empirical studies naming study designs and sample sizes; then official documentation; then practitioner sources labeled as such.

## What the evidence says, for this decision

- No source reports a detection rate, false-positive rate, missed-type count, friction score or detector-leakage score for CI-time scanning of traces, logs or metrics [7].
- Microsoft recommends redacting or minimizing personal data before it enters telemetry and warns against sensitive content in span attributes [2].
- Microsoft warns that request and response bodies and raw trace text can expose personal information [1].
- Collector and backend redaction exist (span processors for query strings, data transformations before Log Analytics), with no measured comparison to CI checks [3] [4].
- The 2024 study of sensitive information in logs is a regulatory analysis and literature review, not a detector evaluation [5].

## Panel and engine flags

- [risk] FLAGGED: the "What You Can Do Now" section uses context from the question and prescribes canary values and keys not in the evidence, and the "contradicts common advice" section overstates what the sources say.
- [retrieval_notes] The draft cites item 6 as a note written by the search step, not a source.
- [table_fidelity] APPROVED (no figures). [direction_and_arithmetic] APPROVED. [usefulness] APPROVED.

## Evidence from web retrieval

| # | Source | Confidence | What it reports | Relevance |
|---|---|---|---|---|
| 1 | Microsoft: Application Insights FAQ ([link](https://docs.azure.cn/en-us/azure-monitor/app/application-insights-faq)) | HIGH | Bodies and raw trace text can expose personal information | Scan log bodies, not only attributes |
| 2 | Microsoft Learn: Monitor AI agents ([link](https://learn.microsoft.com/en-us/azure/azure-monitor/app/agents-view)) | HIGH | Redact before telemetry, no sensitive content in span attributes | The rule this check enforces |
| 3 | Microsoft: OpenTelemetry configuration ([link](https://docs.azure.cn/en-us/azure-monitor/app/opentelemetry-configuration)) | HIGH | Span-processor redaction for query strings | The collector-side alternative |
| 4 | Microsoft: Azure Monitor Logs overview ([link](https://docs.azure.cn/en-us/azure-monitor/logs/data-platform-logs)) | HIGH | Transformations can remove personal data before Log Analytics | The backend-side alternative |
| 5 | arXiv 2024: Sensitive Information in Logs ([pdf](http://arxiv.org/pdf/2409.11313.pdf)) | LOW | Regulatory analysis and review, no detector rates | No measurement |
| 6 | JSS/PMC: Log-based monitoring mapping study ([link](https://pmc.ncbi.nlm.nih.gov/articles/PMC8114802/)) | MEDIUM | Logging tooling and decisions are a challenge | Friction named, not measured |
| 7 | Search-step synthesis | HIGH | No measured figures for any detector | Absence statement, not a source |

## Academic search results (abstract level; HIGH means a named non-preprint venue, not that it was read)

8 CODASPY 2020 sharing logs with confidence · 9 to 18 data-leakage detection in Android, IoT and ML code, and one off-topic optics paper · 19 2025 SDLog deep learning for sensitive log data · 20 2025 LLM log redaction · 21 2025 LLMs for Android log privacy leakage · 22 2021 security logs for data leak detection review · 23 2025 Kubernetes PII redaction · 24 2025 Catamaran mobile logging privacy · 25 2025 LLM data exposure detection · 26 NIST IR 8505 cloud-native data protection

None of 8 to 26 measures CI-time scanning of telemetry for client data.

## Draft as the engine returned it (verbatim; [n] is evidence item n in the tables above)

# Research Brief: CI-Time Detection of Sensitive Data in Application Telemetry

## Answer

**No peer-reviewed empirical study currently reports measured detection rates, false-positive rates, missed data types, leakage risk, or developer-friction scores for CI-time sensitive-data detection in traces, logs, or metrics** [7]. The evidence instead consists of vendor guidance on redaction strategy, recent preprints on machine-learning approaches, and fragments of systematic reviews that acknowledge the problem without quantifying solutions. **The strength of evidence is low:** you have architectural recommendations from Microsoft and early-stage ML papers, but no published experiment comparing allowlists, regexes, checksums, and canaries at scale.

---

## What Peer-Reviewed and Empirical Research Shows

**Systematic mapping, not measurement.** A systematic mapping study in the *Journal of Systems and Software* (PMC) identifies logging as a developer-friction point in monitoring pipelines—tooling and logging-decision quality remain uneven—but does not quantify friction caused by privacy checks or compare detection methods [6]. A 2024 arXiv empirical study titled *An Empirical Study of Sensitive Information in Logs* conducts regulatory analysis and systematic review rather than reporting detector performance: no CI-time rates, false positives, or planted-canary experiments are disclosed [5].

**Recent preprints (2025) on ML-based approaches.** Four recent papers (venue status unlisted) propose large-language-model and deep-learning frameworks for detecting sensitive data in logs:
- *SDLog* proposes a deep-learning framework for software logs [19].
- *Detection and Redaction of Sensitive Data in Application Logs using LLMs* focuses on legal compliance but does not disclose detection accuracy, false-positive rate, or sample size [20].
- *Exploring Large Language Models' Potential for Privacy Leakage Detection in Android App Logs* tests LLMs empirically but on Android logs, not CI-time telemetry spans or metrics; venue not listed [21].
- *A Kubernetes-Based AI Framework for Scalable PII Detection and Redaction in Application Logs* addresses microservice logs but does not report precision, recall, or false-positive thresholds [23].

None of these preprints reports study design, sample size, or comparison against regex-based and allowlist baselines. None quantifies developer friction.

**Hypothesis testing and integrity frameworks exist, but not for CI detection.** *A Hypothesis Testing Approach to Sharing Logs with Confidence* (2020, Conference on Data and Application Security and Privacy) discusses principled methods for protecting logs during sharing, but the focus is post-collection integrity, not CI-time scanning [8]. *Catamaran: User Privacy Violation Detection in Mobile Logging* (2025, venue unlisted) detects privacy violations in mobile app logs but does not name CI integration, allowlist/regex comparison, or measured false-positive rate [24].

---

## What Vendor and Practitioner Sources Claim

**Microsoft's redaction-first architecture.** Official Azure Monitor documentation advises redacting or minimizing personal data *before* telemetry entry and warns against storing secrets, credentials, tokens, or sensitive content in span attributes [2]. The OpenTelemetry configuration guide explicitly supports redacting URL query strings via span processors as a defense against leaking SAS tokens and similar secrets [3]. Azure Monitor's data-transformation layer allows removal of personal data before Log Analytics routing [4]. These are **architectural recommendations from vendor documentation**, not measured performance on CI detectors.

**No head-to-head comparison in official guidance.** Microsoft's documentation does not compare allowlists, pattern scanning (regex/checksums), canary-value planting, or backend redaction. It does not report false-positive rates or developer friction for any method. **Inference:** the vendor position is to redact upstream (at instrumentation or collector) rather than to detect post-hoc at CI.

---

## Findings That Contradict Common Advice

**Common advice** (implicit in many DevOps discussions) holds that pattern scanning (regex-based PII detection) catches names, emails, account numbers, and monetary amounts reliably at parse time. **Contradiction:** The evidence does not support this. None of the retrieved sources quantify which data types regex scanning misses, nor do they report false-positive rates that would validate or refute this assumption. The absence of a study measuring regex miss-rate or false-positive frequency on real telemetry is itself a finding: practitioners may believe pattern scanning works, but empirical evidence does not exist.

**Second contradiction:** Practitioner and vendor sources (including Microsoft) emphasize *prevention* (redaction before emission) over *detection* (scanning at CI), yet the research landscape is skewed toward detection frameworks. This suggests a gap between what is published and what is operationally recommended.

---

## Where Evidence Is Weak, Contested, or Absent

1. **Detection rate and false-positive rate.** No study discloses the percentage of sensitive items caught by allowlist, regex, or canary methods, nor the false-positive rate when scanning real telemetry. Sample sizes for any CI detector study are absent.

2. **Missed data types.** Pattern scanning is often assumed to miss complex identifiers (e.g., government ID numbers by checksum, context-dependent account patterns). No empirical study proves or quantifies this gap.

3. **Leakage risk of the detector itself.** If a CI check prints a flagged value to the log, has it worsened the leak? No retrieved source measures or even names this risk for CI-time detectors.

4. **Developer friction.** How much slower is a CI pipeline with regex + allowlist scanning? How many false positives cause developer complaints or pipeline abandonment? Unmeasured.

5. **Comparative effectiveness.** Do planted canary values in test data offer higher precision than regex, or faster feedback, or lower friction? No head-to-head study exists.

6. **Scope of "telemetry."** Most retrieved sources focus on *logs*. Only [23] and [2] explicitly name metrics and span attributes. CI-time scanning of trace attributes and metric labels is under-represented in the literature.

---

## What You Can Do Now

1. **Adopt the Microsoft upstream-redaction strategy as your baseline** [2][3][4]. Configure Azure Monitor's span processor to redact known high-risk query parameters and URL fields *at instrumentation time*, not at CI. This is vendor-endorsed and moves the burden off your CI check. Document which attribute keys and patterns your instrumentation team redacts upstream.

2. **Design your CI check to prove the *absence* of client data, not to detect its presence** (aligns with your ADDITIONAL CONTEXT). Use allowlists of permitted attribute keys in test spans [test_request_id, service_name, duration_ms]; require test data to use planted canary values (fake SSN 000-00-0000, test email test@example.com) and fail if any non-canary PII patterns appear. This flips the burden from "can we catch leaks?" to "can we prove we don't leak in test?" This approach sidesteps the absence of measured false-positive rates because you are validating a negative.

3. **File or search for an empirical benchmark study.** Contact the authors of the five 2025 preprints on ML-based PII detection ([19][20][21][23][24]) and ask for CI-time sample sizes, false-positive rates, and developer-friction metrics. If none exist, consider designing a small internal pilot: run allowlist + planted-canary checks on a month of your test telemetry, measure detection accuracy and CI latency overhead, and publish the results. This would be the first quantified comparison in the literature.
