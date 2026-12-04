# Research Gate run 86331

**Decision it informs:** which checks ci-kit runs for small-business static websites on every pull request and every deploy, for sites served from Cloud Storage buckets behind one Google Cloud load balancer.
**What the PR did with it:** added a post-deploy live-host check (`web-smoke`) and a Terraform plan-order check (`plan-order`). The run found plan and mocked tests catch structural errors but not what shows on a real deploy, and named post-deploy live-host checks as the gap [5], [6]. It found automated accessibility tools precise but incomplete: axe-core recall of 36% and precision of 90% against expert audits [2], 17% of seeded defects missed by every tool in a small benchmark [1], and low agreement between tools on keyboard and focus issues [4]. An accessibility gate is left for a later PR. It found no evidence on visual diffs, read-back verification or mutation testing for these sites.

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **86331**, 2026-11-05 15:52 UTC
- Verdict **FLAGGED**, confidence MEDIUM, panel approval 25, cost $0.04221, not revised
- Engine integrity: ok, parse_error false
- Evidence: 28 items, 16 HIGH. The first 6 (the search evidence the draft cites) are in `86331.evidence.json`. Items 7 to 28 are scholar-index entries, most off topic (weld and pipeline inspection), and are left out.

## Question as asked

What does peer-reviewed and empirical research show first (study design and sample size), then official documentation (W3C WCAG, Google web.dev and Lighthouse, Playwright, Terraform, Google Cloud), then practitioner sources labeled as such, about which automated checks in CI and deploy pipelines catch real defects for small-business marketing websites served as static sites, and which add cost or false positives without catching defects? Cover: visual regression screenshot diffs, automated accessibility testing (axe and similar, share of WCAG issues detectable automatically), link, redirect and canonical checks, performance budgets and Core Web Vitals in lab versus field data, post-deploy smoke tests against the live host and CDN, read-back verification of uploaded objects, infrastructure plan and apply testing (mocked provider tests versus real ephemeral environments), form submission end-to-end tests, and mutation testing of the test suite. Include findings that contradict common advice. Say plainly where the evidence is weak, contested or absent.

## Question as researched (neutral and scholarly framing)

What does peer-reviewed and empirical research show (with study designs and sample sizes), followed by official documentation from W3C WCAG, Google web.dev and Lighthouse, Playwright, Terraform, and Google Cloud, followed by practitioner sources labeled as such, about which automated checks in CI and deploy pipelines detect real defects versus which add cost or false positives without detecting defects, for static-site small-business marketing websites? Cover: visual regression screenshot diffs; automated accessibility testing including axe and similar tools and the share of WCAG issues detectable automatically; link, redirect, and canonical checks; performance budgets and Core Web Vitals in lab versus field data; post-deploy smoke tests against the live host and CDN; read-back verification of uploaded objects; infrastructure plan and apply testing comparing mocked provider tests with real ephemeral environments; form submission end-to-end tests; and mutation testing of the test suite. Include findings that contradict common advice and state plainly where evidence is weak, contested, or absent.

## What the evidence says (paraphrased, item numbers are evidence positions)

- Automated accessibility: axe-core recall of 36% and precision of 90%, against 86% recall for expert reviewers, over 250 page and criterion records [2]. In a single-page benchmark with 30 seeded defects, axe-core found 16 and Lighthouse 15, and 17% were found by no tool [1]. A mapping of 38 studies found automated evaluation cannot replace expert or user testing [3]. Tools agreed on alt text, labels and contrast but not on keyboard operation, focus order or landmarks [4].
- Infrastructure: terraform plan evaluates configuration and generates an execution plan [5]. Ephemeral resources exist from Terraform 1.10 [6]. No study compares mocked provider tests with real environments.
- Contradicts common advice: a passing automated accessibility check is not evidence of WCAG conformance [2], [3].
- Weak or absent: no defect-detection or false-positive figures for post-deploy smoke tests, link, redirect or canonical checks, visual diffs, read-back verification, form tests or mutation testing on small static sites.

## Panel and engine flags

- [figure_check] the draft's "64% missed" is a computed complement of the 36% recall, not a figure in the item.
- [risk] scope axe's precision to its benchmark, not every site.
