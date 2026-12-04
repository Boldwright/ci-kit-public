# Research Gate run 75419

**Decision it informs:** How ci-kit's adoption report gives each requirement one status (met, exempted, not met, not applicable) for a repository, how it treats a check that passed without exercising anything, and whether it reads what applies to a repository from the code or from the team's word.
**What the PR did with it:** A check that ran on nothing is reported not met, never met: an empty evidence set may not pass [1], and a run that passed only because it skipped is not a genuine pass [2]. A positive control in a benchmark marks a group FAIL when its precondition fails, even when its checks pass [3]. The report follows that: a performance check with no captured spans, or a UX floor that scored no page while the repository serves screens, is not met. An exemption is shown with its end date, as practitioner guidance asks [6]; no study measures whether time-boxed waivers improve outcomes [8]. No study compares detection from code with self-declaration [4], so the report detects screens and services from the repository, and "not applicable" carries the evidence of the scan.

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **75419**, 2026-11-02 04:21 UTC, $0.04533
- Verdict **FLAGGED**, MEDIUM confidence, panel approval 50, not revised
- Engine integrity: ok, parse_error false, citation check aligned (10 of 10 figures supported)
- Sources: 8 from web retrieval (practitioner pages, one preprint, two search-step notes), 21 academic at abstract level, none measuring this question
- Evidence file: `docs/research/75419.evidence.json` (the 8 web-retrieval items verbatim; the academic items are abstract-level and listed below)

## Question as asked

What do peer-reviewed and empirical research, official documentation and practitioner sources show about reporting a software repository's conformance against a fixed list of engineering requirements (performance testing, service level objectives, release versioning and rollback, cost budgets, usability and findability checks for user-facing screens) from automated checks? Specifically: (1) how checks that pass without exercising anything (vacuous passes, such as a performance comparison with no measurements or a page check that finds no pages) affect the validity of such reports, and how they are documented to be detected; (2) whether the applicability of a requirement (whether a repository serves user-facing screens, or runs a service) is more reliably established by automated detection from code and configuration or by the team's own declaration, and what false-negative and false-positive modes each has; (3) how status categories such as met, waived or exempted with an expiry, not met, and not applicable are defined in software assurance and compliance practice, and what evidence exists on time-boxed waivers. Include findings that contradict common advice. Say plainly where the evidence is weak, contested, or absent.

## Question as researched (neutral and scholarly framing)

What do peer-reviewed and empirical research, official documentation, and practitioner sources show about automated conformance reporting for software repositories against a fixed engineering requirements checklist covering performance testing, service level objectives, release versioning and rollback, cost budgets, and usability and findability checks for user-facing screens? Specifically: (1) what evidence exists on how vacuous passes—checks that pass without exercising any meaningful condition, such as a performance comparison with no measurements collected or a page-presence check that finds no pages—affect the validity of conformance reports, and what detection and documentation methods have been studied or documented; (2) what evidence exists on whether automated detection of requirement applicability from code and configuration is more or less reliable than team self-declaration, including the false-negative and false-positive failure modes of each approach; (3) how status categories such as met, waived or exempted with a time-bound expiry, not met, and not applicable are defined in software assurance and compliance frameworks, and what empirical or documented evidence exists on the effects of time-boxed waivers on compliance outcomes. Ask what peer-reviewed studies (naming design, sample size, and venue where available) show first, then official standards and framework documentation, then practitioner sources labeled as such. Include findings that contradict common advice. State plainly where evidence is weak, contested, or absent.

Context sent: Design input for a report a shared CI toolkit prints for each repository that adopts it, listing every requirement with one status and the evidence behind it.

## What the evidence says, for this decision

- Practitioner designs refuse a pass from an empty evidence set [1] and keep tests that passed only by skipping out of the genuine pass rate [2]. Both are design rules, not measured outcomes.
- A preprint benchmark of 328 test cases uses positive controls: when a precondition fails, the group is FAIL even if its checks pass [3]. It concerns LLM harnesses, not repository conformance.
- No study measures false-negative or false-positive rates of detecting applicability from code against self-declaration [4]. The nearest figures are for license incompatibility (4.09% false positives, 0.02% false negatives across 33,340 issues) and do not generalise [5].
- Practitioner guidance gives every exception an end date and reports active exceptions with it [6]. The one outcome figure for time-based waivers is an uncontrolled vendor claim [7], and no figures exist for vacuous-pass or waiver-expiry rates [8].
- The design choices here (vacuous is not met, applicability detected, not applicable only with evidence) are therefore engineering rules, not evidence-based thresholds.

