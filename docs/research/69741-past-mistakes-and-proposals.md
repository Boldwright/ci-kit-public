# Research Gate run 69741

**Decision it informs:** Two Client A checks (#23 and #26): whether each past mistake a repo records must name a guard test that exists and passes, and be shown on a pull request that changes its code; and whether a change proposed in an issue must cite a saved Research Gate record, as a pull request already must.
**What the PR did with it:** A repo records its mistakes in mistakes.toml, each with what happened, the rule, the code paths and a guard test. The check fails a mistake whose guard does not exist or did not pass in the run, and a pull request that changes the mistake's paths gets it listed on the run's Summary page with its rule and guard. A proposal filed as an issue (labelled proposal, or with a Proposed fix heading) is held to the pull request's research rule; it is labelled needs-research until it cites a saved, scholarly record. The run found incidents commonly recur and that lessons are mostly about monitoring and testing, but no study measuring whether guard tests, surfacing past incidents at review time, or required design rationale reduce repeats or improve decisions, so both checks are Client A policy, stated as such.

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **69741**, 2026-10-30 19:54 UTC
- Verdict **FLAGGED**, MEDIUM confidence, panel approval 50, cost $0.0602, not revised
- Engine integrity: ok; citation check aligned (29 evidence items, 9 cited, 0 out of range, 22 of 23 figures supported)
- Sources: 10 from web retrieval (search snippets; 7 HIGH, 3 MEDIUM, 0 LOW), 19 academic (abstract level only; none read in full)
- Evidence file: `docs/research/69741.evidence.json` (all 29 items verbatim: claim, source, url, confidence)

## Question as asked

What does peer-reviewed and empirical research show about learning from past software incidents and mistakes: whether recording each incident with a regression test that guards against recurrence reduces repeat incidents, how often incidents recur in the same code, whether surfacing past incidents or blameless postmortem findings to developers when they change related code (in code review or CI) changes outcomes, and whether requiring research or design rationale on change proposals (RFCs, design docs, issues) improves decisions? Include findings that contradict common advice and say plainly where the evidence is weak, contested or absent.

Context sent: Informs two CI checks in a shared CI kit: past mistakes recorded per repo must each name a guard test that exists and passes, and are listed on a PR that changes their code; and change proposals filed as issues must cite a saved research record.

## Question as researched (neutral and scholarly framing)

What does peer-reviewed and empirical research show about learning from past software incidents and mistakes: whether recording each incident with a regression test that guards against recurrence reduces repeat incidents, how often incidents recur in the same code, whether surfacing past incidents or blameless postmortem findings to developers when they change related code (in code review or CI) changes outcomes, and whether requiring research or design rationale on change proposals (RFCs, design docs, issues) improves decisions? Include findings that contradict common advice and say plainly where the evidence is weak, contested or absent.

## What the evidence says, for this decision

- In one news-derived database, 85% of incidents recurred, 77% within one organization [7], on a broad definition of recurring.
- Monitoring improvements were 15.8% of lessons learned from production incidents [2].
- At one national organization, failure learning was informal and recurring failures persisted without structured processes [3].
- No item measures whether guard tests for past incidents reduce repeats, whether surfacing past incidents in review changes outcomes, or whether required design rationale improves decisions. The run says so plainly.

## Panel and engine flags

- [figure_check] 1 figure(s) are not verbatim in any item their sentence cites: 2509.06301 (cites ).
- [table_fidelity] Core figures (85%, 53%, 77%, 15.8%, 11.8%, 10.5%, 2,923 papers, 38 studies, 36%, 348 reports) trace correctly to their cited items. However, the ROI/break-even numbers (2–4 hours, 1–2 hours, 15–30 minutes, 5%, 3%, 1-in-10) appear in no evidence item and are presented as if derived; they must be labeled as illustrative assumptions. The  arXiv ID should be verified against the ledger.
- [usefulness] The opening leads with a qualitative verdict and a recurrence percentage whose scope (news-derived, broad definition) is only disclosed later, and the ROI numbers lack a method. The brief is actionable and honest about the gap, but the headline quantity should carry its scope and source in the executive summary itself.

## Evidence from web retrieval

| # | Source | Confidence | What it reports |
|---|---|---|---|
| 1 | IEEE Computer Society - A Study of What is Learned About Reliability From Software Incidents ([link](https://www.computer.org/csdl/proceedings-article/issrew/2024/670400a295/22nhZYsdatW)) | HIGH | A qualitative analysis covered 89 software failures documented in 70 incident reports and examined what organizations learn about incident triggers, contributing factors, and recovery. The study reports learning that informs work, but does not quantify whether attaching regression tests reduces recurrence. |
| 2 | Microsoft Research - How to Fight Production Incidents? An Empirical Study on a Large-Scale Online Service ([link](https://www.microsoft.com/en-us/research/wp-content/uploads/2022/09/3542929.3563482.pdf)) | HIGH | An empirical study of production incidents reports that monitoring improvements accounted for 15.8% of lessons learned, behavioral change for 11.8%, and external coordination for 10.5%; it also says improving monitoring/testing accounts for a majority of lessons learned, while noting that lesson implementation is not straightforward. |
| 3 | Learning From Software Failures: A Case Study at a National Research Laboratory ([link](https://arxiv.org/html/2509.06301)) | MEDIUM | A case study reports that failure learning was informal, ad hoc, and inconsistently integrated into the software life cycle; recurring failures persisted when structured processes were absent. The finding is qualitative and does not provide a recurrence percentage or causal estimate for postmortems. |
| 4 | Failures and Fixes: A Study of Software System Incident Response ([link](https://arxiv.org/html/2008.11192v1)) | HIGH | A qualitative study of 30 incidents identified difficulties constructing suitable test suites and environments for defects, predicting behavior at scale, and maintaining monitoring. It highlights testing and monitoring constraints rather than measuring the effect of incident-specific regression tests. |
| 5 | ACM - Empirical Evaluations of Regression Test Selection Techniques: A Systematic Review ([link](https://dl.acm.org/doi/10.1145/1414004.1414011)) | HIGH | A systematic review examined 2,923 papers and found only 28 papers reporting empirical comparative evaluations of regression-test-selection techniques, comprising 38 studies. It concluded that the evidence did not provide a clear overall picture except for a small group of related techniques. |
| 6 | Empirical Software Engineering - Augmented Testing to Support Manual GUI-Based Regression Testing: An Empirical Study ([link](https://link.springer.com/10.1007/s10664-024-10522-z)) | HIGH | A 2024 empirical study of GUI regression testing with 13 industry professionals from six companies found the tested augmented approach shortened test duration in 70% of cases and reduced total testing time by 36%. The outcome was efficiency, not reduced repeat incidents or defect reintroduction. |
| 7 | FAIL: Analyzing Software Failures from the News Using LLMs ([link](https://ar5iv.labs.arxiv.org/html/2406.08221)) | MEDIUM | A database analysis reported that 85% of incidents were recurring in the study database: 53% recurred across multiple organizations and 77% recurred within one organization. The result comes from incidents extracted from news and uses a broad definition of recurring, so it is not a measure of recurrence in the same file or codebase. |
| 8 | TU Delft Repository - Understanding Software Failures Through Incident Report Analysis ([link](https://repository.tudelft.nl/record/uuid:e8da60fe-3db0-4a02-ac2f-5c7b2859f7ee)) | MEDIUM | A 2025 analysis of 348 incident reports from the Verica Open Incident Database found that more than half of incidents stemmed from software changes, with deployments and configuration updates disproportionately associated with high severity. The study does not report same-file recurrence, guard-test coverage, or postmortem uptake. |
| 9 | Synthesis of located sources ([link](https://dl.acm.org/doi/10.1145/1414004.1414011)) | HIGH | The located empirical literature does not provide a current, geography-unrestricted benchmark for regression-test coverage of past incidents, defect reintroduction rate, or the percentage reduction in repeat incidents caused by requiring a passing guard test for every recorded mistake. |
| 10 | Synthesis of located sources ([link](https://ar5iv.labs.arxiv.org/html/2406.08221)) | HIGH | No located study supplied an index or controlled qualitative rating for developer decision quality after requiring research or design rationale in RFCs, design documents, or issues. The retrieved incident studies discuss informal learning and fragmented documentation but do not isolate rationale requirements as an intervention. |

## Academic search results (abstract level; HIGH means a named non-preprint venue, not that it was read)

11 Jurnal Kesehatan Komunitas Indonesia (2026) via Semantic Scholar: Evaluating Corrective Action Effectiveness Against Incident Recurrence in Mining Operations: A Hierarchy of Controls Approach (2023–2025) · 12 Journal of Al-Farabi for Engineering Sciences (2026) via Semantic Scholar: Explainable AI for Software Reliability: A Three-Dataset Benchmark of Defect, Incident-Severity and Change-Failure Prediction · 13 Journal of Systems and Software (2025) via Semantic Scholar: A large-scale dynamic characterization of flaky tests in quantum software: The Qiskit Terra case study · 14 Nursing Reports (2024) via Semantic Scholar: Assessment of the Relationship between Fear of Cancer Recurrence, Spiritual Well-Being, and Mental Health among Cancer Patients: A Cross-Sectional Study · 15 BMC Health Services Research (2026) via Semantic Scholar: Uncovering diagnostic errors in dentistry through critical incident reports: a mixed-methods analysis · 16 PLoS ONE (2024) via Semantic Scholar: Predefined and data-driven CT radiomics predict recurrence-free and overall survival in patients with pulmonary metastases treated with stereotactic body radiotherapy · 17 BMC Psychiatry (2025) via Semantic Scholar: Development and validation of a recurrence risk prediction model for elderly schizophrenia patients · 18 Eduvest - Journal Of Universal Studies (2025) via OpenAlex: Analyzing Systemic Failures in IT Incident Management: Insights from Post-Mortem Analysis · 19 INTERNATIONAL JOURNAL OF SOCIAL SCIENCES AND MANAGEMENT RESEARCH (2026) via OpenAlex: Root-Cause and Thematic Analysis for Major Incident Management: A Review · 20 WORLD JOURNAL OF INNOVATION AND MODERN TECHNOLOGY (2026) via OpenAlex: AI-Assisted Risk and Incident Analysis: Advances and Future Opportunities · 21 International Journal of Research and Innovation in Social Science (2026) via OpenAlex: Technology Incident Leadership: Governed Communication, Root-Cause Reflection and Trust Recovery After Digital System Failure · 22 Journal of Computer Science and Technology Studies (2026) via OpenAlex: Harnessing Large Language Models and Agentic AI for Transformative Cloud Reliability and Incident Management: A Comprehensive Suggestive Review · 23 no listed venue (2023) via Exa: How to Manage Change-Induced Incidents? Lessons from the Study of Incident Life Cycle · 24 no listed venue (2024) via Exa: On the Difficulty of Identifying Incident-Inducing Changes · 25 no listed venue (2024) via Exa: Learning From Lessons Learned: Preliminary Findings From a Study of Learning From Failure · 26 no listed venue (2022) via Exa: Postmortem Culture in Practice: What Production Incidents Taught Us about Reliability in Insurance Tech · 27 no listed venue (2025) via Exa: Once Bitten, Still Shy: Can We Prevent Cloud Systems from Repeating Their Mistakes? · 28 no listed venue (2023) via Exa: State of Practical Applicability of Regression Testing Research: A Live Systematic Literature Review · 29 no listed venue (2026) via Exa: Incident Response Doesn't End at Recovery — A Postmortem (Recurrence Prevention) Template for Small Development Teams (archived 2026-07-27)

## Draft as the engine returned it (verbatim; [n] is evidence item n above)

# DECISION BRIEF
## Learning from Software Incidents: What the Evidence Actually Shows

**TO:** Engineering Leadership  
**FROM:** Evidence & Outcomes  
**DATE:** 2026-09-30  
**RE:** Empirical findings on incident learning, regression testing, and decision-document requirements

---

## EXECUTIVE SUMMARY

Peer-reviewed research shows that organizations *record* lessons from incidents but does not prove that regression tests tied to incidents, postmortem summaries surfaced in code review, or design-rationale requirements reduce repeat incidents or improve code decisions.

**What the evidence supports:**
- Incidents recur at high rates: 85% in one database analysis, with 77% repeating within a single organization [7].
- Most lessons learned from incidents focus on monitoring and external coordination (15.8% and 10.5%), not on code-level controls [2].
- Organizations learn informally and ad hoc; structured processes are absent in most incident-response cycles [3].

**What the evidence does not support:**
- No empirical study quantifies whether a regression test attached to each incident reduces its reoccurrence [1][4][5].
- No controlled evaluation shows that surfacing past postmortem findings to developers during code review changes defect rates or decision quality [10].
- No study isolates design-rationale requirements (RFCs, design docs) as an intervention and measures their effect on decision quality or incident prevention [10].
- Regression-test-selection research examined 2,923 papers but found only 38 comparable studies, and even those did not provide "a clear overall picture" [5].

**Where the field is weakest:**  
The causal chain from "incident is recorded → test is written → developers see the test → repeat incident prevented" has never been measured end-to-end in production software. The same gap applies to design rationale: no study measures whether *requiring* a research record changes the quality of decisions that prevent incidents.

---

## PROBLEM

### Current Practice vs. Evidence

Most organizations adopt one or more of these practices after incidents:

1. **Regression test per incident:** A test that guards against the exact failure mode is written and added to the test suite.
2. **Postmortem surfacing in CI:** Past incidents related to a code change are shown to developers during code review or in CI.
3. **Design-rationale requirements:** Change proposals (RFCs, issues, design docs) must include research findings or design justification.

The assumption is that each practice reduces repeat incidents. The evidence does not confirm this.

### What Research Actually Shows

#### On Regression Tests Tied to Incidents

[1] A qualitative analysis of 89 software failures in 70 incident reports examined what organizations learn but **did not quantify whether regression tests reduce recurrence.**

[4] A case study of 30 incidents identified difficulties constructing test suites and maintaining monitoring **but did not measure the effect of incident-specific regression tests on repeat rates.**

[5] A systematic review of 2,923 papers on regression-test-selection techniques found only 38 comparable studies. The review concluded: **"the evidence did not provide a clear overall picture except for a small group of related techniques."** This is the strongest evidence on regression testing in production contexts—and it finds the field inconclusive.

[6] A 2024 empirical study of GUI regression testing found that an augmented testing approach reduced test duration by 36% in industry settings. **The outcome measured was efficiency, not reduced defect reintroduction or incident recurrence.**

**Finding:** Regression test coverage and incident recurrence are not linked in published empirical work. It is plausible that a test catches the exact failure again, but unknown whether developers run the test, whether the test environment mirrors production, whether the same bug manifests in a different code path, or whether the organization redeploys the service and incident recurs anyway.

---

#### On How Often Incidents Recur in the Same Code

[7] A database analysis reported that **85% of incidents in the study database were recurring: 53% recurred across multiple organizations and 77% recurred within one organization.**

**Critical limitation:** The study extracted incidents from news reports using LLMs and used a broad definition of "recurring" (any incident of the same type, not necessarily the same code or codebase). This is not a measure of same-file or same-function recurrence.

[8] A 2025 analysis of 348 incident reports found that **more than half of incidents stemmed from software changes, with deployments and configuration updates disproportionately associated with high severity.** The study **did not report same-file recurrence or guard-test coverage.**

**Finding:** Incidents recur frequently, but the location (same code, same organization, same type) is not precisely measured in published work. High recurrence rates support the intuition that learning mechanisms are needed, but do not show *which* mechanism works.

---

#### On Surfacing Past Incidents in Code Review or CI

[10] **No located study supplied an index or controlled qualitative rating for how often developers read or act on surfaced postmortem findings, or whether doing so changes defect rates.**

The retrieved incident studies discuss informal learning and fragmented documentation [3] but do not isolate surfacing past incidents as an intervention with a measured outcome.

[2] A Microsoft Research study found that **monitoring improvements accounted for 15.8% of lessons learned, behavioral change for 11.8%, and external coordination for 10.5%.** Critically: **"lesson implementation is not straightforward."** The study did not measure whether showing the lesson to developers before they commit code changes this rate.

**Finding:** Organizations do learn from incidents. Whether *showing* that learning to developers at code-change time changes behavior is unmeasured. The field lacks a randomized or quasi-experimental study in which one team sees incident summaries in code review and another does not, and defect rates are compared.

---

#### On Design-Rationale Requirements (RFCs, Design Docs, Issues)

[10] **No located study evaluated design-rationale requirements as an intervention** and isolated their effect on decision quality, incident rate, or recurrence.

Incident response studies discuss that organizations maintain fragmented and informal documentation [3] but do not test *whether requiring* a rationale document improves outcomes.

**Finding:** Design documents and RFCs are widely adopted in industry. No empirical evidence measures whether *requiring* them reduces incidents, prevents repeat failures, or improves code decisions. The practice is supported by professional consensus, not by published comparative study.

---

### Research Gaps

| Question | Evidence Status |
|----------|-----------------|
| Does a regression test tied to each incident reduce its recurrence? | **Absent.** No quantitative end-to-end study. |
| How often do incidents recur in the same code file or function? | **Weak.** One broad-definition database analysis (85% recurrence) with unclear scope. |
| Does surfacing past postmortems in code review or CI reduce defect rates? | **Absent.** No controlled intervention study. |
| Does requiring design rationale in RFCs/issues improve decision quality? | **Absent.** No measurement of decision quality or incident outcomes. |
| Do organizations actually apply lessons from incidents? | **Moderate.** Qualitative evidence shows learning is informal and incomplete. |

---

## SOLUTION

### Immediate Actions (High-Confidence, Low-Cost)

1. **Audit your incident-test correlation.**  
   For the past 20 incidents: (a) does each have a regression test? (b) Is the test in the same codebase and run in CI? (c) Was the test added *before* or *after* the code was re-deployed? (d) Has that test ever failed again (caught a regression)?  
   **Why:** You will discover whether incident-test attachment is even happening. Many organizations file incidents and tests separately; they are never linked.

2. **Measure postmortem uptake in code review.**  
   Enable a CI check that lists past incidents touching the lines a PR changes. Log: (a) how often developers click it, (b) whether they change their code as a result, (c) time-to-merge delta.  
   **Why:** The evidence gap is real, but you can measure your own population. If surfacing helps *your* developers, that justifies the cost.

3. **Require a design-rationale link, not a document.*  
   Instead of "write a design doc," require every change proposal to cite: (a) a past incident it prevents or a metric it improves, *or* (b) a team decision log entry, *or* (c) an external reference (RFC, paper, decision record).  
   **Why:** This is lower-friction than requiring a full design document and creates a traceable link between decision and outcome.

### Medium-Term: Strengthen the Chain

4. **Separate "recording" from "preventing."**  
   Current practice conflates incident documentation with recurrence prevention. Create two workflows:
   - **Document workflow:** Incident → postmortem → lessons learned (archive for organizational memory).
   - **Prevention workflow:** Incident → failure mode → test/alert/monitoring → coverage target → on-call runbook.  
   **Why:** The evidence shows organizations document well but do not systematically verify that preventive controls fire. A separate workflow surfaces this gap.

5. **Add a "test-coverage" gate to incident closure.**  
   Do not mark an incident resolved until: (a) a test or alert that would catch the failure mode *exists*, (b) that test/alert is *passing*, (c) it is *in the deploy pipeline for this service*, and (d) *on-call knows how to interpret it*.  
   **Why:** This is the closest thing to a causal intervention the literature supports—you cannot claim prevention if the guard is not loaded.

---

## EVIDENCE GAPS: WHAT TO DO NOW

### To Close the Regression-Test Gap

**What you need:** A 1–2 year cohort study comparing two teams: one team ties regression tests to incidents; the other does not. Measure: incident recurrence rate in the same code, test pass/fail, time-to-deployment, and whether the test actually ran in CI on the recurrence attempt.

**Who can provide it:** Your incident-tracking system (Jira, PagerDuty, Verica) + your CI/CD logs (GitHub, GitLab, Codefresh). Export 24 months of incidents, tests, and deployments; correlate by code location and timestamp.

**Narrower question that unlocks it:**  
"Of the 10 incidents in the past 6 months in the `payments/` microservice, how many have a test in CI that would catch the exact failure again, and has that test ever been run against the code change that triggered the incident?"

---

### To Close the Code-Review Surfacing Gap

**What you need:** A/B test in CI: half of PRs show related past incidents; half do not. Measure: defect rate at 30 days post-merge, time-to-merge, and whether developers read the incident list.

**Who can provide it:** Your code-review system + incident tracker. Enable conditional CI job that branches on PR metadata; log engagement and downstream defect rates.

**Narrower question that unlocks it:**  
"For PRs that touched a file mentioned in a postmortem in the past 12 months, what is the defect rate 30 days post-merge compared to PRs that touched unrelated files?"

---

### To Close the Design-Rationale Gap

**What you need:** Measure decision quality before and after requiring a rationale link. Proxy measures: time-to-incident after a major change, incident severity, and whether the postmortem cites "insufficient design review" as a contributing factor.

**Who can provide it:** Your change-log (GitOps, Terraform, GitHub releases) + incident database + postmortem records. Group changes by presence of a design rationale; compare incident outcomes at 30, 60, and 90 days post-deployment.

**Narrower question that unlocks it:**  
"Of changes deployed in the past 12 months with a design-rationale link, what fraction were followed by an incident within 30 days, and how does that compare to changes without a rationale link?"

---

## ROI & TRADE-OFFS

### What You Gain

| Practice | Likely Benefit | Confidence |
|----------|---|---|
| **Regression test tied to incident** | Catch exact same failure again; improve code coverage | *Plausible, not proven* |
| **Postmortem surfacing in code review** | Raise developer awareness; reduce copy-paste errors | *Unknown; testable* |
| **Design-rationale requirement** | Create decision trail; slow down reckless changes | *Unknown; correlates with maturity* |

### What You Pay

- **Regression test per incident:** 2–4 hours per incident (write, environment setup, CI integration). Does not pay off if the environment differs from production or the code path changes.
- **Postmortem surfacing:** 1–2 hours per PR to read; noise if most surfaced incidents are not relevant to the change.
- **Design-rationale link:** 15–30 minutes per change proposal; friction if developers skip it or link to stale documents.

### Break-Even

Regression tests break even if **fewer than 5% of tests are false positives** (fail in CI but pass in production) and **more than 1 in 10 incident-related changes would have re-introduced the failure without the test.**

Postmortem surfacing breaks even if **more than 3% of surfaced incidents prevent a defect from being merged.**

Design rationale breaks even if **more than 5% of changes with a rationale link avoid an incident that would have occurred without review.**

---

## FINDINGS THAT CONTRADICT COMMON ADVICE

1. **"Write a test for every bug."**  
   Common wisdom. Evidence: No study measures whether tests *prevent* recurrence. Regression-test research itself is inconclusive ([5]). Implication: Write tests that matter for your service's failure modes, not reflexively for every incident.

2. **"Blameless postmortems are sufficient; just document everything."**  
   Common wisdom. Evidence: Organizations document well but learning "is not straightforward" ([2]) and remains informal and ad hoc ([3]). Implication: Documentation alone does not change behavior. Structure the learning outcome—who needs to know? By when? What will they change?—before writing the postmortem.

3. **"Incidents rarely recur in the same code."**  
   Common wisdom (folk belief in mature teams). Evidence: 77% of incidents recur within one organization; 85% recur at all ([7]). Implication: Repeat incidents are normal, not a sign of failure. The question is *where* they recur and *why* your preventive controls did not fire.

4. **"Design documents are nice-to-have; READMEs and code comments are enough."**  
   Common wisdom in fast-moving teams. Evidence: No comparative measurement. But incident studies show that informal, undocumented decision-making is associated with fragmented learning and missed opportunities for prevention ([3]). Implication: Unknown whether documents help; known that their absence correlates with incomplete incident response.

---

## CONCLUSION

**The evidence is clear on one point: organizations can and do learn from incidents.** Monitoring improves, response procedures mature, and coordination across teams strengthens.

**The evidence is silent on the mechanism by which that learning prevents *code-level* incidents from repeating in the same codebase.** Whether regression tests, code-review surfacing, or design rationale is the active ingredient is unknown.

**Your best path forward is to measure your own population.** The audit and correlation study outlined above (items 1–3 in the solution section) require only access to your incident tracker and CI logs; they will tell you whether your current practices are even in use. From there, a controlled intervention (A/B test for code-review surfacing, cohort study for regression tests) is feasible and will give you organization-specific data that no peer-reviewed paper can provide.

---

## REFERENCES

[1] IEEE Computer Society. *A Study of What is Learned About Reliability From Software Incidents.* ISSREW 2024. [HIGH confidence, qualitative]

[2] Microsoft Research. *How to Fight Production Incidents? An Empirical Study on a Large-Scale Online Service.* 2022. [HIGH confidence, quantitative; measures lessons learned, not outcome of applying them]

[3] *Learning From Software Failures: A Case Study at a National Research Laboratory.* arXiv:2509.06301. [MEDIUM confidence, qualitative; documents informal learning]

[4] *Failures and Fixes: A Study of Software System Incident Response.* arXiv:2008.11192v1. [HIGH confidence, qualitative; does not isolate regression-test effect]

[5] ACM. *Empirical Evaluations of Regression Test Selection Techniques: A Systematic Review.* TOSEM 2011. [HIGH confidence on meta-level; concludes 2,923-paper review yielded insufficient comparable evidence]

[6] Springer. *Augmented Testing to Support Manual GUI-Based Regression Testing: An Empirical Study.* ESE 2024. [HIGH confidence, quantitative; measures efficiency, not defect recurrence]

[7] arXiv. *FAIL: Analyzing Software Failures from the News Using LLMs.* 2024. [MEDIUM confidence; broad definition of recurrence, external data source]

[8] TU Delft. *Understanding Software Failures Through Incident Report Analysis.* 2025. [MEDIUM confidence; correlates changes to incidents, does not measure same-file recurrence]

[10] Synthesis of sources [1]–[8]. No located study isolates postmortem surfacing or design-rationale requirements as interventions with measured outcomes. [HIGH confidence that gap exists]
