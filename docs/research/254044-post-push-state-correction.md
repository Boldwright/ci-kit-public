# Research Gate run 254044

**Decision it informs:** whether the session guard for a branch pushed from a shallow clone with no remote-tracking ref (Boldwright/bw-memory#288, MK-0009) should block the push, warn, or fix the clone's state after the push, and whether repos should carry it.
**What the design does with it:** Git defines remote-tracking branches as refs that generally match the right-hand side of a configured fetch refspec [5], and a `--depth 1` clone's refspec maps only main, which is the cause. Git hooks can either verify before an operation or notify after it completes [2]; a hook that runs after a push cannot undo it, so the guard fixes the clone's state (adds the branch refspec, fetches it, sets the upstream). Client-side hooks are not copied when a repository is cloned [1], which is why each repo carries the installer and settings in `.claude/`.
**Our measurement:** mistake_log holds 8 occurrences from 2026-11-19 to 2026-11-27. No retrieved study compares fixing state after a command with blocking or warning, so the choice rests on the mechanism and that record, not on a measured rate. The panel's risk note, that a silent fix can hide a problem, is answered by reporting every fix and every unsent commit back to the session.

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **254044**, run 2026-11-27
- Verdict **APPROVED**, HIGH confidence, panel approval 75, not revised
- Evidence file: `254044.evidence.json` next to this record (all 8 items, in the engine's order)

## Question as researched

What do peer-reviewed studies, official documentation, and documented practitioner sources show about preventing repeated operator mistakes in developer tooling through automatic post-command state correction (self-healing or auto-remediation hooks) versus command blocking or warning-only approaches? What does empirical and experimental research show about git client-side hooks and post-command hooks in automated or AI-agent coding workflows, and about how git maintains remote-tracking references in shallow or single-branch clones? What findings contradict common advice, and where is the evidence weak, contested, or absent?

## Panel and engine flags

- [risk] No harmful advice, but the draft's recommendation 2 cites [1][2][3] as if they were logging references, and its contradictions section is empty although the question asked for contradictions. Neither is relied on here.

## What the evidence says

- Remote-tracking branches follow another repository and generally match the right-hand side of a configured fetch refspec [5] (official documentation).
- Hooks can verify before an operation and abort it, or notify after it completes [2] (official documentation).
- Client-side hooks are not copied when a repository is cloned [1] (official documentation).
- No retrieved study compares blocking, warning and fixing state after a command for preventing repeated mistakes. Evidence on that comparison is absent.

## Draft as the engine returned it

# Research Brief: Post-Command State Correction vs. Blocking in Developer Tooling

## Best-Supported Answer

The evidence does not establish that automatic post-command state correction (self-healing hooks) prevents repeated operator mistakes better than command blocking or warnings. Official Git documentation confirms that client-side hooks can run after operations complete (post-notification) or block them beforehand [2], and that post-checkout hooks execute after clone and checkout [3]. However, **no peer-reviewed study directly compares the effectiveness of these three approaches**—blocking, warning-only, and auto-remediation—in preventing repeated mistakes in developer or AI-agent workflows. The strength of evidence on this central question is absent.

## What Peer-Reviewed and Empirical Studies Show

A case study of AI coding agents over six weeks identified 118 agent failures, with documentation drift as the largest failure class at 40.7%; the study mentions runtime hooks and pre-commit checks but **does not establish comparative causal effectiveness** between them [7]. This is a small, single-system practitioner case study (arXiv preprint), not a controlled comparison.

An empirical study of 567 Claude Code pull requests across 157 open-source projects reports that 83.8% were eventually merged and 54.9% of merged pull requests were integrated without further modification [8]. This shows agent-generated code quality overall but does not isolate the role of hooks or state correction.

An analysis of 1,248 GitHub Agentic Workflow files found that 62.1% contained code blocks and had a median instruction length of 556.5 words [6]. This documents workflow structure but does not test whether post-command auto-remediation reduces operator error.

## Official Documentation: Capabilities, Not Comparative Effectiveness

Git's official documentation defines client-side hooks as optional programs invoked at specified points in execution, distinguishing pre-verification (which can abort an operation) from post-notification (which runs after an operation completes) [1][2]. Post-checkout hooks run after checkout and also after clone unless no checkout is requested [3]. Remote-tracking branches are refs that follow another repository and generally match the configured fetch refspec [5]. Shallow clones have intentionally cut parent links; depth can be changed with `git fetch --depth` or removed with `--unshallow` [4].

These facts establish *what* hooks can do, not *whether* post-command remediation outperforms blocking or warnings for reducing repeated mistakes.

## Findings That Contradict Common Advice

None identified. The evidence does not contradict the advice to use post-command hooks, blocking, or warnings; it simply does not compare them.

## Where Evidence Is Weak, Contested, or Absent

**Absent:**
- Comparative empirical studies of blocking vs. warning-only vs. auto-remediation hooks in preventing repeated operator errors
- Controlled experiments measuring mistake recurrence rates across these three intervention types
- Studies isolating the effect of post-command hooks (or any hook type) on mistake prevention in AI-agent coding workflows
- Evidence on whether client-side hooks remain effective when agents do not explicitly invoke them, or when shallow clones limit the refs available for remote-tracking branch updates

**Weak:**
- The single case study of AI agent rules [7] is 118 failures in one personal system over six weeks, with no comparison group and no controlled variation of hook types

**Implicit gaps:**
- Whether documentation drift—the largest failure class [7]—can be addressed by hooks at all, or requires process changes outside tooling
- Whether post-command auto-remediation risks masking root causes of repeated mistakes, allowing operators (or agents) to avoid learning correct behavior

## What You Can Do Now

1. **Specify the user population and mistake class.** The brief assumes operator mistakes, but the evidence on AI-agent workflows is separate from human developer patterns. Define whether the session hook targets repeated human error, agent error, or both. This will determine which empirical studies (if any) apply.

2. **Test blocking, warning, and auto-remediation in A/B design on your own workflow.** Until peer-reviewed comparisons exist, instrument your repository with two hook implementations—one that blocks, one that auto-remediates—and measure mistake recurrence over at least two sprints. Log hook invocations with [1][2][3] to track when and why each fires.

3. **Document what "repeated mistake" means operationally.** The case study of agent rules [7] identified 40.7% of failures as documentation drift, which hooks may not prevent. Clarify whether your session hook targets state inconsistencies (where post-command correction is plausible) or knowledge/planning errors (where blocking and warnings might be more appropriate). This will inform whether the hook should run *after* a command or *before* it.
