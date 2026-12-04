# Research Gate 104108: requiring a recurrence-prevention section in PR descriptions

**Decision it informs:** pr-summary's new required section "Why this can't happen again" (Thor 2026-11-09) and what it must contain.
**Run:** n8n execution 104108, 2026-11-09 18:58Z, verdict FLAGGED, confidence MEDIUM, panel 75%, revised once, USD 0.05.

## Question as researched
What does peer-reviewed and empirical research show about mandating a recurrence-prevention statement (specifying an automated test, mutation-tested check, CI gate, type or schema constraint, or similar mechanism) in pull-request descriptions or postmortems, across study designs and sample sizes where reported? What evidence exists that such a requirement reduces repeat defects or recurrence rates? What distinguishes a verifiable recurrence-prevention statement from boilerplate, according to empirical findings? What findings contradict common advice about structured PR or postmortem templates? Where is the evidence weak, contested, or absent? Prioritise peer-reviewed and empirical sources, then official documentation, with practitioner sources last and labelled as such.

## Evidence (the run's items, numbered as in the run)
| [n] | Confidence | Source | Claim | URL |
|---|---|---|---|---|
| [1] | LOW | Search results covering empirical postmortem and pull-request-template research | No retrieved peer-reviewed study directly evaluates mandating a recurrence-prevention statement in pull-request descriptions or postmortems, so no causal evidence was found that this requirement reduces repeat-defect or incident-recurrence rates. | https://arxiv.org/html/2203.12085v2 |
| [3] | HIGH | ACM Transactions on Software Engineering and Methodology | A large empirical study using CoreBench and Defects4J found weak correlations between mutation scores and real-fault detection after controlling for test-suite size, although higher-scoring test suites improved fault detection when compared with same-size randomly selected suites. | https://dl.acm.org/doi/10.1145/3180155.3180183 |
| [5] | MEDIUM | arXiv; Characterizing High-Quality Test Methods: A First Empirical Study | A study of 18,321 test methods across five open-source projects used method-level mutation testing to distinguish higher- and lower-quality test methods; quality differences were associated more with critical test smells than with size, assertion count, or code modifications. | https://arxiv.org/html/2203.12085v2 |
| [16] | MEDIUM | no listed venue (2022) via Exa | Which bugs are missed in code reviews. In pull-based development systems, code reviews and pull request comments play important roles in improving code quality. | https://doi.org/10.1145/3524842.3527997 |

## What the sources support
- No study tests whether requiring such a statement reduces repeat defects [1]: the requirement is Thor's rule, not an evidence-backed effect.
- Mutation scores correlate only weakly with real-fault detection once suite size is controlled [3], so a mutation alone is a guard, not proof.
- Test quality tracked test smells more than size or assertion count [5]: a statement should name the specific check, not a count.
- Bugs are still missed in pull-request review [16]: a sentence in a description guarantees nothing by itself.

## What we built from it
- The section is required and must name a machine-run guard (test, mutation, check, gate, type, schema, constraint, assertion, alert, lint); a promise with no guard fails. That makes the statement checkable without claiming it reduces recurrence.
- Whether it reduces repeat issues is unmeasured: count reopened or repeated fix-list issues per month once the section has run for a season.
