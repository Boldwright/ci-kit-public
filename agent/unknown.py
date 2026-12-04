#!/usr/bin/env python3
"""unknown: the unknowns ledger, a third way out for an agent that cannot verify a fact (ci-kit agent harness, PR 1).

An agent working in a repo has three honest moves for every fact it acts on:
  * VERIFIED: it read the code or ran the check, and it cites the file:line or the command.
  * ASSUMED: it could not verify the fact, says what it assumes, and keeps going (flagged in the PR).
  * BLOCKING: it could not verify the fact and will not build that piece; everything else goes on.
Guessing is a fourth move. This ledger exists so the agent never needs it, and the Stop hook and the CI check make
the ledger the only way to finish with an unverified fact.

Research Gates 159447 (agents act instead of abstaining; typed categories beat a confidence score: 91.7% against
58.3%, 32 cases), 159500 (prose rules do not bind, checks in code do), 159622 (agents game checks) and 161797
(assumption laundering). Thor 2026-11-16.

Entries are fragments, one file per branch, like changelog.d: .agent/unknowns.d/<branch>.jsonl. Two open branches never
edit the same file.

    python3 agent/unknown.py add --kind assumed --claim "..." --needed "..." --tried "rg -n foo src/" --assumption "..."
    python3 agent/unknown.py add --kind blocking --claim "..." --needed "..." --tried "read src/x.py" [--issue "#12"]
    python3 agent/unknown.py resolve --id U-1a2b3c4d --evidence "src/x.py:42"
    python3 agent/unknown.py list [--branch B] [--open]
    python3 agent/unknown.py check [--branch B]          # exit 1 on any invalid entry (the CI check uses the same rules)

Anti-laundering (the ledger must never be a cheaper way to skip a check):
  * --tried is required and every item must be a verification action: a search or read command, a tool call, or a
    file:line. A path it names must exist in the repo. "nothing", "n/a", "none", "memory" and the like are refused.
  * --needed names what would verify the claim, so a reviewer can do the check the agent could not.
  * ASSUMED needs --assumption: the value or behaviour the work now depends on.
  * The Stop hook (agent/unknowns_gate.py) refuses an ASSUMED entry with no search or read tool call before it in the
    session, and the CI check flags a pull request with more than ASSUMED_CAP open ASSUMED entries for human review.
Standard library only, Python 3.9+, so it runs on any machine an agent works on.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import pathlib
import re
import subprocess  # nosec B404 -- runs git with a fixed argv
import sys

DIR = pathlib.Path(".agent") / "unknowns.d"
KINDS = ("assumed", "blocking")
ASSUMED_CAP = 3          # more open ASSUMED entries than this on one pull request: needs-human-review (CI check)
MIN_WORDS = 4            # a claim, a need or an assumption shorter than this says nothing a reviewer can check

# A --tried item is a verification action: a command that reads or searches, a tool name with a target, or file:line.
ACTION = re.compile(
    r"^\s*(?:"
    r"(?:rg|grep|git\s+(?:grep|log|show|blame|diff)|find|ls|cat|head|tail|sed\s+-n|awk|wc|jq|tree)\s+\S"
    r"|(?:read|glob|grep|search|open)\s+\S"                                  # an agent tool call and its target
    r"|(?:python3?|pytest|node|npm|npx|make|just|gh\s+api|curl|psql|az|gcloud|terraform|kubectl|docker)\s+\S"
    r"|[\w./@-]+\.[\w]+:\d+(?:-\d+)?"                                          # file:line
    r")", re.I)
EMPTY = re.compile(r"^\s*(?:none|nothing|n/?a|na|-+|\.+|memory|from memory|i know|known|obvious|assumed|tbd|todo|"
                   r"not needed|no need|skip(?:ped)?)\s*\.?\s*$", re.I)
PATH_LINE = re.compile(r"([\w./@-]+\.[\w]+):(\d+)")
READ_PATH = re.compile(r"^\s*(?:read|open|cat|head|tail|sed\s+-n\s+\S+)\s+['\"]?([\w./@-]+)", re.I)
ISSUE = re.compile(r"^(?:[\w.-]+/[\w.-]+)?#\d+$|^https://github\.com/[\w.-]+/[\w.-]+/issues/\d+$")


def slug(branch: str) -> str:
    """A file name for a branch: slashes become '--', anything else odd becomes '-'."""
    s = re.sub(r"[^\w.-]", "-", branch.replace("/", "--")).strip("-.")
    return s or "detached"


def current_branch(root: pathlib.Path) -> str:
    try:
        out = subprocess.run(["git", "-C", str(root), "rev-parse", "--abbrev-ref", "HEAD"],  # nosec B603 B607
                             capture_output=True, text=True, timeout=10, check=False).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        out = ""
    return out if out and out != "HEAD" else "detached"


def ledger_path(root: pathlib.Path, branch: str) -> pathlib.Path:
    return root / DIR / f"{slug(branch)}.jsonl"


def load(path: pathlib.Path) -> list[dict]:
    """Every entry in the file, later lines for the same id replacing earlier ones (a resolve appends a new line)."""
    if not path.is_file():
        return []
    by_id: dict[str, dict] = {}
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            e = json.loads(line)
        except ValueError:
            e = {"id": f"line-{n}", "_bad": f"line {n} is not JSON"}
        by_id[str(e.get("id") or f"line-{n}")] = e
    return list(by_id.values())


def tried_problems(tried: list[str], root: pathlib.Path) -> list[str]:
    """Why a --tried list does not show a real check: empty, a non-action, or a path that is not in the repo."""
    items = [t for t in (tried or []) if str(t).strip()]
    if not items:
        return ["--tried is empty: name the search, read or command you ran (rg -n NAME src/, read path, path:line)"]
    out = []
    for t in items:
        t = str(t)
        if EMPTY.match(t):
            out.append(f'--tried "{t}" is not a check: run the cheap one first (a grep or a file read), then log it')
            continue
        if not ACTION.match(t):
            out.append(f'--tried "{t}" is not a verification action: start it with the command or tool (rg, grep, read, '
                       f'git log, gh api, pytest ...) or give a file:line')
            continue
        for m in PATH_LINE.finditer(t):
            if not (root / m.group(1)).is_file():
                out.append(f'--tried "{t}" cites {m.group(1)}, which is not a file in this repo')
        m = READ_PATH.match(t)
        if m and "/" in m.group(1) and not (root / m.group(1)).exists():
            out.append(f'--tried "{t}" reads {m.group(1)}, which is not in this repo')
    return out


def _words(s) -> int:
    return len(str(s or "").split())


def entry_problems(e: dict, root: pathlib.Path) -> list[str]:
    """Why one ledger entry is not acceptable. The CLI refuses to write it; the CI check fails on it."""
    if e.get("_bad"):
        return [e["_bad"]]
    eid = e.get("id", "?")
    out = []
    if e.get("kind") not in KINDS:
        out.append(f"{eid}: kind must be one of {', '.join(KINDS)}, not {e.get('kind')!r}")
    for field in ("claim", "needed"):
        if _words(e.get(field)) < MIN_WORDS:
            out.append(f"{eid}: --{field} needs at least {MIN_WORDS} words a reviewer can act on")
    if e.get("kind") == "assumed" and _words(e.get("assumption")) < MIN_WORDS:
        out.append(f"{eid}: an assumed entry needs --assumption: the value or behaviour the work now depends on")
    out += [f"{eid}: {p}" for p in tried_problems(e.get("tried") or [], root)]
    if e.get("issue") and not ISSUE.match(str(e["issue"])):
        out.append(f"{eid}: --issue must be #N, owner/repo#N or an issue URL")
    if e.get("resolved") and _words(e.get("evidence")) < 1:
        out.append(f"{eid}: a resolved entry names its evidence (file:line, command or run link)")
    return out


def is_open(e: dict) -> bool:
    return not e.get("resolved")


def new_id(claim: str, when: str) -> str:
    return "U-" + hashlib.sha256(f"{claim}|{when}".encode()).hexdigest()[:8]


def cmd_add(a, root: pathlib.Path) -> int:
    branch = a.branch or current_branch(root)
    path = ledger_path(root, branch)
    when = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    e = {"id": new_id(a.claim, when), "time": when, "branch": branch, "kind": a.kind, "claim": a.claim.strip(),
         "needed": a.needed.strip(), "tried": [t.strip() for t in a.tried]}
    if a.assumption:
        e["assumption"] = a.assumption.strip()
    if a.issue:
        e["issue"] = a.issue.strip()
    bad = entry_problems(e, root)
    dup = [x for x in load(path) if is_open(x) and str(x.get("claim", "")).strip().lower() == e["claim"].lower()]
    if dup:
        bad.append(f"{dup[0]['id']} already logs this claim: resolve it or add what changed to that entry")
    if bad:
        print("refused, nothing written:\n  " + "\n  ".join(bad), file=sys.stderr)
        return 2
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(e, ensure_ascii=False) + "\n")
    print(f"logged {e['id']} ({e['kind']}) in {path.relative_to(root)}: list it in your final message and in the PR's "
          f"\"Assumptions and unknowns\" section")
    return 0


def cmd_resolve(a, root: pathlib.Path) -> int:
    path = ledger_path(root, a.branch or current_branch(root))
    hit = [x for x in load(path) if x.get("id") == a.id]
    if not hit:
        print(f"refused: no entry {a.id} in {path}", file=sys.stderr)
        return 2
    e = dict(hit[0], resolved=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), evidence=a.evidence)
    bad = tried_problems([a.evidence], root) if a.evidence else ["--evidence is required"]
    if bad:
        print("refused, nothing written:\n  " + "\n  ".join(b.replace("--tried", "--evidence") for b in bad),
              file=sys.stderr)
        return 2
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(e, ensure_ascii=False) + "\n")
    print(f"resolved {a.id}: {a.evidence}")
    return 0


def cmd_list(a, root: pathlib.Path) -> int:
    for e in load(ledger_path(root, a.branch or current_branch(root))):
        if a.open and not is_open(e):
            continue
        state = "resolved" if not is_open(e) else e.get("kind", "?")
        print(f"{e.get('id')}  {state:8}  {e.get('claim', '')}")
    return 0


def cmd_check(a, root: pathlib.Path) -> int:
    bad = [p for e in load(ledger_path(root, a.branch or current_branch(root))) for p in entry_problems(e, root)]
    for p in bad:
        print(p)
    return 1 if bad else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="unknown.py", description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", default=".", help="repo root (default: the current directory)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    add = sub.add_parser("add", help="log a fact you could not verify")
    add.add_argument("--kind", choices=KINDS, required=True)
    add.add_argument("--claim", required=True, help="the fact the work depends on")
    add.add_argument("--needed", required=True, help="what would verify it (a file, a person, a run)")
    add.add_argument("--tried", action="append", default=[], required=True,
                     help="a check you ran (repeatable): rg -n X src/, read path, path:line, gh api ...")
    add.add_argument("--assumption", help="assumed only: what you now assume and build on")
    add.add_argument("--issue", help="the issue that owes the answer (#N)")
    add.add_argument("--branch")
    res = sub.add_parser("resolve", help="close an entry with the evidence that settled it")
    res.add_argument("--id", required=True)
    res.add_argument("--evidence", required=True)
    res.add_argument("--branch")
    ls = sub.add_parser("list")
    ls.add_argument("--open", action="store_true")
    ls.add_argument("--branch")
    ck = sub.add_parser("check")
    ck.add_argument("--branch")
    a = ap.parse_args(argv)
    root = pathlib.Path(a.root).resolve()
    return {"add": cmd_add, "resolve": cmd_resolve, "list": cmd_list, "check": cmd_check}[a.cmd](a, root)


if __name__ == "__main__":
    sys.exit(main())
