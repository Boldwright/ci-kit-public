"""check_fix_shape: a bug, mistake or incident is fixed in code with a test, never only in docs or notes (Thor
2026-11-16; RFC "CI gates for fixes that are notes", PR C).

Pull request mode (`--pr N`). The rule applies when the pull request carries a `bug`, `mistake` or `incident` label,
or says Fixes, Closes or Resolves #N for an issue with one. It then needs:

  * at least one changed executable file outside docs and notes (not *.md, *.rst, *.txt, docs/, notes/,
    changelog.d/, ops/manual/, CHANGELOG*), and
  * at least one changed test file, and
  * a "Fixes #N" line, so the kit's fix-proof check proves that test fails on the base and passes on the head.

Escape hatch (Thor's guardrail): the label `fix:external-or-config`, for a vendor outage or a secret rotation with no
code to change, passes when the description has an "External reference:" line naming where the change was made (a
vendor status page, a Key Vault secret name, a ticket), never a secret's value.

Issue mode (`--issue N`, on issues: closed). A closed issue with one of those labels needs a merged pull request
linked to it that passes the rule above, or the escape hatch. Closed as not planned: allowed without a PR and labelled
`closed:not-planned` so the weekly report lists it (decision 3); closed as a duplicate (state_reason duplicate, or
not planned with the `duplicate` label) also needs a link to the issue it duplicates. When a closed issue fails, the
gate comments why and, once promoted to blocking, reopens it.

Report-only, then blocking, by gate_rollout (decision 2).

    python check_fix_shape.py --pr N            (pull_request; needs pull-requests: write, issues: read)
    python check_fix_shape.py --issue N         (issues: closed; needs issues: write, pull-requests: read)
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gate_rollout  # noqa: E402

CHECK = "fix-shape"
TRIGGERS = {"bug", "mistake", "incident"}
ESCAPE = "fix:external-or-config"
NOT_PLANNED = "closed:not-planned"
FIXES = re.compile(r"(?im)^\s*[-*]?\s*(?:fix(?:es|ed)?|close[sd]?|resolve[sd]?)\s+#(\d+)\b")
EXTERNAL = re.compile(r"(?im)^\s*[-*]?\s*external reference:\s*(\S.{7,})$")
DOC_DIRS = ("docs/", "notes/", "changelog.d/", "ops/manual/")
API = "https://api.github.com"


def is_doc(path: str) -> bool:
    p = path.lower()
    name = p.rsplit("/", 1)[-1]
    return (p.endswith((".md", ".rst", ".txt", ".adoc")) or name.startswith("changelog")
            or any(p.startswith(d) or f"/{d}" in p for d in DOC_DIRS))


def is_test(path: str) -> bool:
    p = path.lower()
    name = p.rsplit("/", 1)[-1]
    return (("tests/" in p or p.startswith("test/") or "/test/" in p or name.startswith("test_")
             or name.endswith(("_test.py", ".test.js", ".test.ts", ".spec.js", ".spec.ts"))) and not is_doc(path))


def shape(files: list, body: str, labels: set) -> list:
    """What a triggered fix PR lacks; [] when it has the shape (or the escape hatch with its reference). Pure."""
    if ESCAPE in labels:
        return [] if EXTERNAL.search(body or "") else [
            f"`{ESCAPE}` needs an \"External reference:\" line naming where the change was made (never a secret value)"]
    out = []
    if not [f for f in files if not is_doc(f) and not is_test(f)]:
        out.append("no executable file changed: only docs or notes. A fix changes the code that was wrong")
    if not [f for f in files if is_test(f)]:
        out.append("no test changed: a fix carries a test that fails before it and passes after it")
    if not FIXES.search(body or ""):
        out.append("no \"Fixes #N\" line, so fix-proof cannot prove the test fails on the base")
    return out


def triggered(labels: set, linked_labels: list) -> bool:
    """A PR the rule applies to: its own label, or a label on an issue it fixes. Pure."""
    return bool(TRIGGERS & labels) or any(TRIGGERS & set(ls) for ls in linked_labels)


def duplicate_link(comments: list, events: list, own: int) -> bool:
    """True when the close names the issue it duplicates: a marked_as_duplicate event or a #N in a comment. Pure."""
    if any((e or {}).get("event") == "marked_as_duplicate" for e in events):
        return True
    return any(int(n) != own for c in comments for n in re.findall(r"#(\d+)", (c or {}).get("body") or ""))


def issue_verdict(issue: dict, prs: list, comments: list, events: list) -> tuple:
    """('ok' | 'not-planned' | 'fail', reason) for a closed issue. prs: [{'files','body','labels','merged'}]. Pure."""
    labels = {(lb or {}).get("name") for lb in issue.get("labels") or []}
    if not TRIGGERS & labels:
        return "ok", "not a bug, mistake or incident"
    reason = issue.get("state_reason") or ""
    if reason == "duplicate" or (reason == "not_planned" and "duplicate" in labels):
        return (("not-planned", "closed as a duplicate, linked") if duplicate_link(comments, events, issue.get("number"))
                else ("fail", "closed as a duplicate without a link to the issue it duplicates (#N)"))
    if reason == "not_planned":
        return "not-planned", "closed as not planned: allowed without a PR, listed in the weekly report"
    if ESCAPE in labels and any(EXTERNAL.search((c or {}).get("body") or "") for c in comments + [issue]):
        return "ok", f"`{ESCAPE}` with an external reference"
    for pr in prs:
        if pr.get("merged") and not shape(pr.get("files") or [], pr.get("body") or "", set(pr.get("labels") or [])):
            return "ok", f"fixed by #{pr.get('number')}"
    if not [p for p in prs if p.get("merged")]:
        return "fail", "closed as completed with no merged pull request linked to it"
    return "fail", "the linked pull request(s) " + ", ".join(f"#{p.get('number')}" for p in prs if p.get("merged")) + \
        " changed only docs or notes, or carried no test"


