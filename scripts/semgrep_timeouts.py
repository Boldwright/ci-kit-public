"""semgrep_timeouts: name every file Semgrep stopped scanning after rule timeouts. (Boldwright/ci-kit #74)

Semgrep gives each rule `--timeout` seconds on each file (default 5). After `--timeout-threshold` rules time out on
one file (default 3) it skips the rest of that file: "Maximum number of rules that can time out on a file before the
file is skipped" (semgrep 1.182.1 `semgrep scan --help`). A skipped file is a warning, not an error: the scan still
passes with `--error` and `--no-suppress-errors`. On Boldwright/obi-trading every security run logged
"Semgrep stopped running rules on live_trader.py after 3 timeout error(s)", so the money code was only partly scanned
and nothing on the run page said so.

This reads the scan's `--json-output` file and puts each such file on the run page, with an annotation on the file:

    report   a warning per file, and the step passes (the default: a scan that partly ran is still news, not a block)
    fail     an error per file, and the step fails, so a repo can require that every file is scanned in full

    python semgrep_timeouts.py RESULTS.json --threshold 3 --mode report --label "platform scan" [--summary FILE]

A missing or unreadable results file is reported too: under `fail` it fails, so a broken scan cannot pass as a clean one.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

MODES = ("report", "fail")


def timeouts(results: dict) -> dict[str, list[str]]:
    """{path: sorted rule ids that timed out on it}, from the `errors` of Semgrep's JSON output."""
    out: dict[str, set[str]] = {}
    for e in results.get("errors") or []:
        kind = e.get("type")
        kind = " ".join(map(str, kind)) if isinstance(kind, list) else str(kind or "")
        if "Timeout" not in kind or not e.get("path"):
            continue
        out.setdefault(e["path"], set()).add(str(e.get("rule_id") or "?"))
    return {p: sorted(r) for p, r in sorted(out.items())}


def skipped(by_path: dict[str, list[str]], threshold: int) -> list[str]:
    """Files where `threshold` rules timed out, which Semgrep then stopped scanning. 0 means Semgrep never skips."""
    return [p for p, rules in by_path.items() if threshold > 0 and len(rules) >= threshold]


def report(by_path: dict[str, list[str]], threshold: int, mode: str, label: str) -> tuple[list[str], list[str], int]:
    """(run-page markdown lines, workflow annotation lines, exit code)."""
    skip = skipped(by_path, threshold)
    level = "error" if mode == "fail" else "warning"
    notes = [f"::{level} file={p}::Semgrep {label}: stopped scanning {p} after {len(by_path[p])} rule timeouts "
             f"({', '.join(by_path[p])}); the rest of its rules never ran. Raise semgrep-timeout or "
             f"semgrep-timeout-threshold (0 never skips), or fix the slow rules." for p in skip]
    if not by_path:
        return [f"Semgrep {label}: no rule timed out, every file was scanned in full"], [], 0
    md = [f"### Semgrep {label}: rule timeouts (threshold {threshold})", "",
          "| File | Rules that timed out | Rest of the file |", "|---|---|---|"]
    md += [f"| `{p}` | {len(r)}: {', '.join(r)} | {'**skipped**' if p in skip else 'scanned'} |" for p, r in by_path.items()]
    if skip:
        md += ["", f"{len(skip)} file(s) only partly scanned. With `semgrep-timeout-skips: fail` this step fails."
               if mode == "report" else f"❌ {len(skip)} file(s) only partly scanned (`semgrep-timeout-skips: fail`)."]
    return md, notes, 1 if skip and mode == "fail" else 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("results")
    ap.add_argument("--threshold", type=int, default=3)
    ap.add_argument("--mode", default="report")
    ap.add_argument("--label", default="scan")
    ap.add_argument("--summary", default=os.environ.get("GITHUB_STEP_SUMMARY", ""))
    a = ap.parse_args(argv)
    if a.mode not in MODES:
        print(f"semgrep-timeout-skips must be one of {', '.join(MODES)}, not {a.mode!r}")
        return 1
    try:
        with open(a.results, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as exc:
        md, notes, code = ([f"Semgrep {a.label}: no readable results file ({type(exc).__name__}), timeouts not checked"],
                           [f"::{'error' if a.mode == 'fail' else 'warning'}::Semgrep {a.label} wrote no readable "
                            f"results, so files it stopped scanning cannot be named"], 1 if a.mode == "fail" else 0)
    else:
        md, notes, code = report(timeouts(data), a.threshold, a.mode, a.label)
    print("\n".join(notes + md))
    if a.summary:
        with open(a.summary, "a", encoding="utf-8") as f:
            f.write("\n".join(md) + "\n")
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
