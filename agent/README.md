# agent/: the agent harness

Code that runs **while an AI agent works in a repo**, not in CI. It holds:
- the unknowns ledger (PR 1 of the agent harness, Thor 2026-11-16);
- red-CI discipline (layer H, PR 2: `ci_red_guard.py` and `repro.py`, Boldwright/ci-kit#100).

Later PRs add read-before-write, an instruction-file drift check, test integrity and a sync script that vendors this
folder into each repo, pinned by hash. The design is in the AI Consulting project doc
`claude/agent-harness-stop-not-guess-design-2026-11-16.md`.

## Why
When an agent cannot verify a fact, it guesses. Our own rules made that worse: asking a person was penalized, and
nothing gave it a sanctioned way to say "I could not verify this". The ledger is that way. Every fact the agent acts
on is one of:

| State | What the agent does | Where it shows |
|---|---|---|
| VERIFIED | cites the file:line, command or tool output | its message, the PR |
| ASSUMED | `unknown.py add --kind assumed`: states the assumption and keeps going | final message, PR section, label past 3 |
| BLOCKING | `unknown.py add --kind blocking --issue #N`: stops that piece, everything else goes on | final message, PR section, the issue |

Logging an unknown is not asking. The startup rule `unverified_premise_logged_never_guessed` says so, and it amends
`fix_do_not_ask` and `approved_plan_no_confirmation_seeking`.

## Commands
```bash
python3 agent/unknown.py add --kind assumed --claim "the retry count is three" \
  --needed "the vendor's retry policy, or a test that pins it" \
  --tried "rg -n retry src/" --tried "src/pay.py:40" --assumption "three retries, no backoff"
python3 agent/unknown.py add --kind blocking --claim "..." --needed "..." --tried "read docs/api.md" --issue "#12"
python3 agent/unknown.py resolve --id U-1a2b3c4d --evidence "src/pay.py:42"
python3 agent/unknown.py list --open
python3 agent/unknown.py check
```
Entries go to `.agent/unknowns.d/<branch>.jsonl`, one fragment per branch, committed with the change.

## Rules that keep it from becoming a rubber stamp
- `--tried` must name a real check: a search or read command, a tool call with a target, or a `file:line` that exists.
  "none", "memory" and descriptions of effort are refused.
- ASSUMED needs `--assumption`. The same open claim cannot be logged twice.
- The Stop hook `agent/unknowns_gate.py` blocks the stop once when:
  - an ASSUMED entry had no Read, Grep, Glob or searching command before it (one search per entry)
  - a logged id is missing from the final message
  - the session edited files and hedged a fact ("I'll assume", "presumably") with nothing logged
- In CI (pr-summary):
  - the description's `## Assumptions and unknowns` names every open id, or says "None" and why
  - an invented id fails
  - an open BLOCKING entry links an issue
  - more than 3 open ASSUMED entries add the label `needs-human-review`, which auto-merge must refuse

Research Gates 159447, 159500 and 159622 (records in `docs/research/`). No study has measured these controls
(161797, HOLD), so the hook and the check report what they block. The cap of 3 is Thor's starting value, not a
measured one.

## Red CI: read the failed log, reproduce, then push (layer H)
Motivating mistake: client-a/platform#1108. Two CI "fixes" were pushed for guessed causes, each costing a
full prepush and CI round, while the real cause sat in the failed log both times.

| Step | What enforces it |
|---|---|
| The branch's latest run failed | `ci_red_guard.py pre` (PreToolUse on `git push` / `shallow_git.py push`) writes BLOCKING `ci_failure:<run_id>` in the ledger, with the failed job ids, and refuses the push |
| Read the failed log | `ci_red_guard.py post` (PostToolUse) flips that entry to VERIFIED only when `gh run view <id> --log-failed` or `gh api .../actions/jobs/<failed job id>/logs` really returned the log. The `gh api` form keeps working when `gh run view` 404s on a ruleset-required shared workflow. The read must also appear in the session transcript |
| Reproduce locally | `python3 agent/repro.py run --run <id> -- '<command>'` must pass on the commit being pushed, with a clean tree. When the failed log printed `Reproduce locally: <command>` (every ci-kit check does), that exact command |
| Two failed heads in a row | a third push needs an unknowns entry that quotes a failing log line word for word, or the agent stops and labels the pull request `needs:thor` |

`.agent/session_reads.jsonl` and `.agent/local_repro.json` are local to the session machine and listed in
`.git/info/exclude`. The ledger entries are committed with the fix, so the pull request shows what was read. The
guard fails open, and says so, when GitHub cannot be read.

## Wiring (until the sync script lands, copy this folder and add the hooks)
```json
{"hooks": {
  "Stop": [{"hooks": [{"type": "command", "timeout": 20,
    "command": "python3 \"$CLAUDE_PROJECT_DIR\"/agent/unknowns_gate.py"}]}],
  "PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "timeout": 30,
    "command": "python3 \"$CLAUDE_PROJECT_DIR\"/agent/ci_red_guard.py pre"}]}],
  "PostToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "timeout": 15,
    "command": "python3 \"$CLAUDE_PROJECT_DIR\"/agent/ci_red_guard.py post"}]}]}}
```
