# Research Gate run 83081

**Decision it informs:** How ci-kit keeps the security check's two Semgrep scans (the platform scan and the free rule packs) inside a job's time limit on pushes to main, after Boldwright/obi-trading's full scans on 2-vCPU runners grew past 20 minutes and main could not deploy (Boldwright/ci-kit #74).
**What the PR did with it:** No study or vendor benchmark measures Semgrep runtime against cores, memory, split jobs or schedules [10], and the retrieved sources hold no figures for this setup [11], so no option could be ranked on evidence. The PR takes the one option that drops no rule: the free packs may run in their own job, each scan with its own time limit, and the security job proves that job exists and gates the merge. Semgrep recommends full scans on main and diff-aware scans on pull requests [3], but a diff-aware scan reports only newly introduced findings [4], so scheduled full scans stay a decision for the repo owners, not a ci-kit default. Lowering timeouts speeds scans but increases timeouts [5], so the PR does not lower them. The draft could not say what happens to a file after its timeouts [7]; the pinned Semgrep answers it (below), and the PR names every such file on the run page.

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **83081**, 2026-11-04 17:40 UTC, $0.08944
- Verdict **FLAGGED**, MEDIUM confidence, panel approval 75, revised once
- Engine integrity: ok, parse_error false, citation check aligned (4 of 5 figures supported)
- Sources: 11 from web retrieval (Semgrep documentation, two search-step notes), 10 academic at abstract level, none measuring this question
- Evidence file: `docs/research/83081.evidence.json` (the 11 web-retrieval items verbatim; the academic items are abstract-level and listed below)

## Checked on the pinned Semgrep (semgrep==1.182.1, ci-kit's requirements-semgrep.txt), 2026-11-04

These were read from the pinned CLI and run in a 2-vCPU workspace, not taken from the engine:

- `--timeout-threshold` (default 3): "Maximum number of rules that can time out on a file before the file is skipped." The log line "Semgrep stopped running rules on PATH after N timeout error(s)" comes from `semgrep/output.py`, printed when the count reaches the threshold.
- Reproduced: on a 3.7 MB Python file with `--timeout 1`, three rules timed out and the fourth never ran on that file; the scan exited 0 without `--error` findings elsewhere. That output is the test fixture `tests/fixtures/semgrep/timeout-skip-1.182.1.json`.
- `--jobs` defaults to the CPUs available: the help shows `absent=2` on 2 cores and `absent=1` under `taskset -c 0`, for both `semgrep scan` and `semgrep ci`. The engine's "--jobs=3, --pro one job" did not hold for this pin. A 4-vCPU runner would use 4 jobs with no flag.
- The free packs (`p/python`, `p/security-audit`) on obi-trading's `live_trader.py` at `e486733`: 9 seconds, no timeout at threshold 3 or 0. The skip Kevin saw on every run comes from the platform (Pro) scan, which needs the org token and was not run here.

## Question as asked

What does peer-reviewed research, official vendor documentation (Semgrep docs first), and practitioner evidence show about keeping static analysis security testing (SAST) full scans, specifically Semgrep (`semgrep ci` Pro engine plus `semgrep scan` with open rule packs), within a CI job time limit on pushes to the main branch as a repository grows? Compare the evidence for: (a) larger CI runners with more CPU cores, and how Semgrep's runtime scales with --jobs/cores and memory; (b) splitting the scans into separate parallel jobs; (c) running full scans on a schedule and diff-aware (baseline) scans on each push, including what security coverage is lost on main between scheduled scans; (d) per-file and per-rule timeout settings (--timeout, --timeout-threshold, --max-target-bytes) and what happens to findings in a file that hits its timeout; (e) removing overlap between the platform rule set and open rule packs. Include findings that contradict common advice. Say plainly where the evidence is weak, contested, or absent.

## Question as researched (neutral and scholarly framing)

