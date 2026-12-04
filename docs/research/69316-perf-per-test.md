# Research Gate run 69316

**Copied** from client-a/ci-kit-fork 5864225 for Boldwright/ci-kit #10 (which ports Client A's performance check), otherwise unchanged; the decision and PR lines below describe Client A's change, and what Boldwright took from it is in `docs/research/README.md`.

**Decision it informs:** How Client A's performance check should stop failing pull requests that only add tests. It counted every span across the whole test session, so a new test that calls existing code read as the code doing "more work" (seen on tax-workflow #7: source.check 23 to 30 runs, every median flat or faster).
**What the PR did with it:** The capture now tags each span with the pytest id of the test running when it ended (test ids only, never values). The performance check compares counts and medians only on tests present in every base and head capture, and lists tests new in the PR under the table instead of counting them. Three things keep real regressions visible. A test both sides ran that makes more calls or gets slower still fails. Spans emitted outside any test always count. Captures without test ids (an older plugin) fall back to the whole session. No study validates comparing only tests both sides ran, and the run says so plainly. The closest evidence is that a large share of non-flaky CI failures came from the tests themselves rather than the system under test, so suite-level signals mix in changes to the tests. The run's suggestion to calibrate a noise floor from repeated unchanged runs is what the check's A/A margin already does.

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **69316**, 2026-10-30 16:30 UTC
- Verdict **FLAGGED**, MEDIUM confidence, panel approval 50, cost $0.0482; self-check rewrote three mis-attributed citations before release
- Engine integrity: ok; citation check aligned (26 evidence items, 15 cited, 0 out of range, 12 of 12 figures supported)
- Sources: 7 from web retrieval (search snippets; 2 HIGH, 3 MEDIUM, 2 LOW), 19 academic (abstract level only; none read in full)
- Evidence file: `docs/research/69316.evidence.json` (items 1 to 7 verbatim; academic items 8 to 26 as title)

## Question as asked

What does peer-reviewed and empirical research show about detecting performance regressions in continuous integration by comparing operation counts and durations from tests, specifically how adding or removing tests confounds suite-level comparisons, and whether attributing measurements to individual tests and comparing only tests present in both the baseline and the change reduces false positives without hiding real regressions? Include findings that contradict common advice and say plainly where the evidence is weak, contested or absent.

Context sent: informs a fix to a CI performance check in a shared CI kit that compares span counts and medians across a whole test session (base versus head, ABBA order on one runner) and wrongly flags pull requests that only add tests as doing more work.

## Question as researched (neutral and scholarly framing)

What does peer-reviewed and empirical research show about detecting performance regressions in continuous integration by comparing operation counts and durations from tests, specifically how adding or removing tests confounds suite-level comparisons, and whether attributing measurements to individual tests and comparing only tests present in both the baseline and the change reduces false positives without hiding real regressions? Include study designs, sample sizes, and findings that contradict common advice, and state plainly where evidence is weak, contested, or absent.

## What the evidence says, for this decision

- In 61 Travis CI projects, 26% of non-flaky failures were attributable to the test suite itself [2].
- The same study found 13% of failed suite executions were flaky [1].
- A Firefox case study found regression signals detectable but probabilistic, with ROC-AUC up to 0.694 for commit-risk prediction [6].
- No study evaluates per-test attribution with comparison restricted to tests both sides ran; the run names this as the core gap.

## Panel and engine flags

- [usefulness] FLAGGED: the opening gives the best-supported answer and names the gaps, but the venue strength of some ML citations is described inaccurately.
- [risk] FLAGGED: recommendation 2 presents a LOW-confidence practitioner calibration as a concrete step without saying it is unvalidated.
- [table_fidelity] APPROVED: every figure traces to its item. [direction_and_arithmetic] APPROVED.

## Evidence from web retrieval

