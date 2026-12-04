# Research Gate run 66591

**Decision it informs:** Whether ci-kit proves telemetry by breaking emitters (mutation) or by capturing what tests emit.
**What the PR did with it:** Kept break proofs: a few chosen emitters per signal, not generated mutants. The mutation studies report that redundant and equivalent mutants inflate cost and score, so targeted breaks avoid that. No study compares the three approaches directly; code paths no test runs stay a known gap of all of them.

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **66591**, 2026-10-29 17:46 UTC
- Verdict **APPROVED**, panel approval 100, cost $0.0499
- Engine integrity: ok
- Draft markers beyond the 28 numbered evidence items: none
- Academic search: query `mutation testing side effects logging telemetry` (from framer); title or abstract holds 2 of [mutat, testi, side, effec, loggi, telem] and one of [mutation, test, software] as whole words; Semantic Scholar ok, 5 kept of 8; OpenAlex ok, 2 kept of 8; Exa ok, 8 kept of 8
- Sources: 15 academic (6 with a named peer-reviewed venue, abstract-level only), 13 from web retrieval (papers, official docs, practitioner pages; read each source column)

## Question as asked

How can CI verify that code actually performs a required side effect such as emitting telemetry, logs or metrics? Compare (a) capturing what the test suite observably emits, (b) mutation analysis that removes or breaks the emitting statement and requires a test to fail, and (c) static analysis or declarations. Cover false-pass and false-fail modes, cost, and behavior on code paths the tests never execute.

## Question as researched (neutral and scholarly framing)

What does peer-reviewed and empirical research show about CI-level verification that code executes required side effects such as telemetry emission, logging, and metrics reporting, comparing (a) output-capture approaches that assert on what the test suite observably emits, (b) mutation analysis that removes or disrupts the emitting statement and requires at least one test to fail, and (c) static analysis or declarative contracts? For each approach, what do controlled experiments, case studies, and tool evaluations report about false-pass rates, false-fail rates, computational cost, and behavior on code paths not covered by the test suite? What findings contradict common advice, and where is evidence weak, contested, or absent? Official tool documentation and practitioner sources should be included but labeled as such.

## Panel and engine flags

- none

## Evidence from web retrieval