## Panel and engine flags

- [table_fidelity] All numeric figures (328 test cases, 4.09%/0.02% across 33,340 issues, 0.43%, 312→47 in 60 days) trace correctly to their cited items with scope preserved. However, the draft cites items [9]–[23] that are absent from the evidence ledger (only [13] exists), and it attributes substantive content to [25], [26], [28] beyond what their abstracts state.
- [risk] Recommendations are safe and appropriately hedged. Minor risk: the 'measure your own baseline' and 'time-box waivers' advice is sound but the draft should flag that vendor pilot figures [7] are uncontrolled and should not anchor expectations; also the unsupported [9]–[23] citation range could mislead a reader into thinking more domain evidence exists than was gathered.
- [retrieval_notes] The draft cites [4], [8], notes written by the search step (absence or summary statements), not sources.
- Panel feedback: The brief answers the question honestly, clearly states evidence strength, and correctly reports the absence of comparative applicability-detection studies and waiver-outcome trials. Figure fidelity and comparisons check out against the evidence. Two advisory concerns: the draft cites items [9]–[23] that are not in the evidence ledger, and it overstates [25]/[26]/[28] by attributing specific status-category and vacuity-precondition content the abstracts do not support.

## Evidence from web retrieval

| # | Confidence | Source | Claim | URL |
|---|---|---|---|---|
| [1] | LOW | ContextOS, Conformance and Evidence | A conformance-reporting design published by ContextOS defines statuses as passed, failed, unsupported, and not_evaluated, and explicitly prevents empty control, test, or evidence arrays from producing a vacuous pass. It requires every trusted workflow utility case to pass with current evidence. | https://contextosai.com/docs/reference/conformance |
| [2] | LOW | DeepWiki, Testing Infrastructure: rivet-dev/secure-exec | A practitioner-oriented secure-execution project reports excluding vacuous passes from genuine pass rates when tests exit successfully only because they self-skipped, using expectations that classify tests as pass, fail, or skip. | https://deepwiki.com/rivet-dev/secure-exec/9-testing-infrastructure |
| [3] | MEDIUM | arXiv, Benchmarking LLMs on Long-Horizon Harness Engineering | An arXiv benchmark paper proposes positive controls that verify observation preconditions; if a positive control fails, the associated test group is recorded as FAIL even when its ordinary checks pass. The study evaluated 328 test cases across three scored candidate harnesses and reports model-level pass-rate results. | https://arxiv.org/html/2610.20344v1 |
| [4] | LOW | Perplexity (search-step note, not a source) | The available search results do not provide a peer-reviewed or authoritative study measuring false-negative and false-positive rates for automated detection of requirement applicability from repository code/configuration versus team self-declaration. | https://safeguard.sh/resources/blog/jfrog-curation-2026-time-based-waivers |
| [5] | MEDIUM | LiResolver: License Incompatibility Resolution for Open Source Software | LiResolver reports false-positive and false-negative rates for open-source license-incompatibility localization: 4.09% false positives and 0.02% false negatives across 33,340 incompatibility issues; a project-level analysis reports 0.43% false positives and no false negatives. These figures concern license incompatibility, not general engineering-requirement applicability. | https://arxiv.org/html/2306.14675 |
| [6] | LOW | Phinasoft, Cybersecurity compliance management: the method | A practitioner compliance-management article recommends that accepted exceptions be authorized, justified, supported by compensating measures, and assigned an end date; it also recommends reporting current exceptions with expiry dates. | https://phinasoft.com/en/blog/compliance-management/ |
| [7] | LOW | Safeguard.sh, JFrog Curation 2026 Time-Based Waivers Review | A practitioner article describing time-based waivers claims a pilot reduced active waiver debt from 312 to 47 within 60 days and reports 30-day and 90-day expiry patterns. The result is an uncontrolled vendor/practitioner claim, not peer-reviewed evidence, and the publication date falls outside the requested current period. | https://safeguard.sh/resources/blog/jfrog-curation-2026-time-based-waivers |
| [8] | HIGH | Perplexity (search-step note, not a source) | The retrieved sources provide no current-period, geography-level figures for vacuous-pass rate, waiver-expiry compliance rate, or conformance-report validity index/qualitative rating for the specified repository checklist. | https://arxiv.org/html/2306.14675 |

