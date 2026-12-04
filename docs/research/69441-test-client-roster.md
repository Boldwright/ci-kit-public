# Research Gate run 69441

**Decision it informs:** How Client A organizes the test clients every repo tests against (Thor, 2026-10-30: "we will have test patients, so I do think they should be categorized based on form type/relevant testing, and a unit test should run on it"), and what CI requires of them. This replaces diagnosability D6's single made-up client id with a shared roster.
**What the PR did with it:** The roster is a category-partition list. Each test client is an id with its return type (1040, 1120, 1120-S, 1065, 1041), its states and the kinds of testing it is for. A repo declares the return types it handles. The checklist then requires that every roster client of those types appears as bw.tenant.id on a span emitted by a test, so a unit test runs on each one. A repo that does no client work declares that, and the capture must show no tenant at all. The run found no validated minimum number of records per category, so the CI rule is one test run per roster client, a policy choice and not an evidence-based threshold. A separate client-held training and accuracy set stays outside this repo. Pairs of return type and state are reported but not required, because the evidence says defects come from interactions of a few parameters without saying how many pairs a CI gate needs. The roster carries ids and categories only, never documents or values, because the run found that synthetic data derived from real records is not shown to be private by similarity checks alone.

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **69441**, 2026-10-30 17:47 UTC
- Verdict **FLAGGED**, MEDIUM confidence, panel approval 25, cost $0.0421, not revised
- Engine integrity: ok; citation check aligned (27 evidence items, 17 cited, 0 out of range, 11 of 13 figures supported)
- Sources: 8 from web retrieval (search snippets; 1 HIGH, 3 MEDIUM, 4 LOW), 19 academic (abstract level only; none read in full)
- Evidence file: `docs/research/69441.evidence.json` (items 1 to 8 verbatim; academic items 9 to 27 as title)

## Question as asked

What does peer-reviewed and empirical research show about organizing synthetic or test-client data by category (for example by tax return or form type) for automated software testing, including category-partition and combinatorial coverage methods, how well per-category coverage requirements in CI detect defects compared with other test-data selection strategies, how many test records per category are needed, and the privacy risks of synthetic test data derived from real records? Include findings that contradict common advice and say plainly where the evidence is weak, contested or absent.

Context sent: informs the design of a shared roster of test clients (ids only) categorized by return type, which CI requires each category to exercise with automated tests that prove per-client telemetry tagging.

## Question as researched (neutral and scholarly framing)

What does peer-reviewed and empirical research show about organizing synthetic or test-client data by category (for example by tax return or form type) for automated software testing, including category-partition and combinatorial coverage methods, how well per-category coverage requirements in CI detect defects compared with other test-data selection strategies, how many test records per category are needed, and the privacy risks of synthetic test data derived from real records? Include findings that contradict common advice and say plainly where the evidence is weak, contested or absent.

The engine judged the question already neutral and did not reframe it.

## What the evidence says, for this decision

- Systematic combinatorial testing can discover most system defects through interactions involving 2 to 6 parameter values, with no universal detection percentage or record count per category [1].
- Similarity-based privacy metrics can pass even when severe membership attacks remain possible [6].
- There is no consensus standard for evaluating privacy of synthetic data [8].
- No item gives a minimum number of test records per category, or compares per-category CI gates with random selection by detection rate. The run says so plainly.
- The engine's note that a 2026-10-26 test set used SSN swaps is not from any evidence item and is not relied on here.

## Panel and engine flags

- [usefulness] HOLD: the question asks how many records per category, and the opening does not say plainly that no validated number exists.
- [table_fidelity] FLAGGED: the medical re-identification figures come from a LOW-confidence vendor blog (item 4).
- [risk] FLAGGED: the example of 5 returns per form type in recommendation 3 is arbitrary and must not be read as a threshold.
- [figure_check] 2 figures not verbatim in their cited items (an arXiv id and a form number).
- [direction_and_arithmetic] APPROVED.

## Evidence from web retrieval

