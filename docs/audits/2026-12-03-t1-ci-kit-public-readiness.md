# T1: ci-kit public-readiness audit (2026-12-03)

**Decision it informs:** whether Boldwright/ci-kit can be published, and how (TrustWright LLMOps and CI observability
spec, ticket T1).

**Verdict at audit time:** not ready. No secrets anywhere in history, but real client names in the tree and in history.
**Decision (Thor, 2026-12-03):** Option A. Scrub the tree (this PR), then publish a single-commit export with fresh
history as a new public repository. This private repository stays as the archive, so no consumer's pinned SHA changes.

This record is name-free on purpose: this tree is the source of the public export. Client names below are letters.

## Scope

A fresh full clone at `26dd8bd` (main): 178 commits across all refs, not shallow. The repository was private
(`gh api repos/Boldwright/ci-kit` → `visibility: private`).

## Results

| Check | Result | How |
|---|---|---|
| Secrets, full history, gitleaks default rules | 0 findings | `gitleaks git .` (v8.21.2) |
| Secrets, full history, this repo's `gitleaks.toml` | 0 findings | `gitleaks git . -c gitleaks.toml` |
| Test client roster is synthetic | pass | `clients/test-clients.toml`: 5 of 5 ids are `syn-*` with `source = "synthetic"`, keys are id, type, states and testing only, one commit |
| SSN, EIN and 9-digit shapes | pass | only test canaries (`123-45-6789`, `900-12-3456`, `000-00-0000`); 9-digit runs are ids inside cited URLs |
| Email addresses | pass | Boldwright staff, `example.com`, GitHub noreply |
| GUIDs and IPv4 | pass | n8n node ids in fixtures, a cited repository record UUID, `127.0.0.1`; no credentials blocks in n8n fixtures |
| Real client names | **fail** | five clients, below |

## Client names found (letters, not names)

| Client | Where | Hits |
|---|---|---|
| A | research notes, scripts, tests, README, action.yml, ci.yml, commit messages; one research note named the client's principal and a client-held data set; one note named a runner VM | 396 in about 60 files, 46 commit messages |
| B | screenshot fixtures and their test (site paths, branch name, prose) | 48 |
| C | checker tests, terraform fixtures, a quality-gates test docstring | 13 |
| D | README and action.yml example host, consumer repo name in scripts and tests | 12 |
| E | one research note | 3 |

History adds no term that is not at HEAD, but it keeps every one, which is why the public repository gets fresh history.

## What this PR does

1. Replaces every hit with synthetic or neutral wording (`syn-*` tenants and sites, `example.preview.boldwright.com`,
   `client-a`, `ci-kit-fork`, `consumer-repo`), and removes the research-note sentences about the client corpus.
2. Adds `scripts/client_name_check.py` and the `client-names` CI job, required by merge-gate. The list of real names
   lives only in two repository secrets (`CLIENT_NAME_SALT`, `CLIENT_NAME_HASHES`, salted HMAC-SHA256 digests), so it
   never enters the repository or the log, and the report names file, line and entry number only.
3. Six mutation entries in `scripts/mutation_check.py` prove the check fails when it breaks.

After the scrub, the check against the 28-entry list finds 0 matches in the tree, a planted name fails it, and
`gitleaks dir .` finds 0.

## Publish checklist (Option A)

1. This PR merged, with `CLIENT_NAME_SALT` and `CLIENT_NAME_HASHES` set on the repository.
2. Export the merged tree as one commit to the new public repository (no history).
3. On the export: gitleaks over history (one commit) and the name check, both 0.
4. Branch protection on main (merge-gate required), secret scanning and push protection, Dependabot alerts,
   fork pull requests need approval to run workflows, no `pull_request_target` with secrets.
5. Thor flips visibility.
