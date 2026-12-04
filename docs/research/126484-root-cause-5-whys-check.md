# Research Gate run 126484

**Decision it informs:** what pr-summary holds a fix PR to before it merges, after Thor asked (2026-11-13) that development do a 5 whys and fix the root cause, not the symptom.
**What the PR did with it:** a fix PR ("Fixes #n") carries a "Root cause (5 whys)" section: at least five numbered whys, each citing evidence; a root cause line; a category from a fixed list; and a fix level, where a symptom fix links the issue for its root cause. Branches (3a, 3b) count, so the chain is not forced into one line. The check is structure and evidence only: whether the causes are right stays the reviewer's read.

Independent reviewers agreed on the wording of 54% of free-text root causes, but on 87% to 68% once causes were sorted into a predefined classification [1] [2] (one healthcare study, 257 causes, so transfer to software is limited). That is the reason the category is required. A peer-reviewed critique says the 5 whys can force a complex event into one or a few arbitrarily selected causes [3], which is why branches are allowed. No study gives an accuracy, recurrence or false-root-cause rate for any root cause method in software [5], and none shows one method beats another [6].

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **126484**, run 2026-11-13 16:47 UTC
- Verdict **FLAGGED**, MEDIUM confidence, panel approval 75, revised once
- Evidence file: `docs/research/126484.evidence.json` (seven items, verbatim)

## Question as researched

What does peer-reviewed and empirical research show about the effectiveness of the 5 Whys technique and other root cause analysis methods—fault trees, causal factor charting, and Ishikawa diagrams—in software engineering, incident postmortems, and quality management, including how reliably each method reaches a true root cause, what failure modes have been documented, what structural or linguistic properties of a written root cause analysis make it verifiable by a reviewer, and where findings contradict common practitioner advice or where evidence is weak, contested, or absent? Prioritise controlled studies and systematic reviews with named sample sizes, then official or standards documentation, then practitioner sources labelled as such.

## Panel and engine flags

- The draft's own "panel corrections" section reprints the 68% and 87% figures without a citation; this record cites them to [2].
- The 54% and 87% to 68% figures measure different things (wording agreement against classification agreement): the record does not call it a before and after.
- [5], [6] and [7] are the search step's notes on what is absent, not sources.

## Sources
1. International Journal for Quality in Health Care, Smits et al., https://postprint.nivel.nl/PPpp3330.pdf
2. Same study, classification agreement
3. BMJ Quality & Safety, The problem with ‘5 whys’, https://qualitysafety.bmj.com/content/qhc/26/8/671.full.pdf
4. Eduvest, Analyzing Systemic Failures in IT Incident Management (26 post-mortems), https://eduvest.greenvest.co.id/index.php/edv/article/download/51192/4126
5. Search step note: no validated accuracy or recurrence figures
6. Search step note: no comparative evidence between methods
7. Search step note: no tested written-RCA schema