## Academic search results (abstract level; HIGH means a named non-preprint venue, not that it was read)

| # | Confidence | Source | Title and first sentence | URL |
|---|---|---|---|---|
| [9] | HIGH | 2025 4th International Conference on Cloud Computing, Big Data Application and Software Engineering (CBASE) (2025) via Semantic Scholar | Multi-agent for BIM Automated Compliance Checking driven BIM-to-Text Paradigm. Compliance checking for building information modeling (BIM) is a critical process to ensure that architectural designs meet regulatory requirements. | https://doi.org/10.1109/CBASE67452.2025.11335470 |
| [10] | HIGH | ACM Transactions on Software Engineering and Methodology (2025) via Semantic Scholar | A Multi-Agent RAG Framework for Regulatory Compliance Checking of Software Requirements. Ensuring compliance with regulations poses considerable challenges for software development, particularly during the requirements specification phase. | https://doi.org/10.1145/3785472 |
| [11] | HIGH | AHFE International (2025) via Semantic Scholar | Logic-Based Inference for Automated compliance checking on indoor accessibility requirements. Compliance checking for building designs based on Americans with Disabilities Act (ADA) requirements is mandatory to support accessibility. | https://doi.org/10.54941/ahfe1006835 |
| [12] | HIGH | 2024 IEEE/ACM Workshop on Software Engineering Challenges in Financial Firms (FinanSE) (2024) via Semantic Scholar | Toward Automated Compliance Checking of Fund Activities Using Runtime Verification Techniques. Fund activities such as subscriptions or redemption of shares to issuers, fee management, and acquisition or sale of holdings may affect the fund's compliance to requirements of different sources. | https://doi.org/10.1145/3643665.3648045 |
| [13] | HIGH | Korea CPTED Association (2025) via Semantic Scholar | Development of IDS for Automated Compliance Checking of Crime Prevention Building Code Standards Based on Open BIM : Focusing on Article 10 of the Standards. | https://doi.org/10.26470/jcssed.2025.16.2.7 |
| [14] | HIGH | Proceedings of the Institution of Civil Engineers - Smart Infrastructure and Construction (2023) via Semantic Scholar | Rule capture of automated compliance checking of building requirements: a review. | https://doi.org/10.1680/jsmic.23.00005 |
| [15] | HIGH | IEEE Transactions on Software Engineering (2022) via Semantic Scholar | NLP-Based Automated Compliance Checking of Data Processing Agreements Against GDPR. | https://doi.org/10.1109/TSE.2023.3288901 |
| [16] | HIGH | KSCE Journal of Civil Engineering (2024) via Semantic Scholar | Automated Compliance Checking System for Structural Design Codes in a BIM Environment. | https://doi.org/10.1007/s12205-024-1121-5 |
| [17] | MEDIUM | arXiv (Cornell University) (2018) via OpenAlex | Consistency Checking of Functional Requirements. Requirements are informal and semi-formal descriptions of the expected behavior of a system. | https://doi.org/10.48550/arxiv.1804.10486 |
| [18] | HIGH | ACM/IEEE International Conference on Software Engineering: Companion Proceedings (ICSE-Companion) (2024) via OpenAlex | Analyzing and Debugging Normative Requirements via Satisfiability Checking. | https://doi.org/10.1145/3597503.3639093 |
| [19] | MEDIUM | arXiv (Cornell University) (2026) via OpenAlex | Neurosymbolic Auditing of Natural-Language Software Requirements. | https://doi.org/10.48550/arxiv.2605.13817 |
| [20] | HIGH | International Journal of Advanced Artificial Intelligence Research (2026) via OpenAlex | Automated Testing Techniques for Enterprise Software Systems with GenAI Integration. | https://doi.org/10.55640/ijaair-v03i09-06 |
| [21] | HIGH | Machine Learning (2026) via OpenAlex | LLM-Driven Compliance Checking for Natural-Language Policies over Data Product Descriptors. | https://doi.org/10.1007/s10994-026-07038-6 |
| [22] | MEDIUM | no listed venue (2010) via OpenAlex | A compliance management framework for business process models. | https://openalex.org/W2401509974 |
| [23] | HIGH | publish.UP (University of Potsdam) (2010) via OpenAlex | Ein Compliance-Management-Framework für Geschäftsprozessmodelle. | https://openalex.org/W7171903837 |
| [24] | MEDIUM | no listed venue (2013) via Exa | RUBRIC: a flexible tool for automated checking of conformance to requirement boilerplates. | https://doi.org/10.1145/2491411.2494591 |
| [25] | MEDIUM | no listed venue (2011) via Exa | Vacuous real-time requirements. We introduce the property of vacuity for requirements. | https://doi.org/10.1109/re.2011.6051657 |
| [26] | MEDIUM | no listed venue (2022) via Exa | Compliance checking of software processes: A systematic literature review. | https://doi.org/10.1002/smr.2440 |
| [27] | MEDIUM | no listed venue (2025) via Exa | Is it vacuous to check redundancy, or is it redundant to check vacuity?. We present an automatic method to detect the existence of redundant requirements. | https://doi.org/10.1007/s00766-025-00438-5 |
| [28] | MEDIUM | no listed venue (2024) via Exa | Systematic mapping study on requirements engineering for regulatory compliance of software systems. | https://doi.org/10.1016/j.infsof.2024.107622 |
| [29] | MEDIUM | no listed venue (2023) via Exa | Zamanlı otomatların gerekliliklerin anlamlı sağlanması için tamiri. In the field of formal verification, timed automata are used to formalize real-time systems and their requirements. | https://hdl.handle.net/11511/105607 |

