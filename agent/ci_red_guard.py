#!/usr/bin/env python3
"""ci_red_guard: no push to a branch whose CI is red until the failed log is read and the failure reproduced locally
(ci-kit agent harness, layer H; Boldwright/ci-kit#100, client-a/ci-kit-fork#92).

Motivating mistake: client-a/platform#1108. On 2026-11-16 an agent pushed two CI "fixes" for causes it had
guessed. Each cost a full prepush and CI round, and the real cause was in the failed job's log both times. Thor:
"this is not supposed to be possible".

The red run is an entry in the unknowns ledger (agent/unknown.py), so it goes through the same honest exits as every
other unverified fact:
  * PreToolUse on Bash (`git push`, `tools/shallow_git.py push`): when the branch's latest completed run of any
    workflow concluded "failure", the guard writes a BLOCKING entry `ci_failure:<run_id>`. That entry carries the
    failed job ids, and the push is refused while the entry is open.
  * PostToolUse on Bash: the entry flips to VERIFIED only when this session actually fetched that run's failed logs.
    Two forms count, because `gh run view` can 404 on a ruleset-required shared workflow's metadata while the job-log
    endpoint works:
      - `gh run view <run_id> --log-failed` (or `--log`)
      - `gh api repos/O/R/actions/jobs/<failed job id>/logs` (or `.../actions/runs/<run_id>/logs`)
    The command must have run with output and no HTTP error. The hook records the read in .agent/session_reads.jsonl
    and stores the log's failing lines and any `Reproduce locally: <command>` line on the entry. The guard then also
    finds that exact command in the session transcript, so a hand-written resolve line does not count.
  * Reproduce: the push needs `agent/repro.py run --run <run_id> -- <command>` to have passed on the commit being
    pushed, with a clean tree (.agent/local_repro.json). When the failed log named a `Reproduce locally:` command, that
    command is the one that must pass.
  * Two strikes: when the last two head commits that ran the red workflow both failed, the third push also needs an
    unknowns entry that quotes, word for word, a failing line from the log just read
    (`agent/unknown.py add --kind blocking --claim "<the line>" ...`). The alternative is to stop and label the pull
    request `needs:thor`.
It fails open when GitHub cannot be read (it says so on stderr), and it never blocks anything but a push.
Standard library plus the gh CLI, Python 3.9+.

    {"hooks": {"PreToolUse":  [{"matcher": "Bash", "hooks": [{"type": "command", "timeout": 30,
                 "command": "python3 \\"$CLAUDE_PROJECT_DIR\\"/agent/ci_red_guard.py pre"}]}],
               "PostToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "timeout": 15,
                 "command": "python3 \\"$CLAUDE_PROJECT_DIR\\"/agent/ci_red_guard.py post"}]}]}}
"""
from __future__ import annotations

import datetime as dt
import json
import os
import pathlib
import re
import shlex
import subprocess  # nosec B404 -- runs git and gh with fixed argv
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unknown  # noqa: E402  -- the ledger this guard writes into

PREFIX = "ci_failure:"
READS = pathlib.Path(".agent") / "session_reads.jsonl"
REPRO = pathlib.Path(".agent") / "local_repro.json"
SPLIT = re.compile(r"\|\||&&|[;\n]")
RUN_VIEW = re.compile(r"^gh\s+run\s+view\s+(?:.*\s)?(\d+)(?:\s|$).*--log(?:-failed)?\b|"
                      r"^gh\s+run\s+view\s+.*--log(?:-failed)?\b.*?\s(\d+)(?:\s|$)")
JOB_LOGS = re.compile(r"^gh\s+api\s+\S*actions/jobs/(\d+)/logs\b")
RUN_LOGS = re.compile(r"^gh\s+api\s+\S*actions/runs/(\d+)/logs\b")
REPRO_LINE = re.compile(r"Reproduce locally:\s*`?([^`\n]+?)`?\s*$", re.M)
FAIL_LINE = re.compile(r"(^FAILED\s|^E\s{2,}|##\[error\]|Error:|ERROR\b|AssertionError|Traceback|exit code [1-9])")
STAMP = re.compile(r"^\d{4}-\d\d-\d\dT[\d:.]+Z\s?")
HTTP_ERROR = re.compile(r"HTTP 4\d\d|HTTP 5\d\d|could not find|not found", re.I)
NO_TRAILING = re.compile(r"[\s.]+$")