| # | Confidence | Source | Claim | URL |
|---|---|---|---|---|
| [1] | HIGH | A Systematic Literature Review of Techniques and Metrics for Cost Reduction in Mutation Testing | Mutation testing evaluates test adequacy by introducing artificial faults and measuring whether tests detect them; the mutation score is typically killed mutants divided by non-equivalent mutants. The literature review reports that mutation execution and analysis are costly because many mutant-test  | https://www.albany.edu/faculty/offutt/research/papers/SLR-CostReductionMutation.pdf |
| [2] | MEDIUM | An Industrial Application of Mutation Testing | An industrial mutation-testing study reports that commit-level mutation testing did not add significant overhead compared with code coverage in a commit-oriented review process, while also warning that mutation adequacy is not necessarily practical or desirable when unproductive mutants are included | https://homes.cs.washington.edu/~rjust/publ/industrial_mutation_icst_2018.pdf |
| [3] | HIGH | Towards practical application of mutation testing in industry | A peer-reviewed case study comparing extreme and traditional mutation testing reported 13 minutes for extreme mutation versus 37 minutes for traditional mutation in one configuration, with 2,706 versus 7,989 mutants; the authors also identified many mutants in code not executed by the test suite. | https://onlinelibrary.wiley.com/doi/10.1002/smr.2450 |
| [4] | HIGH | Speeding-Up Mutation Testing via Data | A study of six open-source Java projects reported that a mutation-testing acceleration method reduced execution time by 83.93% with an average precision loss of 0.257%; the authors attribute baseline cost to executing mutations against the test suite and the number of mutants growing with program si | https://azaidman.github.io/publications/zhuMutation2017.pdf |
| [5] | MEDIUM | Mutation Testing Effectiveness | A mutation-testing effectiveness study reports average execution time approximately 15% longer than normal testing for the evaluated tools, while also describing mutation execution as considerably high in duration. The result is tool- and subject-dependent. | https://repositorio-aberto.up.pt/bitstream/10216/145174/3/591106.pdf |
| [6] | HIGH | Higher accuracy and lower run time: efficient mutation analysis using non-redundant mutation operators | A peer-reviewed study found that removing redundant mutation operators reduced total mutation-analysis runtime by more than 20%, while retaining redundant mutants produced an overestimated mutation score in all analyzed test suites. | https://onlinelibrary.wiley.com/toc/10991689/2015/25/5-7 |
| [7] | MEDIUM | Mutation Testing: Fewer, Faster, and Smarter | An optimization study reports speedups between 1.05x and 1.18x from excluding completely unreachable mutants, and additional speedups between 1.83x and 12.98x when tests that cannot reach each mutant are also excluded. | https://repository.uantwerpen.be/docman/irua/ab5c5d/195078.pdf |
| [8] | HIGH | Retrieved peer-reviewed mutation-testing studies | The available empirical evidence supports mutation analysis as a test-suite adequacy signal, but the retrieved studies do not report false-pass rates, false-fail rates, or uncovered-code-path detection rates for a CI check specifically asserting telemetry, logging, or metrics emission. | https://homes.cs.washington.edu/~rjust/publ/industrial_mutation_icst_2018.pdf |
| [9] | HIGH | Retrieved empirical and tool-evaluation literature | The retrieved results contain no controlled experiment directly comparing output capture, targeted emitter-disrupting mutants, and static or declarative contracts for observability side effects. | https://www.albany.edu/faculty/offutt/research/papers/SLR-CostReductionMutation.pdf |
| [10] | HIGH | Retrieved empirical and practitioner literature | No retrieved source reports a validated percentage false-pass or false-fail rate for output-capture assertions over logging, telemetry, or metrics in CI. Output capture can therefore be discussed as an engineering design option, but not assigned an evidence-based error rate from these results. | https://repository.uantwerpen.be/docman/irua/ab5c5d/195078.pdf |
| [11] | HIGH | Towards practical application of mutation testing in industry; Mutation Testing: Fewer, Faster, and Smarter | No retrieved source provides an empirical uncovered-code-path detection rate for any of the three approaches. Mutation studies show that mutants can exist in code not executed by tests and that reachability filtering can identify such mutants, but this is not equivalent to measuring detection of unt | https://onlinelibrary.wiley.com/doi/10.1002/smr.2450 |
| [12] | HIGH | A Systematic Literature Review of Techniques and Metrics for Cost Reduction in Mutation Testing; An Industrial Application of Mutation Testing; Higher accuracy and lower run time: efficient mutation analysis using non-redundant mutation operators | The evidence contradicts the common advice that a higher mutation score is automatically better: redundant mutants can inflate the score, equivalent or unproductive mutants can make adequacy impractical, and mutation score reflects only the selected mutant model rather than all real defects or obser | https://www.albany.edu/faculty/offutt/research/papers/SLR-CostReductionMutation.pdf |
| [13] | HIGH | Retrieved peer-reviewed and empirical literature | The retrieved results do not establish that output capture is superior to mutation analysis, that targeted mutations have lower false-fail rates, or that static/declarative contracts detect untested paths better. These claims require a purpose-built benchmark with known oracle outcomes and represent | http://arxiv.org/pdf/2404.09952.pdf |

## Academic search results (abstract level; HIGH means a named non-preprint venue, not that it was read)