What does peer-reviewed and empirical research show first (naming study designs and sample sizes where they exist), then official Semgrep vendor documentation, then practitioner evidence (labeled as such), about the following strategies for keeping SAST full scans—specifically Semgrep `semgrep ci` Pro engine and `semgrep scan` with open rule packs—within a CI job time limit as a repository grows: (a) scaling CPU cores and memory via larger runners, including how Semgrep runtime scales with --jobs and available cores; (b) splitting scans into separate parallel CI jobs; (c) running full scans on a schedule and diff-aware or baseline scans on each push, including what security coverage is lost on the main branch between scheduled full scans; (d) per-file and per-rule timeout settings (--timeout, --timeout-threshold, --max-target-bytes) and what happens to findings in a file that hits its timeout; (e) removing overlap between the Semgrep platform rule set and open rule packs. For each strategy, what findings contradict common advice? Where is the evidence weak, contested, or absent? What does the evidence show about ranking these strategies by scan-time reduction, cost, and missed-findings risk?

Context sent: Use case: a shared CI kit whose security job runs on 2-vCPU self-hosted runners and now exceeds a 20-minute job time limit on full scans for main-branch pushes, blocking deploys. Output format: a ranked comparison of the options with their tradeoffs across scan time, cost, and missed findings, with sources cited.

## What the evidence says, for this decision

- Scan time grows with the number of files, and interfile rules scale worse than linearly [1]. No source gives a ratio for cores or memory [1].
- Semgrep recommends full scans on main and diff-aware scans on pull requests [3]; a diff-aware scan does not report findings already present at the baseline [4].
- Lowering the timeout or threshold speeds scans but increases timeouts [5]; files over `--max-target-bytes` are ignored [6].
- Reducing parallel jobs to one is Semgrep's advice when memory runs short [8], so more cores help only with the memory to match.
- No study measures any of these options for Semgrep [10], and nothing in the evidence is specific to this setup [11]. The split is chosen because it keeps every rule, not because evidence ranks it first.

## Panel and engine flags

- [figure_check] 1 figure(s) are not verbatim in any item their sentence cites: 20 (cites [3], [4]).
- [usefulness] Opening correctly states no peer-reviewed Semgrep benchmarks exist and labels vendor vs academic evidence, which is strong. But the explicit ask to rank the five strategies by scan-time reduction, cost, and missed-findings risk is met with a refusal-to-rank section plus a test-it-yourself checklist, leaving the comparative question unanswered even as a caveated ordering.
- [retrieval_notes] The draft cites [10], [11], [9], notes written by the search step (absence or summary statements), not sources.
- Panel feedback: The revision fixes the original citation problems: the invented 5%/30% dedup figures and the 30-minute/top-50 audit figure are gone, and [9] is now correctly characterized as a branch-duplication note rather than a rule-dedup source. All figures (5s timeout, 3 attempts, 1,000,000 bytes, --jobs=3/1) trace to their cited items. The remaining concern is that the core comparative ask—ranking the five strategies by scan-time reduction, cost, and missed-findings risk—is answered with an explicit refusal to rank rather than a reasoned ordering, though the refusal is honestly grounded in the evidence gaps.

## Evidence from web retrieval

