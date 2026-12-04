# Research Gate run 252844

**Decision it informs:** whether `check_pr_summary.py --body FILE --repo OWNER/REPO`, the check an author runs before opening a pull request, should look up each "Not tested" link through the GitHub API as CI does, after #137 linked a pull request and an unlabelled issue, passed this check locally and failed pr-summary in CI (run 45749601057).
**What the design does with it:** no retrieved study measures how often local and server results disagree or whether a local mirror cuts failed builds, so the change rests on our own case (#137) and not on a measured rate. Local hooks can be bypassed and server CI stays the authority [1], so pr-summary in CI is unchanged and still decides the merge. OWASP advises keeping network-dependent checks out of pre-commit hooks [3]; this lookup is not a hook. It runs only when the author passes `--repo`, uses the read the same invocation already makes for the quality-floor rule, and fails closed: an issue that cannot be read is reported, never passed. Without `--repo` nothing is fetched and the output says the links were not checked. ING ran a subset of checks locally and left integration to the build server [5]; this check likewise mirrors only the one rule that needs the repository's issues.
**Our measurement:** one case, #137 (mistake_log b3e092cf): the local check passed and CI failed on this rule alone, costing a body edit and a CI rerun. Not a rate.

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **252844**, run 2026-11-27
- Verdict **APPROVED**, HIGH confidence, panel approval 100, revised once
- Evidence file: `docs/research/252844.evidence.json` (all 16 items, in the engine's order)

## Question as researched

What do peer-reviewed studies and documented engineering practice show about running continuous-integration checks locally before code submission (pre-commit or pre-push hooks that mirror server-side CI pipelines), including checks that involve network or API calls? What empirical evidence exists—naming study designs and sample sizes where available—on the frequency of disagreement between local and server-side CI results, and on whether local mirrors reduce the rate of failed server-side builds? What findings contradict the common advice to run full CI locally, and where is the evidence weak, contested, or absent? Prioritise controlled studies and large-scale repository analyses, then official tool documentation, with practitioner reports last and labelled as such.

## Panel and engine flags

- The engine's self-check rewrote two sentences before the panel: one that left out the study's own caveat on [6], and one that described [7] and [8] beyond their abstracts. The panel then approved, 4 of 4 seats.
- The draft's advice to keep local checks offline [3] is about pre-commit hooks that run on every commit. This lookup is an opt-in step before a pull request opens, so it is not adopted as a reason to stay offline; it is the reason the lookup needs `--repo` and fails closed.

## What the evidence says

- Across 418 ING projects and 349 open-source Java projects, 26% of observed builds failed [4] (peer-reviewed).
- ING ran unit tests locally before pushing and relied on the build server mainly to verify integration [5] (peer-reviewed, the same study).
- Local hooks can be bypassed or disabled, so server-side CI remains necessary for authoritative enforcement [1] (official documentation).
- OWASP recommends avoiding network-dependent checks in pre-commit and assigns them to CI [3] (official guidance). This contradicts the common advice to run the full pipeline locally.
- No retrieved study measures local and server disagreement, or compares failed-build rates with and without a local mirror. Evidence for the benefit is absent; the case for this change is our own failure on #137.

## Draft as the engine returned it

# Research Brief: Local CI Mirrors and Pre-commit Hooks

## Summary

Peer-reviewed studies document that 26% of CI builds fail across both industrial and open-source settings [4], but no controlled study directly measures whether local mirrors of server-side CI reduce that failure rate or quantify disagreement between local and server-side results. Official guidance (Git, pre-commit framework, OWASP) acknowledges that local hooks are bypassable [1] and recommends against running full test suites or network-dependent checks locally [3], while industry practice (ING) demonstrates partial pre-flight execution (local unit tests) paired with server-side integration verification [5]. No published study establishes a causal link between local CI mirrors and fewer failed builds, nor does any controlled trial compare outcomes between teams using local CI mirrors and teams without them.

---

## What Peer-Reviewed Studies Show

**CI Failure Rates: 26% (Scope and Source)**  
Vassallo et al. analyzed 34,182 failing builds across 418 industrial projects at ING and 349 open-source Java projects, finding that 26% of all observed builds failed in both contexts [4]. The study reports that ING ran local unit tests before push but relied on the build server "mainly to verify integration among developers' changes" [5]—it does not report whether the local step reduced server-side failures, nor does it quantify cases where local tests passed but server-side builds failed.

A 2026 empirical study of Travis CI reports that 10–20% of builds contained test failures and that 52% of failed builds (median) were preceded by another failed build [6]; however, the study itself notes these are CI-failure patterns, not evidence that local mirrors reduce failures.

**Absence of Comparative Data**  
No identified peer-reviewed study compares failure rates between teams using local CI mirrors and teams without them, or measures the frequency of local–server disagreement. The studies cited above examine CI failures post-facto but do not isolate the impact of pre-commit or pre-push hooks.

---

## What Official Documentation and Guidance Say

**Local Hooks Are Bypassable**  
Git documentation defines pre-commit and pre-push as client-side hooks that "can be bypassed or disabled by the developer, so server-side CI remains necessary for authoritative enforcement" [1]. This means local mirrors cannot replace server-side checks.

**Framework Recommendation on Scope**  
The pre-commit framework documents running the same hooks in CI using `pre-commit run --all-files`, while noting that checking only changed revisions is faster [2]. It does not claim that local execution reduces server-side failures.

**OWASP Guidance Against Full Local CI**  
OWASP DevSecOps Guideline explicitly recommends *avoiding* full test suites, slow SAST scans, and network-dependent checks in pre-commit hooks; it assigns those checks to CI and says only that local hooks should be mirrored server-side [3]. This contradicts the common advice to run complete CI pipelines before push.

---

## Contradictions to "Run Full CI Locally"

The most direct contradiction comes from OWASP [3], which advises against full test suites and network-dependent checks in pre-commit—the opposite of running a complete server-side CI pipeline locally. The rationale is implied but not explained in the guidance. 

ING's practice [5] also conflicts with the ideal: despite being a large enterprise, ING ran *only* unit tests locally and deferred integration testing to the server. If full local CI were cost-effective or failure-reducing, an organization of ING's scale would likely have implemented it.

---

## Where Evidence Is Weak, Contested, or Absent

- **No controlled trials** comparing outcomes (server-side failure rates, development velocity, defect escape) between teams using local CI mirrors and teams without.
- **No measurement of local–server disagreement.** No study reports how often a local CI hook passes but the server-side build fails (or vice versa), or what causes those mismatches.
- **No economic analysis.** The cost of running full CI locally (developer machine resources, build time, network/API overhead) versus the benefit (server-side failure reduction) is not quantified in any evidence item.
- **Network and API calls:** OWASP warns against them in pre-commit [3], but no study documents failure rates for local CI when external services are unavailable, cached, or changed between local and server.
- **Generalizability.** The one large empirical study [4] covers Java and one company's tech stack; findings may not transfer to Python, Go, or cloud-native CI/CD patterns.

---

## What You Can Do Now

1. **Accept server-side CI as authoritative** [1]. Design your CI tooling to assume hooks are bypassable and to treat the server pipeline as the final gate. Document this in your repository policy.

2. **Restrict local checks to fast, offline operations** [3]. Run linters, formatters, and local unit tests (no network calls) in pre-commit/pre-push; defer integration tests, SAST, and API-dependent checks to the server. This follows OWASP guidance and avoids the "prettier drift" failure mode seen in practitioner reports [16].

3. **Measure local–server disagreement on your own codebase.** Because no controlled study exists and no peer-reviewed evidence quantifies the rate of disagreement, instrument your CI to log when a local hook permits a commit but the server build fails (or vice versa). This gap is where evidence is entirely absent, and your own data will be the only direct measure available to your team.
