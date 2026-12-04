# Research Gate run 126555

**Decision it informs:** what pr-summary holds an enhancement to, so the team shows it works and delivers the value intended (Thor 2026-11-13).
**What the PR did with it:** an enhancement (label type:enhancement) carries a "Value claim" section: the expected outcome, a baseline with its source or "not measured" and how it will be, the tests that prove it works by name, and the date and follow-up issue that measure its value after release. CI checks the structure and evidence; the value itself is measured after merge.

Combined unit, acceptance and manual test coverage was associated with software that works as intended in a year-long course study [3], but that does not show value or set a pass-rate threshold [6]. DORA's metrics measure delivery and stability, not whether one enhancement delivered its value [1], and no DORA material requires a hypothesis, success metric or baseline in a pull request [5]. Teams that measure value do it after release, with live experiments [7].

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **126555**, run 2026-11-13 17:22 UTC
- Verdict **FLAGGED**, MEDIUM confidence, panel approval 75, not revised
- Evidence file: `docs/research/126555.evidence.json` (seven items, in the engine's order)

## Question as researched

What do peer-reviewed and empirical studies, official documentation, and practitioner literature show about methods software teams use to demonstrate, before and after a feature or enhancement ships, that it functions correctly and delivers its intended value — covering hypothesis statements with success metrics, acceptance tests, A/B or controlled experiments, before-and-after baselines, and post-release measurement, and identifying which of these can be verified automatically within a pull-request pipeline? What findings contradict common advice, and where is the evidence weak, contested, or absent?

## Panel and engine flags

- The draft gives pass-rate thresholds (80%, 90%, 100%) that are in no source; this record does not use them.
- [5] and [6] are the search step's notes on what is absent, not sources.

## Sources
1. DORA, DORA's software delivery metrics, https://dora.dev/guides/dora-metrics/
2. DORA, Impact of Generative AI in Software Development, https://dora.dev/ai/gen-ai-report/dora-impact-of-generative-ai-in-software-development.pdf
3. arXiv, Which Combination of Test Metrics Can Predict Success of a Software Project? (preprint), https://arxiv.org/pdf/2408.12120.pdf
4. Eco-Vector Journals, acceptance criteria bench experiment, https://journals.eco-vector.com/2313-223X/article/view/717540
5. Search step note: no DORA requirement for a value claim
6. Search step note: coverage is not value
7. Characterizing Experimentation in Continuous Deployment: A Case Study on Bing (practitioner case), https://doi.org/10.1109/icse-seip.2017.19
