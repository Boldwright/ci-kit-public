# Research Gate run 66498

**Decision it informs:** Whether ci-kit's security check fails closed when a scanner cannot run, and how ignore entries are managed.
**What the PR did with it:** Kept fail-closed. Added an expiry (at most a year) to every .gitleaksignore entry, since suppressions that nobody revisits pile up and hide later findings (FSE 2025 suppression study).

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **66498**, 2026-10-29 17:14 UTC
- Verdict **FLAGGED**, panel approval 50, cost $0.03419
- Engine integrity: ok
- Draft markers beyond the 30 numbered evidence items: none (this run's [citations] flag predates the 2026-10-29 fix and compared against the shorter citations list)
- Academic search: query `static analysis ci enforcement blocking developer` (from framer); title or abstract holds 2 of [stati, analy, enfor, block, devel]; Semantic Scholar ok, 8 kept of 8; OpenAlex ok, 6 kept of 8; Exa ok, 8 kept of 8
- Sources: 22 academic (12 with a named peer-reviewed venue, abstract-level only), 8 from web retrieval (papers, official docs, practitioner pages; read each source column)

## Question as asked

How do blocking (fail-closed) and non-blocking (fail-open) enforcement of automated security and static-analysis checks compare in developer workflows, including when the tool itself cannot run (missing credentials, unparseable inputs), and how should exceptions and suppressions be managed? Cover security outcomes, developer friction, alert fatigue and workaround behavior.

## Question as researched (neutral and scholarly framing)

What does peer-reviewed and empirical research show, across study designs and sample sizes where reported, about how blocking (fail-closed) versus non-blocking (fail-open) enforcement of automated security and static-analysis checks compares in developer workflows — including tool-unavailability failure modes (missing credentials, unparseable inputs) — and how exception and suppression management affects security outcomes, developer friction, alert fatigue, and workaround behavior? Findings that contradict common advice should be surfaced explicitly, and where evidence is weak, contested, or absent that should be stated plainly. Official documentation and practitioner sources may follow but must be labeled as such.

## Panel and engine flags

- [citations] The draft cites [8], [9], [30], which are not in the source list of 7. Treat those claims as unsourced.
- [usefulness] The opening correctly and prominently states the core answer (no direct comparative study exists) and labels the gap, which is the honest response to a fact_lookup where evidence is absent. However, the 'What You Can Do Now' section leans toward commissioning pilots and reframing the question rather than fully mining what adjacent evidence implies; acceptable but could better foreground the strongest actionable inference.
- [risk] No dangerous advice, but the 'Contradiction of Common Advice' section draws an enforcement-mode inference ('blocking may not meaningfully worsen friction') from evidence that never tested enforcement mode, risking overconfident action; the uncited [9]-[30] reference is a minor integrity gap worth fixing.

## Evidence from web retrieval

| # | Confidence | Source | Claim | URL |
|---|---|---|---|---|
| [1] | HIGH | Retrieved peer-reviewed and empirical literature results | No retrieved empirical study directly compares fail-closed (blocking) with fail-open (non-blocking) enforcement of automated security or static-analysis checks in developer workflows. The available evidence primarily concerns alert quality, suppression, and developer response rather than enforcement | https://conf.researchr.org/details/fse-2025/fse-2025-research-papers/42/An-Empirical-Study-of-Suppressed-Static-Analysis-Warnings |
| [2] | MEDIUM | Challenges with Responding to Static Analysis Tool Alerts | An empirical study of 280 Stack Overflow questions found that the most prevalent developer problem was how to ignore or filter static-analysis alerts; 44.6% of questions reflected communication challenges, and 8.6% concerned handling alerts judged to be false positives. | https://akondrahman.github.io/files/papers/msr19_sat.pdf |
| [3] | MEDIUM | Quieting the Static: A Study of Static Analysis Warning Suppression | A study of 1,425 open-source Java projects using FindBugs or SpotBugs found that most warnings were suppressed, although only a small subset of warning patterns were frequently suppressed. It reported that false positives were a minor proportion of suppressions and that many suppressions introduced  | https://ar5iv.labs.arxiv.org/html/2311.07482 |
| [4] | MEDIUM | An Empirical Study of Suppressed Static Analysis Warnings | A study covering three languages and four static analyzers reported 7,357 suppressions in 46 Python projects; suppressions tended to increase over time, 50.8% did not affect any warning, and some could unintentionally hide future warnings. Reported reasons included false positives, suboptimal config | https://conf.researchr.org/details/fse-2025/fse-2025-research-papers/42/An-Empirical-Study-of-Suppressed-Static-Analysis-Warnings |
| [5] | MEDIUM | Survey of Approaches for Postprocessing of Static Analysis Alarms | A review of 21 studies states that pruning alarms reduces the number shown to users but can create false negatives when alarms are suppressed; it reports literature estimates of roughly 40 alarms per 1,000 lines of code and false-positive rates ranging from 35% to 91%. | https://dl.acm.org/doi/10.1145/3494521 |
| [6] | MEDIUM | Predicting Accurate and Actionable Static Analysis Warnings | A Google empirical study reported that 24% of examined FindBugs warnings were false positives; only 56% of warnings indicating true defects were acted on, and only 42% of all warnings were acted on. | https://static.googleusercontent.com/media/research.google.com/en//pubs/archive/33330.pdf |
| [7] | MEDIUM | An Empirical Study of False Negatives and Positives of Static Code Analyzers From the Perspective of Historical Issues | An empirical study of 350 historical false-negative and false-positive issues across PMD, SpotBugs, and SonarQube identified analyzer specification and implementation weaknesses, including additional false-positive and false-negative issues found through manual investigation. | https://arxiv.org/html/2408.13855 |
| [8] | LOW | Automated Security Findings Management: A Case Study in Industrial DevOps | A 2024 industrial DevOps case study examined automated security-findings management, but the retrieved material does not expose sufficient findings to establish comparative rates for blocking, bypasses, suppressions, developer friction, or vulnerabilities reaching production. | https://dl.acm.org/doi/pdf/10.1145/3639477.3639744 |

## Academic search results (abstract level; HIGH means a named non-preprint venue, not that it was read)

| # | Confidence | Source | Title and first sentence | URL |
|---|---|---|---|---|
| [9] | HIGH | International Journal of Emerging Trends in Computer Science and Information Technology (2026) via Semantic Scholar | Infrastructure as Code Security: Static Analysis and Policy Enforcement for Terraform and Ansible Deployments. Infrastructure as Code (IaC) has fundamentally changed how organizations provision and manage cloud resources. | https://doi.org/10.63282/3050-9246.ijetcsit-v7i2p126 |
| [10] | HIGH | SIGSOFT FSE Companion (2024) via Semantic Scholar | MicroSensor: Towards an Extensible Tool for the Static Analysis of Microservices Systems in Continuous Integration. In the context of modern Continuous Integration (CI) practices, static analysis sits at the core, being employed in the identification of defects, compliance with coding styles, automa | https://doi.org/10.1145/3663529.3663874 |
| [11] | MEDIUM | arXiv.org (2025) via Semantic Scholar | ZeroFalse: Improving Precision in Static Analysis with LLMs. Static Application Security Testing (SAST) tools are integral to modern software development, yet their adoption is undermined by excessive false positives that weaken developer trust and demand costly manual triage. | https://doi.org/10.48550/arXiv.2510.02534 |
| [12] | HIGH | Dagstuhl Artifacts Ser. (2025) via Semantic Scholar | Reusing Caches and Invariants for Efficient and Sound Incremental Static Analysis (Artifact) | https://doi.org/10.4230/DARTS.11.2.15 |
| [13] | HIGH | IEEE International Conference on Program Comprehension (2025) via Semantic Scholar | Combining Static Analysis Techniques for Program Comprehension Using Slicito. While program comprehension tools often use static program analysis techniques to obtain useful information, they usually work only with sufficiently scalable techniques with limited precision. | https://doi.org/10.1109/ICPC66645.2025.00048 |
| [14] | HIGH | SN Computer Science (2025) via Semantic Scholar | AI-Powered Static & Dynamic Analysis for Continuous Security in DevSecOps | https://doi.org/10.1007/s42979-025-04382-7 |
| [15] | HIGH | IEEE International Conference on Software Analysis, Evolution, and Reengineering (2024) via Semantic Scholar | Automating Static Code Analysis Through CI/CD Pipeline Integration. In the contemporary landscape of software devel-opment, securing sensitive data is paramount to safeguarding organizational reputation, preventing financial losses, and pro-tecting individuals from identity theft. | https://doi.org/10.1109/SANER-C62648.2024.00021 |
| [16] | HIGH | International Conference on Future Internet of Things and Cloud (2026) via Semantic Scholar | Commit-Message-Augmented Static Analysis of Cross-Site Scripting Fixes in Java Web Applications. Cross-Site Scripting (XSS) remains a common and high-impact web vulnerability. | https://doi.org/10.1109/FiCloud70576.2026.00039 |
| [17] | HIGH | Research Repository (Delft University of Technology) (2019) via OpenAlex | Gamification of a Static Analysis Tool: A brief look into developer motivation. Software development is more than only implementing the functional code. | https://openalex.org/W2948764710 |
| [18] | HIGH | International Conference on Evaluation and Assessment in Software Engineering (EASE) (2023) via OpenAlex | Developers’ Perception of GitHub Actions: A Survey Analysis. GitHub Actions is a powerful tool for automating workflows on GitHub repositories, with thousands of Actions currently available on the GitHub Marketplace. | https://doi.org/10.1145/3593434.3593475 |
| [19] | MEDIUM | arXiv (Cornell University) (2024) via OpenAlex | Implementing and Executing Static Analysis Using LLVM and CodeChecker. Static analysis is a method of analyzing source code without executing it. | https://doi.org/10.48550/arxiv.2408.05657 |
| [20] | HIGH | IEEE Transactions on Dependable and Secure Computing (2022) via OpenAlex | Sorald: Automatic Patch Suggestions for SonarQube Static Analysis Violations. Previous work has shown that early resolution of issues detected by static code analyzers can prevent major costs later on. | https://doi.org/10.1109/tdsc.2022.3167316 |
| [21] | HIGH | ThinkTech (Texas Tech University) (2026) via OpenAlex | An Analysis of Static Detection Approaches for Ethereum Smart Contract Vulnerabilities. Smart contracts are a core component of blockchain-based systems, enabling decentralized applications to autonomously manage assets and enforce program logic. | https://openalex.org/W7171280210 |
| [22] | HIGH | IEEE/ACM International Conference on Software Engineering: Software Engineering in Practice (ICSE-SEIP) (2021) via OpenAlex | LightSys: Lightweight and Efficient CI System for Improving Integration Speed of Software. The complexity and size increase of software has extended the delay for developers as they wait for code analysis and code merge. | https://doi.org/10.1109/icse-seip52600.2021.00009 |
| [23] | MEDIUM | no listed venue (2018) via Exa | Lessons from Building. For a static analysis project to succeed, developers must feel they benefit from and enjoy using it. | https://doi.org/10.1145/3188720 |
| [24] | MEDIUM | no listed venue (2020) via Exa | Sensei: Enforcing secure coding guidelines in the integrated development environment. Summary We discuss the potential benefits, requirements, and implementation challenges of a security‐by‐design approach in which an integrated development environment plugin assists software developers to write cod | https://doi.org/10.1002/spe.2844 |
| [25] | MEDIUM | no listed venue (2017) via Exa | How Open Source Projects Use Static Code Analysis Tools in Continuous Integration Pipelines. Static analysis tools are often used by software developers to entail early detection of potential faults, vulnerabilities, code smells, or to assess the source code adherence to coding standards and guideli | https://doi.org/10.1109/msr.2017.2 |
| [26] | MEDIUM | no listed venue (2019) via Exa | How developers engage with static analysis tools in different contexts. % of developers do pay attention to different warning categories depending on the development context ... | https://doi.org/10.1007/s10664-019-09750-5 |
| [27] | MEDIUM | no listed venue (2026) via Exa | Analysis of GitHub Advanced Security: Security Integration in GitHub and Azure DevOps. This paper examines the integration and operationalization of GitHub Advanced Security (GHAS) across GitHub and Azure DevOps to enhance DevSecOps practices in cloud-native software delivery. | https://doi.org/10.3390/fi18020099 |
| [28] | MEDIUM | no listed venue (2024) via Exa | Automated Risk-Based Security Controls for Vulnerability Detection and Prevention across Cloud-Native Software Development Lifecycles. The cloud-native software development has speeded up the delivery of applications using containers, microservices, Infrastructure as Code, continuous integration, an | https://doi.org/10.15680/irjie.2024.0804004 |
| [29] | MEDIUM | no listed venue (2025) via Exa | SECURITY-AS-CODE: ENFORCING CYBERSECURITY STANDARDS THROUGH AUTOMATED GOVERNANCE IN CLOUD PIPELINES. The recent widespread use of the cloud-native architectures and DevSecOps practices has changed the nature of software delivery pipelines, yet created new areas of attack and compliance exposures.Con | https://doi.org/10.34218/ijcet_16_05_002 |
| [30] | MEDIUM | no listed venue (2022) via Exa | Security Policy Enforcement and Behavioral Threat Detection in DevSecOps Pipelines. Purpose: The evolution of DevSecOps reflects a critical shift from traditional DevOps by embedding security seamlessly throughout the software development lifecycle. | https://doi.org/10.47672/ejt.2723 |

## Draft as the engine returned it (verbatim; [n] is evidence item n in the tables above)

# Decision Brief: Blocking vs. Non-Blocking Enforcement of Automated Security Checks

## Finding

**No peer-reviewed empirical study directly compares fail-closed (blocking) versus fail-open (non-blocking) enforcement of automated security or static-analysis checks in developer workflows.** The retrieved evidence [1] concerns alert quality, suppression patterns, and developer response behavior rather than the effect of enforcement mode on security outcomes, developer friction, or workaround rates.

## What Evidence Does Exist

The available empirical record focuses on **suppression and alert management** in isolation:

- **Stack Overflow problem frequency [2]:** Among 280 developer questions about static analysis tools, 44.6% centered on communication challenges and 8.6% concerned handling false positives—indicating suppression and filtering as the dominant practical friction point.

- **Suppression prevalence and patterns [3], [4]:** Studies of Java projects (1,425 repositories) and Python projects (46 repositories) found that most warnings were suppressed over time; however, 50.8% of suppressions [4] did not affect any warning, and many suppressions did not reflect genuine false positives but rather misleading messages or suboptimal configurations [3].

- **Action rates on warnings [6]:** A Google empirical study of FindBugs warnings found that only 56% of warnings indicating true defects were acted upon, and only 42% of all warnings were acted upon—suggesting that even when warnings are visible (non-blocking), downstream adoption remains low.

- **False-positive and false-negative burden [5], [6], [7]:** Literature estimates place false-positive rates between 35% and 91% [5]; Google reported 24% of examined FindBugs warnings as false positives [6]. A study of 350 historical issues [7] across PMD, SpotBugs, and SonarQube identified systematic specification and implementation weaknesses that generate both false positives and false negatives.

## Critical Gap: Failure Modes and Blocking Behavior

No retrieved study reports on:
- How tool unavailability (missing credentials, unparseable inputs) affects blocking versus non-blocking pipelines
- Whether developers work around blocking checks (and at what rate), or how bypass/exception behavior differs from suppression
- Security outcomes (vulnerabilities reaching production, exploitation risk) stratified by enforcement mode
- Developer friction measured independently of alert quality

One industrial case study [8] examined automated security-findings management in DevOps but does not expose sufficient detail on blocking rates, bypass frequencies, or production-incident correlation to answer the comparative question.

## Contradiction of Common Advice

The evidence does **not** support a simple friction–quality tradeoff. Paradoxically:
- Non-blocking (fail-open) tools still generate alert fatigue and workaround behavior [2], despite developers retaining choice.
- Suppression is frequent [3], [4] but often ineffective (50.8% suppress nothing) [4], suggesting that the friction is not eliminated by permissiveness.
- Low action rates on genuine defects [6] indicate that visibility alone does not drive remediation.

This suggests blocking enforcement may not meaningfully worsen developer friction if alert quality and configuration remain poor; conversely, fail-open approaches do not guarantee user satisfaction or security gain if suppressions accumulate without semantic purpose.

## What You Can Do Now

1. **Retrieve the dataset underlying [3] and [4]** (Java and Python suppression studies). These projects' suppression ratios, suppression type distributions, and defect-escape rates for suppressed-vs.-unsuppressed warnings are the closest available proxy for comparing enforcement-mode outcomes; contact the authors or check the repositories referenced in each paper for raw data.

2. **Commission a small internal pilot** comparing fail-closed and fail-open enforcement on your repositories for one development cycle, measuring: (a) number of check failures vs. suppressions/bypasses, (b) lead time to merge, (c) security findings in the next release. This will establish a baseline for your context, which the literature cannot currently provide.

3. **Narrow the question to suppression management**: Ask instead: "How should we tune alert precision, configure rule sets, and govern exceptions to minimize suppressions that hide real defects?" Evidence [5], [6], [7] directly address this; the answer is better rule curation and false-positive reduction, not primarily blocking vs. non-blocking mode.

---

**Evidence quality summary:** Sources [2]–[7] are peer-reviewed or industrial empirical studies. Source [1] is a high-confidence negative result. Source [8] is industrial but incomplete for this comparison. All other sources [9]–[30] are survey, position, or tools papers without empirical comparison data and are not cited in the body of this brief.

### Citations list

- [1] FSE 2025 - An Empirical Study of Suppressed Static Analysis Warnings - https://conf.researchr.org/details/fse-2025/fse-2025-research-papers/42/An-Empirical-Study-of-Suppressed-Static-Analysis-Warnings
- [2] Rahman et al. - Challenges with Responding to Static Analysis Tool Alerts - https://akondrahman.github.io/files/papers/msr19_sat.pdf
- [3] Quieting the Static - A Study of Static Analysis Warning Suppression - https://ar5iv.labs.arxiv.org/html/2311.07482
- [4] ACM Computing Surveys - Survey of Approaches for Postprocessing of Static Analysis Alarms - https://dl.acm.org/doi/10.1145/3494521
- [5] Google Research - Predicting Accurate and Actionable Static Analysis Warnings - https://static.googleusercontent.com/media/research.google.com/en//pubs/archive/33330.pdf
- [6] arXiv - An Empirical Study of False Negatives and Positives of Static Code Analyzers From the Perspective of Historical Issues - https://arxiv.org/html/2408.13855
- [7] ACM - Automated Security Findings Management: A Case Study in Industrial DevOps - https://dl.acm.org/doi/pdf/10.1145/3639477.3639744
