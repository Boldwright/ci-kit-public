# Research Gate run 68147

**Decision it informs:** Which cost labels a blocking ci-kit check requires on every Google Cloud resource in Terraform, and what Google's label rules and billing export mean for a tenant label at about 1,000 clients.
**What the PR did with it:** Terraform resources now need `tenant` (client slug, or shared) and `cost-center` next to the existing labels, and literal label keys and values are checked against Google's format before they reach billing.

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **68147**, 2026-10-30 04:26 UTC, engine 28f2fa09
- Verdict **FLAGGED**, confidence MEDIUM, panel approval 75, cost $0.08164, revised once
- Engine integrity: ok, parse_error false
- Evidence: 33 items, 19 HIGH (11 web retrieval, 22 academic, abstract level). Full items in `68147.evidence.json`.

## Question as asked

What do peer-reviewed studies, then official Google Cloud documentation (resource labels, Cloud Billing export to BigQuery, label limits), then practitioner sources (labelled as such), show about attributing cloud cost by resource labels or tags in multi-tenant systems? Cover: (1) study designs and sample sizes on tag or label coverage and cost-allocation accuracy, and findings that contradict common advice; (2) Google Cloud label limits (keys per resource, key and value length and character rules), which resources and charges carry labels into the billing export and which do not (shared, untaggable or unlabelled costs); (3) whether a per-client or per-tenant label on resources works for about 1,000 client organisations versus attribution from usage telemetry for shared resources; (4) evidence on enforcing labels at deploy time (policy as code, CI checks) versus after-the-fact reporting. Include findings that contradict common advice. Say plainly where evidence is weak, contested, or absent.

## Question as researched (neutral and scholarly framing)

What do peer-reviewed and empirical studies (noting study designs and sample sizes), then official Google Cloud documentation on resource labels, Cloud Billing export to BigQuery, and label limits, then practitioner sources (labelled as such), show about attributing cloud cost by resource labels or tags in multi-tenant systems, covering: (1) empirical evidence on tag or label coverage rates and cost-allocation accuracy, including findings that contradict common advice such as the assumption that labelling alone achieves full attribution; (2) Google Cloud label limits including maximum keys per resource, key and value length limits, and character rules, and which resource types and charge categories carry labels into the billing export versus which do not, such as shared infrastructure costs, network egress, support charges, or resources that cannot accept labels; (3) comparative evidence on per-client or per-tenant labelling strategies at a scale of approximately one thousand client organisations versus attribution derived from usage telemetry for shared resources, including where each approach breaks down; (4) empirical or documented evidence on enforcing labels at deploy time through policy-as-code or CI pipeline checks versus after-the-fact reporting, including findings that contradict the assumption that deploy-time enforcement achieves high coverage; and where evidence is weak, contested, or absent, saying so plainly?

## What the evidence says (paraphrased, item numbers are evidence positions)

- [2] Each resource can have up to 64 labels; keys and values use lowercase letters, numbers, underscores and dashes, keys 1–63 characters and values up to 63 characters. This is the BigQuery labels page and is used here as the general rule.
- [5] Billing data for a label covers usage only from the date the label was applied, which is why the check blocks at deploy time.
- [6] Resource-level tags may take up to one hour to reach the BigQuery export, and resources that exist for less than an hour may not appear.
- [3], [4] The standard billing export has no resource-level cost; the detailed export has resource-level information. Cost per service and per tenant (step 4) needs the detailed export.
- [28] Shared clusters make cost accountability hard (practitioner source), so shared resources carry tenant=shared and per-tenant cost for them comes from telemetry.

## Where the evidence is weak or absent

- [8], [10] No study measures label coverage or cost-attribution accuracy, or tests deploy-time enforcement. The check makes labels present; it does not prove attribution is complete.
- [9] Google does not list which charges (egress, support, shared infrastructure) can be attributed by label.
- [11] No study compares per-client labels with telemetry-based attribution at approximately one thousand organisations.

## Panel and engine flags

- [figure_check] 1 figure(s) are not verbatim in any item their sentence cites: 100% (cites [10]).
- [table_fidelity] The 64-label, 63-character, one-hour propagation, and standard-vs-detailed export figures all trace correctly to [2], [6], [3] and [4], and the earlier misattributed '1,000 client organizations' claim has been removed. However, the ledger-flagged '100% coverage' figure still appears in Recommendation 1 attributed to [10], an absence note that contains no such number — remove the numeral or the citation.
- [retrieval_notes] The draft cites [10], [9], [11], notes written by the search step (absence or summary statements), not sources.
