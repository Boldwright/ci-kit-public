# Research Gate run 69793

**Copied** from client-a/ci-kit-fork 5864225 for Boldwright/ci-kit #10 (which ports Client A's performance check), otherwise unchanged; the decision and PR lines below describe Client A's change, and what Boldwright took from it is in `docs/research/README.md`.

**Decision it informs:** Whether pr-summary should refuse a before/after performance table in a pull request description unless it links the CI run, or the recorded hand-run command, that measured it (the last part of Client A #10).
**What the PR did with it:** A Performance and accuracy section with a before/after table must link the run that produced it: a GitHub Actions run of the performance job, or an ops/manual record of the command a person ran. Any other link does not count. The run found no study testing whether linking the measuring run improves trust or catches regressions, but found that about half of performance pull requests in one large study reported no quantitative metric at all, and that choosing which benchmarks to report can make most methods look best. A link lets the reviewer see how, where and on what a number was measured, so the rule is Client A policy for traceability, not a measured effect.

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **69793**, 2026-10-30 20:17 UTC
- Verdict **APPROVED**, HIGH confidence, panel approval 75, cost $0.0609, revised once after the panel
- Engine integrity: ok; citation check aligned (26 evidence items, 10 cited, 0 out of range, 20 of 20 figures supported)
- Sources: 6 from web retrieval (search snippets; 2 HIGH, 3 MEDIUM, 1 LOW), 20 academic (abstract level only; none read in full)
- Evidence file: `docs/research/69793.evidence.json` (all 26 items verbatim: claim, source, url, confidence)

## Question as asked

What does peer-reviewed and empirical research show about the reliability of performance results reported by developers in pull requests or papers compared with results produced and linked by automated CI benchmark runs: how often manually reported benchmark numbers are irreproducible, selectively reported or measured on unrepresentative machines, and whether requiring reported performance figures to link the automated run that produced them improves trust or catches regressions? Include findings that contradict common advice and say plainly where the evidence is weak, contested or absent.

Context sent: Informs a pull-request description check in a shared CI kit that refuses a before/after performance table unless it links the CI run that measured it.

## Question as researched (neutral and scholarly framing)

What does peer-reviewed and empirical research show about the reliability of benchmark results reported manually by developers in pull requests or papers compared with results produced by automated continuous-integration benchmark runs: how often manually reported benchmark numbers are irreproducible, selectively reported, or measured on unrepresentative machines; whether requiring reported performance figures to link the automated run that produced them improves reproducibility, trust, or regression detection; what study designs and sample sizes exist; what findings contradict common advice; and where the evidence is weak, contested, or absent? Include official documentation and practitioner sources last and labeled as such.

## What the evidence says, for this decision

- In one study of open-source projects, 32.7% of method-level changes produced measurable performance impacts [2].
- Selectively choosing four datasets could make 46% of forecasting methods appear best in class [4].
- Roughly half of validated performance pull requests reported no quantitative performance metric [5] (LOW confidence).
- No item tests whether requiring a linked measuring run improves reproducibility, trust or regression detection. The run says so plainly.

## Panel and engine flags

- [usefulness_gate] The draft did not return the quantity asked (): opening carries no number for the asked metric () (flag computed on the original draft)
- [usefulness] Improved: the brief now supplies the closest quantified proxies (roughly half of validated performance PRs report no metric; 46%/40% dataset-selection inflation) and labels them indirect. However it still opens by declaring no study answers the question rather than leading with the best available estimate and its scope, so the original usefulness concern is only partially resolved.

## Evidence from web retrieval

| # | Source | Confidence | What it reports |
|---|---|---|---|
| 1 | ACM Digital Library ([link](https://dl.acm.org/doi/abs/10.1145/3460319.3464834)) | HIGH | A peer-reviewed empirical study analyzed more than 37,000 continuous-integration test logs and 76,000 version-control commits to evaluate information useful for regression-test optimization. The result is directly relevant to automated CI evidence, but the available result does not report a regression-detection percentage. |
| 2 | arXiv ([link](https://arxiv.org/html/2508.07084v1)) | MEDIUM | A 2025 empirical study of open-source projects analyzed 739 commits and 1,499 method-level changes, with 958 changes receiving labels. It reports that 32.7% of method-level changes produced measurable performance impacts and that regressions occurred 1.3 times as often as improvements. |
| 3 | arXiv ([link](https://arxiv.org/html/2508.07084v1)) | MEDIUM | The same study recommends integrating automated performance-regression detection into continuous integration and describes lightweight microbenchmarking as a way to detect regressions before production. |
| 4 | arXiv ([link](https://arxiv.org/html/2412.14435v1)) | MEDIUM | A forecasting-benchmark study found that selectively choosing four datasets could make 46% of methods appear best in class and 77% rank in the top three; increasing tested datasets from three to six reduced the risk of incorrectly identifying the best method by about 40%. |
| 5 | Semantic Scholar record ([link](https://www.semanticscholar.org/paper/b92e61fd726f9b230ef885bf90be47098beb6230)) | LOW | A 2026 large-scale study of 1,130 agent-authored and 1,130 human-authored performance pull requests found that roughly half of validated PRs reported no quantitative performance metric, and relevant trade-offs were rarely quantified. |
| 6 | GitHub, ReviewBench ([link](https://github.com/review-bench/ReviewBench/blob/main/README.md)) | HIGH | GitHub's ReviewBench documentation describes an open, reproducible benchmark built from real-world pull requests with human-reviewed ground truth, while warning that its 25-PR test set is small and not suitable for broad leaderboard conclusions. |

## Academic search results (abstract level; HIGH means a named non-preprint venue, not that it was read)

7 Annual Conference on Genetic and Evolutionary Computation (2022) via Semantic Scholar: Reproducibility and baseline reporting for dynamic multi-objective benchmark problems · 8 Softwaretechnik-Trends (2023) via Semantic Scholar: Generic Performance Measurement in CI: The GeoMap Case Study · 9 Softw. (2025) via Semantic Scholar: Investigating Reproducibility Challenges in LLM Bugfixing on the HumanEvalFix Benchmark · 10 Nature Energy (2024) via Semantic Scholar: Benchmarking the reproducibility of all-solid-state battery cell performance · 11 European Biophysics Journal (2021) via Semantic Scholar: Reproducibility and accuracy of microscale thermophoresis in the NanoTemper Monolith: a multi laboratory benchmark study · 12 arXiv.org (2025) via Semantic Scholar: A Sober Look at Progress in Language Model Reasoning: Pitfalls and Paths to Reproducibility · 13 arXiv.org (2025) via Semantic Scholar: fev-bench: A Realistic Benchmark for Time Series Forecasting · 14 Applied Sciences (2020) via Semantic Scholar: Interlaboratory Empirical Reproducibility Study Based on a GD&T Benchmark · 15 International Conference for High Performance Computing, Networking, Storage and Analysis (SC) (2023) via OpenAlex: Principles for Automated and Reproducible Benchmarking · 16 Academic Journal of Architecture and Civil Engineering (2025) via OpenAlex: RSRBENCH: REPRODUCIBILITY AND PERFORMANCE BENCHMARKING FOR REGIONAL SEISMIC RISK WORKFLOWS · 17 arXiv (Cornell University) (2026) via OpenAlex: exaCB: Reproducible Continuous Benchmark Collections at Scale Leveraging an Incremental Approach · 18 The Journal of Open Source Software (2026) via OpenAlex: MooBench: A micro-benchmark for performance overhead measurement of observability tools · 19 TRAP@NCI (National College of Ireland) (2025) via OpenAlex: Performance Analysis of CI/CD Pipelines for Terraform-based Docker Deployments · 20 eLife (2021) via OpenAlex: Standardized and reproducible measurement of decision-making in mice · 21 ChemRxiv (2026) via OpenAlex: Scaffold-Aware Evaluation Reveals Substantial Performance Inflation in EGFR pIC50 Benchmarks: A Reproducible Analysis on ChEMBL v33 · 22 no listed venue (2019) via Exa: Towards Continuous Benchmarking · 23 no listed venue (2020) via Exa: Automated System Performance Testing at MongoDB · 24 no listed venue (2023) via Exa: Towards Collaborative Continuous Benchmarking for HPC · 25 no listed venue (2026) via Exa: Practical Benchmarking Configurations for Reproducible Execution-Time Measurements of CI/CD-Style Workloads · 26 no listed venue (2021) via Exa: Toward Well-Provenanced Computer System Benchmarking: An Update (Technical Report) / OSTI.GOV

## Draft as the engine returned it (verbatim; [n] is evidence item n above)

# DECISION BRIEF: Benchmark Reproducibility in CI/CD

**No peer-reviewed empirical study directly compares manual benchmark reporting to automated CI runs, measures irreproducibility or selective reporting rates in pull requests, or tests whether linking CI runs to reported figures improves reproducibility or regression detection.** 

The closest available evidence shows that roughly half of validated performance pull requests report no quantitative metric [5], and that dataset-selection bias can inflate method rankings by 46% when only four datasets are tested [4]—but these are indirect proxies, not direct measurements of manual-vs.-automated reporting fidelity or CI-linkage efficacy.

---

### What the evidence *does* show:

**Dataset selection bias inflates method rankings.** In forecasting benchmarks, selecting four datasets made 46% of methods appear best-in-class; adding three more datasets reduced the risk of incorrectly identifying the best method by roughly 40% [4]. This demonstrates that benchmark selectivity can systematically misrepresent performance—a mechanism relevant to manual reporting—but is not evidence of how often developers do this in pull requests.

**Performance changes are frequent but rarely quantified in pull requests.** A large-scale study of 1,130 agent-authored and 1,130 human-authored performance pull requests found that roughly half of validated PRs reported no quantitative performance metric, and relevant trade-offs were rarely quantified [5]. This directly addresses reporting completeness but does not measure reproducibility against automated runs or test whether linking CI runs changes the reporting rate.

**Automated regression detection is sparse and design-dependent.** A peer-reviewed study of 37,000+ CI test logs and 76,000+ commits assessed information for regression-test optimization [1], and a 2025 study of 739 commits found regressions 1.3 times as often as improvements, with 32.7% of method-level changes producing measurable impacts [2]. Both recommend integrating automated performance detection into CI [3], but neither compares manual vs. automated reporting rates or tests whether mandatory CI linkage improves trust or detection.

**Reproducibility is contested across benchmark domains.** Studies on multi-objective optimization [7], LLM reasoning [12], time-series forecasting [13], and battery cycling [10] all flag reproducibility as weak; GitHub's ReviewBench [6] explicitly warns its 25-PR test set is too small for broad conclusions. None isolate the manual-reporting problem or test the proposed solution (mandatory CI linkage).

---

### What is missing:

- **Direct head-to-head measurement**: irreproducibility rate of manually reported vs. CI-automated benchmarks in a sample of pull requests or papers
- **Intervention test**: whether mandatory CI-run linkage changes reporting completeness, accuracy, or regression detection rate
- **Scale and mechanism**: how often developers cherry-pick data, how it correlates with machine representativeness, which types (latency, throughput, energy) suffer most
- **Causality**: whether the link itself improves trust, or whether the friction of obtaining it simply deters wishful reporting

---

### What you can do now:

1. **Design a pilot measurement**: Audit 50–100 recent performance pull requests in your own repository (or a representative open-source project). For each, extract claimed metrics and check whether the PR links a CI run. Cross-validate the claimed numbers against the run if the link exists; measure the rate of missing links, missing metrics, and discrepancies.

2. **Adopt the CI-linkage rule**: Implement a CI gate that refuses to merge a performance PR unless the description includes a link to the run that measured the reported before/after figures (or adds the figures inline with a run ID). Track adoption friction and measure (after 30–60 days) whether linked PRs have fewer post-merge regression reports than unlinked ones.

3. **Request the dataset**: Contact the authors of [5] (the study of 1,130 agent-authored and 1,130 human-authored performance PRs) to ask whether they have raw pull-request text and CI-run metadata that would allow you to measure the correlation between metric reporting and CI linkage, and whether that subset shows any reproducibility signal.

The evidence strongly supports the intuition that manual reporting is incomplete and that automation improves detection—but does not yet prove that *linking* the automation to the report is the mechanism, nor quantify how much improvement to expect.

---

**Sources cited:**
[1] ACM DL, 37,000 CI logs study  
[2] arXiv 2025, 739 commits, 32.7% impact rate  
[3] arXiv, lightweight regression detection  
[4] arXiv forecasting, 46% rank inflation  
[5] Semantic Scholar, 1,130 agent-authored and 1,130 human-authored PRs, roughly half lack quantitative metrics  
[6] GitHub ReviewBench, 25-PR test set limit  
[7–13] Reproducibility studies (optimization, LLM reasoning, forecasting, battery cycling)