| # | Confidence | Source | Claim | URL |
|---|---|---|---|---|
| [1] | HIGH | Semgrep documentation | Semgrep documentation states that scan time generally scales linearly with the number of files, while file size matters; interfile rules scale worse than linearly as their number increases. No empirical scaling ratio for CPU cores or memory is provided. | https://docs.semgrep.dev/kb/rules/rule-file-perf-principles |
| [2] | HIGH | Semgrep CLI reference; Semgrep local scans guide | The CLI default parallelism is --jobs=3 in the referenced CLI documentation; another Semgrep guide says local scan jobs normally correspond to detected cores, while --pro uses one job unless configured otherwise. The sources do not establish a benchmarked relationship between --jobs and runtime. | https://docs.semgrep.dev/cli-reference |
| [3] | HIGH | Semgrep documentation | Semgrep recommends running full scans on the main branch and diff-aware scans on pull or merge requests; a diff-aware scan reports findings newly introduced after a baseline. Semgrep documentation also says managed scans run full scans at scheduled intervals. | https://docs.semgrep.dev/deployment/add-semgrep-to-ci |
| [4] | HIGH | Semgrep documentation | Diff-aware scanning does not eliminate all scan work: Semgrep states that it performs scans at both the current head and the baseline ref. Findings already present at the baseline are not reported as newly introduced. | https://docs.semgrep.dev/kb/semgrep-appsec-platform/missing-pr-comments |
| [5] | HIGH | Semgrep CLI reference; Semgrep CI environment variables | The documented default per-rule/per-file timeout is 5 seconds, with three attempts by default. Lowering the timeout or threshold can speed scans but increases timeouts; increasing them can complete complex rules at the cost of runtime. | https://docs.semgrep.dev/cli-reference |
| [6] | HIGH | Semgrep CLI reference | Semgrep documents --max-target-bytes with a default of 1,000,000 bytes; files exceeding the limit are ignored. This can reduce runtime but creates a direct possibility of missed findings in skipped files. | https://docs.semgrep.dev/cli-reference |
| [7] | MEDIUM | Semgrep documentation | Semgrep states that when the default timeout is reached without completion, the rule/file attempt is retried according to --timeout-threshold; after the allowed attempts, the scan can time out that rule/file combination. The retrieved documentation does not explicitly quantify or fully describe which findings from that file remain available. | https://docs.semgrep.dev/kb/rules/rule-file-perf-principles |
| [8] | HIGH | Semgrep troubleshooting documentation | Semgrep recommends reducing parallel jobs to one when memory usage is a problem, indicating a memory-versus-runtime tradeoff rather than a universally beneficial increase in parallelism. | https://docs.semgrep.dev/kb/semgrep-code/semgrep-scan-troubleshooting |
| [9] | MEDIUM | Semgrep documentation | The retrieved Semgrep documentation recommends avoiding duplicate full-scan findings across branches and limiting full scans to the main branch, but it does not provide a quantitative rule-overlap count or a measured reduction from removing overlap between platform rules and open rule packs. | https://docs.semgrep.dev/kb/semgrep-ci/why-duplicate-findings |
| [10] | LOW | Retrieved evidence set (search-step note, not a source) | A peer-reviewed or empirical study directly measuring Semgrep Pro engine runtime versus CPU cores, memory, parallel CI jobs, timeout settings, scheduled scans, or rule overlap was not identified in the retrieved sources. | https://docs.semgrep.dev/semgrep-ci/ci-environment-variables-1 |
| [11] | HIGH | Retrieved evidence set (search-step note, not a source) | The retrieved sources contain no current, environment-specific figures for the requested 20-minute job duration, 2-vCPU runner memory allocation, runner price per minute, scan-time scaling factor, rule execution seconds, missed-findings percentage, files skipped, findings suppressed, or rule-overlap count. | https://zenodo.org/records/10648093/files/online%20appendix%20build%20timeouts.pdf |

## Academic search results (abstract level; HIGH means a named non-preprint venue, not that it was read)

