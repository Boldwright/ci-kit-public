# Research Gate run 105495

**Decision it informs:** which AI or machine-learning help belongs in client-a-platform's CI (plan 5182efb6, subtasks 3 and 4): change-scoped test selection, flaky-test handling, failure summaries, or automated repair.
**What the design does with it:** change-scoped selection is production-proven [1][3], so PRs run the mutations and tests for changed files and main runs everything. Flaky tests are mostly flaky when added [2] and often depend on the machine's resources [4], so a failed test reruns once, records runner CPU and memory, and new tests run three times on the PR. LLM help is limited to a short failure summary [5]; no source validates LLM build repair [6], so CI never edits code.

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **105495**, run 2026-11-10
- Verdict **FLAGGED**, MEDIUM confidence, panel approval 75, not revised
- Evidence file: `docs/research/105495.evidence.json` (the 6 items this record cites, renumbered 1 to 6 below)

## Question as researched

What do peer-reviewed studies and official documentation show about AI and machine-learning techniques applied to CI/CD testing pipelines—specifically predictive or ML-based test selection, flaky-test detection and quarantine, build-failure prediction, automated failure triage and root-cause analysis, and LLM agents that diagnose or repair failing builds—and what are their measured effects on pipeline execution time, compute cost, and escaped defects? What findings contradict common advice, and where is the evidence weak, contested, or absent?

## Panel and engine flags

- The draft's "2x" and "2-3x faster" multipliers, the "83-94%" range and the merge-count thresholds are in no cited item. Not used.
- Items the draft cites that are search-step notes ([17], [28], [38], [46]) are not sources. Not used.

## What the evidence says

- Facebook's predictive test selection reduced total testing infrastructure cost by a factor of two while reporting more than 95% of individual test failures [1] (ICSE 2019, production).
- Build-system-aware regression test selection reduced end-to-end CI pipeline time by up to 63% on average without undetected real failures [3] (TUM, empirical).
- 75% of 245 flaky tests were flaky when added [2] (OOPSLA 2020). That contradicts the habit of hunting flaky tests later: the PR that adds a test is the place to catch it.
- 46.5% of flaky tests were resource-affected flaky tests [4] (IEEE TSE 2024, 52 projects).
- More than 80% of developers rated LLM explanations of GitHub Actions failures positively on simpler, small logs [5] (ICPC 2025); complex cases need better reasoning.
- No located source establishes measured effects for LLM agents that repair failing GitHub Actions builds [6].

## Where the evidence is weak or absent

LLM build repair has no production evidence [6]. Selection results come from far larger repositories than ours [1][3], so the median PR run is measured here before and after.
