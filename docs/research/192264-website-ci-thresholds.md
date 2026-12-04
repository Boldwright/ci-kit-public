# Research Gate 192264: which website CI checks should hard-fail, and at what thresholds

**Decision it informs:** site-gate (2026-11-19): which checks block a pull request and which are held to the ratchet instead.
**Run:** n8n execution 192264, 2026-11-19 19:21Z, verdict APPROVED, confidence HIGH, panel 75%, not revised, USD 0.04.

## Question as researched
What do peer-reviewed and empirical research, official documentation, and practitioner sources show about automated pre-merge CI checks for websites across the following dimensions: Lighthouse category score thresholds, title and meta description length limits, single-H1 rules, above-the-fold CTA visibility, tap target size standards (44px versus 24px as in WCAG 2.2), number of interactions required to reach a form, mobile autocomplete and inputmode attributes, and trust signals on landing pages? For each dimension: (a) what study designs and sample sizes exist, (b) is there empirical evidence linking the threshold or practice to search ranking, conversion rate, or usability outcomes, (c) how large is run-to-run variance in lab tools such as Lighthouse and Playwright layout checks when run in CI environments, and (d) what findings contradict common advice? State plainly where evidence is weak, contested, or absent. Prioritise peer-reviewed studies with named designs and sample sizes, then official documentation from Google and W3C, then practitioner sources labelled as such.

## Evidence (the run's items, numbered as in the run)
| [n] | Confidence | Source | Claim | URL |
|---|---|---|---|---|
| [1] | HIGH | Google Search Central | Google recommends that every page have a specified, descriptive, concise title, but it does not prescribe a character-count limit; title links may be generated from multiple page elements and truncated to fit the display context. | https://developers.google.com/search/docs/appearance/title-link |
| [2] | HIGH | Google Search Central | Google describes meta descriptions as short, unique summaries and may use them for snippets, but does not establish a universal character limit and may instead generate snippets from page content. | https://developers.google.com/search/docs/appearance/snippet |
| [5] | HIGH | Google Search Central | Google advises making the main visual title distinctive and prominent, often using the first visible H1, but the documentation does not require exactly one H1 per page. | https://developers.google.com/search/docs/appearance/title-link |
| [6] | MEDIUM | Practitioner accessibility synthesis | WCAG-related evidence in the retrieved material distinguishes a 24-by-24 CSS-pixel minimum associated with WCAG 2.2 Level AA from larger platform and usability recommendations such as 44-by-44 or 48-by-48 targets; the result does not establish that 44 px is universally required by WCAG 2.2. | https://github.com/andrew-shwetzer/human-experience/blob/main/ux-research.md |
| [10] | LOW | Practitioner articles and repositories | Practitioner sources assert conversion lifts from larger touch targets, fewer form fields, and trust signals, including claims of 15% higher mobile conversion, nearly 50% improvement from reducing a form from four to three fields, and 15–34% improvement from trust signals. | https://www.schalk-and-friends.de/en/magazine/these-7-usability-mistakes-are-costing-you-conversions/ |
| [11] | HIGH | Retrieved source set (a retrieval note, not a source) | The retrieved results contain no usable current-period figure for Lighthouse category scores, Lighthouse run-to-run variance, Playwright layout-check flakiness, interactions required to reach a form, autocomplete/inputmode effects, above-the-fold CTA visibility, search-ranking changes, conversion rate, or a validated usability index/task-success rate. | https://www.ijfmr.com/papers/2024/5/29091.pdf |

## What the sources support
- Google sets no length for titles [1] or descriptions [2]: missing ones are defects, length is not checked.
- Google does not require exactly one H1 [5]: not a hard fail (the Findability floor still scores it).
- The WCAG 2.2 AA target size is 24 by 24 CSS px; 44 px is platform guidance [6]: axe's target-size rule enforces 24.
- The conversion lifts are practitioner claims with no disclosed design [10]: they justify nothing that blocks.
- No usable figure ties a Lighthouse score to ranking or conversion, and none measures its run-to-run variance in CI [11] (the search step's own note, so "absent from this search", not "proven absent").

## What we built from it
- Hard fails: no title, no description, noindex on a launched site, no visible words, a 404 inside the site, axe critical or serious (including target size).
- Lighthouse, console errors, overflow and minor axe counts are ratcheted against the base commit, measured in the same job, with a 3-point tolerance on performance for lab noise (our choice, not a figure from the run).
