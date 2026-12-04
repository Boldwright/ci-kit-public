## In three sentences
<!-- Required by merge-gate (ci-kit pr-summary). At most 3 plain sentences someone non-technical understands:
     what outcome we were not getting before, how this PR changes that, what was tested, and why those
     tests keep giving us confidence as we scale. ci-kit links this PR's run under it by itself, so leave
     run links out unless you mean a run of the current head commit. Replace this comment. -->

## In plain terms
<!-- Before: what you could not do or could not see. After: what you can now, and why it works.
     How it was tested: each claim links a recorded run. Telemetry: the traces or metrics that show it,
     or say plainly that there are none. -->

## Screenshot
<!-- Required by merge-gate (ci-kit pr-summary) when this PR changes what people see (pages, styles, images,
     screenshot baselines). Show before and after at phone (390) and desktop (1440) width: two images, or one
     side-by-side image whose alt text says before and after. Commit the images to this branch and link
     https://github.com/OWNER/REPO/blob/BRANCH/PATH?raw=true, or drag them into this description; ci-kit looks each
     one up so it is known to load. If only one width changes, say "phone only: <why>". Nothing visible changed:
     write "No visual change: <reason>". Replace this comment. -->

---

## Research
<!-- Required by merge-gate (ci-kit pr-summary). Name each Research Gate run this change acted on as
     "Research Gate <run>", one per design decision, and save each run to docs/research/<run>-<topic>.md
     (the engine frames every question neutral and scholarly). Say in a line what each run changed. -->

## Technical detail
### 1. Why the tests are enough (what they prove, the breaks they catch, where they are not enough)
<!-- What the tests prove, the mutation run that shows each can fail, and where they are not enough. -->
### 2. The change
<!-- The change in 2 or 3 sentences. -->
### 3. Safety (blast radius, rollback, what runs on merge, money or client data touched)
<!-- Blast radius, rollback, what deploys or runs on merge, any money or client data touched. -->
### 4. Impacted services (from telemetry: service.name and namespace)
<!-- service.name and service.namespace from otel-contract.toml and live traces; say plainly when telemetry cannot answer yet. -->
### 5. Performance and accuracy, before vs after
<!-- Point at "the performance job" of the run linked above (its Summary page has the measured table), or paste
     a before/after/delta table with the link of the run whose performance job measured this head commit (a table
     typed by hand fails), or say "not measured" and why. -->
### 6. OpenTelemetry
<!-- The traces, metrics, logs or spans this change emits, with the tag standard's resource tags, and the
     test that proves each one; or "not measured" and why, and the exemption issue that owes it. -->
### 7. Storage
<!-- What this change stores or reads: tables, payload bytes, retention, before vs after; or say plainly
     that it stores nothing new and why. -->
### 8. Not tested (each item links its open planned-test issue)
<!-- One list item per behaviour this PR did not test: what it is, why it could not be tested here, and the issue
     that owes the test, as #N (open, label planned-test, a "Due: YYYY-MM-DD" line). Or say "Nothing" and why. -->
### 9. Why this can't happen again
<!-- The class of issue this PR addresses, and the guard that fails CI if it comes back: a test, a mutation, a check
     or gate, a type, schema or constraint. A promise with no guard fails. -->

## Root cause (5 whys)

<!-- Fix PRs ("Fixes #n") only; delete for other PRs. Ask why at least five times, one numbered line per why; branch
with 3a / 3b when there is more than one cause. Each why cites evidence: a run, issue, commit, file or measured number. -->

Reproduced by: <!-- the failing test, bisected commit, or known-good comparison that pins the failure down -->

1. 
2. 
3. 
4. 
5. 

Root cause: 
Category: <!-- one of: code defect, test gap, missing guard, process, tooling or CI, configuration, dependency or vendor, requirements, data, capacity or performance, knowledge or docs -->
Fix level: <!-- root cause, or symptom with the issue that fixes the root cause (#n) -->

## Value claim

<!-- Enhancements (label type:enhancement) only; delete for other PRs. CI checks that each line carries evidence. -->

Expected outcome: <!-- who or what changes, and the number you expect to move -->
Baseline: <!-- that number today and where it came from (run, query, report), or "not measured" and how it will be -->
Proof it works: <!-- the acceptance tests by name, test_... -->
Value check: <!-- the date (YYYY-MM-DD) and follow-up issue (#n) that measures the value after release -->