| # | Source | Confidence | What it reports | Relevance |
|---|---|---|---|---|
| 1 | FSE 2017: Measuring the Cost of Regression Testing in Practice ([pdf](https://www.cs.ubc.ca/~rtholmes/papers/fse_2017_labuschange.pdf)) | HIGH | Failure causes across many Travis CI projects | Suite signals include test-suite noise |
| 2 | Same paper | HIGH | Share of non-flaky failures from the test suite | Tests themselves confound suite comparisons |
| 3 | dotnet-artisan CI benchmarking reference (practitioner) | LOW | Calibrate thresholds from repeated unchanged runs | What the A/A margin already does |
| 4 | Chalmers: Supporting CI by Code-Churn ([pdf](https://www.cse.chalmers.se/~miroslaw/papers/2015_continous_test_selection_cr.pdf)) | MEDIUM | Test selection evaluated by precision and recall | Test-level attribution, not performance |
| 5 | Same paper | MEDIUM | Definition of false positives for test selection | Framework only |
| 6 | arXiv 2026: Risk-Aware Batch Testing for Performance Regression Detection ([link](https://arxiv.org/abs/2604.00222)) | MEDIUM | Firefox, human-confirmed performance regressions | Signals are probabilistic |
| 7 | ACM 2026: Multi-Tiered Microbenchmark Regression Detection (CockroachDB) ([link](https://dl.acm.org/doi/10.1145/3810991.3811636)) | LOW | Per-PR A/B microbenchmarks with false-positive reporting | Closest production analogue; numbers not exposed |

## Academic search results (abstract level; HIGH means a named non-preprint venue, not that it was read)

8 to 15 test case prioritization and regression testing in CI (IJSEKE 2025, SQJ 2022, JIWE 2026, ICSME 2016, IJCNN 2025, IJIRMPS 2024, AITest 2026, QRS 2015) · 16 ICPE 2020 change point detection for performance regressions in CI · 17 JIER 2025 continuous performance engineering · 18 ICSE 2020 performance regression detection in DevOps · 19 SPE 2018 CI learning algorithm · 20 arXiv 2023 Hunter change point detection · 21 2022 Git project regression-introducing changes · 22 performance risk analysis · 23 2018 Facebook efficiency regressions · 24 2021 Peass · 25 2025 resource usage reduction · 26 change point detection in performance testing

None of 8 to 26 evaluates comparing only tests both sides ran.

## Draft as the engine returned it (verbatim; [n] is evidence item n in the tables above)

# Research Brief: Performance Regression Detection in CI—Test Suite Composition Confounding and Per-Test Attribution

## Summary

The evidence does not directly address whether per-test attribution and common-subset comparison reduces false positives while preserving sensitivity to real regressions. Peer-reviewed research on continuous integration performance detection exists but focuses on change-point methods, risk-aware prioritization, and noise modeling rather than the suite-level confounding problem stated in your question. A single high-confidence empirical study confirms that test-suite instrumentation and composition are sources of noise in CI (26% of non-flaky failures stem from the test suite itself, not the system under test [2]), but no published work isolates or validates your proposed mitigation—per-test attribution with baseline-and-change set intersection.

---

## What Peer-Reviewed and Empirical Studies Show

**Test-suite noise and false signals:**
A 2017 study of 61 Travis CI projects found that 13% of failed test-suite executions were flaky, and among non-flaky failures, 26% were caused by "defective or obsolete tests" rather than the system under test [1]. Only 0.38% of individual test-case executions failed in failed builds [1]. This confirms that test-suite-level signals are contaminated by test authorship defects, not just environmental noise—a direct parallel to your concern that *adding or removing tests confounds suite-level comparisons*. However, this study did not evaluate whether per-test attribution and intersection filtering would have prevented these false positives.

**Change-point detection for performance regression:**
Recent work emphasizes automated detection of performance changes amid noise using statistical methods (change-point detection [16], [20], [26]). A 2026 Firefox case study [6] (preprint, human-confirmed regressions aligned with commit history) reports that risk-aware batching reduced feedback time by 3.8% and achieved ROC-AUC up to 0.694 for commit-risk prediction—indicating that regression signals are detectable but probabilistic, even with careful control. The implication is that noise is non-trivial and thresholds matter, but this study did not isolate the effect of test-suite composition changes.

**Practitioner noise floor:**
A low-confidence practitioner benchmarking guide [3] recommends calibrating CI thresholds by running an unchanged benchmark suite 5–10 times and setting thresholds above the observed noise floor, noting 5–10% variance for both self-hosted and noisy-neighbor shared runners [3]. This aligns with the need to account for environmental variance, but does not address test-set composition as a confounder.

---

## What Contradicts Common Advice

No peer-reviewed evidence directly contradicts the common practice of comparing suite-level metrics (operation counts, durations) across baseline and head. However, the finding that 26% of non-flaky failures are test-suite defects [1] implies that suite-level aggregates inherently carry false-signal risk—suggesting that comparing whole-suite totals *without* filtering for added/removed tests may inflate false positives. This is an inference from the data, not a direct finding.

---

## Where Evidence Is Weak, Contested, or Absent

1. **No direct validation of per-test attribution + intersection filtering:**
   No peer-reviewed study evaluates whether restricting comparisons to tests present in both baseline and head, with per-test span/duration attribution, actually reduces false positives while preserving sensitivity. This is the core of your question and remains unanswered in the literature.

2. **No quantification of confounding from test additions/removals:**
   While [1] shows test-suite defects cause false signals, no study measures how much of suite-level variance is explained by changes in test composition (new tests, deletions, refactoring) versus actual performance regressions in unchanged code.

3. **Sparse measurement guidance for span counts and medians:**
   The evidence includes general change-point and statistical-threshold work ([3], [6], [16], [20]) but no guidance specific to comparing operation *counts* (not just durations) or median choice (versus mean) for span metrics.

4. **False-positive/false-negative trade-off not explored for this design:**
   Test case prioritization studies ([4], [5], [9]) use precision and recall to evaluate test selection, but do not evaluate a per-test attribution strategy aimed at reducing suite-level false positives in performance regression detection.

5. **Contested ground: whether machine learning improves regression detection:**
   Recent 2025–2026 papers ([8], [9], [10], [12], [14]) claim machine learning and prioritization can improve regression testing efficiency, but these are from non-peer-reviewed preprints or workshop venues and do not isolate the test-composition confounding problem.

---

## What You Can Do Now

1. **Implement per-test baseline tagging and filter to intersection:**
   Adopt the practice of storing span counts and durations per test (not suite-aggregate), and compare only tests present in both baseline and head commits. This aligns with the empirical finding [1] that test-suite defects and composition changes introduce 26% of false signals. Although no study validates this directly, it isolates your measurement from test authorship variance.

2. **Establish a noise floor using unchanged test-set runs:**
   Follow [3]'s practitioner guidance: run your CI performance check 5–10 times on an unchanged codebase with the same test set, estimate variance, and set your regression threshold above it. Document the observed noise for self-hosted runners; this calibration step is documented but has not been formally validated for per-test comparisons.

3. **Track false-positive and false-negative rates over one release cycle:**
   Implement your per-test attribution design and compare its false-positive rate against your current suite-level approach on a historical dataset of commits. The Firefox study [6] and CockroachDB case study [7] both report false-positive tracking over production CI pipelines; this is the nearest analogue to validating your mitigation. Record which regressions (if any) your approach misses and which spurious flags it avoids, then publish or share findings—this gap in the literature is genuine and your data would inform it.
