# Research Gate run 140612

**Decision it informs:** whether every pull request must carry exactly one change-type label (type:fix or type:enhancement) that decides which pr-summary sections apply, and whether to use namespaced labels or GitHub's defaults.
**What the PR did with it:** kept the rule Thor set on 2026-11-13 (one type label per PR, blocking) as a design choice, not an evidence-backed one, and recorded what the evidence does and does not say. Namespaced labels were kept so they cannot collide with the bug and enhancement labels repos already use on issues.

No study in the results measures how consistently people apply bug or enhancement labels to pull requests, or shows that a required type label or type-specific description sections improve review outcomes, defect rates or rework. In one ecosystem 33.23% of issues and pull requests carried any label [3]. In 3,347,937 pull requests from 11,230 projects, integrator identity was the strongest reported factor in acceptance, and the study did not establish an effect of change-type labels [4]. Multiple labels per issue are common in practice [8]. GitHub's default labels are not a mutually exclusive taxonomy [2], while Conventional Commits does give every commit exactly one type, feat or fix, for automation [1]. No study compares namespaced labels with default ones. The engine suggested warning before blocking; that choice belongs to the per-repo enforce and report modes planned for a later PR.

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **140612**, run 2026-11-15 04:24 UTC
- Verdict **FLAGGED**, MEDIUM confidence, panel approval 50, not revised
- Evidence file: `docs/research/140612.evidence.json` (the first nine items, in the engine's order)

## Question as researched

What do peer-reviewed and empirical studies show about: (1) how consistently change-type labels such as 'bug' and 'enhancement' are applied to pull requests and commits on GitHub, including mislabeling rates, study designs, and sample sizes; (2) whether requiring type-specific description or review content (such as root-cause analysis for fixes or expected-value statements for enhancements) is associated with changes in review outcomes, defect rates, or rework; (3) whether namespaced or prefixed label schemes (such as 'type:fix') differ from default label schemes in consistency and automation suitability across repositories numbering in the hundreds to approximately one thousand; (4) what official documentation such as GitHub default labels and the Conventional Commits specification states about change-type classification; and (5) what practitioner sources, labeled as such, report? Include findings that contradict common advice and state plainly where evidence is weak, contested, or absent.

## Panel and engine flags

- The draft rounds 3,347,937 to 3.3 million without saying so; this record uses the exact figure.
- The draft's summary says change type "did not emerge as a significant factor"; the study only did not establish an effect, and this record says that.
- [3] studies issues and pull requests together, and [8] studies issues, not pull requests.

## Sources
1. Conventional Commits 1.0.0, https://www.conventionalcommits.org/en/v1.0.0/
2. GitHub Docs, About labels, https://docs.github.com/en/issues/using-labels-and-milestones-to-track-work/managing-labels
3. Analyzing GitHub Issues and Pull Requests in nf-core Pipelines, https://dl.acm.org/doi/10.1145/3793302.3793376
4. Pull Request Decision Explained: An Empirical Overview (preprint), https://arxiv.org/pdf/2105.13970.pdf
5. GitHub Actions: The Impact on the Pull Request Process (preprint), https://arxiv.org/pdf/2206.14118.pdf
6. Automated Code Review in Practice, https://ieeexplore.ieee.org/document/11121707
7. An Empirical Study of Cross-Project Pull Request Recommendation in GitHub, https://ieeexplore.ieee.org/document/10967325/
8. MULA: A Just-In-Time Multi-labeling System for Issue Reports, https://ieeexplore.ieee.org/document/9442373
9. Enhancing Issue Labeling in Open-source Projects, https://ieeexplore.ieee.org/document/11303474/