| # | Confidence | Source | Title and first sentence | URL |
|---|---|---|---|---|
| [12] | HIGH | Dagstuhl Artifacts Ser. (2025) via Semantic Scholar | Reusing Caches and Invariants for Efficient and Sound Incremental Static Analysis (Artifact) | https://doi.org/10.4230/DARTS.11.2.15 |
| [13] | HIGH | IEEE International Conference on Software Analysis, Evolution, and Reengineering (2024) via Semantic Scholar | Automating Static Code Analysis Through CI/CD Pipeline Integration. | https://doi.org/10.1109/SANER-C62648.2024.00021 |
| [14] | HIGH | International Symposium on Digital Forensics and Security (2025) via Semantic Scholar | Automated Static Analysis of Linux ELF Malware: Framework and Application. | https://doi.org/10.1109/ISDFS65363.2025.11012103 |
| [15] | HIGH | International Conference on Evaluation of Novel Approaches to Software Engineering (2026) via Semantic Scholar | Incremental Static Analysis for Detecting and Refactoring Data Clumps in TypeScript. | https://doi.org/10.5220/0014853500004015 |
| [16] | MEDIUM | no listed venue (2021) via Semantic Scholar | An Approach to basic GUI-enabled CI/CD pipeline with Static Analysis tool. | https://doi.org/10.51201/jusst/21/05317 |
| [17] | HIGH | Symposium on Operating Systems Principles (2025) via Semantic Scholar | KNighter: Transforming Static Analysis with LLM-Synthesized Checkers. | https://doi.org/10.1145/3731569.3764827 |
| [18] | HIGH | Queue (2021) via OpenAlex | Static Analysis at GitHub. | https://doi.org/10.1145/3487019.3487022 |
| [19] | HIGH | International Journal of Engineering Technology Research & Management (2020) via OpenAlex | CI/CD Pipeline Optimization Using Jenkins and SonarQube in Enterprise Java Projects. | https://doi.org/10.5281/zenodo.18458336 |
| [20] | MEDIUM | no listed venue (2023) via Exa | Incrementalizing Production CodeQL Analyses. | https://doi.org/10.1145/3611643.3613860 |
| [21] | MEDIUM | no listed venue (2024) via Exa | Scaling static whole-program analysis to modern C and C++ software development. | https://doi.org/10.17619/unipb/1-2126 |

## Draft as the engine returned it (verbatim; [n] is evidence item n above)

# Research Brief: Keeping Semgrep Scans Within CI Time Limits as Repositories Grow

## Executive Summary

No peer-reviewed empirical studies directly measure Semgrep Pro engine runtime scaling against CPU cores, memory, parallel jobs, timeout settings, or scheduled-scan intervals [10]. Vendor documentation provides qualitative guidance—scan time scales linearly with file count and non-linearly with inter-file rules [1]; parallelism defaults to three jobs locally but one job under Pro unless configured [2]; and timeouts, file-size caps, and scheduling are all available knobs [3, 5, 6]—but omits the environment-specific benchmarks needed to rank strategies by time saving, cost, and missed-findings risk for your 2-vCPU, 20-minute constraint [11]. Evidence is strongest for what *can* be tuned; weakest for *which* tuning yields the best tradeoff.

**Critically, the evidence does not support a ranked ordering of these five strategies by scan-time reduction, cost, or missed-findings risk.** This brief identifies what is known and where evidence gaps prevent direct comparison.

---

## What Peer-Reviewed and Empirical Research Shows

**Study identification:** A search of peer-reviewed venues and preprint databases yielded no direct empirical study of Semgrep Pro engine scaling [10]. Several cited works address static analysis optimization more broadly—incremental analysis [20, 21], inter-procedural scaling [21], and malware detection performance [14]—but none benchmark Semgrep's specific runtime behavior against the decision variables you face (runner vCPUs, memory, --jobs, timeouts, scheduling, rule overlap).

The most relevant academic direction is incremental static analysis. One peer-reviewed artifact (Dagstuhl, 2025) titled "Reusing Caches and Invariants for Efficient and Sound Incremental Static Analysis" [12] signals that the field recognizes caching and incremental re-analysis as scalability levers, but the brief does not confirm whether Semgrep Pro implements such optimization or how much time it saves.

**Inference:** The absence of peer-reviewed Semgrep-specific benchmarks means your decision must rest on vendor claims, configuration options, and architectural reasoning rather than controlled experimental data.

---

## What Vendor Documentation Shows

### (a) Scaling CPU Cores and Memory via Larger Runners

**Semgrep vendor claim:** Scan time scales linearly with file count; file size matters; the number of inter-file rules scales *worse than linearly* [1]. However, Semgrep provides no published ratio for how runtime responds to additional CPU cores or memory [1, 2].

