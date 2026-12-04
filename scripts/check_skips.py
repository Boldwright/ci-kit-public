"""check_skips: no test skips in CI unless a written, dated, issue-tracked exemption says why. 2026-10-31.

Ported from client-a/ci-kit-fork (check_skips.py, 2026-10-28; tracked exemptions ci-kit-fork #8, Research
Gate 68174). Closes Boldwright/ci-kit #11. BoldWright rule process_ci_tests_never_skip, learned twice:
  * content-platform: a test that skipped when a dependency was missing hid a CI gap.
  * a Client A repo: every database test had been skipping in CI (no Postgres in the job), so a grant check and a
    collation bug never ran there, and the run stayed green.

Reads this run's junit.xml and fails (exit 1) when:
  * no test ran at all (a gate that checked nothing is not a pass)
  * a test was skipped and is not listed in ci-skips.toml
  * a listed exemption has no reason of at least 5 words, no expiry date, has expired, or runs more than 14 days out
  * a listed exemption has no open GitHub issue tracking it (found by marker or opened by this check; the job
    needs issues: write), or its issue was closed while the entry is still listed (exemptions.py)
  * a listed exemption no longer matches any skipped test (stale entries hide future skips)

ci-skips.toml, in the repo root (optional when nothing skips):

    [[skip]]
    test = "tests/test_x.py::test_needs_gpu"
    reason = "needs a GPU runner, which this repo's CI does not have; covered by the nightly VM job"
    expires = 2026-11-12   # at most 14 days out

    python check_skips.py --junit junit.xml [--root DIR] [--today YYYY-MM-DD]

Prints a Markdown report for the run's Summary page.
"""
from __future__ import annotations

import datetime as dt
import pathlib
import sys
import tomllib
import xml.etree.ElementTree as ET  # nosemgrep: use-defused-xml -- only reads junit.xml written by pytest in the same CI job

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import exemptions  # noqa: E402

MIN_WORDS = 5


def skipped_tests(junit: str) -> tuple[int, dict[str, str]]:
    """(tests run, {test id: skip message}). Parametrized cases fold into their function."""
    root = ET.parse(junit).getroot()  # nosemgrep: use-defused-xml-parse -- trusted file, see the import
    total, skipped = 0, {}
    for tc in root.iter("testcase"):
        total += 1
        sk = tc.find("skipped")
        if sk is None:
            continue
        mod = tc.get("classname", "").split(".")
        file_parts = [p for p in mod if not p[:1].isupper()]
        tid = "/".join(file_parts) + ".py::" + tc.get("name", "").split("[", 1)[0]
        skipped[tid] = (sk.get("message") or sk.text or "").strip()
    return total, skipped


def check(root: pathlib.Path, junit: str, today: dt.date, tracker=None) -> tuple[list[str], list[str]]:
    """(problems, report). tracker(kind, key, entry) finds or opens each exemption's issue (exemptions.github_tracker)."""
    problems: list[str] = []
    rows: list[tuple[str, str, str, str]] = []
    total, skipped = skipped_tests(junit)
    if total == 0:
        problems.append("no test ran in this job: a gate that checked nothing is not a pass")
    allow_path = root / "ci-skips.toml"
    allowed = tomllib.loads(allow_path.read_text()).get("skip", []) if allow_path.is_file() else []
    by_test = {}
    for e in allowed:
        t = str(e.get("test", ""))
        by_test[t] = e
        if len(str(e.get("reason", "")).split()) < MIN_WORDS:
            problems.append(f"ci-skips.toml {t}: the reason must say in a sentence why it may skip")
        exp = e.get("expires")
        try:
            exp_d = exp if isinstance(exp, dt.date) else dt.date.fromisoformat(str(exp))
        except ValueError:
            problems.append(f"ci-skips.toml {t}: expires must be a YYYY-MM-DD date")
            continue
        bad = exemptions.expiry_problem(f"ci-skips.toml {t}", exp_d, today)
        if bad:
            problems.append(bad)
        if t not in skipped:
            problems.append(f"ci-skips.toml {t}: no longer skipped, remove the entry")
            continue
        issue, tracked = exemptions.track("skip", t, {**e, "expires": exp_d}, tracker)
        problems += tracked
        rows.append((t, exp_d.isoformat(), issue, str(e.get("reason", ""))))
    for t, msg in sorted(skipped.items()):
        if t not in by_test:
            problems.append(f"{t} skipped in CI ({msg or 'no reason given'}): make it run, or list it in ci-skips.toml with a reason and an expiry")
    report = exemptions.report("skip", rows) + ["## Skipped tests", "", f"{total} tests ran, {len(skipped)} skipped.", ""]
    if skipped:
        report += ["| Test | Skip message | Exemption |", "|---|---|---|"]
        for t, msg in sorted(skipped.items()):
            e = by_test.get(t)
            report.append(f"| `{t}` | {msg} | {'until ' + str(e.get('expires')) + ': ' + str(e.get('reason')) if e else '❌ none'} |")
    report += ["", "✅ no unexplained skips" if not problems else f"❌ {len(problems)} problem(s):",
               *[f"- {p}" for p in problems]]
    return problems, report


def main(argv: list[str]) -> int:
    if "--junit" not in argv:
        print("usage: check_skips.py --junit junit.xml [--root DIR] [--today YYYY-MM-DD]")
        return 2
    junit = argv[argv.index("--junit") + 1]
    root = pathlib.Path(argv[argv.index("--root") + 1]).resolve() if "--root" in argv else pathlib.Path.cwd()
    today = dt.date.fromisoformat(argv[argv.index("--today") + 1]) if "--today" in argv else dt.date.today()
    problems, report = check(root, junit, today, exemptions.tracker_from_env())
    print("\n".join(report))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
