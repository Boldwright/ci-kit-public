# Research Gate run 68188

**Decision it informs:** what a blocking ci-kit check refuses in Terraform IAM for a multi-tenant Google Cloud platform (plan 38885bef subtask 2, item R).
**What the PR did with it:** the otel-contract check now refuses basic roles, service account user or token creator granted above the service account, and grants to individual users unless listed with a reason. Drift and the IAM recommender review are not static and are left to a runtime check.

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **68188**, 2026-10-30 04:49 UTC, engine 28f2fa09
- Verdict **FLAGGED**, confidence MEDIUM, panel approval 25, cost $0.07613, revised once
- Engine integrity: ok, parse_error false
- Evidence: 28 items, 14 HIGH (12 web retrieval, 16 academic, abstract level). Full items in `68188.evidence.json`.

## Question as asked

What do peer-reviewed studies, then official Google Cloud IAM documentation, then practitioner sources (labelled as such), show about enforcing least-privilege access control for cloud infrastructure defined as code? Cover: (1) study designs and sample sizes on how often cloud IAM policies are over-privileged, and which misconfigurations (basic or primitive roles such as owner, editor and viewer, grants to individual users rather than groups, project-wide service account impersonation such as roles/iam.serviceAccountUser at project level, service account keys) lead to incidents; (2) what Google Cloud documentation says about basic roles, granting to groups, service account user and token creator scope, and the IAM recommender and its observation window; (3) evidence on static checks of Terraform IAM in CI versus usage-based recommenders and drift detection after deploy, including false positives and what static checks cannot see; (4) what changes at about 1,000 client organisations with one project or folder per client. Include findings that contradict common advice. Say plainly where evidence is weak, contested, or absent.

## Question as researched (neutral and scholarly framing)

What do peer-reviewed studies, then official Google Cloud IAM documentation, then practitioner sources (labelled as such), show about enforcing least-privilege access control for cloud infrastructure defined as code, covering: (1) empirical study designs and sample sizes on prevalence of over-privileged cloud IAM policies and which misconfiguration types (primitive roles such as owner, editor, viewer; grants to individual users rather than groups; project-wide service account impersonation such as roles/iam.serviceAccountUser at project level; service account keys) are associated with incidents; (2) what Google Cloud official documentation states about primitive roles, granting to groups versus individuals, scoping of roles/iam.serviceAccountUser and roles/iam.serviceAccountTokenCreator, and the IAM recommender including its observation window; (3) empirical and practitioner evidence comparing static analysis of Terraform IAM resources in CI pipelines versus usage-based recommenders and post-deploy drift detection, including reported false-positive rates and categories of misconfiguration that static checks cannot detect; (4) how the enforcement and detection landscape changes at scale of approximately 1,000 client organisations each with one Google Cloud project or folder. Include findings that contradict common advice. State plainly where evidence is weak, contested, or absent.

## What the evidence says (paraphrased, item numbers are evidence positions)

- [3] Google calls the basic roles Owner, Editor and Viewer highly permissive and recommends more narrowly scoped roles. The check refuses them in Terraform.
- [5] Google's role reference lists the service account itself as the lowest grantable resource for roles/iam.serviceAccountUser and roles/iam.serviceAccountTokenCreator. The check refuses both on a project, folder or organisation.
- [4] roles/iam.serviceAccountUser attaches a service account to a resource but does not mint short-lived credentials; roles/iam.serviceAccountTokenCreator does. Both are in scope.
- [6] Google says granting Service Account User requires caution when the service account can do highly privileged operations.
- [1] A 2025 peer-reviewed study scanned Terraform in 812 open-source GitHub projects with Checkov and Tfsec, and access policy was the most adopted security category. It gives no over-privilege prevalence.

## Where the evidence is weak or absent

- [10] No study links basic roles, individual grants, project-wide service account roles or service account keys to incidents. The rules rest on Google's documentation and on Thor's requirement, not on measured incident data.
- Granting to groups rather than individuals is Thor's requirement (plan 38885bef subtask 2, item R). No retrieved item states or compares it, and the record says so.
- [11] No false-positive rate exists for static Terraform IAM checks, and no study compares them with usage-based recommenders or drift detection.
- [12] Static analysis sees declared grants only, not inherited or effective permissions, runtime use or drift. IAM drift and the weekly recommender review stay owed as runtime checks.
- [7] The retrieved page did not state the IAM recommender's observation window.

## Panel and engine flags

- [figure_check] 2 figure(s) are not verbatim in any item their sentence cites: 1,000 (cites [8]); 1,000 (cites [7], [11]).
- [table_fidelity] Major improvement: 812 [1], 300/10 [8], and the serviceAccountUser/TokenCreator distinctions [4,5] all trace correctly, and the fabricated 30-day and 10-50 pilot figures are gone. However, '1,000 organizations' still appears in recommendation 4 with no evidence item containing it, and the references list labels [10],[11],[12] as search notes, which is honest but means they cannot support factual claims.
- [direction_and_arithmetic] No reversed comparisons; the static-vs-runtime and inheritance/drift claims match [12] and [27]. But the draft's own inference that a blocking rule is 'stricter than Google Cloud's own guidance' is not stated in [3],[5],[6], which only express preference for narrower scopes, not a prohibition standard against which 'stricter' can be measured.
- [risk] The earlier 'flag-not-block' and 'non-preventive' assertions are now framed as pilot-and-measure with override tracking, which is a reasonable posture. Residual concern: recommendation 4's '1,000 organizations' scale advice rests on no evidence item, so readers could over-index on a number the literature does not support.
- [retrieval_notes] The draft cites [12], [10], [7], [11], notes written by the search step (absence or summary statements), not sources.
