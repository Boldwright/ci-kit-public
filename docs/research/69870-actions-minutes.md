# Research Gate run 69870

**Decision it informs:** How ci-kit and the repos that use it cut GitHub Actions billed minutes without weakening a required check, after the org used its monthly quota in about an hour on 2026-10-29.
**What the PR did with it:** Per-job rounding [1] is the one billing rule the evidence fixes, so the changes remove whole jobs and whole runs rather than seconds: one run per change, superseded runs cancelled, canaries only when the security check changes (and weekly), and a description-only edit reuses a commit's passing results. Savings are measured on our own runs, because no study measures them [9], [10].

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **69870**, 2026-10-30 20:54 UTC
- Verdict **FLAGGED**, confidence MEDIUM, panel approval 75, cost $0.06958, revised once
- Engine integrity: ok, parse_error false
- Evidence: 30 items, 20 HIGH (10 web retrieval, 20 academic, abstract level). Full items in `69870.evidence.json`.

## Question as asked

What does evidence show about which practices most reduce GitHub Actions billed minutes for a small organization with a few private repositories and shared reusable workflows? Cover current (2026) GitHub billing rules (included minutes per plan, per-job rounding up to the minute, runner OS and size multipliers, larger runners, self-hosted runner pricing changes), and the measured effect of: concurrency groups with cancel-in-progress, path filters, job-level conditions, dependency and Docker layer caching, affected-only test selection, matrix pruning, job timeouts, merge queues versus running on every push, reusable workflow and many-small-jobs overhead, service container (Postgres) startup time, and self-hosted or cloud-hosted (e.g. Google Cloud) runners versus GitHub-hosted runners including their security risks on private repos. Include findings that contradict common advice. Say plainly where the evidence is weak, contested, or absent.

## Question as researched (neutral and scholarly framing)

What does peer-reviewed and empirical research show, and what do official GitHub billing documents show, about which CI workflow practices most reduce GitHub Actions billed minutes for a small organization with private repositories and shared reusable workflows? Cover: current (2026) GitHub billing rules including included minutes per plan, per-job rounding to the next whole minute, runner OS and size multipliers, larger runners, and self-hosted runner pricing; and the measured or documented effect of concurrency groups with cancel-in-progress, path filters, job-level conditions, dependency and Docker layer caching, affected-only test selection, matrix pruning, job timeouts, merge queues versus per-push runs, reusable workflow and many-small-jobs overhead, service container startup time, and self-hosted or cloud-hosted runners versus GitHub-hosted runners including security risks on private repositories. Prioritize controlled measurements and empirical studies with stated sample sizes and study designs; include official GitHub documentation second and practitioner reports last, labeled as such. Report findings that contradict common advice and state plainly where evidence is weak, contested, or absent.

## What the evidence says (paraphrased, item numbers are evidence positions)

- [1] GitHub rounds each job's minutes, including partial minutes, up to the next whole minute, so many short jobs can bill more than one job doing the same work.
- [2] Private-repository runs use the plan's included minutes, then standard Linux is $0.006 per minute.
- [3] Self-hosted runners carry no GitHub Actions usage charge; the machine and its upkeep are paid elsewhere.
- [7] The usage dashboard does not apply minute multipliers, so displayed minutes can differ from billed ones; our own figures come from job start and end times, rounded up per job.
- [8] Practitioner source: the Team plan includes 3,000 minutes a month. To check against the org's own plan.

## Where the evidence is weak or absent

- [9], [10] No study and no GitHub document measures the savings from concurrency, path filters, job conditions, caching, test selection or merge queues. The only basis for them is the rounding rule plus our own before/after counts.
- [17], [26], [29] Academic work on CI speed (test selection, caching, Bazel) measures build time, not billed minutes.
- Self-hosted runner security on private repositories was not covered by any retrieved source; the draft's discussion of it is the engine's judgment.

## Panel and engine flags

- [figure_check] 2 figure(s) are not verbatim in any item their sentence cites: 50 (cites [1]); 20 (cites [1]).
- [risk] No catastrophic risk, but two standard gaps remain: the self-hosted runner security discussion asserts risk without a cited source and should be marked as judgment, and the consolidation guidance is still slightly muddled about dependency structure when consolidation saves billing regardless.
- [retrieval_notes] The draft cites [10], [9], notes written by the search step (absence or summary statements), not sources.

## Sources

| # | Confidence | Source | URL |
|---|---|---|---|
| [1] | HIGH | GitHub Docs, Actions runner pricing | https://docs.github.com/en/billing/reference/actions-runner-pricing |
| [2] | HIGH | GitHub Docs, GitHub Actions billing | https://docs.github.com/en/billing/concepts/product-billing/github-actions |
| [3] | HIGH | GitHub Docs, Billing and usage | https://docs.github.com/en/actions/concepts/billing-and-usage |
| [7] | HIGH | GitHub Docs, Billing and usage | https://docs.github.com/en/actions/concepts/billing-and-usage |
| [8] | MEDIUM | Nx (practitioner) | https://nx.dev/docs/kb/github-actions-pricing |
| [17] | HIGH | ICST 2025, pipeline-aware regression test optimization | https://doi.org/10.1109/ICST62969.2025.10989002 |
| [26] | MEDIUM | TSE 2020, caching environments in CI | https://doi.org/10.1109/tse.2020.3048335 |
| [29] | MEDIUM | EMSE 2024, Bazel and CI build speed | https://doi.org/10.1007/s10664-024-10497-x |
