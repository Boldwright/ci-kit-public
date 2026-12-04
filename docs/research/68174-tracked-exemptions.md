# Research Gate run 68174

**Decision it informs:** Whether Client A's ci-kit should port Boldwright's rule that every gate exemption expires within 14 days and is tracked by an auto-opened GitHub issue (Boldwright/ci-kit 1688629, research record 67056), applied to Client A's two exemption files (`ci-skips.toml`, `perf-exemptions.toml`), which today carry a reason and an expiry but no cap and no issue.
**What the PR did with it:** Ported the rule into one shared module (`scripts/exemptions.py`) used by both checks: expiry at most 14 days out, an open issue found by marker or opened by the check, a closed issue with the entry still listed fails, and every exemption prints first. No study compares time-boxed, issue-tracked exemptions with open-ended waivers, inline ignores or reviewer discretion. The closest evidence is that identified technical debt was then ignored in 27.3% of 3,598 GitHub repositories: an issue alone is passive, so the expiry is what forces a decision. The 14-day cap is Thor's policy (2026-10-29), not a studied value; the panel flagged the engine's own use of "14" as unsourced, and this record treats it as policy. The run's advice to pilot first is met by the scope: Client A's ci-kit itself lists no exemptions, so the rule bites only when an adopter re-pins.

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **68174**, 2026-10-30 04:44 UTC
- Verdict **FLAGGED**, MEDIUM confidence, panel approval 50, cost $0.0374, not revised
- Engine integrity: ok; citation check aligned (21 evidence items, 7 cited, 0 out of range); 15 of 16 figures supported, the miss being the engine's own "14-day" (a policy number, in no item)
- Sources: 8 from web retrieval (search snippets; 4 HIGH, 2 MEDIUM, 2 LOW), 13 academic (abstract level only; none read in full)
- Evidence file: `docs/research/68174.evidence.json` (items 1 to 8 verbatim; academic items 9 to 21 as title and first sentence)

## Question as asked

What does peer-reviewed and empirical research show about time-boxed exceptions to automated CI quality gates (skipped tests, waived performance regressions, deferred telemetry requirements), specifically requiring each exception to carry an expiry date of at most a few weeks and an automatically opened tracking issue, compared with open-ended waivers, inline ignore comments or reviewer discretion? Cover effects on how long exceptions persist, technical debt accumulation, gate trust and bypass behaviour, and developer friction. Include findings that contradict common advice and say plainly where the evidence is weak, contested or absent.

Context sent: informs whether and how to port a CI rule that every exemption (skip, performance, telemetry) names an auto-opened GitHub tracking issue and expires within 14 days into a second organization's shared CI kit that already has exemptions with reason, approver and expiry but no cap and no issue.

## Question as researched (neutral and scholarly framing)

What does peer-reviewed and empirical research show about time-boxed exceptions to automated CI quality gates—specifically requiring each exception to carry a short fixed expiry date and an automatically opened tracking issue—compared with open-ended waivers, inline ignore comments, and reviewer-discretion mechanisms, across effects on exception persistence duration, technical debt accumulation, gate trust and bypass behaviour, and developer friction? Studies should be named with design type and sample size where available. Findings that contradict common advice should be included, and the answer should state plainly where evidence is weak, contested, or absent. Official documentation and practitioner sources may be included but must be labeled as such.

## What the evidence says, for this decision

- No study compares the mechanisms asked about, on any of the outcomes asked about; the run says so plainly.
- Debt that was identified was then ignored in 27.3% of 3,598 repositories, and in 69.0% all debt issues came from one developer [3]: tracking alone does not drive the fix.
- Absent feedback was the most common CI configuration anti-pattern in a study of about 600,000 Travis CI configuration files [8] (LOW confidence, dated record). The run page printing every exemption first, with its issue, is the feedback.
- Quality-assurance practices correlated only weakly across 1,454 Java projects [2]: a gate by itself is not shown to improve outcomes, which is why this rule stays narrow.

## Panel and engine flags

- [figure_check] 1 figure is not in any item its sentence cites: 14 (cites [8]). It is the reader's policy value, not a finding.
- [table_fidelity] FLAGGED: every other figure traces to its item; the "14-day" figure appears in no evidence item and should be presented as a proposed parameter.
- [usefulness] FLAGGED: the opening carries the core answer, but the unsourced "14-day" could read as evidence-backed.
- [retrieval_notes] The draft cites [1], a note written by the search step, not a source.
- [direction_and_arithmetic] APPROVED. [risk] APPROVED: audit, pilot, define trust and bypass locally.