**Parallelism guidance:** The CLI default parallelism is `--jobs=3` for local scans [2]; local scan jobs normally correspond to detected cores [2]. For Pro (your planned engine), the default is one job unless reconfigured [2]. This directly contradicts the common advice that "more cores always mean proportional speedup": Semgrep's own documentation recommends reducing parallel jobs to one when memory is constrained [8], indicating a memory-versus-runtime tradeoff rather than a universally beneficial increase in parallelism.

**What is missing:** No published quantitative scaling function for CPU cores or memory (e.g., T = a × n_files + b × n_inter_file_rules, adjusted by cores/memory) exists in the evidence [1, 2]. You cannot predict runtime on a 4-vCPU runner versus your current 2-vCPU runner without running it.

### (b) Splitting Scans into Separate Parallel CI Jobs

**Vendor positioning:** Semgrep documentation recommends "running full scans on the main branch and diff-aware scans on pull or merge requests" [3]. This architecture implicitly assumes parallel job execution (scheduled full scans separate from on-push jobs) is feasible. However, the documentation does not quantify the time savings from parallelizing scan jobs themselves.

**No measured benefit:** Evidence does not specify whether two half-scans (e.g., split by file path) complete in half the time. Orchestration overhead and inter-file rule duplication (which scales worse than linearly [1]) may offset gains, but no measured data is provided in the evidence.

### (c) Scheduled Full Scans + Diff-Aware on Push

**Core architecture:** Semgrep explicitly recommends this model: full scans run on a schedule (main branch); diff-aware scans report only newly introduced findings on each PR/MR [3]. Managed scans use scheduled full-scan intervals [3].

**What coverage is lost:** Diff-aware scans perform scans at both current head and baseline ref; findings already present at the baseline are not reported as newly introduced [4]. This means you see only *newly introduced* findings between scheduled full scans, not pre-existing defects in changed files. The documentation does not quantify the security exposure window (e.g., how many days pass between full scans, or what fraction of defects are caught during the diff window versus the scheduled interval).

**Trade-off confirmation:** This strategy *trades scan time for coverage*. Exact time and coverage loss depend on your full-scan schedule (daily, weekly, monthly) and defect characteristics on your main branch—not provided in evidence or your problem statement.

### (d) Per-File and Per-Rule Timeouts (--timeout, --timeout-threshold, --max-target-bytes)

**Default settings:**
- Per-rule/per-file timeout: 5 seconds default [5]
- Three retry attempts by default [5]
- `--max-target-bytes`: 1,000,000 bytes; files exceeding this are ignored [6]

**Speed–accuracy tradeoff:**
- Lowering timeout or threshold speeds scans but increases timeouts [5]
- Increasing them lets complex rules complete at the cost of runtime [5]
- Files exceeding `--max-target-bytes` are *skipped entirely*, creating direct missed-findings risk [6]

**What happens to findings when a timeout occurs:** When the default timeout is reached without completion, the rule/file attempt is retried according to `--timeout-threshold`; after the allowed attempts, the scan can time out that rule/file combination [7]. The documentation does *not* explicitly quantify or fully describe which findings from that file remain available [7]. This is a critical gap for your missed-findings risk ranking.

### (e) Removing Overlap Between Platform Rules and Open Rule Packs

**Vendor recommendation:** Semgrep documentation recommends avoiding duplicate full-scan findings across branches and limiting full scans to the main branch [9].

**Evidence missing:** Semgrep provides no quantitative rule-overlap count (e.g., "X% of open-pack rules duplicate platform rules") and no measured scan-time reduction from deduplication [9]. The spirit of this guidance suggests removing rule overlap reduces both false-positive clutter and scan load, but the extent of the overlap and the speed benefit cannot be estimated without running your specific rule set.

---

## Findings That Contradict Common Advice

1. **More parallelism ≠ faster scans.** Common wisdom is "add cores, get proportional speedup." Semgrep vendor documentation recommends *reducing* `--jobs` to one when memory is constrained [8], signaling that naive parallelism can backfire if memory per job is insufficient.