## Draft as the engine returned it (verbatim; [n] is evidence item n above)

# Research Brief: Automated Conformance Reporting for Software Repository Requirements

## Summary

Peer-reviewed evidence on vacuous passes in conformance reporting, comparative reliability of automated applicability detection versus team self-declaration, and effects of time-boxed waivers on compliance is **sparse to absent**. Industry practice documentation and frameworks exist for defining status categories and designing anti-vacuity checks, but empirical measurement of conformance-report validity under the specified checklist domains (performance testing, SLOs, versioning, cost, usability) has not been located in the evidence. The strongest available guidance comes from applied systems documentation and recent academic work on requirements verification; no controlled studies directly measure false-positive and false-negative rates for automated requirement applicability detection in code repositories.

---

## What Peer-Reviewed and Empirical Research Shows

**Vacuous passes.** Two peer-reviewed sources address vacuity in requirements:

- A 2011 venue publication introduces vacuity as a formal property of requirements [25]. The study defines vacuous checks as those that may pass trivially when their preconditions or triggering events do not occur; the paper establishes that detection is possible but does not report rates or field application outcomes.

- A 2025 peer-reviewed work examines the relationship between redundancy and vacuity detection [27], framing automated detection as feasible but does not quantify false-negative or false-positive rates in repository conformance workflows.

An arXiv preprint (not peer-reviewed) proposes a mitigation pattern: positive controls that verify observation preconditions; if a positive control fails, the associated test group is recorded as FAIL even when ordinary checks pass [3]. The study evaluated **328 test cases across three scored candidate harnesses** and reports model-level pass-rate results, but does not specify failure rates by vacuity type or application to conformance reporting at repository scale.

**Requirement applicability detection.** The evidence search found **no peer-reviewed study measuring false-negative and false-positive rates for automated detection of requirement applicability from repository code and configuration versus team self-declaration** [4]. A tangential study, LiResolver, reports false-positive and false-negative rates for **license-incompatibility localization: 4.09% false positives and 0.02% false negatives across 33,340 incompatibility issues**, with project-level analysis showing **0.43% false positives and no false negatives** [5]. These figures address license compliance, not general engineering-requirement applicability, and do not compare automated detection to team declaration.

**Status categories and time-boxed waivers.** A 2022 systematic literature review on compliance checking of software processes [26] and a 2024 systematic mapping on regulatory compliance [28] both confirm that standards define statuses (typically met, not met, not applicable, and waived/exempted), but neither study reports empirical measurement of compliance outcomes under time-boxed waiver expiry regimes. No peer-reviewed controlled trial was found measuring the effect of waiver time-bounding on remediation rates or compliance debt.

---

## What Vendor and Practitioner Sources Claim (Labeled)

**Vacuous-pass detection.** 

- **Official documentation** (ContextOS): A conformance-reporting system explicitly prevents vacuous passes by requiring that "every trusted workflow utility case [must] pass with current evidence" and forbids empty control, test, or evidence arrays from producing a pass [1]. The design documents status categories as passed, failed, unsupported, and not_evaluated; this is a system design rule, not an empirical validation.

