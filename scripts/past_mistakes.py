"""past_mistakes: every past mistake stays guarded by a test, and a PR near one is shown it (Client A #23).

Ported 2026-10-31 from client-a/ci-kit-fork 5864225. Every problem starts with [mistakes].

Research Gate 69741. A repo records its mistakes in mistakes.toml at its root:

    [[mistake]]
    id = "2026-10-29-http-source"            # dated slug
    what = "the source check fetched an http:// URL, which Semgrep blocked in the push run"
    rule = "fetch https sources only"
    paths = ["tools/verify_sources.py"]      # globs: the code where it happened
    guard = "tests/test_verify_sources.py::test_only_https_sources_are_ever_fetched"

Runs inside otel-contract (it needs the run's junit and the PR's changed files):
  * fails when a mistake is missing a field, its guard test does not exist, or (with --junit) the guard did not pass:
    a mistake is closed only by a test that would catch it again
  * on a pull request, lists on the Summary page every mistake whose paths the PR changes, with its rule and guard,
    so the author and reviewer see what went wrong there before
"""
from __future__ import annotations

import fnmatch
import pathlib
import re
import tomllib

FILE = "mistakes.toml"
FIELDS = ("id", "what", "rule", "paths", "guard")
ID = re.compile(r"^\d{4}-\d{2}-\d{2}-[a-z0-9-]+$")


def load(root: pathlib.Path) -> list[dict]:
    f = root / FILE
    return tomllib.loads(f.read_text()).get("mistake", []) if f.is_file() else []


def problems(root: pathlib.Path, changed: list[str] | None, junit: dict[str, str] | None,
             test_exists) -> tuple[list[str], list[str]]:
    out, near = [], []
    seen = set()
    for m in load(root):
        mid = str(m.get("id", ""))
        missing = [k for k in FIELDS if not m.get(k)]
        if missing:
            out.append(f"[mistakes] {mid or '(no id)'}: missing {', '.join(missing)}")
            continue
        if not ID.match(mid):
            out.append(f"[mistakes] {mid}: id must be YYYY-MM-DD-slug")
        if mid in seen:
            out.append(f"[mistakes] {mid} is listed twice")
        seen.add(mid)
        guard = str(m["guard"])
        if not test_exists(root, guard):
            out.append(f"[mistakes] {mid}: guard {guard} does not exist: a past mistake is closed only by a test that "
                       "would catch it again")
        elif junit is not None and junit.get(guard) != "passed":
            out.append(f"[mistakes] {mid}: guard {guard} {junit.get(guard, 'did not run')} in this run")
        if changed:
            hit = sorted({f for f in changed for g in m["paths"] if fnmatch.fnmatch(f, g)})
            if hit:
                near.append(f"| {mid} | {m['what']} | {m['rule']} | `{guard.split('::')[-1]}` | {', '.join(hit[:3])} |")
    report = []
    if near:
        report = ["### Past mistakes in the code this PR changes (Research Gate 69741)", "",
                  "| Mistake | What happened | Rule | Guard test | Files |", "|---|---|---|---|---|", *near, ""]
    return out, report
