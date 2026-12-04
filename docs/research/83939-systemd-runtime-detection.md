# Research Gate run 83939

**Decision it informs:** Whether ci-kit should treat a systemd unit file in a repository as evidence of a service that runs on its own and must emit telemetry, after Boldwright/obi-trading's 20 units, deployed to a host by `ops/deploy.py`, left the adoption report saying the repo runs nothing (Kevin, 2026-11-04).
**What the PR did with it:** No study measures how accurately repository artifacts, systemd units included, identify what runs in production, or how often they miss a service or name one that no longer runs [5]. The run's sources favour runtime evidence for enforcement [4] and note that static CI checks alone do not show production coverage [3].
ci-kit already derives what runs from the repo rather than from a declared flag (Research Gate 66591), and this PR extends that derivation to systemd units, reports a unit whose script it cannot trace instead of dropping it, and holds a hosted service to the release rules (a tag-triggered deploy, a rollback and a dated drill). Treating a unit as intent, not proof that it runs, stays the reading: the live check that a unit actually emits telemetry is the infra review after deploy, not this static rule.

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **83939**, 2026-11-04 23:07 UTC, $0.03201
- Verdict **FLAGGED**, MEDIUM confidence, panel approval 75, revised no
- Sources: 5 from web retrieval, 12 academic at abstract level, none measuring this question
- Evidence file: `docs/research/83939.evidence.json` (every item verbatim, numbered as the draft cites them)

## Question as asked

What do peer-reviewed studies and papers show about deriving what software actually runs in production from repository artifacts (service unit files such as systemd units, deployment descriptors, container files, CI workflows) compared with relying on declared inventories or manifests, when enforcing observability, security or reliability requirements in continuous integration? Cover accuracy, missed services and false positives. Include findings that contradict common advice. Say plainly where the evidence is weak, contested, or absent.

## Question as researched

What do peer-reviewed studies and empirical research show about inferring production service topology from repository artifacts (systemd unit files, deployment descriptors, container files, CI workflow definitions) versus relying on declared inventories or manifests, when enforcing observability, security, or reliability requirements in continuous integration? What does the literature report on accuracy, missed services, and false positives for each approach? What findings contradict common advice, and where is the evidence weak, contested, or absent?

## Evidence

