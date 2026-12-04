# ci-kit

The shared merge-gate for every Boldwright repository: the checks a pull request must pass
before it can merge. Each repo's `merge-gate` workflow runs its own tests, then three jobs that
each use this repo as an action, pinned to one ci-kit commit:

```yaml
  security:
    runs-on: ubuntu-latest
    permissions: {contents: read}
    steps:
      - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262  # v4.4.0
        with: {persist-credentials: false, fetch-depth: 0}
      - uses: Boldwright/ci-kit@<full commit sha>
        with:
          check: security          # or: descriptions, otel-contract (with junit-artifact)
          semgrep-app-token: ${{ secrets.SEMGREP_APP_TOKEN }}
```

It is an action rather than a reusable workflow so GitHub downloads these files itself under the
org's Actions Access setting; ci-kit stays private and no extra token is needed.

- **Test descriptions:** every test states, in plain English, the rule it guards.
- **OpenTelemetry contract:** traces, metrics, logs, DB monitoring and GenAI spans, each proven
  by a test that passed in the same run, exported through the Collector to Google Cloud and
  ClickHouse.
- **Tags (telemetry tag standard v1):** `[signals.resource]` is required and lists every section 1
  tag (`service.name`, `service.version`, `deployment.environment.name`, `service.namespace`,
  `vcs.repository.url.full`, `vcs.ref.head.revision`, `bw.component.kind`, `bw.owner`), proven like
  any signal. High-cardinality keys (commit SHA, run or request ids, instance id, and since D7 the
  tenant ids `bw.tenant.id` and `bw.client` and trace or span ids) may not be metric attributes.
  Every labelable `google_*` Terraform resource carries the labels `service`, `env`, `namespace`,
  `owner`, `managed-by`, `tenant` (the client slug, or `shared` on a platform resource) and
  `cost-center` (Cloud SQL in `settings.user_labels`, monitoring resources in `user_labels`), and
  literal label keys and values must be valid Google Cloud labels: lowercase letters, digits, `_` and
  `-`, at most 63 characters, keys starting with a letter (Research Gate 68147).
- **Diagnosability (D1 to D7):** every repo that runs something declares `[signals.diagnosability]`:
  a failure must be traceable from telemetry alone to its host, tenant and file:line. Its `tests` run
  and are break-proven like any signal, and `[signals.diagnosability.covers]` names which of them
  prove each requirement: D1 error span with an exception event, D2 the injected file and line, D3
  the error log carries the trace and span id, D4 Error Reporting can group it, D5 the host or the
  cloud trio plus instance id, D6 `bw.tenant.id` on the span and error log, D7 no tenant or trace id
  on metrics. Research Gate 67924 and 67929.

  ```toml
  [signals.diagnosability]
  tests = ["tests/test_diag.py::test_injected_fault_names_host_tenant_and_line"]
  [signals.diagnosability.covers]
  D1 = ["tests/test_diag.py::test_injected_fault_names_host_tenant_and_line"]
  # ... D2 to D7, each naming at least one test from the list above
  ```
- **RBAC (Terraform IAM):** no basic roles (`roles/owner`, `roles/editor`, `roles/viewer`), no
  `roles/iam.serviceAccountUser` or `roles/iam.serviceAccountTokenCreator` on a project, folder or
  organisation (grant it on the one service account), and no grant to an individual `user:` unless
  `[[iam_individual_grants]]` names the member with an 8+ word reason (the organisation admin, say).
  Applies to every `google_*_iam_member|binding|policy` resource and `google_iam_policy` data block.
  Static only: inherited or effective permissions and drift after deploy need a runtime review.
  Research Gate 68188.
- **Exemptions:** a signal, `collector`, `labels` or `iam` that is not built yet may be exempted:

  ```toml
  [[exemptions]]
  signal  = "traces"
  reason  = "traces are built in plan 38885bef subtask 6, not merged yet"
  expires = 2026-11-12          # at most 14 days out; renew by editing the date
  ```

  The exemption is printed first on the run page. The check finds the GitHub issue that tracks it, or
  opens one, so the fix is owed by a later PR: give the otel-contract job `issues: write`. It fails
  when the date has passed or is more than 14 days out, when the issue was closed while the exemption
  is still in the file, or when no issue can be found or opened (Research Gate 67056).