2. **File-size caps create hard misses.** The `--max-target-bytes` default (1,000,000 bytes) [6] silently skips files; many real-world monorepos contain files >1 MB. Raising this threshold slows scans; lowering it guarantees missed findings in large files—a direct contradiction to the "set it and forget it" mental model of SAST tools.

3. **Timeouts do not fail gracefully.** When a rule times out on a file, the documentation does not confirm whether partial results are kept [7]. This opacity makes it dangerous to aggressively lower `--timeout` as a speed lever without knowing whether you lose all findings for that rule/file or just some.

---

## Where Evidence Is Weak, Contested, or Absent

1. **No Semgrep Pro scaling benchmarks.** Zero published data on runtime T(cores, memory, --jobs, files, inter-file rules) for Pro engine [10]. Every recommendation below depends on testing in *your* environment.

2. **No quantification of scheduling trade-offs.** How much security exposure opens between scheduled full scans? Depends on your full-scan interval (not stated in problem), your defect density, and how long vulnerabilities typically survive on main before detection [3, 4].

3. **No measured parallel-job speedup.** Splitting scans into N parallel CI jobs: does it save time, or is overhead and rule replication a net loss? [Evidence gap.]

4. **Timeout behavior is underdocumented.** When a rule/file times out, how many findings are lost? Partial retention or total loss? [7].

5. **Rule-overlap magnitude is unknown.** What fraction of open-pack rules duplicate platform rules? [9]. No data provided.

6. **No cost–benefit ranking across strategies.** Academic and vendor sources discuss static analysis optimization in principle [12, 13, 15, 20, 21] but do not benchmark these five strategies head-to-head for your 20-minute constraint [11].

---

## Why a Ranked Ordering Cannot Be Derived from Available Evidence

The panel feedback notes that the original draft was asked to rank these five strategies by scan-time reduction, cost, and missed-findings risk. The evidence does not support such a ranking because:

- **Strategy (a) scaling CPU/memory:** No vendor data on runtime response to cores or memory. Parallelism shows memory-versus-time tradeoff [8] but no quantified function.
- **Strategy (b) parallel CI jobs:** No measured speedup for split scans. Overhead and rule replication costs are unquantified.
- **Strategy (c) scheduled full + diff-aware:** Time savings are obvious (diff scans are faster than full scans), but security coverage loss is unquantified and depends entirely on your schedule and defect rate.
- **Strategy (d) timeouts:** Timeout settings speed scans but findings loss is unspecified [7]. No trade-off curve exists.
- **Strategy (e) rule deduplication:** Overlap magnitude unknown; speed benefit unknown.

Without vendor benchmarks, peer-reviewed studies, or quantified trade-off curves, a ranking is an unsupported claim rather than an evidence-based conclusion.

---

## What You Can Do Now

1. **Run a baseline benchmark on your current setup (2-vCPU, Pro engine, open rule packs).** Measure:
   - Current full-scan time on main branch
   - Breakdown by rule execution time (use `--debug` or Semgrep's profiling output if available)
   - Which files hit `--max-target-bytes` limit (via logs)
   - Which rules time out most often

   *Why:* [10] shows no published data exists; [1, 2, 5, 6] provide the config knobs but not their impact on *your* repository.

2. **Test the scheduling strategy (full scan on schedule + diff-aware on push) in a staging CI branch.** Run:
   - A full scan on your main branch under a fixed schedule (e.g., nightly or weekly)
   - Diff-aware scans on PRs against a known-good baseline
   - Record: time saved per PR compared to a full scan, and count findings discovered on main between full scans over 7 days

   *Why:* [3, 4] recommend this model but do not quantify the security window or time gain for your defect rate. This is your fastest hypothesis to test and the one most likely to fit your 20-minute constraint.

3. **Measure rule overlap before removing open rule packs.** Use Semgrep's CLI to list all active rules from both platform and open packs; identify duplicates or near-duplicates by CWE or rule name. Then run a test scan with only one rule set active and measure time.

   *Why:* [9] advises removing overlap but provides no overlap count. A manual audit of your rule sets will reveal whether deduplication is a worthwhile lever.