## Evidence from web retrieval

| # | Source | Confidence | What it reports | Relevance |
|---|---|---|---|---|
| 1 | Search-step note | HIGH | No direct comparison of the mechanisms was retrieved | Absence statement, not a source |
| 2 | Wiley SPE: Quality assurance in Java-based OSS ([pdf](https://onlinelibrary.wiley.com/doi/pdfdirect/10.1002/spe.3321)) | HIGH | Weak correlation among QA practices across many projects | Gates alone are not shown to move outcomes |
| 3 | arXiv: Technical Debt Management in OSS Projects on GitHub ([pdf](https://arxiv.org/pdf/2212.05537.pdf)) | HIGH | How often identified debt is then managed | Tracking alone is passive |
| 4 | Where to Document Technical Debt: Comments or Issues ([pdf](https://zenodo.org/record/5722723/files/SurveyAnswers.pdf)) | MEDIUM | Survey on comments vs issue trackers | Inline ignore vs issue, no CI outcomes |
| 5 | EMSE: Bad Practices in Continuous Integration ([pdf](https://www.ifi.uzh.ch/seal/people/vassallo/ZampettiEMSE2019.pdf)) | MEDIUM | Catalogue of CI bad practices incl. quality gates | No causal comparison |
| 6 | Characterizing Timeout Builds in CI ([link](https://rebels.cs.uwaterloo.ca/journalpaper/2024/04/08/characterizing-timeout-builds-in-continuous-integration.html)) | HIGH | Timeout builds persist and block | Not exemptions |
| 7 | IJSRMT: Performance governance framework ([link](https://ijsrmt.com/index.php/ijsrmt/article/view/1434)) | LOW | Review naming waiver governance as part of mature practice | Practitioner-level; not cited in the draft |
| 8 | RUG: CI/CD-based Technical Debt Management ([link](https://research.rug.nl/en/publications/investigating-cicd-based-technical-debt-management-in-open-source/)) | LOW | Absent feedback is the top configuration anti-pattern | Supports printing exemptions first |

## Academic search results (abstract level; HIGH means a named non-preprint venue, not that it was read)

9 IJSSIS 2025 deep-learning TD detection · 10 IEEE Software 2023 requirements on technical debt · 11 IJMST 2026 LLM code review and TD · 12 QPAIN 2026 estimating TD with ML · 13 TechDebt 2021 carrot and stick TD management · 14 SBES 2023 CI sub-practices and code quality · 15 IEMCON 2025 CodeClarity · 16 COMPSAC 2026 agent-generated tests · 17 2025 OTT quality gates (no venue) · 18 2023 SATD and static analysis (Software Quality Journal) · 19 2022 CI bad practices and quality · 20 2020 CI bad practices in closed source · 21 EMSE 2020 CI bad practices

None of 9 to 21 measures exemption expiry or issue tracking for CI gates.

## Draft as the engine returned it (verbatim; [n] is evidence item n in the tables above)

# Research Brief: Time-Boxed CI Exceptions with Automatic Tracking Issues

## Core Finding

**No peer-reviewed empirical study directly compares time-boxed exceptions with automatic tracking-issue creation against open-ended waivers, inline ignore comments, or reviewer-discretion mechanisms** [1]. The specific combination you propose—short fixed expiry plus automatic issue opening—has not been tested in the literature against the outcomes you specified (exception persistence, technical debt accumulation, gate trust, bypass behaviour, developer friction). This is a gap, not a contradiction; the absence means you cannot rely on peer-reviewed evidence to predict the comparative effect of this rule in your second organization.

## What Peer-Reviewed and Empirical Studies Show

**On technical-debt issue persistence and lifecycle:**
A GitHub-based empirical study of 3,598 repositories (2009–2020) found that after technical-debt issues were identified, 27.3% of repositories ignored the debt entirely; 31.1% had only one identified debt issue; and 69.0% of all debt issues were identified by a single developer [3]. This suggests that passive tracking alone—creating an issue without mechanisms to enforce action—does not reliably drive remediation. Whether automatic issue creation *plus* expiry dates would change this outcome remains unstudied.

**On CI quality-gate practices:**
An empirical characterization of bad practices in continuous integration (peer-reviewed, venue: Empirical Software Engineering) examined quality-gate practices but did not report a causal comparison of time-boxed exemptions with open-ended waivers [5]. A separate empirical study of 1,454 popular Java open-source GitHub projects found weak correlation among quality-assurance practices and no strong change in CI usage as projects matured, suggesting that CI practices (including gate configuration) have limited explanatory power for outcomes [2].

**On CI timeouts and build duration:**
A study of 936 CircleCI projects and 105,663 CI builds (peer-reviewed, venue: University of Waterloo) found a median timeout-build duration of 19.7 minutes versus 3.4 minutes for passing or failing builds; 64.03% of timeout builds occurred consecutively, with a median 24-hour wait before a pass or fail result [6]. This reveals that gate blocking does occur and persists, but does not isolate the effect of exception mechanisms on that persistence.

**On technical-debt documentation:**
A survey study examined whether technical-debt documentation should live in source-code comments or issue trackers [4], proposing guidelines for the choice. This touches on your "automatic issue creation" element but does not measure its effect on gate trust or developer bypass behaviour.

**On CI configuration anti-patterns:**
A large GitHub-based study of CI/CD technical-debt management (dataset: approximately 600,000 Travis CI configuration files, 50,000 supporting scripts, 3,684 pipelines containing at least one technical-debt-management tool) reported absent feedback as the most common configuration anti-pattern [8]. This implies that silent failures or unnotified exemptions are common, but does not test whether automatic issue creation would reverse this pattern.

## Contradictions to Common Advice

No contradicting findings were identified. The literature does not show that time-boxed exceptions *worsen* technical-debt accumulation or gate trust compared to open-ended waivers; it simply does not measure these mechanisms side-by-side.

## Where Evidence Is Weak, Contested, or Absent

1. **Direct comparison is entirely absent.** No study measures the comparative effect of time-boxed + automatic-issue exemptions versus any alternative (open-ended waivers, inline ignore, reviewer discretion) on any of your four outcomes [1].

2. **Persistence of exceptions is not tracked empirically.** The GitHub study of technical-debt issues [3] shows repositories ignore debt after it is identified, but does not separate exemptions (temporary, justified exceptions) from neglected debt (unmanaged longer-term problems). No study measures how often exemptions with expiry dates are renewed, extended, or allowed to lapse.

3. **Developer friction and bypass behaviour are not measured in the literature.** No peer-reviewed study quantifies the effect of exemption mechanisms on developer satisfaction, workaround adoption, or frequency of CI bypass attempts.

4. **Gate trust is not defined or measured.** The literature does not operationalize or empirically assess what "trust in quality gates" means or how exemption policy affects it.

5. **The 14-day expiry cap is not studied.** No evidence supports or refutes a 14-day (or any fixed) expiry duration.

6. **Scale and context matter but are unstated.** Your second organization's size, exemption frequency, debt remediation velocity, and developer experience level will determine whether a rule that works elsewhere transfers. The evidence does not reveal this.

## What You Can Do Now

1. **Audit your current exemption state before rule change.** Using your existing logs (exemptions with reason, approver, expiry, but no cap and no issue), measure:
   - How many current exemptions lack an issue and have indefinite or missing expiry dates
   - The median time from exemption creation to resolution or deadline
   - How often exemptions are extended or overridden
   
   This baseline will let you detect a real change after you port the rule. The GitHub study [3] shows that 27.3% of repositories abandon technical debt entirely; your audit will reveal whether your organization resembles that pattern or whether exemptions are actively managed.

2. **Implement the rule as a monitored pilot, not a mandate.** Because no peer-reviewed study supports the 14-day + automatic-issue model, treat it as a hypothesis. Roll it out to a subset of CI rules or teams first; measure exception renewal rates, issue triage time, and developer complaints. The study of CI configuration anti-patterns [8] identified absent feedback as the top failure mode—design your pilot to capture feedback (do developers open issues promptly? do maintainers respond?). If feedback does not materialize, the automatic issue creates noise without benefit.

3. **Define "gate trust" and "bypass behaviour" operationally for your context.** The literature does not measure these. Before enforcing the rule, decide: Is "gate trust" measured by exemption-request rate, build-skip rate, or developer survey? Is "bypass behaviour" detectable from your CI logs? Once defined, you can measure whether the new rule changes these metrics. The early finding that CI practices show weak correlation with outcomes [2] suggests that rule enforcement alone is insufficient; feedback loops and developer involvement matter.