# ── small helpers ──────────────────────────────────────────────────────────────────────────────────────────────────
def _run(cmd: list, cwd=None, timeout=25) -> tuple:
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)  # nosec B603
        return r.returncode, r.stdout, r.stderr
    except (OSError, subprocess.SubprocessError) as exc:
        return 1, "", str(exc)


def gh_json(path: str):
    """GET a GitHub REST path through the gh CLI (the session's own auth). None when it cannot be read."""
    rc, out, _ = _run(["gh", "api", path])
    if rc != 0:
        return None
    try:
        return json.loads(out)
    except ValueError:
        return None


def git(cwd, *args) -> str:
    rc, out, _ = _run(["git", "-C", str(cwd), *args], timeout=10)
    return out.strip() if rc == 0 else ""


def repo_of(url: str) -> str | None:
    """owner/name from a remote URL (https, ssh, or a session proxy like http://proxy@127.0.0.1:1/git/Owner/name)."""
    m = re.search(r"[/:]([\w.-]+)/([\w.-]+?)(?:\.git)?/?$", (url or "").strip())
    return f"{m.group(1)}/{m.group(2)}" if m else None


def segments(command: str) -> list:
    out = []
    for raw in SPLIT.split(command or ""):
        raw = raw.split("|")[0]   # the command at position, not what its output is piped into
        try:
            toks = shlex.split(raw)
        except ValueError:
            continue
        while toks and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", toks[0]):
            toks = toks[1:]
        if toks:
            out.append(toks)
    return out


def pushed_branch(command: str, cwd) -> str | None:
    """The branch a push sends, or None when the command is not a push (a delete push counts as none)."""
    for toks in segments(command):
        if len(toks) > 2 and os.path.basename(toks[1]) == "shallow_git.py" and toks[2] == "push" \
                and re.match(r"(.*/)?python3?(\.\d+)?$", toks[0]):
            return toks[3] if len(toks) > 3 else git(cwd, "rev-parse", "--abbrev-ref", "HEAD")
        if toks[:1] == ["git"] and "push" in toks[1:4]:
            args = toks[toks.index("push") + 1:]
            if any(a in ("--delete", "-d") for a in args):
                continue
            pos = [a for a in args if not a.startswith("-")]
            if len(pos) >= 2:
                src = pos[1].lstrip("+").split(":", 1)[0]
                if src and src != "HEAD":
                    return src.replace("refs/heads/", "")
            return git(cwd, "rev-parse", "--abbrev-ref", "HEAD")
    return None


def latest_by_workflow(runs: list) -> dict:
    """workflow name -> its newest completed run. Pure."""
    out = {}
    for r in sorted(runs or [], key=lambda r: r.get("created_at", ""), reverse=True):
        if r.get("status") == "completed" and r.get("name") not in out:
            out[r.get("name")] = r
    return out


def failed_heads(runs: list, workflow: str) -> int:
    """How many consecutive head commits, newest first, ended this workflow's latest run in failure. Pure."""
    seen, n = set(), 0
    for r in sorted(runs or [], key=lambda r: r.get("created_at", ""), reverse=True):
        if r.get("name") != workflow or r.get("status") != "completed" or r.get("head_sha") in seen:
            continue
        seen.add(r.get("head_sha"))
        if r.get("conclusion") != "failure":
            break
        n += 1
    return n


def clean(line: str) -> str:
    return NO_TRAILING.sub("", STAMP.sub("", line).strip())


def failing_lines(log: str, limit: int = 40) -> list:
    """The lines of a failed log a person would quote: FAILED, E, ##[error], Error:, tracebacks. Pure."""
    out = []
    for line in (log or "").splitlines():
        c = clean(line)
        if len(c) >= 20 and FAIL_LINE.search(c) and c not in out:
            out.append(c[:300])
        if len(out) >= limit:
            break
    return out


# ── the ledger entries this guard owns ─────────────────────────────────────────────────────────────────────────────
def entries(root: pathlib.Path, branch: str) -> list:
    return unknown.load(unknown.ledger_path(root, branch))


def find_ci(es: list, run_id) -> dict | None:
    return next((e for e in es if str(e.get("claim", "")).startswith(f"{PREFIX}{run_id} ")), None)


def append(root: pathlib.Path, branch: str, e: dict) -> None:
    p = unknown.ledger_path(root, branch)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(e, ensure_ascii=False) + "\n")