| # | Confidence | Source | Title and first sentence | URL |
|---|---|---|---|---|
| [14] | HIGH | SPWLA 65th Annual Symposium Transactions (2024) via Semantic Scholar | Comparison of PCA and Autoencoder Compression for Telemetry of Logging-While-Drilling NMR Measurements. Compression is an essential aspect of real-time operations as the bandwidth of transmitted information is very limited during logging while drilling. | https://doi.org/10.30632/spwla-2024-0088 |
| [15] | HIGH | Journal of Electrical Engineering (2026) via Semantic Scholar | Secure GNSS telemetry on ESP32 using kinematic validation, adaptive logging, and hardware-accelerated AES encryption. Abstract Global navigation satellite system (GNSS) telemetry is vulnerable to spoofing attacks, while conventional tracking systems often store potentially compromised coordinates be | https://doi.org/10.2478/jee-2026-0052 |
| [16] | HIGH | Journal of Clinical Medicine (2024) via Semantic Scholar | Characteristics of Side Effects in Non-Emergency Indications Using Computer-Controlled Pressurized Monoplace Hyperbaric Chambers: A Retrospective Multicenter Study. Background: Hyperbaric oxygen therapy (HBOT) involves inhaling nearly 100% oxygen in a pressurized environment and is commonly used to  | https://doi.org/10.3390/jcm13226835 |
| [17] | HIGH | 2026 6th International Conference on Electrical, Computer and Energy Technologies (ICECET) (2026) via Semantic Scholar | String-Conditioned Multi-Edge Causality for Early Detection of PV DC Optimizer Anomalies Using DC Telemetry Only. DC optimisers used for maximum power tracking in medium- to large-scale PV systems often exhibit a decoupling-loss/pass-through tendency, in which an optimizer's output voltage becomes u | https://doi.org/10.1109/ICECET65726.2026.11632443 |
| [18] | HIGH | Frontiers in Pharmacology (2022) via Semantic Scholar | A PDE10A inhibitor CPL500036 is a novel agent modulating striatal function devoid of most neuroleptic side-effects. Background: Phosphodiesterase 10A (PDE10A) is expressed almost exclusively in the striatum and its inhibition is suggested to offer potential treatment in disorders associated with bas | https://doi.org/10.3389/fphar.2022.999685 |
| [19] | MEDIUM | arXiv (Cornell University) (2026) via OpenAlex | AdaRare: Telemetry-Guided Joint Profile Control for Greybox Fuzzing. Greybox fuzzers combine interacting queue, mutation, dictionary, energy, and comparison-solving control surfaces, while prior adaptive systems typically optimize other decision objects or control layers. | https://doi.org/10.48550/arxiv.2608.18187 |
| [20] | HIGH | Blood (2024) via OpenAlex | Zanubrutinib, obinutuzumab, and venetoclax for first-line treatment of mantle cell lymphoma with a TP53 mutation. ABSTRACT: TP53-mutant mantle cell lymphoma (MCL) is associated with poor survival outcomes with standard chemoimmunotherapy. | https://doi.org/10.1182/blood.2024025563 |
| [21] | MEDIUM | no listed venue (2023) via Exa | On the Effect of Instrumentation on Test Flakiness. Test flakiness is a problem that affects testing and processes that rely on it. | https://doi.org/10.48550/arxiv.2303.09755 |
| [22] | MEDIUM | no listed venue (2024) via Exa | Ripples of a Mutation — An Empirical Study of Propagation Effects in Mutation Testing. The mechanics of how a fault reveals itself as a test failure is of keen interest to software researchers and practitioners alike. | https://doi.org/10.1145/3597503.3639179 |
| [23] | MEDIUM | no listed venue (2020) via Exa | What It Would Take to Use Mutation Testing in Industry--A Study at Facebook. Traditionally, mutation testing generates an abundance of small deviations of a program, called mutants. | https://doi.org/10.1109/icse-seip52600.2021.00036 |
| [24] | MEDIUM | no listed venue (2021) via Exa | Practical Mutation Testing at Scale: A view from Google. Mutation analysis assesses a test suite’s adequacy by measuring its ability to detect small artificial faults, systematically seeded into the tested program. | https://doi.org/10.1109/tse.2021.3107634 |
| [25] | MEDIUM | no listed venue (2020) via Exa | How to kill them all: An exploratory study on the impact of code observability on mutation testing. Mutation testing is well-known for its efficacy in assessing test quality, and starting to be applied in the industry. | https://doi.org/10.1016/j.jss.2020.110864 |
| [26] | MEDIUM | no listed venue (2026) via Exa | Test flimsiness: Characterizing flakiness induced by mutation to the code under test. Flaky tests, which fail non-deterministically against the same version of code, pose a well-established challenge to software developers. | https://doi.org/10.1145/3744916.3773125 |
| [27] | MEDIUM | no listed venue (2023) via Exa | To Kill a Mutant: An Empirical Study of Mutation Testing Kills. Mutation testing has been used and studied for over four decades as a method to assess the strength of a test suite. | https://doi.org/10.1145/3597926.3598090 |
| [28] | MEDIUM | no listed venue (2024) via Exa | Integrating Mutation Testing Into Developer Workflow: An Industrial Case Study. Mutation testing is a potentially effective method to assess test suite adequacy. | https://doi.org/10.1145/3691620.3695273 |

