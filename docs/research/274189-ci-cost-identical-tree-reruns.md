# Research Gate 274189: CI compute and latency where branches must be up to date before merge

**Decisions it informs:** whether main's push run of merge-gate may reuse the pull request's results when the merge commit's tree is the tested head's (`tools/tree_carry.py`, the `carry` job), whether a merge of main onto a head whose performance check passed needs timing again (`tree_carry.py --perf`), and how the merge queue wakes up (`merge-queue.yml`). Audit: project doc `claude/client-a-ci-runaway-claude-fixing-audit-2026-11-30.md`.
**Run:** n8n execution 274189, 2026-11-30 18:27Z, verdict APPROVED, confidence HIGH, panel 100%, revised once, about USD 0.076. Evidence: docs/research/274189.evidence.json (the first 6 items, the ones the draft cites from search; items 7 to 23 are scholar-index entries at abstract level, not used).

## Question as researched
What do peer-reviewed and empirical research (reporting study design and sample size), then official GitHub Actions documentation, then labeled practitioner sources, show about the following practices for reducing CI compute consumption and pull-request merge latency in repositories that enforce branch-up-to-date requirements before merge: (1) event and path filtering to separate PR metadata checks such as description or label validation from code-test jobs; (2) concurrency groups with cancel-in-progress semantics; (3) whether re-running the full test suite on the main branch after merge adds defect-detection value when the merged tree is identical to the previously tested PR head commit; (4) serial versus batched merge queues and the re-testing cost incurred after each queue update; (5) measurement noise and false-failure rates of performance-regression checks executed on shared or ephemeral CI runners; (6) whether local pre-push test runs that duplicate CI checks reduce or increase overall cost and end-to-end latency? Report findings that contradict common advice, and state plainly where evidence is weak, contested, or absent.

## What the sources support
- Cancelling a superseded run in the same concurrency group is documented, and documented as unsafe where side effects must complete [1]. The merge queue's own group stays uncancelled for that reason.
- No retrieved source shows any defect-detection gain from re-running a full suite on an identical, already-tested tree [6]. That item is the engine's synthesis (LOW), so it says the evidence is absent, not that the gain is zero.
- Undetected flaky failures were 9.8%–16.3% of failed pipeline runs across 8.8 billion test executions in four industrial projects [3]. A re-run on the same tree mostly re-samples this.
- Batching merges cuts runs under low conflict, but failed batches need bisection, which can raise latency and cost: a practitioner simulation of batch sizes 1, 4, 8 and 16, not a peer-reviewed measurement [4].
- Separating metadata checks from code tests is feasible, with no published measurement of the saving [5].
- Native merge-queue concurrency is a documented setting [2]; this repo's plan has no native queue.
- Local pre-push duplication of CI: no source measures it either way (the draft names it a gap).

## Decision
- Main's push run carries the pull request's code-run results when the merge tree is byte-identical to the tested head and that run passed. Any other tree, or anything unreadable, runs the whole gate. The nightly full runs still cover non-hermetic tests and runner drift, the risk the panel named.
- A merge of main onto a head whose performance check passed is not timed again. Main's own change is timed by its own pull request and by performance-nightly.
- Our own measurement, not from this run: 15 of 15 sampled merges on main had the tested head's tree, and main's push run used 4,727 of 25,496 runner-minutes in 14 days.