| # | Source | Confidence | What it reports | Relevance |
|---|---|---|---|---|
| 1 | NIST: Combinatorial Testing for Building Reliable Systems ([link](https://www.nist.gov/publications/combinatorial-testing-building-reliable-systems)) | HIGH | Most defects come from interactions of a few parameters | Supports reporting return type by state pairs |
| 2 | JAMRIS 2026: Sand Cat Swarm Optimization for Test Case Generation ([link](https://www.jamris.org/index.php/JAMRIS/article/view/1926)) | MEDIUM | Optimizer benchmark for t-way suites | No detection rate |
| 3 | Frontiers 2026: Constructing t-way Test Suites, a survey ([link](https://www.frontiersin.org/journals/computer-science/articles/10.3389/fcomp.2026.1946723/full)) | LOW | Survey of suite construction | No CI threshold |
| 4 | Pebblous: synthetic medical data re-identification (vendor blog) ([link](https://blog.pebblous.ai/report/synthetic-medical-data-reidentification/en/)) | LOW | Membership and linkage attacks on synthetic records | Medical, not test data |
| 5 | arXiv 2026: Privacy vs. Fidelity in Synthetic Social Media Datasets ([link](https://arxiv.org/html/2603.03906v2)) | LOW | Residual authorship attribution on synthetic posts | Different population |
| 6 | arXiv: The Inadequacy of Similarity-based Privacy Metrics ([pdf](https://arxiv.org/pdf/2312.05114.pdf)) | MEDIUM | Similarity checks miss real attacks | Why the roster holds ids only |
| 7 | Zenodo 2026: Records at Risk for Membership Inference ([link](https://zenodo.org/records/21991998)) | LOW | Risk varies by synthesizer and dataset | Contradicts the outlier heuristic |
| 8 | PMC 2025: scoping review of synthetic data metrics ([link](https://pmc.ncbi.nlm.nih.gov/articles/PMC11772694/)) | MEDIUM | No consensus privacy standard | Report privacy explicitly |

## Academic search results (abstract level; HIGH means a named non-preprint venue, not that it was read)

9 model transformation test generation (2013) · 10 input domain partitioning for search-based test data (2021) · 11 variable strength combinatorial generation (SNPD 2018) · 12 EFSM-based test data generation (2022) · 13 combinatorial test data for big data (ASE 2016) · 14 choice relation framework for category-partition (IEEE TSE 2003) · 15 particle swarm test data generation (2021) · 16 gravitational search t-way generation (2021) · 17 whale optimization combinatorial suites (IEEE Access 2020) · 18 combinatorial vs random vs adaptive random testing (IEEE TSE 2018) · 19 metadata-aware swarm framework (2026 preprint) · 20 category partition with constraints (2017 thesis) · 21 the category-partition method (1988) · 22 category partition and SMT (2012) · 23 category partition 1-way and 2-way criteria (2013) · 24 NIST combinatorial coverage measurement (2012) · 25 base choice criterion with constraints (2017) · 26 coverage criteria for category partition (2012 thesis) · 27 tool support for category-partition testing (2026 preprint)

None of 9 to 27 sets a number of test records per category.

## Draft as the engine returned it (verbatim; [n] is evidence item n in the tables above)

# BRIEF: Category-Based Test Data Organization & Synthetic Privacy Risks
**Prepared for:** Decision Makers in Tax Software Testing & CI/CD  
**Evidence Status:** Published peer-reviewed + empirical sources, 2013–2026  
**Date:** 2026-10-26

---

## FINDINGS

### 1. **Category-Partition & Combinatorial Testing Are Established but Unprescriptive**

Peer-reviewed research confirms that **systematic combinatorial testing discovers most system defects through interactions involving 2 to 6 parameter values** ([1], NIST). However, the evidence provides **no universal defect-detection percentage** and **no validated rule for how many test records per category** are needed.

The category-partition method itself has been formalized since 1988 ([21]) and is recognized as effective for black-box testing ([20], [23]). Extensions to handle constraints ([25]) and comparisons of 1-way vs. 2-way selection criteria ([23]) exist, but **no published study quantifies detection rate per category threshold or establishes a minimum test-record count** as a function of return type, form type, or parameter space size.

**Contradiction to common advice:** While practitioners often assume that category-partition testing provides high coverage assurance, research shows that **similarity-based privacy metrics can pass even when severe membership and privacy attacks remain possible** ([6]). The implication: coverage alone does not validate synthetic test data as safe.

---

### 2. **Per-Category Coverage in CI vs. Other Strategies: Evidence Is Contested**

An empirical comparison of combinatorial testing (CT), random testing (RT), and adaptive random testing (ART) was published ([18], 2018, IEEE TSE), but the available results do **not report a quantified detection-rate advantage for per-category CI gates over random or adaptive strategies**.

A 2026 benchmark ([2]) evaluated t-way suites with interaction strengths 2–6 and value counts 2–10 across 30 experiments, repeating each 5 times. It reported **comparative optimizer performance rather than a defect-detection rate**, leaving the relative effectiveness of category-based vs. unconstrained CI unclear.

**Where evidence is absent:** Published literature does not provide:
- Defect-detection rates stratified by CI strategy (per-category vs. random vs. adaptive)
- Empirical threshold (e.g., "5 records per category reduces defects by X%")
- Return-type or form-type specific validation (partnership vs. S-corp vs. trust)

---

### 3. **Synthetic Test Data: Privacy Risks Are Real, Detection Is Probabilistic**

Synthetic medical data derived from real records showed **membership inference recovery of 122 of 449 original records at 80% precision** in one setting; another reported **~20% membership-inference risk** ([4], 2026, Pebblous). A 2026 synthetic-social-media study reported authorship-attribution accuracy of 16.5%–29.7% on synthetic posts vs. 81% on real posts, characterizing the 20%–30% residual as **"reduced but non-negligible risk"** ([5]).

**Critical finding contradicting reassurance:** Researchers explicitly warn that **similarity-based privacy metrics can pass even when severe membership and linkage attacks remain possible; robust guarantees are associated with differential privacy rather than ad hoc similarity checks** ([6], arXiv 2312.05114).

A 2026 membership-disclosure study found that **risk varied substantially across synthesizers and datasets and did not support the common assumption that outliers are universally the most vulnerable** ([7]). A 2025 scoping review of medical synthetic data found **no consensus standard for evaluating privacy** and identified a wide variety of unvalidated evaluation methods ([8], PMC).

**Implication:** Synthetic tax returns derived from real client returns (names, SSNs, income, withholding) carry quantifiable re-identification risk. Swapping names and SSNs, does not constitute a proven privacy guarantee without differential privacy or formal disclosure control.

---

### 4. **Test Records Per Category: No Validated Minimum Found**

Literature on test-suite size ([1], [2], [11], [13], [16], [17]) emphasizes that t-way interaction strength and parameter-value counts drive suite size, but **none establish a minimum number of test records per tax-form category** (e.g., "at least 8 1040-EZ returns per CI run").

NIST's combinatorial testing literature ([1], [24]) discusses coverage metrics but does not prescribe category-based record counts.

---

## CONTRADICTIONS TO COMMON ADVICE

1. **"Synthetic data is private if it resembles real data"** — False. Similarity metrics do not prevent membership inference or record reconstruction ([6]).

2. **"Outliers are always the highest privacy risk"** — Contested. Risk distribution varies by synthesizer and dataset; outlier vulnerability is not universal ([7]).

3. **"High combinatorial coverage = defect detection"** — Unproven. No published study quantifies defect reduction as a function of per-category CI gates vs. random selection.

---

## WHERE EVIDENCE IS WEAK OR ABSENT

| Question | Status |
|----------|--------|
| Defect-detection rate (%) per CI category threshold | Absent |
| Minimum test records per return type | Absent |
| Per-category CI gates vs. random/adaptive strategy (empirical comparison) | Contested |
| Privacy risk of swapped-name/SSN synthetic tax data | Weak (extrapolated from medical/social-media studies) |
| Consensus privacy evaluation standard | Absent ([8]) |

---

## WHAT YOU CAN DO NOW

1. **Instrument your CI category gates with defect capture:** Log defects by form type and test-record count per category. Compare against random and adaptive baselines over 6–12 months. This will answer whether per-category gates detect defects faster than unconstrained strategies in your tax-software domain.

2. **Commission a formal disclosure-risk assessment of your synthetic test set:** Engage a privacy researcher to conduct membership inference and record-linkage attacks on your synthetic returns (with real client data held out). This will quantify residual re-identification risk beyond name/SSN swaps. NIST SP 800-188 or the differential privacy framework (ε-δ parameters) provide the formal language.

3. **Adopt a minimum test-record requirement as a policy decision, not an evidence-based threshold:** Since no published standard exists, define your own (e.g., "5 returns per form type per CI run") based on your observed defect-capture lag and re-run cost. Document it as a SOP and measure compliance. The evidence will not validate this choice, but it will force consistency and enable future defect/cost correlation.

---

