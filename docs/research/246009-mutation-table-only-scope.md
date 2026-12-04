# Research Gate run 246009

**Decision it informs:** whether a pull request that edits only the MUTATIONS table in `scripts/mutation_check.py` (its entries and the string constants they use) can run the entries it added or changed instead of the full set, after the full set took 45 minutes on #135 (run 45752934426) for a change that added one entry.
**What the design does with it:** changed lines are not a complete proxy for the mutants a change can affect; in one study 81% of commit-relevant mutants were outside the changed program region [2]. So the existing rules stay: an entry still runs when its own file or test files changed, or when its tests import a changed script. Only the rule "any edit of the runner runs everything" is narrowed, and only when the runner's code outside the table is identical at the merge base, compared as syntax trees, so the unchanged entries' outcomes cannot depend on the edit. A selected run can miss what the full run would catch, with a 30-40% difference in fault detection between strategies in one study [3], so pushes to main and the weekly run still check every entry. File-level selection could be precise and efficient in a separate study [6], which is the granularity the runner already uses.
**Our measurement:** of the 42 pull requests merged into main that changed `scripts/mutation_check.py`, 39 changed only the table (measured with this change's own comparison on each merge). #135 would have run 321 of its 834 entries instead of all of them: locally on 2 workers, at 12318d7, those 321 took 7.4 minutes (all caught) against 17 minutes for the full set, one run each. Savings are reported in wall-clock time, not entry counts (Research Gate 245526).

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **246009**, run 2026-11-26
- Verdict **FLAGGED**, MEDIUM confidence, panel approval 75, revised once
- Evidence file: `docs/research/246009.evidence.json` (the 6 items this record cites)

## Question as researched

What does peer-reviewed and empirical research show about selecting a subset of mutants or tests to run on a code change—variously called change-aware mutation testing, regression mutation testing, or diff-based mutant selection—compared with rerunning the full mutation set: what reductions in execution time are measured across what project sizes and mutation operators, how frequently does subset selection fail to detect faults that the full run would catch (fault-detection loss, mutation score delta), and under what conditions is restricting selection to changed files or changed mutants unsafe or insufficient? Prioritise controlled experiments and longitudinal studies with reported sample sizes and project counts; include findings that contradict common advice (e.g. that diff-scope selection is always safe, or that time savings are uniform); and state plainly where evidence is weak, contested, or absent. Official tool documentation and practitioner reports may be cited last and labelled as such.

## Panel and engine flags

- The panel flagged the draft's rounded Ekstazi and STARTS ranges as not verbatim in their source. This record uses the source's own figure, 86.24% for Ekstazi [4].
- The draft's suggestion to add reachability or data-flow analysis is not adopted: the runner selects by file and import, and the full set remains the check on main.

## What the evidence says

- Across 288 commits in five repositories, commit-relevant selection cut test executions by 4.28x on average [1] (peer-reviewed).
- 81% of commit-relevant mutants were outside the changed program region, which is evidence against treating changed lines as a complete proxy [2] (peer-reviewed).
- Selection strategies differed by 30-40% in fault detection, and standard techniques missed approximately 45% of subsuming commit-relevant mutants in small scopes [3] (peer-reviewed).
- File-level regression test selection cut executed mutants by 86.24% with Ekstazi [4], and the same study found file-level selection could be precise and efficient while method-level selection tended to be less precise [6] (peer-reviewed).
- Google's diff-based mutation analysis was evaluated on more than 70,000 code diffs [5] (industrial study).
- No retrieved study covers selection by edits to a mutant table itself. That case rests on the runner's code being unchanged, which this change checks, and on the full set running on main.