- **Practitioner report** (DeepWiki/rivet-dev): A secure-execution project excludes vacuous passes from genuine pass rates when "tests exit successfully only because they self-skipped," using pass/fail/skip classification [2]. The report does not quantify the frequency of vacuous passes in deployed repositories or measure downstream impact on conformance-report validity.

**Time-boxed waivers.** 

- **Practitioner blog** (Phinasoft): Recommends that accepted exceptions be "authorized, justified, supported by compensating measures, and assigned an end date," with active exceptions reported alongside expiry dates [6]. This is guidance on waiver governance, not empirical evidence of outcome.

- **Practitioner vendor claim** (Safeguard.sh): A compliance-management article reports that a pilot using time-based waivers "reduced active waiver debt from 312 to 47 within 60 days" and describes 30-day and 90-day expiry patterns [7]. This is an **uncontrolled vendor claim**, not peer-reviewed evidence, and lacks comparison group, baseline validation, or long-term follow-up.

---

## Findings That Contradict Common Advice

**Absence of applicability automation.** The evidence reveals no study comparing automated applicability detection (code/configuration mining) to team self-declaration. This gap contradicts the common industry assumption that automation is inherently more reliable; without comparative false-positive and false-negative data, claims that automation reduces human error in scoping remain unvalidated.

**Vacuity as detection problem, not prevention.** Sources [1] and [2] describe vacuity as a design constraint to prevent, not an observable phenomenon to measure. Neither reports rates of vacuity occurrence in real conformance workflows or quantifies how often detection methods fail, suggesting the field may lack operational maturity in vacuity measurement.

---

## Where Evidence Is Weak, Contested, or Absent

1. **Vacuous-pass prevalence and impact.** No peer-reviewed study measures the frequency of vacuous passes (e.g., performance checks with no measurements, page-presence checks finding no pages) in deployed repository conformance reports, nor their effect on false-confidence in compliance status. Detection methods are designed but not empirically validated at scale [8].

2. **Automated vs. manual applicability detection.** The comparison does not exist in peer-reviewed literature. Specific false-negative and false-positive rates for either approach are unavailable. Evidence [4] and [5] confirm this gap and note that license-incompatibility detection (a narrower domain) shows low false-positive rates, but that does not generalize to requirement applicability.

3. **Compliance outcomes under time-boxed waivers.** No controlled study measures whether time-bound waiver expiry improves remediation rates, reduces waiver debt, or increases compliance maturity versus indefinite waivers or waiver-free workflows. Evidence [7] is a vendor anecdote without a control group or reproducibility details.

4. **Conformance validity for the specified domains.** No geography-level, industry-standard, or deployment-scale figures exist for vacuous-pass rates, waiver-expiry compliance rates, or conformance-report validity indices within the checklist domains named (performance testing, SLOs, release versioning, cost budgets, usability/findability) [8].

5. **Recent domain-specific work on compliance checking.** Multiple 2024–2026 publications address automated compliance checking in adjacent domains—building information modeling (BIM), GDPR data processing agreements, structural design codes, natural-language requirements, and financial fund activities [9–23]—but none address software repository requirements checklists or the three sub-questions posed. These works confirm compliance checking is an active research area; they do not transfer to the software repository conformance domain.

---

## What You Can Do Now

1. **Adopt anti-vacuity design rules from [1] and [2].** Implement controls that require every check to collect evidence (e.g., performance baseline values, list of user-facing screens) before declaring a pass. Document which checks failed or were skipped separately from those that passed with evidence. This matches the ContextOS pattern and practitioner practice but does not yet eliminate vacuity; pair it with logging to track prevalence and refine over time.

2. **Baseline your applicability scoping method now.** Since no comparative study exists, measure your current approach (whether team self-declaration or code-based detection) by recording: (a) which requirements each repository team marked as applicable; (b) which the automated scanner marked applicable; (c) which actually appeared in repository code or configuration. Document false positives (marked applicable, not present) and false negatives (present, not marked) for a sample of repositories. This creates a local benchmark against which to evaluate changes.

3. **Time-box waivers with expiry tracking, but measure outcomes.** Implement the Phinasoft governance rules [6]—authorization, justification, compensating measures, end dates—but also record: waiver count at each reporting cycle, count reaching expiry, count renewed versus remediated, and time from expiry to closure. This measurement regime will reveal whether time-bounding changes behavior in your organization and provide data to share with the field, filling the current evidence void.
