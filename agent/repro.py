#!/usr/bin/env python3
"""repro: run the failed CI check locally and record it against the exact commit (ci-kit agent harness, layer H).

A push to a branch whose last CI run failed needs a local run of that check that passes on the commit being pushed
(agent/ci_red_guard.py refuses it otherwise). This runs the command itself, so the record is the command's own exit
code, never a claim:

    python3 agent/repro.py run --run 43968533963 -- 'python -m pytest -q tests/test_x.py::test_y'
    python3 agent/repro.py run --run 43968533963 -- 'python $CI_KIT/scripts/check_skips.py --junit junit.xml'
    python3 agent/repro.py show

Give the command in single quotes, exactly as the failed log's `Reproduce locally:` line prints it: it runs under
bash (so `;` and `$CI_KIT` work there) and is recorded as written, which is what the guard compares.

Each run is kept in .agent/local_repro.json: {"run_id", "sha", "dirty", "command", "exit", "at"}. A run with
uncommitted changes is recorded as dirty and does not count: the commit pushed must be the commit tested. The file is
local to the session machine and listed in the repository's .git/info/exclude, so it never makes the tree unclean.
Thor 2026-11-16: "an agent can never push a speculative CI fix without reading the failed CI log and reproducing it
locally first" (Boldwright/ci-kit#100). Standard library only, Python 3.9+.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import subprocess  # nosec B404 -- runs git and the caller's own command
import sys

STORE = pathlib.Path(".agent") / "local_repro.json"
LOCAL_ONLY = (".agent/local_repro.json", ".agent/session_reads.jsonl")


def git(*args, cwd=".") -> str:
    r = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True)  # nosec B603
    return r.stdout.strip() if r.returncode == 0 else ""


def exclude_local_files(root: pathlib.Path) -> None:
    """List the session-only files in .git/info/exclude, so recording them never dirties the tree."""
    gd = git("rev-parse", "--absolute-git-dir", cwd=root)
    if not gd:
        return
    ex = pathlib.Path(gd) / "info" / "exclude"
    have = ex.read_text().splitlines() if ex.is_file() else []
    missing = [p for p in LOCAL_ONLY if p not in have]
    if missing:
        ex.parent.mkdir(parents=True, exist_ok=True)
        with ex.open("a") as fh:
            fh.write("".join(p + "\n" for p in missing))


def load(root: pathlib.Path) -> list:
    try:
        got = json.loads((root / STORE).read_text())
    except (OSError, ValueError):
        return []
    return got if isinstance(got, list) else [got]


def record(root: pathlib.Path, run_id: str, command: list, code: int) -> dict:
    exclude_local_files(root)
    row = {"run_id": str(run_id), "sha": git("rev-parse", "HEAD", cwd=root),
           "dirty": bool(git("status", "--porcelain", "--untracked-files=no", cwd=root)),
           "command": " ".join(command), "exit": code,
           "at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    rows = [r for r in load(root) if not (r.get("run_id") == row["run_id"] and r.get("sha") == row["sha"])] + [row]
    (root / STORE).parent.mkdir(parents=True, exist_ok=True)
    (root / STORE).write_text(json.dumps(rows[-50:], indent=1) + "\n")
    return row


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="repro.py", description=(__doc__ or "").splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run the check and record its exit code against HEAD")
    r.add_argument("--run", required=True, help="the failed GitHub Actions run id being reproduced")
    r.add_argument("command", nargs=argparse.REMAINDER)
    sub.add_parser("show")
    a = ap.parse_args(argv)
    root = pathlib.Path(git("rev-parse", "--show-toplevel") or ".")
    if a.cmd == "show":
        print(json.dumps(load(root), indent=1))
        return 0
    command = a.command[1:] if a.command[:1] == ["--"] else a.command
    if not command:
        ap.error("give the command after --")
    code = subprocess.run(["bash", "-c", " ".join(command)]).returncode  # nosec B603 -- the caller's own check command
    row = record(root, a.run, command, code)
    print(f"repro: run {row['run_id']} at {row['sha'][:12]}{' (dirty: does not count)' if row['dirty'] else ''}: "
          f"exit {code}")
    return code


if __name__ == "__main__":
    sys.exit(main())