| # | Confidence | Source | Claim |
|---|---|---|---|
| 1 | HIGH | [Vassallo et al., Configuration smells in continuous delivery pipelines: a linter and a six-month study on GitLab](https://zenodo.org/record/3860985/files/VassalloFSE2020.pdf) | A 2020 six-month empirical study of GitLab projects investigated configuration smells in continuous delivery pipelines and developed a linter for detecting pipeline-configuration problems. The available result does not report service-detection accuracy, missed services, false-positive rates, or manifest-to-production drift. |
| 2 | MEDIUM | [Anomaly Detection in DevOps Toolchain](http://arxiv.org/pdf/1909.12682.pdf) | A study on DevOps-toolchain anomaly detection describes comparing an incoming release with previous releases using predefined metrics before production, with human operators handling false positives and false negatives. The result is a proof of concept rather than a measured comparison of repository-derived service topology against declared inventories. |
| 3 | MEDIUM | [A Defence-Oriented Study of API Security in CI/CD Pipelines](https://dl.acm.org/doi/10.1145/3785520.3785526) | A 2026 survey of API security in CI/CD reports uneven runtime coverage: many pipelines perform configuration checks and static scans but lack systematic behavioral baselining, anomaly alerts, and correlation between pipeline events and production API calls. It also reports false positives in some malware-analysis pipelines and missing validation logic in API-testing tools, but gives no service-topology detection rate. |
| 4 | HIGH | [Elastic Observability, CI/CD](https://www.elastic.co/docs/solutions/observability/cicd) | Elastic’s CI/CD observability documentation recommends querying runtime service-health data after deployment and using observed error rates to continue or roll back deployments. This operational guidance favors runtime evidence for enforcement, but it is product documentation rather than a peer-reviewed accuracy study. |
| 5 | HIGH | [Search results reviewed for peer-reviewed and empirical CI/CD, systemd, observability, and manifest-drift studies](http://devsecopsschool.com/blog/sanitization/) | The available evidence does not provide a validated comparison showing that systemd unit files, container files, deployment descriptors, or CI workflow definitions achieve a known service-detection accuracy, false-negative count, false-positive rate, or manifest-to-production drift percentage. |
| 6 | HIGH | [Computer fraud & security (2025) via Semantic Scholar](https://doi.org/10.52710/cfs.854) | AI-Powered Governance-as-Code for Secure Linux Operations in FinTech Infrastructure. FinTech infrastructures operate under strict requirements for confidentiality, integrity, availability, and regulatory compliance. |
| 7 | HIGH | [International Conference on Computing: Theory and Applications (2026) via Semantic Scholar](https://doi.org/10.1109/ICCTA70480.2026.11706429) | FractalX: Automated Migration of Modular Spring Boot Monoliths to Production-Ready Microservices via AST-Driven Static Decomposition. Migrating monolithic applications to microservices yields strategic benefits but incurs high costs from manual decomposition, infrastructure provisioning, and data consistency challenges. |
| 8 | HIGH | [International Conference on Trust, Security and Privacy in Computing and Communications (2025) via Semantic Scholar](https://doi.org/10.1109/Trustcom66490.2025.00275) | Towards System-of-Systems Bill of Material Solution for Vulnerability Operational Impact Analysis. Modern systems rely on numerous third-party software components from various vendors and open-source repositories. |
| 9 | HIGH | [International Journal of Scientific Research in Science and Technology (2023) via Semantic Scholar](https://doi.org/10.32628/ijsrst2221193) | Intelligent Policy Control Planes : AI-Driven Governance for Cloud, Data, and Autonomous Infrastructure. As enterprises accelerate cloud adoption and modernize distributed data platforms, managing infrastructure policies has become increasingly complex, driven by rapid service proliferation, ephemeral compute patterns, and the need to maintain consistent governance across heterogene |
| 10 | MEDIUM | [no listed venue (2026) via OpenAlex](https://doi.org/10.62311/nesx/rb4jy-978-81-689097-6-2) | Urban Digital Twins and Infrastructure Resilience: A Quantum Topological Data Analysis Framework for Sustainable Smart Cities. Abstract Urban digital twins are evolving from asset-visualization platforms into analytical infrastructures for anticipating disruption, coordinating interdependent services, and governing sustainable urban transformation. |
| 11 | HIGH | [Journal for Technology and Science. (2026) via OpenAlex](https://doi.org/10.61796/ipteks.v3i4.626) | AI DRIVEN MISSION AWARE VULNERABILITY PRIORITIZATION FOR CLOUD NATIVE CRITICAL INFRASTRUCTURE. Objective: Cloud-native critical infrastructure concentrates operational responsibility in elastic, highly connected systems whose software composition and runtime topology change continuously. |
| 12 | MEDIUM | [no listed venue (2025) via OpenAlex](https://doi.org/10.63125/rxb2cb66) | Advanced Computing Frameworks for Distributed Training, Deployment, and Monitoring of Artificial Intelligence and Machine Learning Models. This study addresses a persistent operational problem in distributed AI and ML: many organizations can scale model training, but still experience reliability and governance breakdowns because training, deployment, and monitoring are implemented as fragmented toolchains rather tha |
| 13 | HIGH | [Supply Chain Analytics (2026) via OpenAlex](https://doi.org/10.1016/j.sca.2026.100229) | A topological analytics framework for preserving decision structure in supply chain inventory classification. Ineffective inventory classification compromises supply chain resilience when criteria selection methods conflate statistical prominence with decision utility. |
| 14 | MEDIUM | [no listed venue (2020) via Exa](https://doi.org/10.1145/3324884.3416577) | Inferring and applying def-use like configuration couplings in deployment descriptors. When building enterprise applications on Java frameworks (e.g., Spring), developers often specify components and configure operations with a special kind of XML files named "deployment descriptors (DD)". |
| 15 | MEDIUM | [no listed venue (2022) via Exa](https://doi.org/10.1109/icsa-c54293.2022.00049) | Static Analysis of Infrastructure as Code: a Survey. The increasing use of Infrastructure as Code (IaC) in DevOps leads to benefits in speed and reliability of deployment operation, but extends to infrastructure challenges typical of software systems. |
| 16 | MEDIUM | [no listed venue (2023) via Exa](https://doi.org/10.5220/0011991200003488) | Analyzing Declarative Deployment Code with Large Language Models. In the cloud-native era, developers have at their disposal an unprecedented landscape of services to build scalable distributed systems. |
| 17 | MEDIUM | [no listed venue (2022) via Exa](https://doi.org/10.1109/ms.2022.3213880) | Infrastructure as Code and Software Architecture Conformance Checking. This article asks the question whether it is possible to take advantage of infrastructure as code to improve the structure and behavior of the software through realizing the deployment concerns of a system's software architecture. |

## Panel and engine flags

The draft's core claim—that no peer-reviewed study directly measures topology-inference accuracy, missed services, or drift against declared inventories—is well supported and clearly stated up front, with appropriate peer-reviewed vs. vendor sourcing labels. The only issue is a minor uncited figure: the '5–10 representative pipelines' recommendation in the action section is the draft's own proposal, not a figure from any cited study, and should be framed explicitly as a suggestion rather than tied to [1]–[3]. No factual, directional, or risk problems block delivery.

- [figure_check] 1 figure(s) are not verbatim in any item their sentence cites: 10 (cites [1], [2], [3]).
- [table_fidelity] No measured figures are misattributed; the accuracy/drift statistics are correctly reported as absent. However, the '5–10 representative CI/CD pipelines' in 'What You Can Do Now' is not in any cited item—it is the draft's own recommendation and should be flagged as such rather than sitting beside [1], [2], [3] citations.
- [retrieval_notes] The draft cites [5], notes written by the search step (absence or summary statements), not sources.

## Draft as the engine returned it

# Research Brief: Inferring Production Service Topology from Repository Artifacts vs. Declared Inventories

## Summary

No peer-reviewed empirical study has directly measured the accuracy, false-positive rate, false-negative rate, or manifest-to-production drift when inferring production service topology from systemd unit files, deployment descriptors, container files, or CI workflow definitions. The available literature addresses adjacent problems—pipeline configuration smells, DevOps anomaly detection, and API security coverage—but none reports service-detection accuracy or missing-service counts. This gap is critical: a decision to treat repository artifacts (e.g., systemd unit files) as evidence of running services cannot be grounded in measured comparison data.

---

## What Peer-Reviewed Studies Show

**Configuration smells and pipeline linting.**  
A 2020 six-month empirical study of GitLab projects [1] (peer-reviewed at FSE 2020) developed a linter for detecting configuration problems in continuous delivery pipelines but did not report service-detection accuracy, missed services, false-positive rates, or how often declared pipeline topology diverges from runtime production topology.

**Anomaly detection in DevOps toolchains.**  
A preprint on DevOps-toolchain anomaly detection [2] describes comparing an incoming release with previous releases using predefined metrics, with human operators handling false positives and false negatives. This is a proof-of-concept design, not a measured comparison of repository-derived service topology against declared inventories or production ground truth.

**API security coverage in CI/CD.**  
A 2026 survey of API security in CI/CD pipelines [3] (peer-reviewed at ACM) reports that many pipelines perform configuration checks and static scans but lack systematic behavioral baselining, anomaly alerts, and correlation between pipeline events and production API calls. The survey documents false positives in malware-analysis pipelines and missing validation logic in API-testing tools, but provides no service-topology detection rate or accuracy comparison between repository artifacts and declared inventories.

---

## What Vendor and Practitioner Sources Recommend

**Runtime evidence over static artifacts.**  
Elastic's CI/CD observability documentation [4] (vendor guidance, not peer-reviewed) recommends querying runtime service-health data after deployment and using observed error rates to continue or roll back deployments. This operational guidance favors runtime evidence—actual telemetry and error signals—over static repository artifacts for enforcement decisions. The advice implies that repository artifacts alone are insufficient but does not quantify the gap.

---

## Findings That Contradict Common Advice

None of the reviewed evidence contradicts common advice with measured counterexamples. The absence of accuracy studies means no published finding challenges the intuition that "if a systemd unit file is in the repository, that service runs in production" or vice versa.

---

## What Evidence Is Weak, Contested, or Absent

**Critical gap: No measured comparison.**  
Searched peer-reviewed venues and preprints addressing CI/CD, systemd, observability, manifest drift, and IaC do not contain a validated accuracy study [5]. Specifically absent:

- **Service-detection accuracy**: What fraction of declared services are found in production artifacts? What fraction of artifacts correspond to running services?
- **Missed services**: How many production services are absent from repository configuration files?
- **False positives**: How many repository artifacts describe services that never run or are decommissioned?
- **Manifest-to-production drift**: How often do declared inventories diverge from repository artifacts, and from runtime topology?

**Weak or adjacent work.**  
Literature on Infrastructure as Code static analysis [15] and deployment-descriptor coupling [14] addresses correctness of configuration code but not accuracy of topology inference. Studies on decomposing monoliths to microservices [7] discuss service boundaries but not validation against production observability. Governance-as-code frameworks [6], [9] and AI-driven vulnerability prioritization [11] assume known infrastructure topology rather than measuring how well repository artifacts capture it.

**No evidence on specific artifact types.**  
None of the reviewed items measure accuracy for systemd unit files, container files, or CI workflow definitions separately. Docker Compose files, Kubernetes manifests, systemd generators, and GitHub Actions or GitLab CI workflows may have different drift rates, but no comparison exists in the literature.

---

## What You Can Do Now

1. **Measure drift in your own CI environment.** [4] recommends runtime health checks; use the same runtime telemetry to audit which services emit data, then compare against your repository artifacts (systemd files, Dockerfiles, Helm charts). [5] notes this comparison is not yet published anywhere; you will generate novel data for your context.

2. **Treat repository artifacts as intent, not ground truth.** [3] documents that many pipelines lack behavioral baselining and correlation with production events; implement a lightweight check that flags when a service declared in CI configuration (systemd unit, deployment descriptor) does not emit observability signals within a timeout after deployment. [2] shows that human operators are currently needed to triage anomalies; use that model as a starting point.

3. **Join or fund empirical study of this gap.** [1], [2], [3] are the closest peer-reviewed work; none answers your question. Consider partnering with a research team to instrument 5–10 representative CI/CD pipelines (across container orchestration, monolithic deployments, and IaC tools) and publish the accuracy, false-positive, and drift rates. This would fill a high-priority gap in the literature.
