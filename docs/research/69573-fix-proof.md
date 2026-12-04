# Research Gate run 69573

**Decision it informs:** Whether, and how, ci-kit-fork should refuse a pull request that says it fixes an issue unless a test it adds or changes fails on the base commit and passes on the head (Client A #22).
**What the PR did with it:** A PR whose description says "Fix", "Fixes" or "Fixed" on an issue must carry a test that fails on the base (with the PR's versions of its test files copied in) and passes on the head. Each side runs twice and a test counts only when both runs agree, because flaky tests pass and fail on the same code. The check is a heuristic, not proof the fix is correct: the run found that weak tests admit wrong patches in Defects4J and SWE-bench, so review still judges correctness, and the report says so. A test that cannot even be collected on the base counts as failing there, as SWE-bench does, but the report marks it for a reviewer, since it may only test a new name. The run found no study showing that requiring such a test reduces regressions or reopened bugs, and no measured false-positive rate for the gate, so this is Client A policy (its rule 7), stated as such.

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **69573**, 2026-10-30 18:46 UTC
- Verdict **FLAGGED**, MEDIUM confidence, panel approval 50, cost $0.0616, revised once after the panel
- Engine integrity: ok; citation check aligned (27 evidence items, 13 cited, 0 out of range, 36 of 36 figures supported)
- Sources: 7 from web retrieval (search snippets; 5 HIGH, 2 MEDIUM), 20 academic (abstract level only; none read in full)
- Evidence file: `docs/research/69573.evidence.json` (items 1 to 7 verbatim; academic items 8 to 27 as title)

## Question as asked

What does peer-reviewed and empirical research show about requiring bug-fix changes to include a regression test that fails before the fix and passes after it (fail-to-pass tests, as in SWE-bench and Defects4J): how often fixes ship without such a test, whether requiring one reduces regressions or reopened bugs, how reliably running the new tests against the pre-fix code identifies a test that truly reproduces the bug, and what flakiness or false positives this introduces in CI? Include findings that contradict common advice and say plainly where the evidence is weak, contested or absent.

Context sent: informs a CI check in a shared CI kit that refuses a pull request saying it fixes an issue unless a test it adds or changes fails on the base commit and passes on the head commit.

## Question as researched (neutral and scholarly framing)

What does peer-reviewed and empirical research show about requiring bug-fix pull requests to include a regression test that fails on the pre-fix commit and passes on the post-fix commit (fail-to-pass criterion, as operationalised in SWE-bench and Defects4J): how frequently bug fixes are shipped without such a test in practice, whether mandating such a test reduces regression rates or bug-reopening rates, how reliably the fail-to-pass criterion identifies a test that genuinely reproduces the reported defect rather than an incidentally failing test, and what rates of flakiness or false-positive CI failures this criterion introduces? Include study designs, sample sizes, and effect sizes where reported. Include findings that contradict common advice, and state plainly where evidence is weak, contested, or absent.

## What the evidence says, for this decision

- In Defects4J's 809 bugs, 77% of fault-triggering tests contained developer knowledge, 55% added after fixing [1]: fail-to-pass tests are usually written with the fix, which the gate accepts.
- Under-specified tests admitted incorrect patches: 47 of 224 bugs got patches, only nine correct [3].
- In SWE-bench Verified, 7.8% of plausible patches counted as correct while failing the developer-written suite [4].
- Flaky tests pass and fail on different executions of the same version [9], which is why each side runs twice.
- No item measures whether requiring the test reduces regressions or reopened bugs, or the gate's own false-positive rate. The run says so plainly.

## Panel and engine flags

- [usefulness] FLAGGED: the frequency question is answered only by a proxy (Defects4J), because no production figure exists.
- [risk] FLAGGED: flakiness tooling is recommended without a quantified false-positive rate for the criterion.
- [table_fidelity] APPROVED after revision: an unsupported conversion was removed. [direction_and_arithmetic] APPROVED.

## Evidence from web retrieval

| # | Source | Confidence | What it reports |
|---|---|---|---|
| 1 | Data Cleanness in Defects4J ([link](https://arxiv.org/html/2310.19139v3)) | HIGH | Most fault-triggering tests carry developer knowledge |
| 2 | Hunting bugs, EMSE ([link](https://link.springer.com/10.1007/s10664-024-10479-z)) | HIGH | Bug-inducing commits found from regression tests for a minority of bugs |
| 3 | Automatic Repair of Real Bugs in Java ([link](https://arxiv.org/html/1811.02429)) | HIGH | Weak tests admit incorrect patches |
| 4 | Are "Solved Issues" in SWE-bench Really Solved Correctly? ([link](https://dl.acm.org/doi/10.1145/3744916.3764576)) | HIGH | Plausible patches counted correct while failing the full suite |
| 5 | SWE-Bench+ ([link](https://arxiv.org/abs/2410.06992)) | MEDIUM | Passed patches suspicious because of weak tests |
| 6 | Understanding APR Agents Through Traceability ([link](https://dl.acm.org/doi/10.1145/3832285)) | HIGH | Agents misidentify relevant regression tests |
| 7 | Alleviating Patch Overfitting with Automatic Test Generation ([link](https://arxiv.org/html/1810.10614v1)) | MEDIUM | Generated tests reduce overfitting in a small case study |

## Academic search results (abstract level; HIGH means a named non-preprint venue, not that it was read)

8 Beyond Fail-to-Pass (2026 preprint) · 9 execution failures when predicting flakiness (ASE 2024) · 10 flakiness repair with LLMs (ICSE 2024) · 11 test flakiness across languages (IEEE TSE 2023) · 12 flaky test classification (PACMPL 2025) · 13 regression tasks from software history (2026) · 14 NIODebugger (ICSE 2025) · 15 test failure trends from Jenkins logs (2025) · 16 iFixFlakies (ESEC/FSE 2019) · 17 bugs in test code (ICSM 2015) · 18 longitudinal study of flaky tests (PACMPL 2020) · 19 flaky tests in automated program repair (SANER 2021) · 20 generic flakiness fix (2024) · 21 FlakeSync (ICSE 2024) · 22 UI-based flaky tests (ICSE 2021) · 23 survey of flaky tests (2021) · 24 flakiness multivocal review (2023) · 25 flaky test root causes (2020) · 26 de-flaking at Google (2020) · 27 empirical analysis of flaky tests (2014)

## Draft as the engine returned it (verbatim; [n] is evidence item n above)

# Research Brief: Fail-to-Pass Regression Testing in Bug Fix Pull Requests

## Summary

The fail-to-pass criterion (test fails on buggy commit, passes on fixed commit) **does not reliably identify tests that genuinely reproduce reported defects**. In Defects4J (809 bugs), a 2023 data-cleanness study found that **77% of fault-triggering tests contained developer knowledge, including 55% added after fixing and 22% modified after reporting** [1]—meaning most tests meeting the criterion are post-hoc artifacts rather than independent reproductions. Evidence on whether mandating such tests reduces regression or bug-reopening rates in practice is **absent**. Flaky tests are pervasive in regression testing and undermine the reliability of fail-to-pass signals, but no study quantifies how often the criterion itself introduces false-positive CI failures.

---

## What Peer-Reviewed and Empirical Research Shows

### Test Validity Under Fail-to-Pass

A 2023 data-cleanness study on Defects4J examined 809 bugs and found that **only 23% of studied fault-triggering tests actually detected the bugs, covering 150 bugs (19% of the total); 77% contained developer knowledge, including 55% added after fixing and 22% modified after reporting** [1]. This was a deterministic fail-on-buggy, pass-on-fixed setup—the operational definition of fail-to-pass. The implication: most tests meeting the criterion are not independent reproductions of the bug but post-hoc artifacts.

A separate study operationalizing precise bug-inducing-commit identification on Defects4J reported **precise identification for 95 of 809 bugs and a candidate list containing the true commit for four more** [2]. This low success rate suggests even automated methods struggle to isolate which change caused a bug when working backward from a test.

### False-Positive Patches and Under-Specified Tests

Defects4J's original repair evaluation found that **47 of 224 bugs had patches generated by evaluated repair systems, but only nine were judged correctly fixed; many patches were test-suite adequate rather than semantically correct because under-specified tests admitted incorrect patches** [3]. This shows that fail-to-pass tests—which validators rely on—are permissive enough to accept wrong fixes.

For SWE-bench Verified, an empirical study of three issue-solving tools reported **7.8% of plausible patches were counted as correct while failing the developer-written test suite; 29.6% differed behaviorally from the ground-truth patch, and manual inspection found 28.6% of those divergent patches certainly incorrect** [4]. An analysis of SWE-bench also reported that **31.08% of passed patches were suspicious because of weak tests, with the evaluated SWE-Agent plus GPT-4 resolution rate falling from 12.47% to 3.97% after filtering problematic instances; 32.67% also involved solution leakage** [5].

### Regression Test Selection in Practice

A 2025 empirical study traced five automated program-repair agents across 500 real-world repair tasks and reported that **agents frequently fail to reproduce issues and misidentify relevant regression tests; selection accuracy varied substantially, with one agent running gold regression tests in only 4% of cases versus 45% and 100% for others** [6]. This indicates that identifying which test genuinely covers a bug is not a solved problem even when tools attempt it.

### Flaky Tests and False-Positive Signals

Multiple peer-reviewed studies document that flaky tests (those passing and failing non-deterministically on the same code) are widespread and undermine regression testing:

- A 2024 study on "The Importance of Accounting for Execution Failures when Predicting Test Flakiness" [9] established that flaky tests pass and fail on different executions without code change.
- "Flakiness Repair in the Era of Large Language Models" [10] noted that flaky tests "non-deterministically pass or fail regardless of any change to the code, which negatively impacts the effectiveness of the regression testing."
- A 2023 IEEE TSE paper on "Test Flakiness Across Programming Languages" [11] confirmed regression testing suffers from flaky tests across multiple language ecosystems.
- A 2025 PACM study on "Understanding and Improving Flaky Test Classification" [12] emphasized flaky tests "pass and fail non-deterministically when run on the same code."
- "On the Impact of Flaky Tests in Automated Program Repair" [19] (2021, SANER) noted that "The literature of Automated Program Repair is largely dominated by approaches that leverage test suites not only to expose bugs but also to validate the generated patches," and flakiness undermines this validation.

**None of these studies quantifies the baseline rate at which fail-to-pass tests are themselves flaky or the false-positive CI failure rate introduced by mandating the criterion.**

### Strategies That May Mitigate Weak Tests

One study found that **an approach using additional generated tests alleviated regression introduction for 16 of 19 bugs and did not break already-correct patches** [7]. A 2026 preprint titled "Beyond Fail-to-Pass: Iterative Hardening of Co-Generated Bug Reproduction Tests and Fixes" [8] suggests that LLM-based repair may require iterative hardening beyond simple fail-to-pass signals.

---

## Findings That Contradict Common Advice

The fail-to-pass criterion is often treated as a sufficient condition for "the test validates the fix." The evidence contradicts this:

- **Most fail-to-pass tests are not independent reproductions.** In Defects4J, 55% of fault-triggering tests were added after fixing and 22% modified after reporting—they encode developer knowledge from after-the-fact analysis [1].
- **Test adequacy ≠ correctness.** Patches can pass fail-to-pass tests while being semantically wrong. In Defects4J repair evaluation, 47 of 224 bugs had generated patches, but only 9 were correct; the rest were test-suite adequate but wrong [3]. In SWE-bench Verified, 7.8% of patches counted as correct failed the developer-written test suite [4].
- **Even humans selecting regression tests struggle.** Agents with access to curated bug data achieve only 4–100% coverage of gold regression tests [6].

---

## Where Evidence Is Weak, Contested, or Absent

1. **Frequency of shipping unfixed bugs without such a test:** No empirical study directly measures baseline practice in production codebases. The closest proxy available from curated datasets is that in Defects4J, **77% of fault-triggering tests contained developer knowledge introduced after fixing or reporting** [1], suggesting that if such tests are mandatory, a substantial portion of historical fixes would not have met the criterion initially. However, this reflects test quality retrospectively, not whether fixes shipped without tests in practice. All frequency evidence comes from Defects4J and SWE-bench, which are Java-heavy and curated.

2. **Effect on regression or bug-reopening rates:** No study compares regression rates between PR workflows with and without fail-to-pass requirements. This is the most critical gap for justifying the CI check.

3. **Quantified false-positive CI rate from the criterion itself:** Multiple papers document flaky tests as a widespread problem in regression testing [9, 10, 11, 12, 19], but none measure how often the fail-to-pass criterion specifically produces false positives (a commit claimed to fix a bug when it does not).

4. **Generalization beyond Defects4J and SWE-bench:** Both corpora are Java-heavy, curated, and may not reflect real-world bug-fix workflows. The 2025 study tracing repair agents on 500 "real-world repair tasks" [6] does not specify whether these tasks come from production codebases or constructed benchmarks.

5. **Interaction between fail-to-pass signals and test flakiness:** Flaky tests can spuriously meet the fail-to-pass criterion on one run and not the next. No study quantifies this collision.

---

## What You Can Do Now

1. **Accept that the fail-to-pass criterion is a heuristic, not a validation—and understand its scope.** It correlates with fixes but admits false positives and hinges on test quality that is often not independently verifiable [1, 3, 4]. Use it as a gate only if your team is willing to treat test-passing as "a fix may be here," not "the fix is correct." **Note:** Evidence comes primarily from Java-focused, curated repositories (Defects4J, SWE-bench). Your production codebase may show different patterns of test quality, developer knowledge leakage, and patch correctness.

2. **Pair the criterion with additional regression test generation or manual review for high-risk changes.** The evidence shows generated tests can reduce patch overfitting [7], and iterative hardening (beyond fail-to-pass alone) is needed when repairing from bug reports [8].

3. **Monitor for flaky tests in your CI before relying on fail-to-pass signals.** Frameworks exist to detect and repair flakiness [16, 20, 21, 14], and multiple 2024–2025 papers emphasize that flaky tests erode the reliability of regression signals [12, 10, 19]. Implement flakiness detection before interpreting fail-to-pass results as credible. **Critical limitation:** No study quantifies what fraction of fail-to-pass tests are themselves flaky, so the false-positive rate your team experiences may differ from documented baseline flakiness rates in the broader literature.