# ── GitHub (injected in tests) ─────────────────────────────────────────────────────────────────────────────────────
def _call(method: str, path: str, body=None) -> object:
    token = os.environ.get("GITHUB_TOKEN", "")
    req = urllib.request.Request(f"{API}/{path}", method=method, data=json.dumps(body).encode() if body else None,  # nosemgrep: dynamic-urllib-use-detected -- fixed GitHub API host
                                 headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                                          "User-Agent": "ci-kit-fix-shape"})
    with urllib.request.urlopen(req, timeout=20) as r:  # nosemgrep: dynamic-urllib-use-detected
        return json.loads(r.read() or b"null")


def _paged(call, path: str) -> list:
    out, page = [], 1
    while True:
        got = call("GET", f"{path}{'&' if '?' in path else '?'}per_page=100&page={page}") or []
        out += got
        if len(got) < 100:
            return out
        page += 1


def pr_facts(repo: str, number: int, call=_call) -> dict:
    pr = call("GET", f"repos/{repo}/pulls/{number}")
    files = [f["filename"] for f in _paged(call, f"repos/{repo}/pulls/{number}/files")]
    return {"number": number, "files": files, "body": pr.get("body") or "", "merged": bool(pr.get("merged")),
            "labels": [lb["name"] for lb in pr.get("labels") or []]}


def linked_prs(repo: str, number: int, call=_call) -> list:
    """Pull requests that reference the issue (timeline cross-references), with their files."""
    out = []
    for e in _paged(call, f"repos/{repo}/issues/{number}/timeline"):
        src = ((e or {}).get("source") or {}).get("issue") or {}
        if e.get("event") == "cross-referenced" and src.get("pull_request") and \
                (src.get("repository") or {}).get("full_name", repo) == repo:
            out.append(pr_facts(repo, src["number"], call))
    return out


def run_pr(repo: str, number: int, call=_call, get_state=gate_rollout.mode, flag=gate_rollout.flag) -> int:
    facts = pr_facts(repo, number, call)
    linked = [[lb["name"] for lb in (call("GET", f"repos/{repo}/issues/{n}") or {}).get("labels") or []]
              for n in sorted(set(FIXES.findall(facts["body"])))]
    print("## Fix shape: a bug is fixed in code with a test\n")
    if not triggered(set(facts["labels"]), linked):
        print("Not a bug, mistake or incident fix: nothing to check.")
        return 0
    found = shape(facts["files"], facts["body"], set(facts["labels"]))
    state = get_state(CHECK)
    print(f"Rollout: {state['note']}.\n")
    if found:
        flag(CHECK, number)
        print("\n".join(f"- {f}" for f in found))
    else:
        print("Code and a test changed, with a Fixes line for fix-proof.")
    return gate_rollout.exit_code(found, state)


def run_issue(repo: str, number: int, call=_call, get_state=gate_rollout.mode) -> int:
    issue = call("GET", f"repos/{repo}/issues/{number}")
    comments = _paged(call, f"repos/{repo}/issues/{number}/comments")
    events = _paged(call, f"repos/{repo}/issues/{number}/timeline")
    verdict, why = issue_verdict(issue, linked_prs(repo, number, call), comments, events)
    print(f"## Fix shape on close: #{number}\n\n{verdict}: {why}")
    if verdict == "not-planned":
        call("POST", f"repos/{repo}/issues/{number}/labels", {"labels": [NOT_PLANNED]})
        return 0
    if verdict == "ok":
        return 0
    state = get_state(CHECK)
    blocking = state["mode"] == "block"
    call("POST", f"repos/{repo}/issues/{number}/comments", {"body": (
        f"**Fix shape:** {why}. A bug, mistake or incident closes with a merged PR that changes code and carries a "
        f"test (or `{ESCAPE}` with an \"External reference:\" line). "
        + ("Reopened." if blocking else f"Report-only for now ({state['note']}), so it stays closed."))})
    if blocking:
        call("PATCH", f"repos/{repo}/issues/{number}", {"state": "open"})
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="check_fix_shape.py")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--pr", type=int)
    g.add_argument("--issue", type=int)
    a = ap.parse_args(argv)
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    try:
        return run_pr(repo, a.pr) if a.pr else run_issue(repo, a.issue)
    except urllib.error.HTTPError as exc:
        print(f"GitHub API {exc.code}: the job needs the permissions in this file's docstring")
        return 1


if __name__ == "__main__":
    sys.exit(main())
