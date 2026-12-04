# Research Gate run 243407

**Decision it informs:** whether ci-kit adds an optional local pre-push gate that runs the tests a push touches and keeps receipts by git tree hash (ci-kit #129 follow-up).
**What the design does with it:** the hook is advisory and opt-in (`core.hooksPath .githooks`), since git lets any push skip it [1]; merge-gate stays the only proof. No study measures this design [2][3], so the hook logs commit, scope, cache hit, result and seconds to `.git/ci-kit-pre-push/log.jsonl` to measure its own worth, as practitioner guidance advises [4]. The receipt key adds the Python version and installed packages to the tree hash, because a key on the tree alone goes stale when the toolchain changes. Selection falls back to the whole suite for shared files and for code no test names.
**Our measurement:** on `81b7433` the hook ran 14 test files (507 tests) in 17.9 s against 52 s for the full suite, and the repeat push took 0.5 s from its receipt. A ci-kit PR run spends about 7 minutes in jobs and up to 2 hours waiting for runners.

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **243407**, run 2026-11-25
- Verdict **FLAGGED**, MEDIUM confidence, panel approval 50, not revised
- Evidence file: `docs/research/243407.evidence.json` (the 5 items this record cites)

## Question as researched

What do peer-reviewed studies and practitioner evidence show about local git pre-push hooks that run only checks scoped to changed files and cache passing results keyed by git tree hash, compared with relying on full CI pipelines? Cover measured effects on CI load and feedback latency, defect escape rates, flaky or non-hermetic cache hits, developer bypass (--no-verify) rates, and conditions under which local hooks add friction without measurable benefit. Include findings that contradict common advice, and state plainly where evidence is weak, contested, or absent. Prioritise controlled studies and empirical data, then official documentation, then practitioner sources labelled as such.

## Panel and engine flags

- The draft said [5] "contradicts common advice"; the panel showed it agrees with it. Not used as a contradiction.
- The draft cited abstract-only security papers as if they addressed hooks. Not used.
- The five-second bypass threshold [5] is a LOW-confidence practitioner claim with no measured rate. Not used as a target; the log measures our own bypass-relevant timing instead.

## What the evidence says

- A pre-push hook is advisory: `--no-verify` skips it [1] (official docs).
- Peer-reviewed CI studies measure CI adoption and failure triage, not local hooks [2][3]; delivery-time effects of CI adoption were small in a replication [2].
- Practitioner guidance favours narrow changed-file checks with caching and a time budget, and says to measure locally [4] (practitioner, no effect size).
- No source measures defect escape, cache staleness or bypass rates for this design. Those stay unknown until the hook's log has data.
