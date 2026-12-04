"""pre_review_audit: before a person reviews a change to tools/, .claude/ or .github/, catch a manual step written in
place of code, a setup step that is not idempotent, and a global state change with no guard (Thor 2026-11-16; RFC
"CI gates for fixes that are notes", PR D).

It reads only the lines the pull request adds, in files under a tools/ folder (any depth), .claude/ or .github/:

  * manual-step: "one-time setup", "run this manually", "by hand", "remember to", "don't forget to" ... in code,
    config or docs there (tests excluded). A step a person must remember is a note, not a fix.
  * global-state (not in .github/workflows: every runner there is a fresh machine or container, RFC audit):
    apt/yum/dnf/brew install, systemctl enable/start/restart, pip install, npm install -g,
    git config --global, useradd, crontab, writes under /etc or /usr. Each needs a presence guard in the 15 lines
    above it (which, command -v, shutil.which, exists/isfile/isdir, dpkg -s, pg_isready, test -e/-f/-d, [ -e ...),
    or a `# state-change: <why, 5+ words>` note on the line.
  * idempotency: mkdir without -p, os.mkdir, makedirs or Path.mkdir without exist_ok=True, initdb with no folder
    check above it.

Findings: one comment, edited in place, and the `claude-fixing` label, so the agent fixes it before anyone is asked
to review. At most 3 bounce-backs per rule on one pull request (a new head commit with the same rule still failing
counts as one): the 4th sets `needs:thor` instead, so an agent cannot loop (Thor's guardrail). A clean run removes the
`claude-fixing` this audit added, never one another check set. Report-only (comment and label `gate:pre-review`
only) until 20 flagged PRs at 80% precision, by gate_rollout (decision 2).

    python pre_review_audit.py --base <sha> [--root DIR] [--pr N]
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import subprocess
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gate_rollout  # noqa: E402

CHECK = "pre-review"
MAX_BOUNCES = 3
FIXING, ESCALATE = "claude-fixing", "needs:thor"
MARK = "<!-- pre-review-audit "
GUARD_WINDOW = 15

MANUAL = re.compile(r"(?i)\b(one[- ]time setup|one[- ]off setup|run (?:this|it|these|the \w+) (?:once )?(?:manually|by hand)|"
                    r"^\W*(?:then )?manually (?:run|start|install|create)|remember to|don'?t forget to|"
                    r"before (?:the )?first run,? run)\b")   # an instruction to a person, not "typed by hand"
SEP = r"[\s\"',]+"   # a shell line or a Python argument list: "apt-get", "install"
STATE = re.compile(rf"(?i)(\b(?:apt-get|apt|yum|dnf|brew){SEP}install\b|\bsystemctl{SEP}(?:enable|start|restart)\b|"
                   rf"\bpip3?{SEP}install\b|\bnpm{SEP}(?:install|i){SEP}(?:-g|--global)\b|\bgit{SEP}config{SEP}--global\b|"
                   r"\buseradd\b|\badduser\b|\bcrontab\s+(?!-l)|(?:>>?|\btee\b|\bcp\b|\bmv\b|\binstall\b)\s+[^|;&]*?/(?:etc|usr)/)")
GUARD = re.compile(r"(\bwhich\b|command -v|shutil\.which|\.exists\(|\bexists\(|isfile\(|isdir\(|is_file\(|is_dir\(|"
                   r"dpkg(?:-query)? -[sWl]|pg_isready|\btest -[efdx]\b|\[\[? -[efdx]\b|PackageNotFoundError|"
                   r"\bmd\.version\(|importlib\.util\.find_spec|answers\(|getpwnam|\bid -u\b|getent passwd)")
RUNS = re.compile(r"\b(?:subprocess\.\w+|os\.system|check_call|check_output|Popen|_run|run)\(")   # Python that runs a command
QUOTED = re.compile(r'"[^"]*"|\u201c[^\u201d]*\u201d')
NOTE = re.compile(r"#\s*state-change:\s*(\S+(?:\s+\S+){4,})")
MKDIR_SH = re.compile(r"(?<![\w.-])mkdir\s+(?!-p\b|--parents\b|-m\s+\S+\s+-p\b)(?:-m\s+\S+\s+)?[\"'$\w./~{]")
MKDIR_PY = re.compile(r"\b(?:os\.mkdir|os\.makedirs|\.mkdir)\(")
INITDB = re.compile(r"\binitdb\b[\"'\s]*(?:-D|--pgdata)")   # the command, not the word
DIR_GUARD = re.compile(r"(isdir\(|is_dir\(|exists\(|\[\[? -d\b|test -d\b|PG_VERSION|rm -rf)")


def in_scope(path: str) -> bool:
    parts = path.split("/")
    return (".claude" in parts or parts[0] == ".github" or "tools" in parts[:-1]) and not (
        "tests" in parts or parts[-1].startswith("test_"))


def _code(path: str) -> bool:
    return not path.endswith((".md", ".rst", ".txt"))


def findings(path: str, lines: list, added: set) -> list:
    """[(rule, line number, text)] for the added lines of one file; lines is the whole new file. Pure."""
    out = []
    for n in sorted(added):
        text = lines[n - 1] if 0 < n <= len(lines) else ""
        above = "\n".join(lines[max(0, n - 1 - GUARD_WINDOW):n - 1])
        if MANUAL.search(QUOTED.sub('""', text)):   # a quotation of someone's words is not an instruction
            out.append(("manual-step", n, text.strip()))
        if not _code(path):
            continue
        near = "\n".join(lines[max(0, n - 4):n + 3])
        if path.endswith(".py"):   # in Python only a command a call runs counts, never a message or a docstring
            runs = bool(RUNS.search(near))
            cmd = STATE.search(text) if runs else None
        else:
            cmd = STATE.search(text)
        if cmd and not path.startswith(".github/workflows/") and not GUARD.search(above + "\n" + text) \
                and not NOTE.search(text):
            out.append(("global-state", n, text.strip()))
        if path.endswith((".sh", ".bash", ".yml", ".yaml")) and MKDIR_SH.search(text):
            out.append(("idempotency", n, text.strip()))
        elif MKDIR_PY.search(text) and "exist_ok=True" not in text:
            out.append(("idempotency", n, text.strip()))
        if INITDB.search(text) and not DIR_GUARD.search(above + "\n" + text):
            out.append(("idempotency", n, text.strip()))
    return out


def added_lines(base: str, root: pathlib.Path) -> dict:
    """path -> set of added line numbers in the new file, from git diff -U0."""
    out = subprocess.run(["git", "-C", str(root), "diff", "-U0", "--no-color", "--diff-filter=AM", f"{base}...HEAD"],
                         capture_output=True, text=True)
    if out.returncode:
        raise SystemExit(f"git diff against {base} failed: {out.stderr.strip()[:200]}")
    res, path = {}, None
    for line in out.stdout.splitlines():
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else None
        elif line.startswith("@@") and path:
            m = re.search(r"\+(\d+)(?:,(\d+))?", line)
            start, count = int(m.group(1)), int(m.group(2) or 1)
            res.setdefault(path, set()).update(range(start, start + count))
    return res


def audit(base: str, root: pathlib.Path) -> list:
    found = []
    for path, nums in sorted(added_lines(base, root).items()):
        if not in_scope(path):
            continue
        try:
            lines = (root / path).read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        found += [(rule, path, n, text) for rule, n, text in findings(path, lines, nums)]
    return found


def bounce(prev: dict, rules: set, head: str) -> dict:
    """The per-rule bounce count after this run. A rule failing on a new head commit counts once more; a rule that
    passes drops out. Pure."""
    counts = dict(prev.get("counts") or {})
    if head != prev.get("head"):
        counts = {r: counts.get(r, 0) + 1 for r in rules}
    else:
        counts = {r: max(1, counts.get(r, 0)) for r in rules}
    return {"head": head, "counts": counts, "added_fixing": prev.get("added_fixing", False)}


def labels_to_set(state: dict, mode: str, has_findings: bool) -> tuple:
    """(add, remove) label lists. Pure."""
    if not has_findings:
        return [], ([FIXING] if state.get("added_fixing") else [])
    if mode != "block":
        return [], []
    if any(c > MAX_BOUNCES for c in state["counts"].values()):
        return [ESCALATE], ([FIXING] if state.get("added_fixing") else [])
    return [FIXING], []


def render(found: list, state: dict, rollout: dict) -> str:
    head = f"{MARK}{json.dumps(state, sort_keys=True)} -->\n## Pre-review audit\n\nRollout: {rollout['note']}.\n\n"
    if not found:
        return head + "Nothing found: no manual step, no unguarded global change, no non-idempotent setup."
    rows = "\n".join(f"| {r} | `{p}:{n}` | `{t[:100].replace('|', '/')}` | {state['counts'].get(r, 1)} of {MAX_BOUNCES} |"
                     for r, p, n, t in found)
    return head + ("| Rule | Where | Line | Bounce |\n|---|---|---|---|\n" + rows +
                   "\n\nFix each in code: make the step run itself, guard the change with a presence check (or "
                   "`# state-change: <why>`), and make setup safe to run twice. Wrong? Add `audit-false-positive`.")


# ── GitHub (injected in tests) ─────────────────────────────────────────────────────────────────────────────────────
def _call(method, path, body=None):
    req = urllib.request.Request(f"https://api.github.com/{path}", method=method,  # nosemgrep: dynamic-urllib-use-detected -- fixed GitHub API host
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {os.environ.get('GITHUB_TOKEN', '')}",
                                          "Accept": "application/vnd.github+json", "User-Agent": "ci-kit-pre-review"})
    with urllib.request.urlopen(req, timeout=20) as r:  # nosemgrep: dynamic-urllib-use-detected
        return json.loads(r.read() or b"null")


def publish(repo: str, pr: int, found: list, head: str, rollout: dict, call=_call) -> dict:
    """Edit the one audit comment, set or clear the labels. Returns the new state."""
    comments = call("GET", f"repos/{repo}/issues/{pr}/comments?per_page=100") or []
    mine = next((c for c in comments if (c.get("body") or "").startswith(MARK)), None)
    prev = json.loads(mine["body"][len(MARK):mine["body"].index(" -->")]) if mine else {}
    state = bounce(prev, {r for r, *_ in found}, head)
    add, remove = labels_to_set(state, rollout["mode"], bool(found))
    if FIXING in add:
        state["added_fixing"] = True
    if FIXING in remove:
        state["added_fixing"] = False
    body = render(found, state, rollout)
    if mine:
        call("PATCH", f"repos/{repo}/issues/comments/{mine['id']}", {"body": body})
    elif found:
        call("POST", f"repos/{repo}/issues/{pr}/comments", {"body": body})
    if add:
        call("POST", f"repos/{repo}/issues/{pr}/labels", {"labels": add})
    for name in remove:
        try:
            call("DELETE", f"repos/{repo}/issues/{pr}/labels/{name}")
        except OSError:
            pass
    return state


def request_review(repo: str, pr: int, login: str, call=_call) -> str:
    """Ask `login` to review, run only after merge-gate passed: never while claude-fixing or needs:thor is on the pull
    request, and never twice. Returns what it did."""
    if not (repo and pr and login):
        return "no reviewer configured"
    data = call("GET", f"repos/{repo}/pulls/{pr}") or {}
    labels = {lb.get("name") for lb in data.get("labels") or []}
    if labels & {FIXING, ESCALATE}:
        return f"not requested: {', '.join(sorted(labels & {FIXING, ESCALATE}))} is on the pull request"
    if login in {u.get("login") for u in data.get("requested_reviewers") or []} or \
            (data.get("user") or {}).get("login") == login:
        return "already requested"
    call("POST", f"repos/{repo}/pulls/{pr}/requested_reviewers", {"reviewers": [login]})
    return f"review requested from {login}"


def main(argv=None, call=_call, get_state=gate_rollout.mode, flag=gate_rollout.flag) -> int:
    ap = argparse.ArgumentParser(prog="pre_review_audit.py")
    ap.add_argument("--base", required=True)
    ap.add_argument("--root", type=pathlib.Path, default=pathlib.Path("."))
    ap.add_argument("--pr", type=int, default=0)
    ap.add_argument("--request-review", default="", help="after merge-gate passed: ask this login to review")
    a = ap.parse_args(argv)
    if a.request_review:
        print(request_review(os.environ.get("GITHUB_REPOSITORY", ""), a.pr, a.request_review, call))
        return 0
    found = audit(a.base, a.root)
    rollout = get_state(CHECK)
    head = subprocess.run(["git", "-C", str(a.root), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    if found:
        flag(CHECK, a.pr)
    state = publish(repo, a.pr, found, head, rollout, call) if (repo and a.pr) else bounce({}, set(), head)
    print(render(found, state, rollout).split("-->\n", 1)[1])
    return gate_rollout.exit_code(found, rollout)


if __name__ == "__main__":
    sys.exit(main())
