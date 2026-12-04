# Research Gate run 76764

**Decision it informs:** How ci-kit's pr-summary requires screenshots on a pull request that changes what people see (ci-kit #66): how it tells a change is visual, what the screenshots must show, how it proves an embedded image loads in a private repository, and how an opt-out works.
**What the PR did with it:** The evidence does not show that screenshots speed review or raise acceptance: one observational preprint found no significant acceptance difference between pull requests with visual-regression results and those with images only, and slower resolution with the visual-regression results [1][2]. The rule is Thor's policy, not a finding, and the record says so. No source measures path-based detection [7], so visual detection is a heuristic each repository can extend or narrow in otel-contract.toml [screenshots]. No source sets viewport widths [8]: the phone and desktop pair is the house standard, and a section can say which one only applies and why. Images are looked up with the job token and the contents API at the pull request's own refs [4][5]; GitHub uploads cannot be fetched by a token, which no source measures either [9], so they pass on their address with a notice. No source measures opt-out abuse [10], so the reason is printed in the job summary for the reviewer to read.

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **76764**, 2026-11-02 18:20 UTC, $0.05112
- Verdict **FLAGGED**, MEDIUM confidence, panel approval 75, revised once
- Engine integrity: ok, parse_error false, citation check aligned (19 of 23 figures supported; the 4 misses are in the draft's own change log)
- Sources: 10 from web retrieval (one observational preprint, one code-review preprint, three GitHub docs pages, four search-step notes of absence), 23 academic at abstract level, none measuring this question
- Evidence file: `docs/research/76764.evidence.json` (the 10 web-retrieval items verbatim)

## Question as asked

What does peer-reviewed and empirical research, then official documentation, then labeled practitioner sources, show about requiring visual evidence (before/after screenshots) in code review for user-interface changes? Cover: whether screenshots in pull requests change review outcomes, defect detection or review time; how teams detect that a change is visual from changed file paths and how accurate path-based detection is (false positives and negatives); which viewport widths reviews should cover; how to verify that an image embedded in a GitHub pull request description actually resolves in a private repository (GitHub REST contents API, user-attachments uploads, raw URLs, authentication and redirects); and whether written opt-out reasons get abused. Include findings that contradict common advice. Say plainly where the evidence is weak, contested, or absent.

## Question as researched (neutral and scholarly framing)

What do peer-reviewed and empirical research, official documentation, and labeled practitioner sources show about requiring visual evidence (before/after screenshots) in code review for user-interface changes? Specifically: whether screenshots in pull requests change review outcomes, defect detection, or review time; how teams detect that a change is visual from changed file paths and how accurate path-based detection is (false positive and negative rates); which viewport widths code reviews should cover; how to verify that an image embedded in a GitHub pull request description actually resolves in a private repository (GitHub REST contents API, user-attachments uploads, raw URLs, authentication, and redirects); and whether written opt-out reasons get abused. Include findings that contradict common advice and state plainly where evidence is weak, contested, or absent.

Context sent: Informs the design of a CI check that fails pull requests containing visual changes unless the pull request description includes before/after screenshots that load. Output format: evidence-graded findings and concrete design constraints.

## What the evidence says, for this decision

- No significant acceptance difference was found between pull requests with visual-regression results and pull requests with images only (91.9% versus 86.6%), and the visual-regression ones took 3.75 times longer to resolve [1]. Observational, a preprint, and about Chromatic results, not plain before/after screenshots.
- Those pull requests also carried 10 times more discussion comments [2]: visual evidence widens the review conversation; it is not shown to find more defects.
- Longer review intervals and larger changes go with less useful review comments [3], an argument for one concise before/after image over many.
- GitHub's REST API is authenticated with a bearer token and its redirects are followed [4][5]; token scopes decide what private content a request sees [6].
- Absent: measured accuracy of path-based visual detection [7], an evidence-based set of viewport widths [8], resolution rates for GitHub uploads in private repositories [9], and abuse rates of written opt-outs [10].

## Panel and engine flags

- [figure_check] 4 figure(s) are not verbatim in any item their sentence cites: 3.75× (cites [3]); 607 (cites [1]); 10 (cites [5], [4]); 20 (cites [5], [4]).
- [table_fidelity] Core figures now trace correctly: 307/299, 91.9%/86.6%, 3.75×, 10×, and 1.75–4.5× all match [1]/[2]. However, the 'Changes Made' section still quotes '607' and '10–20 PRs' (the ledger flags these as not found in the cited items), and the '2–4 weeks' window is uncited. Reword the changelog to avoid restating corrected figures as sourced.
- Panel feedback: The revision fixes the original errors: the 607 count is gone, the 3.75× ratio is now attributed to [1], the unsourced 10–20 PR pilot range is removed, and the preprint status is stated. Remaining advisory issues are minor: the 'Changes Made' section quotes the corrected figures ('607', '10–20 PRs') in a way the citation ledger flags as unmatched, and the '2–4 weeks' measurement window and 'monthly' allowlist review are unsourced suggestions presented with a specificity that reads like findings. Deliver with those notes; the core evidence, comparisons, and hedges are sound.

## Evidence from web retrieval

| # | Confidence | Source | Claim | URL |
|---|---|---|---|---|
| [1] | MEDIUM | arXiv - What Are Developers Actually Discussing When Visual Regression Testing Results Appear in Pull Requests? | A 2026 empirical study of 307 pull requests using Chromatic visual-regression-test results and 299 pull requests containing image attachments without visual-regression results found no statistically significant acceptance-rate difference: 91.9% versus 86.6%. Visual-regression PRs had 3.75 times longer median resolution time and substantially more discussion comments. | https://arxiv.org/html/2608.07020 |
| [2] | MEDIUM | arXiv - What Are Developers Actually Discussing When Visual Regression Testing Results Appear in Pull Requests? | The same study reports that visual-regression-test PRs generated 10 times more discussion comments and 1.75 to 4.5 times larger code changes than image-only visual PRs. | https://arxiv.org/html/2608.07020 |
| [3] | MEDIUM | arXiv - What Makes a Code Review Useful to OpenDev Developers? An Empirical Investigation | Empirical code-review research reports that comment usefulness is associated with comprehensibility, politeness, reviewer experience, and review context; larger modified line counts and longer review intervals are negatively associated with usefulness. | https://ar5iv.labs.arxiv.org/html/2302.11686 |
| [4] | HIGH | GitHub Docs - Best practices for using the REST API | GitHub documents that REST API requests may return HTTP redirects, that redirects should be followed, and that authenticated requests receive higher rate limits than unauthenticated requests. | https://docs.github.com/en/rest/using-the-rest-api/best-practices-for-using-the-rest-api |
| [5] | HIGH | GitHub Docs - REST API endpoints for pull requests | GitHub documents authenticated REST endpoints for pull requests and shows bearer-token authorization in API requests. | https://docs.github.com/en/rest/pulls/pulls |
| [6] | HIGH | GitHub Docs - REST API endpoints for users | GitHub’s REST documentation distinguishes public and private authenticated-user responses and states that token scopes affect access to private information. | https://docs.github.com/en/rest/users/users |
| [7] | HIGH | No authoritative figure located in the retrieved sources | The available sources provide no measured false-positive or false-negative rates for classifying visual changes from changed file paths. | https://docs.github.com/en/rest/using-the-rest-api/best-practices-for-using-the-rest-api |
| [8] | HIGH | No authoritative figure located in the retrieved sources | The available sources provide no evidence establishing a universally correct set of viewport widths for code review of responsive UI changes. | https://docs.github.com/en/rest/users/users |
| [9] | HIGH | No authoritative figure located in the retrieved sources | The available sources provide no current-period percentage for GitHub user-attachment image-resolution success in private repositories. | https://www.rapidnative.com/blogs/collaborate-on-code |
| [10] | HIGH | No authoritative figure located in the retrieved sources | The available sources provide no current-period percentage for abuse of written opt-out reasons. | https://ar5iv.labs.arxiv.org/html/2302.11686 |

Academic results (23, abstract level only, none measuring this question) include "Visuals in Pull Request Descriptions: What Developers Show, Why, and How Review Differs" (Zenodo preprint, https://doi.org/10.5281/zenodo.23647357), "The Value of Effective Pull Request Description" (MSR, https://doi.org/10.1145/3793302.3793368) and "Code review guidelines for GUI-based testing artifacts" (Information and Software Technology, https://doi.org/10.1016/j.infsof.2023.107299). None was read past its abstract.