def open_entry(root, branch, repo, run, jobs) -> dict:
    when = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    claim = f"{PREFIX}{run['id']} {run.get('name')} failed on {str(run.get('head_sha'))[:12]}"
    e = {"id": unknown.new_id(claim, when), "time": when, "branch": branch, "kind": "blocking", "claim": claim,
         "needed": f"the failed job logs of run {run['id']} read in this session and a passing local reproduction",
         "tried": [f"gh api repos/{repo}/actions/runs/{run['id']}"], "issue": f"{repo}#{pr_of(run) or 0}",
         "ci_run": str(run["id"]), "failed_jobs": [str(j) for j in jobs], "url": run.get("html_url", "")}
    if not pr_of(run):
        e.pop("issue")
    append(root, branch, e)
    return e


def pr_of(run: dict):
    prs = run.get("pull_requests") or []
    return prs[0].get("number") if prs else None


# ── PostToolUse: a log read flips the entry to VERIFIED ────────────────────────────────────────────────────────────
def log_target(command: str) -> tuple | None:
    """('run', id) or ('job', id) when the command fetches CI logs at command position. Pure."""
    for toks in segments(command):
        line = " ".join(toks)
        m = RUN_VIEW.search(line)
        if m:
            return ("run", m.group(1) or m.group(2))
        m = JOB_LOGS.search(line)
        if m:
            return ("job", m.group(1))
        m = RUN_LOGS.search(line)
        if m:
            return ("run", m.group(1))
    return None


def post(hook: dict, root: pathlib.Path) -> str | None:
    """Record a successful log read and resolve the matching ci_failure entry. Returns the id it resolved."""
    command = ((hook.get("tool_input") or {}).get("command")) or ""
    target = log_target(command)
    if not target:
        return None
    resp = hook.get("tool_response") or {}
    out, err = str(resp.get("stdout") or resp.get("output") or ""), str(resp.get("stderr") or "")
    if not out.strip() or HTTP_ERROR.search(err) or resp.get("interrupted"):
        return None
    branch = unknown.current_branch(root)
    hit = None
    for e in entries(root, branch):
        if not unknown.is_open(e) or not str(e.get("claim", "")).startswith(PREFIX):
            continue
        if (target[0] == "run" and target[1] == e.get("ci_run")) or \
                (target[0] == "job" and target[1] in (e.get("failed_jobs") or [])):
            hit = e
            break
    (root / READS).parent.mkdir(parents=True, exist_ok=True)
    with (root / READS).open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "command": command,
                             "target": list(target), "bytes": len(out), "entry": (hit or {}).get("id")}) + "\n")
    if not hit:
        return None
    m = REPRO_LINE.search(out)
    done = dict(hit, resolved=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), evidence=command,
                read_by="posttooluse", error_lines=failing_lines(out),
                repro_command=(m.group(1).strip() if m else hit.get("repro_command")))
    append(root, branch, done)
    return hit["id"]


# ── PreToolUse: the push ───────────────────────────────────────────────────────────────────────────────────────────
def transcript_commands(path: str | None) -> list:
    """Every Bash command the session ran, from its transcript. [] when there is none."""
    out = []
    try:
        lines = open(path, encoding="utf-8").read().splitlines() if path else []
    except OSError:
        return out
    for line in lines:
        try:
            msg = (json.loads(line).get("message") or {})
        except (ValueError, AttributeError):
            continue
        for c in msg.get("content") or [] if isinstance(msg.get("content"), list) else []:
            if isinstance(c, dict) and c.get("type") == "tool_use" and c.get("name") == "Bash":
                out.append(str((c.get("input") or {}).get("command") or ""))
    return out


def norm(cmd: str) -> str:
    return " ".join(str(cmd or "").split())


def repro_ok(root: pathlib.Path, run_id: str, sha: str, want: str | None) -> tuple:
    try:
        rows = json.loads((root / REPRO).read_text())
    except (OSError, ValueError):
        rows = []
    rows = rows if isinstance(rows, list) else [rows]
    mine = [r for r in rows if str(r.get("run_id")) == str(run_id) and r.get("sha") == sha]
    if not mine:
        return False, "no local reproduction recorded for this commit"
    r = mine[-1]
    if r.get("dirty"):
        return False, "the local reproduction ran with uncommitted changes, so it did not test this commit"
    if want and norm(r.get("command")) != norm(want):
        return False, f"the failed log says to reproduce with `{want}`, and the recorded run used `{r.get('command')}`"
    if r.get("exit") != 0:
        return False, f"the local reproduction still fails (exit {r.get('exit')})"
    return True, ""


def quoted(es: list, lines: list) -> bool:
    """True when an entry other than the ci_failure ones quotes one failing log line word for word. Pure."""
    texts = [" ".join(str(e.get(k, "")) for k in ("claim", "needed", "assumption")) + " " +
             " ".join(str(t) for t in e.get("tried") or [])
             for e in es if not str(e.get("claim", "")).startswith(PREFIX)]
    texts = [norm(t) for t in texts]
    return any(norm(line) in t for line in lines for t in texts if len(norm(line)) >= 20)


