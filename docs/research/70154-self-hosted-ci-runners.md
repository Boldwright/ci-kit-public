# Research Gate run 70154

**Decision it informs:** Whether and how Boldwright runs private-repo GitHub Actions jobs on self-hosted runners in its own Google Cloud project.
**What the PR did with it:** One ephemeral just-in-time runner per job on a Spot VM [1], a runner group limited to selected private repos [20], and the job log kept in Cloud Logging because the runner is gone after one job [2]. Because no source measures start latency, Spot preemption effect or small-scale cost [7], [29], nothing required moves until a one-week pilot measures them.

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **70154**, 2026-10-30 23:00 UTC
- Verdict **FLAGGED**, confidence MEDIUM, panel approval 0, cost $0.11484, not revised
- Engine integrity: one Perplexity cell truncated (parse_error salvaged 7 items)
- Evidence: 50 items, 36 HIGH. Full items in `70154.evidence.json`.

## Question as asked

What does evidence show about running GitHub Actions jobs for private repositories on self-hosted runners in Google Cloud compared with GitHub-hosted runners? Cover: (1) documented security risks of self-hosted runners on private repositories (persistence between jobs, credential and token exposure, lateral movement into the cloud project, supply-chain incidents) and which controls GitHub and Google document (ephemeral or just-in-time runners, runner groups limited to selected repositories, no service-account permissions on the VM, network egress limits); (2) ephemeral one-job-per-VM designs versus persistent pooled runners, and autoscaling approaches on Google Cloud (webhook-driven VM creation, managed instance groups, Actions Runner Controller on GKE, Google's own Terraform module) with measured job start latency and failure modes; (3) Spot VM preemption rates and its effect on CI jobs; (4) cost at small scale versus GitHub-hosted per-minute pricing, and the current status of GitHub's announced self-hosted runner platform charge. Include findings that contradict common advice. Say plainly where the evidence is weak, contested, or absent.

## Question as researched (neutral and scholarly framing)

What does peer-reviewed and empirical research show, and what do GitHub and Google official documentation record, about running GitHub Actions jobs for private repositories on self-hosted runners in Google Cloud versus GitHub-hosted runners, covering: (1) documented security risks of self-hosted runners on private repositories (persistence between jobs, credential and token exposure, lateral movement into the cloud project, supply-chain incidents) and which controls GitHub and Google document (ephemeral or just-in-time runners, runner groups limited to selected repositories, absence of service-account permissions on the VM, network egress limits); (2) ephemeral one-job-per-VM designs versus persistent pooled runners, and autoscaling approaches on Google Cloud (webhook-driven VM creation, managed instance groups, Actions Runner Controller on GKE, Google's own Terraform module) with measured job start latency and failure modes; (3) Spot VM preemption rates and their effect on CI job reliability; (4) cost at small scale versus GitHub-hosted per-minute pricing, and the current status of GitHub's announced self-hosted runner platform charge — asking first what controlled studies and empirical measurements show (naming study designs and sample sizes where they exist), then what official GitHub and Google documentation states, with practitioner sources last and labeled as such; including findings that contradict common advice; and stating plainly where evidence is weak, contested, or absent?

## What the evidence says (paraphrased, item numbers are evidence positions)

- [1] GitHub recommends ephemeral self-hosted runners for autoscaling and does not recommend persistent ones: an ephemeral runner takes one job and is deregistered, which limits exposure to what earlier jobs left and helps mitigate a compromised runner receiving later jobs. It reduces, it does not remove, token and lateral-movement risk.
- [2] Ephemeral runners should forward logs to external storage, because the runner is gone after one job.
- [3] GitHub documents webhook-driven autoscaling on runner labels.
- [9] A job waits while no matching runner is online; a runner that does not accept an assigned job within 60 seconds causes a re-queue; a job queued more than 24 hours fails.
- [20] Runner groups restrict which repositories may use a runner.
- [4], [21] Self-hosted runner usage is free; GitHub-hosted Linux 2-core is $0.006 per minute after included minutes, each job rounded up to a whole minute.
- [23], [27] GitHub announced a $0.002 per minute self-hosted charge from March 1, 2026, then postponed it (The Register, MEDIUM; GitHub's own announcement page).
- [10], [11], [17] Spot preemption rate varies by day, zone and machine type; Google calls it generally low but variable, gives 30 seconds' notice, and does not bill a VM preempted in its first minute.

## Where the evidence is weak or absent

- [7], [29] No source measures job start latency, Spot preemption effect on CI, autoscaling response time or small-scale monthly cost. The pilot in runners/README.md measures them.
- [25] The one peer-reviewed design paper on self-hosted runner security (Sher) is a prototype with no measurement. [32] SHCRGuard (Journal of Systems and Software 2026) was found at abstract level only.
- Neither GitHub nor Google says what permissions the runner VM's service account should have, or how to limit egress. Logs-and-metrics only, and no ingress, are our choices.

## Panel and engine flags

- [figure_check] 5 figure(s) are not verbatim in any item their sentence cites: 10 (cites [7], [29]); 0.006 (cites [7], [29]); 10 (cites [7], [29]); 50% (cites [21], [7], [29]); 100 (cites [11], [18]).
- [evidence_parser] [cell 0 2022/none] JSON.parse failed (Expected ':' after property name in JSON at position 3767 (line 1 column 3768)) — likely a truncated Perplexity response (max_tokens cutoff). Salvaged 7 complete evidence_items; any items after the cutoff point were lost, not fabricated.
- [table_fidelity] The ledger flags five figures absent from their cited items: '$0.006' and '10' (jobs/day) attributed to [7][29], '50%' to [21][7][29], and '100' jobs to [11][18] — [7],[18],[29] are search-step absence notes, not sources, so these figures trace to nothing. The $0.006/minute rate is correctly sourced to [5][21] elsewhere, but the break-even paragraph repeats it against [7][29] where it does not appear. Also, [1] is cited for 'eliminate this persistence risk' when [1] says 'limits exposure' and 'helps mitigate.' [ledger] Disproved by the citation ledger: 0.006 is in item [5], [21], [7], [29].
- [direction_and_arithmetic] No reversed comparisons found — the $0.002 vs $0.006 vs $0.005 rate ordering matches [5][21], and the 'self-hosted free vs hosted billed' direction matches [4][13][28]. However, the draft computes a '50% gap' threshold and a '5% retry rate' trigger with no inputs shown, and treats the postponed $0.002 platform charge as potentially 'matching' 1-core hosted pricing without noting that figure is a proposal, not a documented rate.
- [usefulness] The request explicitly asks for cost at small scale versus GitHub-hosted per-minute pricing, and the opening returns no cost quantity for the Google Cloud side — only 'break-even is unknown.' The draft hands the reader a list of missing data (no latency, no preemption rate, no TCO) rather than a figure, which this seat cannot approve. It should at minimum compute an illustrative monthly hosted cost from the documented $0.006/min rate and clearly label the Google Cloud side as unmeasured.
- [risk] The security guidance (ephemeral runners, runner groups, external log forwarding) is sound and matches [1][2][20], so no catastrophic risk. But the draft asserts ephemeral runners 'eliminate' credential-persistence risk and that this works 'without requiring any missing security controls,' which could give false assurance; it should note that ephemeral design reduces but does not remove token-exposure and lateral-movement risk, and that VM service-account scoping is not addressed in the evidence.
- [retrieval_notes] The draft cites [7], [18], [29], [24], notes written by the search step (absence or summary statements), not sources.

## Sources

| # | Confidence | Source | URL |
|---|---|---|---|
| [1] | HIGH | GitHub Docs — Self-hosted runners reference | https://docs.github.com/en/actions/reference/runners/self-hosted-runners |
| [2] | HIGH | GitHub Docs — Autoscaling with self-hosted runners | https://docs.github.com/fr/actions/hosting-your-own-runners/autoscaling-with-self-hosted-runners |
| [3] | HIGH | GitHub Docs — Autoscaling with self-hosted runners | https://docs.github.com/fr/actions/hosting-your-own-runners/autoscaling-with-self-hosted-runners |
| [4] | HIGH | GitHub Docs — Billing and usage | https://docs.github.com/en/actions/concepts/billing-and-usage |
| [9] | HIGH | GitHub Docs | https://docs.github.com/en/actions/reference/runners/self-hosted-runners |
| [10] | HIGH | Google Cloud Documentation | https://docs.cloud.google.com/compute/docs/instances/view-spot-preemption-price |
| [11] | HIGH | Google Cloud Documentation | https://docs.cloud.google.com/compute/docs/instances/spot |
| [17] | HIGH | Google Cloud — Spot VMs | https://cloud.google.com/solutions/spot-vms |
| [20] | HIGH | GitHub Docs, About self-hosted runners | https://docs.github.com/en/enterprise-server@3.13/actions/concepts/runners/about-self-hosted-runners |
| [21] | HIGH | GitHub Docs, Actions runner pricing | https://docs.github.com/en/billing/reference/actions-runner-pricing |
| [23] | MEDIUM | The Register, GitHub walks back plan to charge for self-hosted runners | https://www.theregister.com/software/2025/12/17/github-walks-back-plan-to-charge-for-self-hosted-runners/2064954 |
| [25] | LOW | Scientific Research Publishing, Sher: A Secure Broker for DevSecOps and CI/CD Wo | https://www.scirp.org/journal/paperinformation?paperid=133473 |
| [27] | HIGH | GitHub Resources - Pricing changes for GitHub Actions | https://github.com/resources/insights/2026-pricing-changes-for-github-actions |
| [32] | HIGH | Journal of Systems and Software (2026) via Semantic Scholar | https://doi.org/10.1016/j.jss.2026.113018 |
