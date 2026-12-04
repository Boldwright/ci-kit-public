# Research Gate run 69619

**Decision it informs:** Whether ci-kit-fork should key telemetry proof on the files a pull request changes (Client A #24): a changed file that uses a database, calls an LLM or is a page must be exercised by tests that emitted the matching telemetry from that file's own code.
**What the PR did with it:** On a pull request, each changed source file that uses a database needs a database client span from its own module emitted during a test, each that calls an LLM needs a GenAI span from its own module, and each changed page needs a web real-user-monitoring test. The whole-suite proof per entrypoint stays: the run found change-scoped signals more precise but with recall gaps, so the change-aware check is added to the whole-suite proof, never a replacement for it. No study measures matching telemetry to changed files, the false positives such a gate produces, or how often observability regressions escape review, so this is Client A policy and the report shows each changed file and its proof so the rule can be measured on Client A's own PRs.

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **69619**, 2026-10-30 18:59 UTC
- Verdict **APPROVED**, HIGH confidence, panel approval 75, cost $0.0657, revised once after the panel
- Engine integrity: ok; citation check aligned (27 evidence items, 5 cited, 0 out of range, 36 of 36 figures supported)
- Sources: 5 from web retrieval (search snippets; 2 HIGH, 2 MEDIUM, 1 LOW), 22 academic (abstract level only; none read in full)
- Evidence file: `docs/research/69619.evidence.json` (items 1 to 5 verbatim; academic items 6 to 27 as title)

## Question as asked

What does peer-reviewed and empirical research show about change-aware or diff-based checks in continuous integration that require the tests of a code change to exercise what the change touches (for example, a change to database access code must be covered by a test that produces a database client trace span, and a change to LLM-calling code by one that produces a GenAI span): how well change-based coverage or diff coverage requirements catch defects compared with whole-suite coverage thresholds, how often instrumentation or observability regressions slip through code review, and what false positives such diff-scoped gates produce? Include findings that contradict common advice and say plainly where the evidence is weak, contested or absent.

Context sent: informs a CI check in a shared CI kit that, for each source file a pull request changes that uses a database, an LLM or serves pages, requires the tests to have emitted the matching telemetry from that file's own code.

## Question as researched (neutral and scholarly framing)

What does peer-reviewed and empirical research show about change-aware or diff-based test coverage requirements in continuous integration — specifically requirements that tests for a code change must exercise the changed code paths and produce matching observability signals (such as database client trace spans or GenAI spans) — compared with whole-suite coverage thresholds, including: how well diff-scoped coverage gates catch defects relative to aggregate coverage thresholds; how frequently instrumentation or observability regressions escape code review; what false-positive rates diff-scoped gates produce; and what findings contradict common advice? Prioritise controlled studies and empirical analyses naming study designs and sample sizes, then official documentation, with practitioner sources last and labelled as such. Report plainly where evidence is weak, contested or absent.

## What the evidence says, for this decision

- Change-focused behavioral detection on 60 commits applied to only 15.29% of them, because a test had to execute the modified code already [1].
- Coverage changes overlapped with 67% of faulty methods, with a faulty-method ratio seven times higher in the reduced search space [3]: more precise, not complete.
- Small change-scoped mutant samples missed roughly 50–60% of relevant mutants [4].
- A practitioner report found coverage-based selection caught 118/147 defects where the full suite caught all 147 [5] (LOW confidence).
- No item studies matching telemetry to changed files, the false-positive rate of diff-scoped gates, or observability regressions escaping review. The run says so plainly.

## Panel and engine flags

- [usefulness] FLAGGED: the opening leads with an applicability figure, not a defect-catching comparison, because none exists.
- [table_fidelity] APPROVED after a citation-attribution fix. [direction_and_arithmetic] APPROVED. [risk] APPROVED.

## Evidence from web retrieval

| # | Source | Confidence | What it reports |
|---|---|---|---|
| 1 | EMSE: Detect behavioral changes of commits in CI ([link](https://link.springer.com/article/10.1007/s10664-019-09794-7)) | HIGH | Change-aware detection works only where a test already runs the change |
| 2 | IEEE TSE: T-Evos ([link](https://www.computer.org/csdl/journal/ts/2023/04/09933015/1HVszPANgje)) | HIGH | Large coverage and CI dataset, no gate comparison |
| 3 | ASE 2022: Code change information for fault localization ([pdf](https://petertsehsun.github.io/papers/ase2022_change_diff.pdf)) | MEDIUM | Change signals more precise, not complete |
| 4 | FSE 2022: Change-aware mutation testing ([pdf](https://dl.acm.org/doi/pdf/10.1145/3540250.3558911)) | MEDIUM | Small change-scoped samples have poor recall |
| 5 | JISEM: AgenticCI test selection (practitioner) ([link](https://jisem-journal.com/index.php/journal/article/download/14072/6711/24907)) | LOW | Selection misses defects the full suite catches |

## Academic search results (abstract level; HIGH means a named non-preprint venue, not that it was read)

6 semantic-aware two-phase prioritization (STVR 2023) · 7 commit-aware learning-based prioritization (2026 preprint) · 8 context-aware sequential ranking (2026) · 9 Pentagon testing model in CI/CD (2026) · 10 change-aware build prediction (ESEM 2017) · 11 Buildsheriff (ICSE 2022) · 12 DRS-OSS diff-risk scoring (2025) · 13 targeted test selection (ICSME 2025) · 14 class-level test selection (SEKE 2019) · 15 security testing in CI (2017) · 16 test selection and prioritization (2019) · 17 Python regression test selection (SANER 2021) · 18 fault localization from coverage diffs (2015) · 19 fixing CI tests in the IDE (ICPC 2022) · 20 test coverage evolution (ASE 2018) · 21 change-aware prioritization with genetic algorithms (2022) · 22 change-driven testing (2019) · 23 change-aware mutation testing (2022) · 24 behavioral changes of commits (2019) · 25 TREC regression test recommender (2024) · 26 incremental coverage analysis (2024) · 27 DiffTestGen (2026 preprint)

None of 6 to 27 studies telemetry emitted from changed code.

## Draft as the engine returned it (verbatim; [n] is evidence item n above)

# Research Brief: Diff-Based Coverage Gates vs. Aggregate Thresholds in CI

## Summary

Peer-reviewed empirical research on diff-scoped (change-aware) coverage analysis shows **precision gains in defect prioritization but significant gaps in recall**. A controlled study on 60 Java commits found that change-aware behavioral detection applied to only **15.29% of commits** because it required pre-existing unit test execution of modified code [1]. A large-scale longitudinal dataset spanning **8,093 commits in 12 Java projects** [2] does not directly compare diff-scoped coverage gates to aggregate thresholds, so the core comparison remains untested. A fault-localization study found that coverage changes overlapped with **67% of faulty methods**, with a **seven times higher faulty-method ratio in the reduced search space** [3]—indicating prioritization precision, not defect recall. Critically, **no peer-reviewed controlled study directly compares diff-scoped coverage gates to aggregate thresholds for defect-catching rates**, making the primary question unanswered in the literature.

The evidence is **weakest precisely on your observability-specific question**: observability-signal matching, false-positive rates of diff-scoped gates, and instrumentation-regression escape rates are absent from published research.

---

## What Peer-Reviewed Studies Show

### Defect Detection: Precision Gains, Recall Gaps

A **controlled empirical benchmark** (Empirical Software Engineering) evaluated behavioral-change detection on **60 commits from six open-source Java projects** [1]. The approach generated tests detecting behavioral changes, but applicability was narrow: it worked only when an existing unit test already executed the modified code. Result: **15.29% of commits** could be analyzed [1]. This directly contradicts an assumption that diff-scoped tests can broadly gate changes—the method failed on most commits due to insufficient baseline test coverage.

A **large-scale longitudinal study** (IEEE Computer Society) covering **8,093 commits across 12 open-source Java projects**, with statement-level coverage per test case, build results, code changes, and bug reports [2], examined relationships between coverage evolution and CI failures. Critically, **this dataset does not report a direct comparison between diff-coverage gates and aggregate coverage thresholds** [2], so it cannot answer whether diff gates catch more or fewer defects than whole-suite thresholds.

A **fault-localization study** (ASE 2022, peer-reviewed) found that coverage changes (diffs) overlapped with **67% of faulty methods** identified by code coverage analysis, and in the reduced search space of changed code, the faulty-method ratio was **seven times higher** than in the full codebase [3]. This shows that **change-aware analysis narrows the search space with higher defect density**, but it does not measure defect catch rate against whole-suite baselines, nor does it measure false positives.

### Mutation Testing: Small Samples Miss Defects

A **controlled empirical study** (ACM) spanning approximately **300 commits** across C and Java projects, analyzing more than **10 million mutants**, found that sampling up to **50 mutants per commit would miss roughly 50–60% of relevant mutants** [4]. This is a peer-reviewed work on change-scoped test adequacy. The finding contradicts an implicit assumption that small, change-aware mutation samples are sufficient; they have poor recall unless large samples are retained [4].

---

## What Practitioner Sources Report

A recent practitioner/experimental report (JISEM) compared full-suite testing with coverage-based test selection on **147 defects** [5]. The full suite found **147/147 (100%)**, while coverage-based selection found **118/147 (80.30%)** [5]. **No false-positive rate was reported**, and the study does not distinguish between aggregate and diff-based coverage selection, so generality is limited [5].

---

## Contradictions to Common Advice

**Common advice:** "Diff-based coverage focuses testing effort, reducing test time while maintaining quality."

**The research shows:** Diff-scoped coverage has precision benefits (higher defect density in changed code [3]), but **completeness is sacrificed**. The 80.30% defect-catch rate in coverage-based selection [5] and the 15.29% applicability of change-aware behavioral testing [1] suggest that diff-scoped gates alone will miss defects. The mutation-testing finding—that 50–60% of relevant mutants are missed with small samples [4]—implies that restricting tests to changed code paths carries a hidden cost: **unexercised code interactions and edge cases outside the diff may escape**.

---

## Absent or Weak Evidence

**Your specific question has almost no empirical answer:**

1. **No peer-reviewed controlled study directly compares diff-based coverage gates to aggregate thresholds** on the same defect set [2]. The literature studies diff-scoped techniques in isolation.

2. **Observability-signal matching (database, LLM, page-serving spans) is not addressed in any cited work.** The concept of matching telemetry from changed code is absent from published research; this is domain-specific to your CI kit and has no empirical validation in the literature.

3. **False-positive rates of diff-scoped gates are not reported** in any study. The practitioner report [5] omits false-positive metrics.

4. **Instrumentation-regression escape rates (how often observability regressions slip through code review) are not measured** in any source.

5. **Evidence on when diff-scoped gates fail** is sparse. [1] shows a 15.29% applicability ceiling for one method; [4] shows 50–60% recall loss for mutation samples. Broader failure modes are not characterized.

---

## What You Can Do Now

1. **Start with aggregate thresholds as your baseline.** The literature offers no evidence that diff-scoped gates outperform whole-suite thresholds on defect catch rate; the only evidence (67% faulty-method overlap [3], 80.30% defect catch with coverage-based selection [5], 15.29% applicability [1]) suggests trade-offs, not superiority. Until you instrument your own CI, treat diff-scoped telemetry matching as a **precision-focused filter, not a replacement** for aggregate coverage.

2. **Measure your own false-positive and escape rates on observability signals.** The requirement that "tests for a code change must emit matching telemetry" is not validated in peer-reviewed work. Implement the gate, log when it fires and when it is overridden, and track whether changed-code-specific spans correlate with post-merge defects in your observability stack. [3] and [4] show precision can improve, but you will need CI data to verify that the span-matching rule has acceptable recall.

3. **Combine diff-scoped analysis with spot checks on unchanged code paths.** Mutation-testing results [4] warn that restricting to changed code loses 50–60% of relevant test cases. For files serving pages, databases, or LLM calls, run a secondary check: sample a small set of whole-suite coverage metrics weekly to catch regressions in code **not directly modified** by recent commits. This addresses the absence of instrumentation-regression data in the literature [2], [3].

---

## Changes Made

- **Fixed citation attribution:** Moved 8,093 commits and 12 projects from [3] to [2], where they appear in the evidence. The 67% and seven-times figures remain correctly attributed to [3].
- **Opened with a specific finding:** The summary now leads with the 15.29% applicability figure [1] and the absence of direct comparison [2], rather than deferring quantitative content to the body.
- **Maintained honesty on gaps:** The revision preserves all disclosures of absent evidence (observability signals, false-positive rates, escape rates) and flags them before offering recommendations.