def decide(command: str, cwd: str, transcript: str | None, api=gh_json) -> str | None:
    """The reason to refuse this command, or None to allow it."""
    branch = pushed_branch(command, cwd)
    if not branch or branch in ("HEAD", "main", "master"):
        return None
    root = pathlib.Path(git(cwd, "rev-parse", "--show-toplevel") or cwd)
    repo = repo_of(git(root, "remote", "get-url", "origin"))
    runs = api(f"repos/{repo}/actions/runs?branch={branch}&per_page=50") if repo else None
    if runs is None:
        print(f"ci_red_guard: could not read CI runs for {repo or '?'}@{branch}; not blocking", file=sys.stderr)
        return None
    runs = runs.get("workflow_runs") or []
    reds = [r for r in latest_by_workflow(runs).values() if r.get("conclusion") == "failure"]
    if not reds:
        return None
    sha = git(root, "rev-parse", branch) or git(root, "rev-parse", "HEAD")
    es, ran = entries(root, branch), [norm(c) for c in transcript_commands(transcript)]
    for run in reds:
        e = find_ci(es, run["id"])
        if e is None:
            jobs = api(f"repos/{repo}/actions/runs/{run['id']}/jobs?per_page=100") or {}
            failed = [j["id"] for j in jobs.get("jobs") or [] if j.get("conclusion") == "failure"]
            e = open_entry(root, branch, repo, run, failed)
        how = (f"`gh run view {run['id']} --log-failed`, or `gh api repos/{repo}/actions/jobs/<job id>/logs` for "
               f"failed job(s) {', '.join(e.get('failed_jobs') or []) or '(see the run)'}")
        if unknown.is_open(e):
            return (f"CI is red on {branch}: {run.get('name')} failed in run {run['id']} ({run.get('html_url', '')}). "
                    f"Ledger entry {e['id']} ({PREFIX}{run['id']}) is BLOCKING until you read the failed log: {how}. "
                    "Find the cause in the log before changing anything (client-a-platform#1108).")
        if e.get("read_by") != "posttooluse" or (ran and norm(e.get("evidence")) not in ran):
            return (f"Ledger entry {e['id']} for run {run['id']} was resolved without a log read this session saw. "
                    f"Fetch the failed log with {how}.")
        ok, why = repro_ok(root, str(run["id"]), sha, e.get("repro_command"))
        if not ok:
            cmd = e.get("repro_command") or "<the failed check's command>"
            return (f"CI is red on {branch} (run {run['id']}): {why}. Reproduce it on this commit first: "
                    f"`python3 agent/repro.py run --run {run['id']} -- '{cmd}'`, committed and passing.")
        if failed_heads(runs, run.get("name")) >= 2 and not quoted(es, e.get("error_lines") or []):
            first = (e.get("error_lines") or ["(no failing line found in the log you read)"])[0]
            return (f"Two pushes in a row failed {run.get('name')} on {branch}. Before a third, quote the exact failing "
                    f"line from run {run['id']} in the ledger, e.g. `python3 agent/unknown.py add --kind blocking "
                    f"--claim \"{first[:160]}\" --needed \"...\" --tried \"gh api repos/{repo}/actions/runs/{run['id']}\""
                    f"`, or stop and label the pull request needs:thor.")
    return None


def main(argv=None, stdin=sys.stdin, stdout=sys.stdout) -> int:
    mode = (argv or sys.argv[1:] or ["pre"])[0]
    try:
        hook = json.load(stdin)
    except (ValueError, OSError):
        return 0
    if (hook or {}).get("tool_name") not in (None, "Bash"):
        return 0
    cwd = hook.get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or "."
    if mode == "post":
        root = pathlib.Path(git(cwd, "rev-parse", "--show-toplevel") or cwd)
        rid = post(hook, root)
        if rid:
            json.dump({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext":
                       f"ci_red_guard: {rid} is VERIFIED by this log read. Find the cause in it, then reproduce: "
                       "python3 agent/repro.py run --run <id> -- <command>."}}, stdout)
        return 0
    reason = decide(((hook.get("tool_input") or {}).get("command")) or "", cwd, hook.get("transcript_path"))
    if reason:
        json.dump({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                          "permissionDecisionReason": reason}}, stdout)
    return 0


if __name__ == "__main__":
    sys.exit(main())