- **PR summary (`check: pr-summary`):** the description opens with "In three sentences": what
  outcome we lacked, how the PR changes it, what was tested (linking the Actions run), and why those
  tests keep giving confidence as we scale. Copy `.github/pull_request_template.md` into each repo and
  add `types: [opened, edited, synchronize, reopened]` to its `pull_request` trigger so editing the
  description re-runs merge-gate. The check confirms the section is there, short and linked; whether
  the sentences are good is still the reviewer's read. The description must also name at least one
  "Research Gate <run>", and each named run needs a saved record in `docs/research/` whose researched
  question is scholarly and neutral and whose verdict is not HOLD (see below). Each record must also state
  its run's figures correctly: every figure on a line the author wrote that cites `[n]` must be word for
  word in evidence item n, read from `docs/research/<run>.evidence.json` (saved with the record, Research
  Gate skill Step 6) or the record's own evidence tables. Misses in the engine's verbatim draft and flags
  are printed as notices and do not fail; records dated before 2026-10-30 without evidence get a notice.
  The ledger (`scripts/citation_ledger.js`) is vendored from Boldwright/n8n-platform and pinned by hash on
  both sides. Needs Node on the runner (GitHub's ubuntu runners have it); without it the check fails.
  Below the summary the description carries the technical report, one section each: **Why the tests
  are enough, The change, Safety, Impacted services, Performance and accuracy, OpenTelemetry,
  Storage, Not tested, Why this can't happen again**. The last one names the class of issue and the guard that
  fails CI if it comes back (a test, mutation, check, gate, type, schema or constraint); a promise with no guard
  fails (Research Gate 104108). Performance and accuracy holds a before/after/delta table, or says "not measured" and
  why; OpenTelemetry names the signals the change emits, or says "not measured" and why.
  **Not tested** lists each behaviour the PR did not test, one list item each, and each item links the
  issue that owes the test as `#N`: an open issue in the same repository, labelled `planned-test`, with
  a `Due: YYYY-MM-DD` line that has not passed. The check looks each one up, so give the pr-summary job
  `issues: read` next to `actions: read`. With nothing untested the section says "Nothing" and why. A
  planned-test issue closes only with a link to the run that proves the test (Research Gate 70342).
  **The run link writes itself (ci-kit #22):** when "In three sentences" links no run, the check adds a line
  naming this run and the head commit it tests, between `<!-- ci-kit:run -->` markers, and rewrites it on the
  next push. Give the pr-summary job `pull-requests: write` for that; an edit made with the job token starts
  no new run. The line is not counted as one of the three sentences. A run linked by hand must have tested the
  pull request's current head commit, or the check fails.
  **Screenshots (ci-kit #66, Research Gate 76764):** a pull request that changes what people see (pages, styles,
  images, screenshot baselines; fixtures, `docs/` and `.github/` excluded) has a `## Screenshot` section with
  before and after images at phone (390) and desktop (1440) width, or says which one only and why. Every image is
  looked up: a link in this repository is fetched with the contents API at the head commit, the head branch or the
  base branch, and must be an image file; a malformed link (stray backticks, spaces) fails as written; another host
  fails. Drag-and-drop uploads (`github.com/user-attachments/...`) pass on their address with a notice, since the
  job token cannot fetch them. `No visual change: <reason of 5+ words>` opts out, and the reason is printed for the
  reviewer. The check lists the pull request's files, so the job needs `pull-requests: read` (it already has write
  for the run link). Tune what counts as visual in `otel-contract.toml`: `[screenshots] paths = ["sites/*/header/*.mjs"]`
  adds globs, `ignore = [...]` drops some. No study measures path-based detection, so treat it as a heuristic and
  extend it when a visual change slips through. Offline: `check_pr_summary.py --body FILE --changed FILE`.
- **Type label (pr-summary):** every pull request carries exactly one of `type:fix` or `type:enhancement`; none or
  both fails. `type:fix` (or `Fixes #n` with no type label) requires a `## Root cause (5 whys)` section: how it was
  reproduced, at least five numbered whys each citing evidence, the root cause, a category and a fix level.
  `type:enhancement` requires a `## Value claim`: expected outcome, baseline, the acceptance tests by name and a
  dated value check with its follow-up issue (Research Gates 126484, 126494, 126555). Create both labels in the repo
  and add `labeled, unlabeled` to the workflow's `pull_request` types so a label change re-checks it at once.
- **Assumptions and unknowns (pr-summary, agent harness PR 1, Thor 2026-11-16):** a repo that keeps the agent's unknowns
  ledger (`agent/unknown.py`, fragments in `.agent/unknowns.d/<branch>.jsonl`) needs a `## Assumptions and unknowns`
  section. It names every open entry by id, or says "None" and why. pr-summary fails on:
  - an entry without a real check in `tried`
  - an ASSUMED entry without its assumption
  - an id the ledger does not hold
  - an open BLOCKING entry with no issue

  More than 3 open ASSUMED entries add the label `needs-human-review` (the job's `pull-requests: write`), and the check
  fails if the label cannot be added. A repo with no `.agent/` folder is not checked. The Stop hook
  `agent/unknowns_gate.py` holds the agent to the same rules during the session. See `agent/README.md`. Research
  Gates 159447, 159500 and 159622.
- **Planned tests (`check: planned-tests`, weekly):** fails when any open `planned-test` issue is past
  its due date or has none, so a late promise turns the Monday run red. Run it as its own job with
  `if: github.event_name == 'schedule' || github.event_name == 'workflow_dispatch'` and
  `permissions: {contents: read, issues: read}`, outside merge-gate: a late issue belongs to the repo,
  not to whichever pull request is open. Name the job `planned-tests`: a pull request's run skips it, and
  pr-summary accepts a linked run where that job, and only that job, was skipped (never failed).
- **Security:** secrets (gitleaks), code (Semgrep), dependencies, and the CI configuration
  itself (zizmor, every action pinned to a commit SHA). A `.gitleaksignore` entry needs a reason
  of 5+ words and `expires YYYY-MM-DD` (at most a year out) on the line above it.
- **Semgrep time limits (`check: semgrep-packs`, Boldwright/ci-kit #74, Research Gate 83081):** the security job runs
  two Semgrep scans, the platform scan (org token) and the free rule packs, back to back. When their full scans on a push
  to main outgrow the job's time limit, run the packs in their own job so each scan gets the whole limit. No rule is
  dropped and pull requests stay diff-aware. The security job then reads its own workflow file and fails unless a job runs
  `check: semgrep-packs` and every job that needs security (the merge gate) needs that job too:

  ```yaml
  security:
    # ... as above, plus:
        with:
          check: security
          semgrep-app-token: ${{ secrets.SEMGREP_APP_TOKEN }}
          semgrep-packs-job: "true"
  semgrep-packs:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    permissions: {contents: read}
    steps:
      - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262  # v4.4.0
        with: {persist-credentials: false, fetch-depth: 0}   # the merge base for a pull request's diff-aware scan
      - uses: Boldwright/ci-kit@<the same full commit sha>
        with:
          check: semgrep-packs
          semgrep-app-token: ${{ secrets.SEMGREP_APP_TOKEN }}   # required on PRs: without it the packs run fewer rules
  merge-gate:
    needs: [tests, security, semgrep-packs, ...]
  ```

  **Files Semgrep stopped scanning.** Semgrep gives each rule `semgrep-timeout` seconds per file (default 5), and after
  `semgrep-timeout-threshold` rules time out on one file (default 3) it skips the rest of that file, with no error and a
  passing scan. Both scans now write their results and name every such file on the run page, with an annotation on the
  file. `semgrep-timeout-skips: report` (default) warns; `fail` fails the step, so a repo can require every file scanned in
  full. To scan a slow file in full, raise `semgrep-timeout` or set `semgrep-timeout-threshold: 0` (never skip), at the
  cost of scan time. Semgrep uses every CPU the runner has (`--jobs` defaults to the CPU count), so a bigger runner is
  the other lever; no published benchmark says by how much.
- **Performance (`check: performance`, Boldwright/ci-kit #10, ported from client-a/ci-kit-fork):** on a pull
  request, the repo's tests run four times in one job on one runner, base, head, head, base (ABBA), each under the
  OpenTelemetry capture plugin (`scripts/otel_capture.py`). Per span name the head may not run an operation more often
  than a deterministic base (an exact gate), and its median duration may not grow by more than three times the base's
  own A/A noise (both base runs, and the spread inside them; gated only with five or more samples per run). Counts come
  only from tests both sides ran. A repo where nothing runs on its own (`scripts/detect_runtime.py`) passes with a
  note. An intentional regression needs a `perf-exemptions.toml` entry, printed first on the run page:

  ```toml
  [[exemption]]
  span        = "SELECT orders"
  reason      = "the new audit trail reads one more table per order on purpose"   # eight words or more
  approved_by = "reviewer-login"
  expires     = 2026-11-12          # at most 14 days out; tracked by an issue the check finds or opens
  ```

  The job checks out the base too, and needs `issues: write` only when the repo lists exemptions:

  ```yaml
  performance:
    if: github.event_name == 'pull_request'
    runs-on: ubuntu-latest
    permissions: {contents: read}
    steps:
      - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262  # v4.4.0
        with: {persist-credentials: false}
      - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262  # v4.4.0
        with: {ref: "${{ github.event.pull_request.base.sha }}", path: .perf-base, persist-credentials: false}
      - uses: Boldwright/ci-kit@<full commit sha>
        with:
          check: performance
          test-command: python -m pytest -q tests
          setup-command: pip install -r requirements-dev.txt
  ```

  **Actions minutes:** the job runs the repo's test suite four times, so a 3-minute suite bills about 13 minutes per
  pull request; point `test-command` at the tests that exercise the code that runs. pr-summary refuses a performance
  table typed by hand: a table in "Performance and accuracy" links the run whose `performance` job measured the head
  commit (looked up in CI), or the section points at "the performance job" of the run linked above.
- **n8n expressions (`check: n8n-expressions`, ci-kit #16):** every string under a node's `parameters`
  in each n8n workflow export (`workflows/*.json`, or the `n8n-workflows` input) that starts with `=` is
  compiled by n8n's own expression parser, `@n8n/tournament` 1.7.1 (what production n8n 2.31.5 runs,
  pinned with its lockfile in `scripts/n8n_expressions/`), and never run. n8n ends an expression at the
  first `}}`, even inside a string or object literal; a value n8n would reject with `invalid syntax` fails
  with its workflow, node, parameter path and offset (n8n-platform PR #58). A Code node's `jsCode` is not
  an expression. Needs Node.js on the runner (ubuntu-latest has it). Required by merge-gate in every repo:
  a repo with no exports passes with a note. Add to the repo's workflow, and to merge-gate's `needs`:

  ```yaml
  n8n-expressions:
    runs-on: ubuntu-latest
    permissions: {contents: read}
    steps:
      - uses: actions/checkout@<sha>
        with: {persist-credentials: false}
      - uses: Boldwright/ci-kit@<full commit sha>
        with:
          check: n8n-expressions
  ```
  When production n8n is upgraded, move the pins in `scripts/n8n_expressions/package.json` to the
  `@n8n/tournament` version that n8n release's `n8n-workflow` depends on.
- **merge-gate (`check: merge-gate`):** the fixed set above (performance included since ci-kit #10), at least one of
  the repo's own test jobs, nothing failed, skipped or cancelled, and the merge-gate job itself has `if: always()`.
  The one allowed skip: `performance` on a push or schedule run, which has no base to compare (shown ➖).
  Without it a failed test makes GitHub skip merge-gate, and a skipped required check counts as
  passed.

## Process checks (2026-10-31, ported from client-a/ci-kit-fork)

Four checks on how a change is made, ported from ci-kit-fork, where they started. `fix-proof`, `socket` and `skips`
join merge-gate's fixed set, so a repo that re-pins ci-kit past this change adds the three jobs below to its
workflow and to its merge-gate `needs`; until then its merge-gate fails, naming each missing job. Give none of them an
`if:`: merge-gate counts a skipped job as failed, and fix-proof and socket pass by themselves on a push or schedule.

- **Fix proof (`check: fix-proof`, ci-kit-fork #22, Research Gate 69573):** a pull request whose description says
  "Fix", "Fixes" or "Fixed" on an issue (`#n`, `owner/repo#n` or the issue's URL) must add or change a test that
  fails on the base commit, with the PR's test files copied in, and passes on the head. Each side runs twice and only
  agreeing results count, so a flaky test proves nothing. "Closes" and "Resolves" ask for no proof. It is a heuristic:
  review still judges the fix. Test files it runs (ci-kit #37):
  - Python under `tests/` (`test_*.py`, `*_test.py`) with `fix-proof-test-command` (pytest, junit).
  - JS and TS `*.test.*` / `*.spec.*` outside `node_modules`, run from the nearest folder with a `package.json`, with
    `fix-proof-js-test-command` (default `npx vitest run --reporter=junit --outputFile={junit}`; for jest use
    `npx jest --ci --reporters=jest-junit`, which reads `JEST_JUNIT_OUTPUT_FILE`). The base run reuses the head's
    `node_modules`, so install them in `fix-proof-setup`.
  - Terraform `*.tftest.hcl`, run in the module above its `tests/` folder with `terraform init -backend=false` and
    `terraform test -junit-xml` (`fix-proof-terraform` names the binary; put `hashicorp/setup-terraform` first).
- **Socket (`check: socket`, ci-kit-fork #25, Research Gate 69720):** waits up to `socket-timeout` seconds (900) for
  the Socket app's "Socket Security: Pull Request Alerts" check on the PR's head commit and passes only on success or
  neutral. A check that never appears fails: the app must be enabled for the repo. What Socket blocks is set in
  Socket's own settings.
- **Skips (`check: skips`, Boldwright/ci-kit #11):** a test that skipped in this run's junit fails the gate unless
  `ci-skips.toml` lists it with a reason of 5+ words and an `expires` date at most 14 days out, tracked by an open
  issue the check finds by marker or opens itself (`scripts/exemptions.py`, ci-kit-fork #8, Research Gate 68174). An
  entry that has expired, whose issue was closed, or whose test no longer skips fails too, and a run where no test ran
  fails. Every exemption is printed first on the run page.

  ```toml
  [[skip]]
  test    = "tests/test_db.py::test_grants"
  reason  = "needs a Postgres service this job does not start yet, added in the next PR"
  expires = 2026-11-12          # at most 14 days out
  ```
- **Proposals (`check: issue-research`, ci-kit-fork #26, Research Gate 69741):** an issue labelled `proposal`, or
  with a `## Proposed fix` or `## Proposal` heading, must name a Research Gate run with a saved record, judged by
  pr-summary's own research rule. The issue is labelled `needs-research` until it does. Not part of merge-gate: run it
  from its own workflow, copied from `.github/workflows/issue-research.yml`.

```yaml
  fix-proof:
    runs-on: ubuntu-latest
    permissions: {contents: read}
    steps:
      - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262  # v4.4.0
        with: {persist-credentials: false, fetch-depth: 0}
      - uses: Boldwright/ci-kit@<full commit sha>
        with:
          check: fix-proof
          fix-proof-setup: pip install -q -r requirements-dev.txt   # whatever the tests need
  socket:
    runs-on: ubuntu-latest
    permissions: {contents: read, checks: read}
    steps:
      - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262  # v4.4.0
        with: {persist-credentials: false}
      - uses: Boldwright/ci-kit@<full commit sha>
        with: {check: socket}
  skips:
    needs: tests                     # the job that uploads this run's junit.xml
    if: always()
    runs-on: ubuntu-latest
    permissions: {contents: read, issues: write}
    steps:
      - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262  # v4.4.0
        with: {persist-credentials: false}
      - uses: Boldwright/ci-kit@<full commit sha>
        with: {check: skips, junit-artifact: junit}
```

## Telemetry proven from a capture (2026-10-31, ci-kit #12 and #15)

Ported from client-a/ci-kit-fork 5864225. What runs on its own is detected from the repo, never declared
(`scripts/detect_runtime.py`): a Python script that a scheduled, dispatched or deploying workflow starts (Cloud Run,
Cloud Functions, Cloud Build, `docker push`, `terraform apply` and the rest count as deploys), and a container's
Python CMD or ENTRYPOINT, and a systemd service unit's ExecStart (`*.service` in the repo, read from its
WorkingDirectory, a host path mapped to the repo file by its longest suffix; Boldwright 2026-11-04, Research Gate 83939). A workflow that also runs on `pull_request` or `push` and deploys nothing is CI on a timer: a
script it starts counts only if it touches a database or an LLM. For every entrypoint the repo's own tests must emit,
from that module's code, a span, a metric and a log record, a database CLIENT span (`db.system.name` and
`server.address`) when it uses a database (a `psql` call counts) and a GenAI span when it calls an LLM. Add the
capture to the pytest job, before the tests:

```yaml
      - uses: Boldwright/ci-kit@<full commit sha>
        with:
          check: capture             # loads otel_capture into the next pytest run; nothing is exported
      - run: python -m pytest -q --junitxml=junit.xml
      - uses: actions/upload-artifact@<sha>
        if: always()
        with: {name: telemetry-capture, path: telemetry-capture.json, if-no-files-found: error}
```

and give the otel-contract job `pull-requests: read` (the files a pull request changes). Runtime repos also declare:

```toml
[privacy]
canaries = ["Canary Clientname", "987654.32"]   # 2+ fake client values of 8+ characters, planted in tests/
[clients]
client_types = ["grooming"]   # roster types the code does per-client work for, or: client_work = false
```

- **Ids only:** the capture scans every span, span event, log and metric value for the canaries, SSN and EIN shapes,
  email addresses and prompt or completion content, and records only where and what kind. A find fails as `[leak]`
  and cannot be exempted (Research Gate 69192).
- **Test clients:** copy `clients/test-clients.toml` (synthetic ids by client type, state and kind of testing) to
  `tests/test-clients.toml` byte for byte, and run a test on every client of the declared types with `bw.tenant.id`
  set to its id. With `client_work = false`, D6 is not required and no test may emit a tenant (Research Gate 69441).
- **Change-aware:** on a pull request, each changed file that uses a database or an LLM needs that span from its
  own module, emitted during a test; a changed page needs `[signals.web_rum]` (Research Gate 69619).
- **Past mistakes:** each `[[mistake]]` in `mistakes.toml` names a guard test that must pass, and a pull request
  that changes a mistake's paths is shown it on the Summary page (Research Gate 69741).
- **Telemetry hygiene:** an OTel LoggingHandler on the root logger must filter the `google`, `urllib3` and
  `opentelemetry` loggers, and every `force_flush` passes a timeout (Research Gate 72219).
- **Adopting:** `capture`, `privacy`, `clients`, `telemetry`, `mistakes` and `changes` can each be exempted for up to
  14 days with `[[exemptions]]`, tracked by an issue, like an unbuilt signal. Without `pull-requests: read` the
  change-aware step warns until 2026-11-14 and fails from then.

## Releases, the LLM gate and the UX floor (2026-10-31)

Ported from client-a/ci-kit-fork 5864225, run by otel-contract. Each can be exempted for up to 14 days with
`[[exemptions]]` (`release`, `llm_gate`, `ux`) while a repo adopts it.

- **Releases (`[release]`, Research Gate 69646):** code that runs on its own keeps `CHANGELOG.md` with an `## Unreleased`
  or `## <version>` section, and a pull request that changes runtime code adds a line, either in `CHANGELOG.md` or as a fragment
  `changelog.d/<name>.md` (one file per PR, stitched at release, so parallel PRs never conflict on one line). A workflow that deploys (Cloud
  Run services or jobs, Cloud Functions, Cloud Build, `docker push`, `terraform apply`, helm, kubectl) runs only for a
  semver release tag (`v*.*.*`, or per service `web/v*.*.*` or `web-v*.*.*`) or under
  `if: startsWith(github.ref, 'refs/tags/')`, never pushes or deploys only `:latest` or a branch, and the repo names
  how it rolls back and its last drill. A systemd service is deployed to a host, so it needs the same: a tag-triggered
  (or tag-guarded) workflow that starts the services with `systemctl`, directly or through a repo script, plus the
  rollback and drill below:

  ```toml
  [release]
  rollback = "gcloud run services update-traffic web --to-revisions <previous>=100"
  rollback_drill = "ops/manual/2026-10-15-rollback-drill.md"   # dated, at most 90 days old
  ```
- **LLM gate (`[signals.llm_gate]`, Research Gate 69730):** code that calls an LLM names tests that run its real output
  path through `scripts/llm_gate.py` (`gate(text, sources, judge_flags=...)`: every `[n]` exists and every figure on a
  citing sentence is in that source; a judge's notes are carried as flags and never decide). Proven like any signal,
  with breaks that remove the gate call. A GenAI span carrying prompt, completion or message content fails as `[leak]`.
- **UX floor (`[ux]`, Research Gate 69775):** built public HTML (`[pages].dir`) with `noindex` or no visible words in
  its server HTML fails. Each page scores out of 100 on title, description, lang, one h1, canonical, visible words,
  indexable and JSON-LD; a page under 90 opens a `quality-floor` issue (give otel-contract `issues: write`), and while
  one is open every pull request must fix or link it (`Fixes #n`, `Refs #n`), checked by pr-summary. Pages under
  `[pages].login_only` and reasoned `[[page_exemptions]]` are not scored. The Beautiful Scale is not built.

## Static websites: the live host and the Terraform plan (2026-11-05, Research Gate 86331)

Two checks for website repos, for what only shows on the real platform. Research Gate 86331 found mocked and offline
tests catch structural errors but not what appears at apply time or on the live host and CDN, with no study measuring
how often post-deploy checks catch defects. Both come from failures on Boldwright/boldwright-websites that every pull
request test passed.

- **`check: web-smoke`** runs after a deploy. For the home page and every `DIST/page/index.html` it requests
  `https://HOST/page` and `https://HOST/page/` without following redirects, and each must answer 200, `text/html`, and
  byte-for-byte the built file. A 301 to `/page/index.html` fails, and so does a 200 from the wrong origin (an old site
  still proxied) or a stale CDN copy, which a status-only smoke test would pass. Inputs: `web-host`, `web-dist`
  (default `dist`), `web-slash-only` for sites that serve folders only at `/page/`.

  ```yaml
  - uses: Boldwright/ci-kit@<sha>
    with: {check: web-smoke, web-host: example.preview.boldwright.com, web-dist: sites/example/dist}
  ```
- **`check: plan-order`** runs on a saved plan (`terraform plan -out plan.out && terraform show -json plan.out >
  plan.json`). It fails when a resource updated in place depends, in prior state, on a resource the plan deletes,
  unless that resource's block sets `lifecycle { create_before_destroy = true }`. Terraform's default order deletes the
  dependency first (hashicorp/terraform `docs/destroying.md`), and Google refuses to delete a backend service a URL map
  still uses, so the apply would stop half way. Inputs: `plan-json` (default `plan.json`), `tf-dir`.
- **Not built, with what the research found:** automated accessibility checks such as axe are precise but incomplete
  (one benchmark: 90% precision, 36% recall against expert audits), so a reported violation is worth failing on and a
  pass is not proof of WCAG conformance. Visual diffs, read-back of uploads and mutation testing had no evidence either
  way in this run.

## Google Cloud: SLOs and infrastructure metrics (2026-10-31, Research Gate 69674 and 69693)

Ported from ci-kit-fork's `slo_check.py` and `infra_metrics.py` (Azure, Bicep) to Google Cloud and Terraform. Both run
inside `otel-contract` on the repo's Terraform; a repo with no `google_*` resources has nothing to check. A service is
the `service` label of its resources (the tag standard's label, written literally or in a `locals` map).

**These problems fail the check from 2026-11-01.** The dated transition (warnings first, failing from a date) was
ended early on 2026-11-01. A repo that is not ready adds an `[[exemptions]]` entry with `signal = "slo"` or
`signal = "infra"` (at most 14 days, tracked by an issue, like any signal).

- **SLOs (`[slo]`, `scripts/slo_check.py`):** every service that runs (a Cloud Run service or job, a Cloud Function, a
  Compute Engine VM) has an `[[slo]]`:

  ```toml
  [[slo]]
  service = "api"                                  # the `service` label of its resources
  slo = "google_monitoring_slo.api_availability"   # the Terraform SLO
  sli = "run.googleapis.com/request_count"         # the metric type its SLI reads
  objective = 99.5                                 # percent, above 0 and below 100
  window_days = 28                                 # 1 to 30 (Cloud Monitoring's rolling period)
  tests = []                                       # needed when the SLI is a metric the code emits
  ```

  The `google_monitoring_slo` must name the SLI metric in its filters, and its literal `goal` and
  `rolling_period_days` must match. At least two `google_monitoring_alert_policy` resources must be multi-window
  burn-rate alerts on it: `combiner = "AND"` over two or more `select_slo_burn_rate` conditions with one literal
  `threshold_value` above 1, a short lookback 1/24 to 1/6 of the long one, notification channels, and a different long
  window per policy. The SRE Workbook pages at **14.4 over 1h and 5m** and at **6 over 6h and 30m**. Write the lookbacks
  and thresholds literally: a `for_each` over burn rates cannot be read. When the SLI is a metric the code emits
  (`workload.googleapis.com/`, `custom.googleapis.com/`, `prometheus.googleapis.com/`, `logging.googleapis.com/user/`),
  `tests` names tests from `[signals.metrics].tests`, so they must pass in the run and fail when the emitter breaks. A
  Google platform metric is emitted by Google, and `infra-review` proves it has datapoints.
- **Infrastructure metrics (`[infra]`, `scripts/infra_metrics.py`):** every metric a service's resources call for is
  read by an alert policy of that service (its `user_labels.service`, resolved through `locals` and `for_each` maps) or
  a `google_monitoring_dashboard` whose JSON carries `"labels": {"service": "..."}`:

  | Resource | Must be covered |
  |---|---|
  | Cloud Run service | `container/cpu/utilizations`, `container/memory/utilizations`, `container/instance_count`, `container/startup_latencies`, `request_count`, `request_latencies` (a distribution), and errors (`request_count` split by `response_code_class`) |
  | Cloud Run job | container CPU and memory (`utilizations` or `allocation_time`), `job/running_task_attempts`, failed executions (`job/completed_execution_count` with `failed`), and job duration: a custom or log-based metric whose type holds `duration`, because Cloud Run publishes none for jobs |
  | Compute Engine VM | `instance/cpu/utilization`, `agent.googleapis.com/memory/percent_used` (needs the Ops Agent: guest memory is not in the host view), `instance/uptime` |
  | Cloud SQL | `database/cpu/utilization`, `database/memory/utilization`, connections (`database/postgresql/num_backends` or `database/network/connections`), `database/up` |
  | Pub/Sub subscription, Cloud Tasks queue | queue depth (`subscription/num_undelivered_messages` or `oldest_unacked_message_age`; `queue/depth`) |

  Cloud Functions, GKE clusters and managed instance groups are listed on the run page as not covered yet.
- **`check: infra-review` (scheduled, live):** every metric above and every `[[slo]]` SLI has datapoints in Cloud
  Monitoring in the last 25 hours for its resource, and every alert policy with a literal `display_name` in the
  Terraform exists and is enabled. A failed or empty collection fails the review with what failed, never a pass.

### Google Cloud reviews: how a consumer runs them

The live reviews run on a schedule from the consumer repo, signed in through **GitHub OIDC and Workload Identity
Federation** as a read-only service account. No key is stored in any repository or secret.

```yaml
on:
  schedule: [{cron: "41 6 * * 1"}]   # weekly
  workflow_dispatch:
permissions: {}
jobs:
  infra-review:
    runs-on: ubuntu-latest
    permissions: {contents: read, id-token: write}   # id-token: the OIDC token Workload Identity Federation trades
    steps:
      - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262  # v4.4.0
        with: {persist-credentials: false}
      - uses: Boldwright/ci-kit@<full commit sha>
        with:
          check: infra-review
          gcp-workload-identity-provider: projects/123456789/locations/global/workloadIdentityPools/github/providers/github
          gcp-service-account: ci-review@my-project.iam.gserviceaccount.com
          gcp-project: my-project
```

| Input | What it is |
|---|---|
| `gcp-workload-identity-provider` | The provider's full name. Its attribute condition should admit only this repository (`assertion.repository == "Boldwright/<repo>"`) |
| `gcp-service-account` | The review identity. It needs `roles/monitoring.viewer` on the project and `roles/iam.workloadIdentityUser` for the pool's principal set of this repository, nothing that writes |
| `gcp-project` | The project id the review reads |

None of these is a secret: they name an identity, they do not prove it.

## Google Cloud: cost and RBAC (2026-10-31, Research Gate 68147, 68188, 69541 and 69535)

Ported from ci-kit-fork's `azure_cost_review.py` and `rbac_review.py`. The static parts run inside `otel-contract` as
the areas `[cost]` and `[rbac]`, and, like SLOs, fail from **2026-11-01**
(exemptable as `signal = "cost"` or `"rbac"`, at most 14 days, tracked by an issue). The labels themselves were already required (tag standard
section 4, Research Gate 68147).

- **Cost in CI (`[cost]`, `scripts/cost_review.py`):** when the Terraform holds a billable resource,
  `otel-contract.toml` names each project's budget:

  ```toml
  [[cost.budget]]
  project = "my-project"
  budget = "google_billing_budget.my_project"
  ```

  The budget must filter on `budget_filter.projects`, set an `amount`, have two or more `threshold_rules` with a
  `threshold_percent` above 0 and one with `spend_basis = "FORECASTED_SPEND"`, and notify through `all_updates_rule`
  (monitoring channels or a Pub/Sub topic). The Terraform also needs an **over-consumption alert**
  (`COMPARISON_GT` on a usage metric: `run.googleapis.com/container/billable_instance_time` or `instance_count`,
  `logging.googleapis.com/billing/bytes_ingested`, `monitoring.googleapis.com/billing/bytes_ingested`, BigQuery
  `query/scanned_bytes_billed`, Cloud SQL `disk/bytes_used`, `storage/total_bytes`, `instance_group/size`) and a **waste
  alert** per billable kind with a CPU metric (Cloud Run service, Cloud SQL, VM): `COMPARISON_LT` on its CPU
  utilization. Alerts with `for_each` over a literal `locals` map are read per entry.
- **`check: cost-review` (scheduled, live):** `gcloud asset search-all-resources` on the project, and every billable
  resource must carry the required labels (one made by hand, or a label removed after deploy, fails). With
  `billing-account`, a live budget with threshold rules must filter on the project's number. Net cost per `service`
  label over 30 days comes from the BigQuery billing export (`billing-export-table`, the detailed export:
  resource-level cost needs it, Research Gate 68147) and is reported with the share no service label covers. Every
  collection that failed or came back empty fails with its name: Client A's review crashed on one.
- **RBAC in CI (`[rbac]`, `scripts/rbac_review.py`):** a repo with `google_*` Terraform has `contracts/rbac.toml`:

  ```toml
  scope = "projects/my-project"
  [[grant]]
  member = "serviceAccount:deployer@my-project.iam.gserviceaccount.com"   # or group:, principal://, principalSet://
  role = "roles/run.admin"
  resource = "//cloudresourcemanager.googleapis.com/projects/my-project"  # optional; the scope's own resource
  reason = "deploys the api service from the main branch through Workload Identity Federation"
  ```

  Never `user:` or `domain:`, never a basic role, a reason of 8+ words, no duplicates. Write `resource` the way Asset
  Inventory names it (a secret, for example, as `//secretmanager.googleapis.com/projects/NUMBER/secrets/NAME`).
- **`check: rbac-review` (scheduled weekly, live):** `gcloud asset search-all-iam-policies --scope=<scope>` and fails
  on a live grant nobody declared (drift or a hand grant), a declared grant that is gone, any live grant to a user, and
  a failed or empty collection. Google's own service agents (`service-NUMBER@...`, `...@gcp-sa-*`,
  `NUMBER@cloudservices.gserviceaccount.com`) are counted, not compared; the Compute Engine default service account is
  the project's and is compared. Weekly is a choice: no study sets a review cadence (Research Gate 69535).

The scheduled jobs look like `infra-review` above, with `check: cost-review` (plus `billing-export-table` and optionally
`billing-account`) or `check: rbac-review` (plus `rbac-declaration`, default `contracts/rbac.toml`). The review
identity stays read-only:

| Review | Roles the review service account needs |
|---|---|
| `cost-review` | `roles/cloudasset.viewer` and `roles/browser` on the project, `roles/bigquery.jobUser` on the project and `roles/bigquery.dataViewer` on the billing export dataset; `roles/billing.viewer` on the billing account only when `billing-account` is set |
| `rbac-review` | `roles/cloudasset.viewer` on the declared scope |

## Adoption report (`check: adoption-report`, ci-kit #58, Research Gate 75419)

What a repo still owes ci-kit, generated from the repo instead of remembered. For the repo it runs in, the report lists
every requirement in the parity brief (the 13, with UX split into the floor, real-user monitoring and a synthetic check,
plus x1 to x5) with one status, and every service the repo runs:

| Status | Means |
|---|---|
| ✅ met | the check that enforces it found nothing wrong and measured something; a CI-only check (security, pr-summary, fix-proof, socket, skips, planned-tests, n8n-expressions, merge-gate) is wired to ci-kit and its check run passed on this commit |
| ⚠️ exempted | a tracked `[[exemptions]]` entry covers it, shown with its issue and expiry |
| ❌ not met | what is missing, in the words the blocking check prints |
| ➖ not applicable | only with the evidence of the scan that found nothing in scope; one without evidence is shown not met |

- **A vacuous pass is not met.** A performance check whose capture holds no span from the code that runs, a UX floor that
  scored no page while the repo serves screens, a CI check wired but never seen passing: each is not met.
- **Screens are detected, never declared:** HTML, Astro, JSX and TSX files, web frameworks (Flask, Django, Streamlit,
  Gradio, Jinja templates, Next, React DOM, Vue, Svelte, Astro, Nuxt, Remix, Gatsby, Angular), n8n workflow exports whose
  Respond to Webhook node answers with HTML or a `text/html` Content-Type, and HTML a workflow publishes to Cloud Storage
  (an n8n HTTP Request upload of an `.html` object, or `gsutil`/`gcloud storage` copying HTML to `gs://`). Each needs the
  UX floor, `[signals.web_rum]` with a test, and a `google_monitoring_uptime_check_config` whose Terraform names its path.
- **Services:** `detect_runtime` entrypoints, deploy targets (`gcloud run deploy`, `run jobs`, `functions deploy`,
  `docker push`) and Terraform Cloud Run, Cloud Functions, Compute Engine, Cloud SQL and GKE resources. Each is listed
  with its SLO, performance budget (spans captured from its code, or a latency SLO or alert), release tag, rollback and
  cost budget, or what is missing.
- **No rule is reimplemented:** the OpenTelemetry contract's problems (with SLO, infrastructure, cost, RBAC, release, LLM
  gate and UX), check_merge_gate's required set and `if:` rule and the description check decide; the report routes them.

It is a report, not a gate: the step exits 0 unless the report cannot run. Output is Markdown on the run page and a JSON
list (`adoption-report` artifact; locally `python scripts/adoption_report.py --root DIR [--capture F] [--checks F] --json`),
and its last section is a checklist of what the repo owes, one planned-test issue each, so a re-pin plan comes from it.
Run it after the repo's other jobs, outside merge-gate:

```yaml
  adoption-report:
    needs: [tests, security, otel-contract, pr-summary, merge-gate]   # the jobs whose results it reads
    if: always()
    runs-on: ubuntu-latest
    permissions: {contents: read, checks: read, issues: read}
    steps:
      - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262  # v4.4.0
        with: {persist-credentials: false}
      - uses: Boldwright/ci-kit@<full commit sha>
        with: {check: adoption-report}
```

Requirement numbers 4, 5, 6, 7, 9 and 11 are the parity brief's as quoted in ci-kit #58; the others follow this README's
order and are to be checked against the brief.

## Actions minutes (2026-10-30, Research Gate 69870)

GitHub bills every job rounded **up** to a whole minute, so a 10-second check run as its own job costs a full minute, and a workflow that runs on both `push` and `pull_request` pays for everything twice. On 10-29 the org used its whole monthly quota in about an hour. In every repo that uses ci-kit:

- **Trigger on `pull_request` and `push: branches: [main]` only**, never a bare `push:` (every branch push ran the full set next to its pull request run). pr-summary's run link can point at the pull request's own run.
- **Cancel superseded runs:** `concurrency: {group: ci-${{ github.event.pull_request.number || github.ref }}, cancel-in-progress: ${{ github.event_name == 'pull_request' }}}`.
- **Cache installs** (`actions/setup-python` with `cache: pip`).
- **Run expensive proofs only when what they prove changes**, and on a weekly schedule: ci-kit's canaries now run only when the security check changes (`scripts/canary_plan.py`); the obi-trading mutation check runs only the entries for the files a pull request changes.
- **On a description-only edit, reuse the commit's passing result** (`scripts/prior_result.py`): the code did not change, so the scan proves nothing new. A failed, skipped, cancelled or missing earlier result runs in full.

### Runner classes: `RUNS_ON_FAST` and `RUNS_ON_HEAVY` (2026-11-19, Research Gate 192869)

Every job asks for one of two runner classes, so a repo can send its light jobs to a quicker pool without moving its test suites:

```yaml
  pr-summary:     # light gate job: scope, descriptions, skips, socket, pr-summary, merge-gate, planned tests
    runs-on: ${{ fromJSON(vars.RUNS_ON_FAST || '["self-hosted","linux","x64","bw-gcp"]') }}
  pytest:         # heavy job: tests, mutation check, security scans, canaries, performance, fix-proof
    runs-on: ${{ fromJSON(vars.RUNS_ON_HEAVY || '["self-hosted","linux","x64","bw-gcp"]') }}
```

- **The default is the repo's own self-hosted runner.** Nothing moves until someone sets the repository variable `RUNS_ON_FAST` or `RUNS_ON_HEAVY` to a JSON list of labels (Settings → Secrets and variables → Actions → Variables). Use `["client-ci"]` for Client A repos and `["self-hosted","linux","x64","bw-gcp"]` for Boldwright repos.
- **A repo that holds client data keeps both classes on its own self-hosted runner** (Thor 2026-11-19). The fast class is for queue time, not for leaving our infrastructure.
- **GitHub-hosted runners are off** while the org's Actions budget is $0 (n8n-platform #146). A class set to `ubuntu-latest` would be refused before it starts.
- ci-kit's own `ci.yml` follows this. `tests/test_ci_minutes.py` pins both defaults and which jobs are fast and which are heavy, and `scripts/mutation_check.py` proves each of those rules can fail.
- Measured 2026-11-19 (last 10 runs): gate jobs run in 8 to 24 s but waited 40 to 71 s for a cold runner on Azure, and 470 to 547 s median on bw-gcp after every ci-kit job moved there. That wait is what a warm fast pool would remove.

### Local pre-push gate: `tools/pre-push` (2026-11-25, Research Gate 243407)

A ci-kit pull request run spends about 7 minutes in jobs and up to 2 hours waiting for bw-gcp runners, so a failure CI finds costs hours. The pre-push hook finds most of them in under a minute:

```sh
git config core.hooksPath .githooks     # once per clone
tools/pre-push --commit HEAD            # or run it by hand
```

- **It tests the pushed commit, not your working tree.** Each commit is checked out into a throwaway worktree, so unstaged edits cannot pass a push.
- **It runs what the change touches.** A changed test runs itself, a changed script runs every test that names it, and a shared file (conftest, requirements, workflows, `action.yml`) or code no test names runs the whole suite. Markdown no test reads runs nothing.
- **Receipts.** A passing run is kept under `.git/ci-kit-pre-push/`, keyed by the commit's tree hash plus the Python version and installed packages, so a reworded or rebased commit with the same content passes at once and a new toolchain runs again.
- **It is advisory.** `git push --no-verify` skips it and merge-gate still decides. Every push appends commit, scope, cache hit, result and seconds to `.git/ci-kit-pre-push/log.jsonl`, so the hook's worth can be measured.
- Measured on `81b7433`: 14 test files (507 tests) in 17.9 s against 52 s for the full suite, and 0.5 s for a repeat push from its receipt.

## Research behind each rule

Every design choice here is checked with the BoldWright Research Gate before the code is written.
The question is framed **neutral** (it never names the answer we expect) and **scholarly**
(peer-reviewed and empirical studies first, with study design and sample size; official
documentation next; practitioner sources last and labeled; findings that contradict common advice;
weak or absent evidence said plainly). The engine applies that framing to every run since
2026-10-29. Each run is saved in [`docs/research/`](docs/research/) and cited by number in the PR
that acted on it.

Origin: Boldwright/obi-trading PR #17, 2026-10-28.


## Quality gates: site-gate, media-gate, copy-lint (2026-11-19)

Thor's rule: objective defects hard-fail; scores with no evidence-backed threshold may not get worse than main
(Research Gates 192264 and 192295). The ratchet (`scripts/ratchet.py`) compares the pull request with its own base
commit, measured in the same job, so the floor rises by itself as main improves and nothing stored can go stale.

| check | hard fails | ratcheted against the base |
|---|---|---|
| `site-gate` | no title, no meta description, noindex on a launched site, no visible words, a site-relative link/image/script/stylesheet that is a 404, axe-core critical or serious at 390 and 1440 (WCAG 2.0 to 2.2 AA, including the 24 px target size) | axe moderate and minor, console errors, horizontal overflow, Lighthouse 4 categories mobile and desktop (median of 3; performance +-3, others +-1) |
| `media-gate` | wrong frame for the channel (9:16 1080x1920 for reels, shorts, tiktok; 16:9 1920x1080 for youtube, web), no audio track or only silence, true peak above -1 dBTP | distance from the loudness target (-16 LUFS by default), fps, black in the first and last second, frozen seconds, missing .srt, caption drift |
| `copy-lint` | a feedback case marked `caught` that is no longer caught | tells per file and in total (em dash, delve, tapestry, elevate, seamless, placeholders, connective tissue and the rest of `DEFAULT_RULES`) |

copy-lint calibrates first: any rule that fires on more than `max-fp` (5%) of the approved examples in `golden-dir`
is switched off for that run, so a noisy rule never blocks good copy.

```yaml
      - uses: Boldwright/ci-kit@<full commit sha>
        with:
          check: site-gate
          site-dist: sites/example/dist
          site-base-dist: .base/sites/example/dist   # the base commit, built by the caller
          site-pages: / /contact
          lighthouse: "true"
```
Repos in another GitHub organization cannot use a private action from this one, so they check ci-kit out at the same
pinned commit with a read-only token and run the same scripts (see consumer-repo `.github/workflows/quality-gates.yml`).

## Tree carry, fix leases and the waste report (2026-11-30, Research Gates 274177 and 274189)

Ported from client-a/platform (same scripts as ci-kit-fork) after a 14-day audit found the CI waste was not
where it was assumed: description edits and labels cost 0.6% of runner time, main's push run re-testing a tree the PR
had just passed cost 19%, queue updates re-running the whole gate 29%, and a bot's `claude-fixing` label had no
worker behind it (max 42.9 hours on). Every consumer (consumer-repo, boldwright-tax, boldwright-websites,
content-platform, n8n-platform) adopts these in its own PR, starting from its own numbers:

```sh
python scripts/ci_waste_report.py --repo Boldwright/<repo> > report.md   # read-only: minutes by event, identical-tree
                                                                         # re-runs on main, fix-label episodes
```

- **Tree carry** (only where main requires PRs to be up to date): a `carry` job on `push: main` checks out the repo
  with `fetch-depth: 2` and the kit at its pinned commit, then runs
  `python ci-kit/scripts/tree_carry.py --repo "$GITHUB_REPOSITORY" --sha "$GITHUB_SHA" --gate <gate workflow name> --needs "<gate job needs>" >> "$GITHUB_OUTPUT"`
  with `GH_TOKEN: ${{ github.token }}` and `actions: read`. Heavy jobs add `needs: carry` and
  `if: ${{ !cancelled() && needs.carry.outputs.carried != 'true' }}`; the gate's verdict reads
  `needs.carry.outputs.results` when carried. Anything unreadable gives `carried=false` and the whole gate runs.
- **Tree carry as an action** (a repo that uses the kit only through `uses:`, such as premier-platform): a `carry` job on
  `push: main` with `actions: read`, checkout `fetch-depth: 2`, then `uses: Boldwright/ci-kit@<pin>` with
  `check: tree-carry`, `gate: <gate workflow>`, `code-job: <a job every code run runs>` and `needs: "<gate needs>"`.
  The action's `carried` and `results` outputs work as above.
- **Fix leases**: a workflow every 30 minutes runs `python ci-kit/scripts/fix_lease.py --repo "$GITHUB_REPOSITORY" sweep`
  (`issues: write`, `pull-requests: read`, `actions: read`) and keeps one "Fix line" issue listing PRs on
  `claude-fixing`, orphans with neither queue label, and PRs into an already merged base. Report-only first;
  `--enforce` moves an escalation (over 3 drops, or unclaimed 2 hours) to `needs:thor`, the label
  `scripts/pre_review_audit.py` already uses for its 3-bounce cap.
- **Pre-push**: `tools/pre-push` already keeps tree-hash receipts and runs only what a change touches; client-a-platform's
  prepush adopts the same model. Keep it advisory (Research Gate 274189: no study measures local pre-push against CI).
- **Value check** (every speed change names its number): `scripts/ci_value_check.py` measures what a change is judged
  by, from the API only: gate wall p50/p90 for code runs, runner wait by label set, each job's finish time and which
  job finished last before the gate, label-to-merge split by whether the queue updated the branch, drops, the merge
  gap while a PR waited, failures by job and head type (author, queue update, merge of main), and carried push runs.
  A daily workflow keeps the series: on `schedule` (and `workflow_dispatch`), check out the kit at its pin, then
  `python ci-kit/scripts/ci_value_check.py --repo "$GITHUB_REPOSITORY" --days 7 --workflow <gate workflow> --gate <gate job> --json value.json >> "$GITHUB_STEP_SUMMARY"`
  with `GH_TOKEN: ${{ github.token }}`, `actions: read`, `pull-requests: read`, `issues: read`, and upload
  `value.json` as an artifact. Read-only; about 90 seconds for 7 days of a busy repo.
