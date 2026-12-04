# Research Gate 274177: failure modes of automated fix loops, and leases, retry caps and escalation

**Decisions it informs:** how the merge queue's `claude-fixing` label gets an owner, a deadline, an attempt cap and a hand-off to a person (`tools/fix_lease.py`, `fix-lease-sweep.yml`), and how the queue treats a PR whose only failure is its description (`tools/merge_queue.py`). Audit: project doc `claude/client-a-ci-runaway-claude-fixing-audit-2026-11-30.md`.
**Run:** n8n execution 274177, 2026-11-30 18:24Z, verdict FLAGGED, confidence MEDIUM, panel 50%, revised once, about USD 0.065. Evidence: docs/research/274177.evidence.json (all 33 items, in run order).

## Question as researched
What does peer-reviewed and empirical research show, by study design and sample size, about failure modes in automated program-repair agents and CI auto-fix loops—specifically silent stalls where a work item is claimed but not processed, infinite retry loops, lock or lease expiry, and missed escalation to humans—and which control patterns (lease or visibility timeouts with heartbeats, max-retry caps, dead-letter queues, idempotent state machines, circuit breakers) have measured evidence of reducing those failure modes? What findings contradict common advice, and where is evidence weak, contested, or absent? Official documentation from GitHub and cloud queue services should follow peer-reviewed sources, and practitioner sources should be included but labeled as such.

## What the sources support
- No study reports stall rate, lease or lock expiry, missed escalation or wasted runs for pull-request auto-fix loops [11].
- No study compares lease timeouts, heartbeats, retry caps, dead-letter queues, idempotent state machines or circuit breakers in program repair or CI auto-fix [12].
- Retries past the first buy little: 49.00% with one retry, 50.00% with three, 51.67% with five, in one system with no replication [6].
- Failure memory did not reliably improve retries: 181 failed attempts, none of the gains significant after correction [5].
- Agents do not fail fast: failed repairs used 33%–440% more input tokens and 35%–330% more execution time, over 404 bugs and 1,616 trajectories [7].
- Each additional failed CI check cut the odds of an agentic pull request merging by about 15% [9].
- Capping execution cut tokens 56–62% and wall time 48–54% for a 1.25-percentage-point, statistically nonsignificant resolve-rate gap [4]. This is the only control with a measured effect.

## Panel and engine flags
- The draft subtracted the retry figures into a percentage-point span that is not in the item. This record uses the item's own figures only.
- Items 13 to 33 are scholar-index entries cited by title, mostly off topic, kept in the evidence file but not used.

## Decision
- The lease, heartbeat and hand-off mechanics come from queue practice, not from program-repair evidence, so they start report-only and their values are starting points, not findings.
- The attempt cap is supported in direction by the weak returns of more retries and by the cost of failed attempts, not in value.
- Our own measurement, not from this run: in 14 days the queue put `claude-fixing` on 66 times, the label came off 69 times by hand, the longest wait was 42.9 hours, and 18 of 70 drops failed only the description check.
