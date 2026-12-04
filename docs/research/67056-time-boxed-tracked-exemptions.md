# Research Gate run 67056

**Decision it informs:** how ci-kit's OpenTelemetry contract may let a repo through while a signal, its tags or its Terraform labels are not built yet.
**What the PR did with it:** exemptions are per signal, reasoned, at most 14 days out, printed first on the run page, and each one is tracked by a GitHub issue that the check finds or opens. Closing the issue while the exemption is still in the file fails, as does an expired or far-off date. No study tested this design (the evidence below shows debt that is not tracked mostly stays), so it is a design choice, and the issue count is how we will measure it here.

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **67056**, 2026-10-29 20:32 UTC, engine b10aad17
- Verdict **FLAGGED**, confidence MEDIUM, panel approval 50 (4 seats), cost $0.03506, not revised
- Engine integrity: ok, parse_error false (HOLD-rate measurement run 7 of 10)
- Evidence: 22 items, 11 HIGH (7 web retrieval, 15 academic, abstract level). Several academic hits are off topic (optical imaging, antennas, radiotherapy): the relevance filter let them through.

## Question as asked

What do peer-reviewed and empirical studies on static analysis suppressions, technical debt tracking, self-admitted technical debt and CI policy gates show about time-boxed exemptions linked to tracked issues versus open-ended suppressions or waivers, including measured effects on how often exemptions are later resolved and on debt that accumulates unnoticed? Include findings that contradict common advice. Say plainly where the evidence is weak, contested, or absent.

## Question as researched (neutral and scholarly framing)

What do peer-reviewed and empirical studies on static analysis suppressions, technical debt tracking, self-admitted technical debt, and CI policy gates show about time-boxed exemptions linked to tracked issues compared with open-ended suppressions or waivers, including measured effects on exemption resolution rates and unnoticed debt accumulation? What findings contradict common advice, and where is the evidence weak, contested, or absent?

## What the evidence says (paraphrased, item numbers are evidence positions)

- [2] ICPC 2019, SonarQube in 246 projects (421,976 issues): average project resolution rate about 13%, median fix 18.99 days, about a third of fixes after a year.
- [1] ICSME 2014: self-admitted debt in 2.4% to 31% of files across four projects, and only 26.3% to 63.5% of it was ever removed.
- [4] ICSME 2020, 20 Apache Python projects: debt fixed by the person who introduced it lived shorter than debt fixed by someone else, which supports giving each exemption an owner and an issue.
- [3] Same SonarQube study: 20% of rules produced 80% of fixes, and some checkers inflate apparent debt. Strict gating on every finding is not supported.

## Where the evidence is weak or absent

- [7] No study measures time-boxed, issue-linked exemptions against open-ended suppressions. This design rests on the measured persistence of untracked debt ([1], [2]), not on a tested comparison.
- [6] The suppression-density figure comes from a LOW source and is not used.

## Panel and engine flags

- [usefulness] HOLD seat: the question asked for a resolution-rate effect and none exists, so the draft could only give adjacent proxies. Final verdict FLAGGED.
- [risk] Treat "pilot and measure locally" as a hypothesis to test, not a validated recommendation.
