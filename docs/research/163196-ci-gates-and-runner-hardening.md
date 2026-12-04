# Research Gate run 163196

**Decision it informs:** how to gate "a note instead of a fix" in CI (unwired scripts, docs-only bug fixes, unguarded setup steps) and how to harden the self-hosted CI runner (RFC "CI gates for fixes that are notes, and self-hosted runner hardening", approved by Thor 2026-11-16).
**What the PR did with it:** GitHub recommends one-job ephemeral runners and separate automation that wipes the runner afterwards [1][3]; client-ci already gives each job a fresh container, so the change makes the job's own setup safe on any runner instead: `tools/test_env.py` changes nothing on a CI runner, keeps its server out of the working tree, and prepush removes it on exit. GitHub's 60 seconds is the re-queue limit for a runner that does not pick up its job, and a job with no runner waits up to 24 hours [2]: neither is an alert threshold, so the 60 s queue alert is Thor's decision. No retrieved study reports a false-positive rate for unwired-script, docs-only-fix or idempotency detectors, or shows that regression-test rules lower bug recurrence [5], so each new gate runs report-only and measures its own precision before it can block.

Not from the evidence: the 20-PR report-only window and the 80% precision bar (Thor's decisions 2026-11-16), and the audit of where each job runs (read from the three repos' workflows).

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **163196**, run 2026-11-16 21:09 UTC
- Verdict **FLAGGED**, MEDIUM confidence, panel approval 50, not revised. Panel: absence in this search means not retrieved, not proven absent.
- Evidence file: `docs/research/163196.evidence.json`

## Question as researched
What does peer-reviewed and empirical research show first (naming study designs and sample sizes where they exist), then official GitHub documentation, then practitioner sources (labeled as such), about: (1) static CI checks that flag newly added scripts not referenced from any entrypoint, hook, or workflow (dead or orphaned code detection), and their false-positive rates across study populations; (2) CI rules requiring bug-fix pull requests to change executable code and include a regression test that fails before the fix, versus documentation-only fixes, and whether such rules reduce bug recurrence in controlled or observational studies; (3) heuristic or static detection of non-idempotent setup steps and unguarded global state changes (package installs, service starts, global config writes) in pull requests, and the precision of such detectors as reported in evaluations; (4) automatically applying labels or blocking review based on these checks, and reported reviewer or developer reactions in user studies or surveys; (5) ephemeral one-job self-hosted GitHub Actions runners versus job-started and job-completed cleanup hooks for preventing cross-job state leakage, including any evidence that one approach outperforms the other or that both fail in documented ways; (6) measuring GitHub Actions queue wait time (job created_at to started_at), disk usage, and host identity per job with OpenTelemetry, and evidence-based alerting thresholds for queue wait. Include findings that contradict common advice. Say plainly where evidence is weak, contested, or absent.

## Findings
- [1] GitHub recommends ephemeral one-job runners, deregistered after one job, and does not recommend persistent ones.
- [2] A job not picked up within 60 seconds is re-queued; a job with no matching runner can wait up to 24 hours.
- [3] GitHub recommends separate automation to wipe an ephemeral runner afterwards.
- [4] An empirical study of almost 200 projects across ten languages documents workflow maintenance burden; it does not evaluate these gates.
- [5] No retrieved study reports whether regression-test rules for bug fixes reduce recurrence.
- [6] Developers' engagement with static analysis differs by context (2019); it does not measure reactions to automated blocking.
