# Research Gate run 70342

**Decision it informs:** How a pull request records what it did not test, and how the shared kit makes sure that promise is kept across many repositories.
**What the PR did with it:** Recorded test debt is the debt category least likely to be repaid, so a ticket alone does not get it done [1]. The kit therefore asks for three things. Each "Not tested" item links an open planned-test issue with a due date. A weekly check fails on any issue past its date. An issue closes only with a link to the run that proves the test, because debt removal rarely adds the targeted test on its own [2]. No study measures linked tickets with due dates or any kit at scale [10], so we count overdue issues on our own repositories.

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **70342**, 2026-10-31 00:57 UTC
- Verdict **FLAGGED**, confidence MEDIUM, panel approval 50, cost $0.04242, not revised
- Engine integrity: ok, parse_error false, citation check aligned (39 of 39 figures supported)
- Evidence: 20 items, 12 HIGH (10 web retrieval, 10 academic, abstract level). Full items in `70342.evidence.json`.

## Question as asked

What does peer-reviewed and empirical research show about how software teams record and follow up on known testing gaps (untested behaviour, deferred tests, test debt) identified at code review, for example as linked issue tickets with due dates, review checklists, or automated pull-request checks, and how well each holds up across many repositories? Ask for peer-reviewed and empirical studies first (study design, sample size), official documentation next, practitioner sources last and labelled. Include findings that contradict common advice. Say plainly where the evidence is weak, contested or absent.

## Question as researched (neutral and scholarly framing)

What do peer-reviewed and empirical studies (noting study design and sample size) show about how software teams record and follow up on known testing gaps — untested behaviour, deferred tests, test debt — identified at code review, including mechanisms such as linked issue tickets with due dates, review checklists, and automated pull-request checks, and how well each mechanism holds up across many repositories? Include official documentation next and practitioner sources last, labelled as such. Include findings that contradict common advice, and state plainly where evidence is weak, contested, or absent.

## What the evidence says (paraphrased, item numbers are evidence positions)

- [1] Across 312 technical-debt items from 3,000 tracker issues in five projects, test debt was the category least likely to be repaid in source code, and identification commonly took about one year.
- [2] In 784 self-admitted debt instances, 60.7% of the affected code already had test coverage, yet only 3.4% of debt-removal commits added tests aimed at the resolved debt.
- [3] In 2,035 pull requests across 12 Apache repositories, test debt grew faster than production-code debt: 30.5% versus 14.1%.
- [5] Reviewers' fix suggestions were generally followed; the gaps left open were judged not worth fixing now, or the reviewer and developer disagreed.
- [7] Preprint, one tool: 73.8% of automated review comments were acted upon. Not a like-for-like comparison with tracker follow-up.
- [9] Official guidance (OWASP): run the automated checks on every pull request and show findings on the diff.

## Where the evidence is weak or absent

- [10] No study looks at a shared CI kit across many organisations; the largest samples are tens of repositories.
- No retrieved source compares linked tickets with due dates against unlinked ones, or compares tickets, checklists and automated checks on the same task. The due date and the weekly overdue check are our design, measured on our own repositories.
- [6] Checklist evidence is a single experiment reported through a practitioner site (LOW).

## Panel and engine flags

- [usefulness] The recommendations lean on a single preprint [7] and make a cross-study compliance comparison the evidence does not license; they should be labelled as extrapolation.
- [risk] No catastrophic risk; the 73.8% figure and the one-year cycle are indicative, not measured for our repositories.
- The panel noted the checklist experiment is labelled a practitioner source although it is a controlled experiment; it is reported only through a practitioner site, so it stays LOW here.

## Sources

| # | Confidence | Source | URL |
|---|---|---|---|
| [1] | HIGH | University of Groningen, lifecycle of technical debt in code and issue trackers | https://research.rug.nl/en/publications/the-lifecycle-of-technical-debt-that-manifests-in-both-source-cod/ |
| [2] | HIGH | ESEM 2026 (Dagstuhl), is self-admitted technical debt tested? | https://drops.dagstuhl.de/entities/document/10.4230/LIPIcs.ESEM.2026.36 |
| [3] | HIGH | TechDebt 2026 (ACM), technical debt in test code, a pull-request study | https://dl.acm.org/doi/10.1145/3794915.3795781 |
| [5] | HIGH | IEEE, security defects found in code review, OpenStack and Qt | https://ieeexplore.ieee.org/document/10304852/ |
| [6] | LOW | Awesome Code Reviews (practitioner), code review checklist | https://www.awesomecodereviews.com/checklists/code-review-checklist/ |
| [7] | MEDIUM | arXiv preprint, automated code review in practice | https://arxiv.org/html/2412.18531v2 |
| [9] | HIGH | OWASP DevSecOps Guideline, secure code review | https://owasp.github.io/DevSecOpsGuideline/2-Process/2-2-Develop/2-2-3-Secure-Code-Review/ |
| [10] | HIGH | Engine synthesis of the studies above (retrieval note, not a source) | https://archive.org/cors/a_20261014_20261014/g.html |