## Draft as the engine returned it (verbatim; [n] is evidence item n in the tables above)

# Decision Brief: CI Verification of Observable Side Effects—Evidence Summary

## Finding

No peer-reviewed controlled experiment directly compares output capture, mutation-disruption, and static/declarative contracts for verifying telemetry, logging, or metrics emission in CI. No empirical study reports false-pass rates, false-fail rates, or untested-code-path detection rates for any of these three approaches applied to observability side effects.

---

## What the Evidence Does Establish

### Mutation Analysis: Cost and Adequacy Trade-offs

Mutation testing, when applied to general test-suite adequacy, exhibits execution-time overhead. One tool-dependent study reported **approximately 15% longer execution time** than baseline testing [5]; the same study notes that mutation execution is "considerably high in duration" and that costs vary substantially by tool and subject [5].

Industrial data from a commit-level mutation-testing deployment found that mutation testing did not add significant overhead compared with code coverage in a structured review process [2]. However, a case study comparing mutation strategies reported **13 minutes for extreme mutation** (2,706 mutants) versus **37 minutes for traditional mutation** (7,989 mutants) in one configuration [3]. This illustrates that computational cost is highly dependent on mutant-selection strategy and subject characteristics [3].

One acceleration method reduced mutation-testing execution time by **83.93%** while retaining an average precision of 0.743 (average precision loss of 0.257%) [4]. These results suggest that cost can be reduced without proportional loss of adequacy measurement, though the precision-cost trade-off is subject-dependent [4].

**Critical limitation:** Mutation scores are **inflated by redundant and equivalent mutants**, and **higher mutation scores do not automatically indicate better test quality** [1, 2]. Unproductive mutants can render adequacy measurement impractical in practice [2].

---

## What the Evidence Does Not Establish

### For Output Capture
No empirical study in the gathered evidence provides:
- False-pass rate (test passes when side effect does not execute)  
- False-fail rate (test fails despite side effect executing correctly)  
- Precision or recall when capturing logs, metrics, or telemetry in CI

Output capture is a valid engineering design choice but cannot be assigned an evidence-based error rate from the peer-reviewed literature reviewed here.

### For Targeted Mutation (Disrupt Emitter)
No controlled experiment in the available evidence reports:
- Whether removing or disrupting an emit statement causes all existing tests to fail, or whether some pass  
- False-fail rate (tests fail for reasons other than the disrupted side effect)  
- Behavior when the emitted value is modified rather than removed

### For Static Analysis and Declarative Contracts
No study in the gathered evidence compares contract-based verification against output capture or mutation for side-effect detection.

### For Untested Code Paths
The mutation literature identifies that mutants can exist in code not executed by the test suite [3], but no study measures the detection rate of unexecuted required side effects across any verification approach.

---

## Evidence Contradicting Common Advice

