# Research behind ci-kit's rules

Each file here is one BoldWright Research Gate run (n8n workflow `wo0t4maMQk4wTEVR`), saved from the run's own output:
the question as asked, the question as researched, the verdict, every flag, every source, and the draft verbatim. The
PR that acted on a run cites it by number.

**How the questions are framed.** Neutral: the question never names the answer we expect. Scholarly: peer-reviewed and
empirical studies first, with study design and sample size; official documentation next; practitioner sources last and
labeled; findings that contradict common advice; weak or absent evidence said plainly. Since 2026-10-29 the engine's
framer applies both to every run (rules 13 to 15 in its Prep Frame Topic node), so a caller cannot skip them.

**How to read a record.** The verdict is the engine's panel, not a fact check. `HOLD` means the run is not evidence
(an evidence step failed, a cell came back empty, or no panel seat judged it). Academic results are abstract-level:
`HIGH` there means a named non-preprint venue, not that anyone read the paper. A `[n]` in the draft is evidence item
`n` in the record's tables.

| Run | Decision | Verdict | PR |
|---|---|---|---|
| [254044](254044-post-push-state-correction.md) | Each repo carries bw-memory's current guard installer: the push guard fixes a shallow clone's tracking ref after a push (refs follow the fetch refspec; a hook after a push cannot undo it) and reports each fix; no study compares fixing, blocking and warning | APPROVED | guard update PR |
| [252844](252844-local-check-mirrors-ci-lookups.md) | `check_pr_summary.py --body --repo` looks up each Not tested link as CI does, opt-in and fail closed, with CI still the authority: no study measures local and server disagreement, hooks are bypassable, and OWASP keeps network checks out of pre-commit hooks, so the lookup needs `--repo` and is not a hook | APPROVED | ci-kit #145 fix |
| [192869](192869-ci-runner-latency.md) | Light gate jobs and heavy test jobs ask for separate runner classes, both defaulting to our own runners: batching has peer-reviewed support for resource savings, but no study measures ephemeral-runner cold start, so queue wait is measured locally | APPROVED | ci-kit #116 |
| [76764](76764-pr-screenshots.md) | A visual change shows before and after screenshots at phone and desktop width that are looked up so they load; detection by path is a tunable heuristic and an opt-out carries a printed reason, since no source measures either. Screenshots are policy, not a finding: one preprint found no acceptance difference | FLAGGED | screenshots PR (#66) |
| [159447](159447-agent-abstention.md) | The unknowns ledger has two kinds, ASSUMED (keep working, flagged) and BLOCKING (stop that piece only): agents act instead of abstaining, typed categories beat a confidence score, and blunt abstain rules over-abstain | FLAGGED | agent harness PR 1 |
| [159500](159500-instructions-vs-enforcement.md) | The rule to log unverified facts is enforced by a Stop hook and pr-summary, not instruction text alone: no study measures instruction-file compliance and agents follow stale instruction files over the code | APPROVED | agent harness PR 1 |
| [159622](159622-guardrails-and-gaming.md) | Every anti-laundering rule is in code with a mutation proving it, and more than three open assumptions send the PR to a person: agents game checks and prompting barely helps | FLAGGED | agent harness PR 1 |
| [83939](83939-systemd-runtime-detection.md) | A systemd unit in the repo is a service that runs on its own: its script must emit telemetry and is held to the release rules; no study measures how well repository artifacts find what runs, so a unit is read as intent and the live check stays the infra review | FLAGGED | systemd-services PR |
| [83081](83081-semgrep-time-limits.md) | The free Semgrep packs may run in their own job so each scan has its own time limit, and a file Semgrep stopped scanning after rule timeouts is named on the run page; no study ranks the options, so the one that drops no rule was taken | FLAGGED | ci-kit #74 PR |
| [75419](75419-adoption-report-statuses.md) | The adoption report: one status per requirement, a vacuous pass is not met, screens and services detected from the repo, not applicable only with evidence, exemptions shown with their expiry | FLAGGED | adoption-report PR |
| [69541](69541-azure-cost-tags.md) | A budget as code that alerts on actual and forecasted spend, and a scheduled review of what the cloud actually holds. Client A's run (Azure), copied from ci-kit-fork; here as google_billing_budget, cost alerts in Terraform and a live Asset Inventory review | FLAGGED | #49 |
| [69535](69535-azure-rbac.md) | A scheduled review of live grants against a declared list, because a static check sees declared intent only; weekly by choice, as no study sets a cadence. Client A's run (Azure), copied from ci-kit-fork; here as contracts/rbac.toml against Asset Inventory IAM | FLAGGED | #49 |
| [69775](69775-findability-floor.md) | Built public pages pass deterministic Findability; noindex and empty server HTML block, a score under 90 opens an issue (Client A's run, ported) | FLAGGED | #48 |
| [69730](69730-llm-gate.md) | Cited LLM output is checked deterministically before use, a judge only flags, GenAI telemetry is metadata only (Client A's run, ported) | FLAGGED | #48 |
| [69646](69646-release-versioning.md) | Semver release tags, a CHANGELOG, untagged deploys refused and a dated rollback drill (Client A's run, ported) | APPROVED | #48 |
| [72219](72219-telemetry-hygiene.md) | Telemetry never feeds on itself: a root-logger OTel handler filters the exporter's own loggers, and every flush has a timeout (Client A's run, ported) | FLAGGED | #47 |
| [69741](69741-past-mistakes-and-proposals.md) | Each recorded past mistake stays guarded by a test that passed, and a PR near one is shown it (Client A's run, ported) | FLAGGED | #47 |
| [69619](69619-change-aware-signals.md) | A pull request's tests emit the telemetry of the database, LLM or page code it changes (Client A's run, ported) | APPROVED | #47 |
| [69441](69441-test-client-roster.md) | A roster of synthetic test clients by category, each run by a unit test (Client A's run, ported) | FLAGGED | #47 |
| [69192](69192-ids-only-telemetry.md) | Client values never reach telemetry: planted canaries and shapes scanned in the capture, reported by place and kind (Client A's run, ported) | APPROVED | #47 |
| [69693](69693-infra-metrics.md) | Which infrastructure metrics each service must have covered (CPU, memory, instances, startup, requests, latency histograms, errors, pools, queues, job duration), and a scheduled live review of them. Client A's run, copied from ci-kit-fork; the Google Cloud metric types come from Google's metric lists | FLAGGED | #42 |
| [69674](69674-slo-burn-rate.md) | SLOs with multi-window, multi-burn-rate alerts as code (SRE Workbook 14.4 over 1h/5m, 6 over 6h/30m) and a proven SLI. Client A's run, copied from ci-kit-fork; here as google_monitoring_slo and select_slo_burn_rate in Terraform | APPROVED | #42 |
| [69741](69741-past-mistakes-and-proposals.md) | A proposal filed as an issue cites a saved Research Gate record, as a PR must (record from ci-kit-fork #26) | FLAGGED | #38 |
| [69720](69720-socket.md) | Socket's pull-request check is a required, blocking job beside the dependency audits (record from ci-kit-fork #25) | FLAGGED | #38 |
| [69573](69573-fix-proof.md) | A "Fixes #n" PR carries a test that fails on the base and passes on the head (record from ci-kit-fork #22) | FLAGGED | #38 |
| [68174](68174-tracked-exemptions.md) | Skip exemptions expire within 14 days and are tracked by an issue, in one shared module (record from ci-kit-fork #8) | FLAGGED | #38 |
| [70154](70154-self-hosted-ci-runners.md) | One single-use runner per job on a Spot VM in our own Google Cloud project, piloted on one non-required job first | FLAGGED | #21 |
| [70342](70342-planned-test-issues.md) | What a PR did not test is owed by an open, dated planned-test issue, checked weekly | FLAGGED | #20 |
| [69870](69870-actions-minutes.md) | Cut Actions billed minutes: per-job rounding, one run per change, canaries only when the security check changes | FLAGGED | #17 |
| [68188](68188-terraform-iam-rbac.md) | What a blocking check refuses in Terraform IAM (basic roles, wide service account roles, individual grants) | FLAGGED | #14 |
| [68147](68147-cost-labels.md) | Which cost labels Terraform resources must carry, and Google's label format rules | FLAGGED | #13 |
| [67929](67929-telemetry-testing-cardinality.md) | Tenant and trace ids off metrics (SDK series limit), and how CI tests telemetry | FLAGGED | #13 |
| [67924](67924-telemetry-diagnosability.md) | Which fields make a failure traceable to host, tenant and file:line | FLAGGED | #13 |
| [69793](69793-perf-table-link.md) | A performance table in a PR description links the run that measured it; a typed table fails (copied from client-a/ci-kit-fork) | APPROVED | #10 |
| [69316](69316-perf-per-test.md) | The performance check compares only tests both base and head ran, so adding tests is not "more work" (copied from client-a/ci-kit-fork) | FLAGGED | #10 |
| [66796](66796-figure-to-citation-ledger.md) | Check research figures in code (figure-to-citation) rather than with an LLM judge | APPROVED | #7 |
| [66591](66591-telemetry-proof-methods.md) | Prove telemetry by breaking emitters, or by capturing what tests emit | APPROVED | #4 |
| [66559](66559-merge-gate-required-checks.md) | A fixed central set of required checks, and how skipped or cancelled jobs count | FLAGGED | #4 |
| [66498](66498-fail-closed-security-checks.md) | Fail closed when a scanner cannot run; how ignore entries are managed | FLAGGED | #4 |

The performance check's design (ABBA order on one runner, an A/A noise floor, exact counts) comes from runs 64170, 64171,
64172 and 64181, kept together in [2026-10-28-performance-accuracy-gate.md](2026-10-28-performance-accuracy-gate.md), copied
from client-a/ci-kit-fork with the code. Those runs predate per-run records and evidence files.

Earlier runs on the same three questions (66399 to 66401, 66424, 66425, 66428, 66496, 66497 and 66547) ran before the 2026-10-29 engine
fix: their academic search used framing words as its query and pulled off-topic papers, and a run whose evidence step
failed could still score APPROVED, or they ran before the field-word filter, or hit a Perplexity rate limit. They are superseded by the runs above and not kept here.