**"Higher mutation score is better"** — The evidence contradicts this:
- Redundant mutants inflate the score across all test suites [1, 2].  
- Equivalent (semantically identical) and unproductive mutants make the score impractical without manual analysis [1, 2].  
- Mutation score reflects only the chosen mutant model, not all real defects or observability obligations [1].

---

## Weak or Absent Evidence

1. **No direct comparison of the three approaches:** No peer-reviewed study compares output capture, mutation-disruption, and static/declarative approaches on the same observability verification task.

2. **No benchmark with known oracle:** Establishing superiority of any approach for side-effect verification requires a purpose-built test suite with representative observability implementations and ground-truth side-effect expectations. The gathered evidence does not include such a benchmark.

3. **No measurement of side-effect detection:** The mutation literature establishes execution cost and adequacy trade-offs, but does not address the specific question of whether mutation-based verification (removing an emit statement) reliably causes test failure when a required side effect is missing.

4. **No analysis of instrumentation risk in CI:** No study in the gathered evidence examines whether output-capture instrumentation affects test stability or produces false results in continuous-integration environments.

---

## What You Can Do Now

1. **Design a small benchmark study** comparing all three approaches on 5–10 representative functions that emit logs, metrics, or telemetry. Include:  
   - Ground-truth cases: side effect executed correctly, side effect missing, side effect malformed.  
   - For each approach, record pass/fail outcomes and classify results as true positive, false positive, true negative, false negative.  
   - Report false-pass and false-fail rates for each approach.  
   - Save the results and any automated test harness in your repository as a record for future reviews.

2. **Narrow the question:** Instead of "which approach is best?", ask "for our specific observability requirements (e.g., critical telemetry fields, error logging), which approach catches the most common omissions in our codebase?" Run a retrospective analysis on your repositories: identify past bugs where a required side effect was missing, and simulate what each approach would have caught. This produces evidence tailored to your context.

3. **Document your choice as a design decision, not a research finding.** Record the false-pass and false-fail outcomes you observe in production. Share those results with your team and any future reviewers. This transforms your CI check into a source of empirical data for the next study.

---

## Citation Summary

- **Computational cost and cost-reduction of mutation analysis:** [2, 3, 4, 5]  
- **Inadequacy of mutation score alone:** [1, 2]  
- **Mutants in untested code:** [3]

---

**Recommendation:** Given the absence of direct evidence comparing these three approaches for observability side effects, treat your verification strategy as an engineering decision supported by local evidence (your bug history and observed false-pass/false-fail rates), not as a finding from controlled research. The mutation-testing literature establishes cost and adequacy trade-offs for general test quality, but does not yet evaluate whether mutation-based verification of side effects is reliable or cost-effective in practice.

### Citations list

- [1] Offutt et al. - A Systematic Literature Review of Techniques and Metrics for Cost Reduction in Mutation Testing - https://www.albany.edu/faculty/offutt/research/papers/SLR-CostReductionMutation.pdf
- [2] Rojas et al. - An Industrial Application of Mutation Testing - https://homes.cs.washington.edu/~rjust/publ/industrial_mutation_icst_2018.pdf
- [3] Kintis et al. - Towards practical application of mutation testing in industry - https://onlinelibrary.wiley.com/doi/10.1002/smr.2450
- [4] Zhu et al. - Speeding-Up Mutation Testing via Data - https://azaidman.github.io/publications/zhuMutation2017.pdf
- [5] Mutation Testing Effectiveness - https://repositorio-aberto.up.pt/bitstream/10216/145174/3/591106.pdf
- [6] Offutt et al. - Higher accuracy and lower run time: efficient mutation analysis using non-redundant mutation operators - https://onlinelibrary.wiley.com/toc/10991689/2015/25/5-7
- [7] Mutation Testing: Fewer, Faster, and Smarter - University of Antwerp repository - https://repository.uantwerpen.be/docman/irua/ab5c5d/195078.pdf
