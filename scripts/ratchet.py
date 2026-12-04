#!/usr/bin/env python3
"""ratchet: a pull request may not make a scored quality metric worse than main is today (Thor 2026-11-19).

Thor's split (2026-11-19, after Research Gates 192264 and 192295): objective defects hard-fail in their own gate
(site_gate, media_gate). Scores with no evidence-backed absolute threshold (Lighthouse categories, em dashes and
denylist hits, LLM-judge rubrics) are held to a no-regression ratchet instead: the pull request's value may not be
worse than the base commit's. The floor rises by itself, because the base is whatever main is now.

Both sides are measured in the same job by the same tool (the caller builds the base commit too), so there is no
stored baseline to go stale, and lab noise hits both sides alike. A metric may carry a tolerance (Lighthouse varies
run to run, so its callers pass a few points); deterministic counts use 0.

Every gate writes the same file shape:

    {"tool": "site-gate", "metrics": {"/about|lh_performance": {"value": 91, "better": "higher", "tolerance": 3}}}

    python scripts/ratchet.py BASE.json HEAD.json      # markdown table on stdout, exit 1 on any regression

A metric the base does not have (a new page, a new post) has no floor yet and passes; it becomes the floor once
merged. A metric the head no longer has (a page removed) is not compared.
"""
from __future__ import annotations

import json
import pathlib
import sys


def load(path: str | pathlib.Path) -> dict:
    data = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    return data.get("metrics", {})


def worse(base: float, head: float, better: str, tolerance: float) -> bool:
    """True when head is worse than base by more than the tolerance, in the metric's own direction."""
    if better == "higher":
        return head < base - tolerance
    if better == "lower":
        return head > base + tolerance
    raise ValueError(f"better must be 'higher' or 'lower', not {better!r}")


def compare(base: dict, head: dict) -> tuple[list[dict], list[dict]]:
    """Return (regressions, rows). Rows cover every head metric, for the report."""
    regressions, rows = [], []
    for key in sorted(head):
        h = head[key]
        better, tol = h.get("better", "higher"), float(h.get("tolerance", 0))
        if key not in base:
            rows.append({"key": key, "base": None, "head": h["value"], "status": "new: no floor yet"})
            continue
        b = base[key]["value"]
        row = {"key": key, "base": b, "head": h["value"], "status": "ok"}
        if worse(float(b), float(h["value"]), better, tol):
            row["status"] = f"WORSE than main ({better} is better, tolerance {tol:g})"
            regressions.append(row)
        elif (better == "higher" and h["value"] > b) or (better == "lower" and h["value"] < b):
            row["status"] = "better: raises the floor on merge"
        rows.append(row)
    return regressions, rows


def report(rows: list[dict], regressions: list[dict]) -> str:
    out = ["### Quality ratchet (no regression against main)", "",
           "| metric | main | this PR | result |", "|---|---|---|---|"]
    for r in rows:
        if r["status"] == "ok":
            continue  # unchanged rows add nothing to read
        out.append(f"| `{r['key']}` | {'' if r['base'] is None else r['base']} | {r['head']} | {r['status']} |")
    unchanged = sum(1 for r in rows if r["status"] == "ok")
    out += ["", f"{len(rows)} metrics compared, {unchanged} unchanged, {len(regressions)} worse than main."]
    return "\n".join(out)


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    if not pathlib.Path(argv[2]).is_file():
        print(f"ratchet: the pull request's measurements ({argv[2]}) were not written, so nothing can be compared")
        return 1
    if not pathlib.Path(argv[1]).is_file():
        print(f"ratchet: the base commit was not measured ({argv[1]} missing): every metric is new, with no floor yet")
        base = {}
    else:
        base = load(argv[1])
    regressions, rows = compare(base, load(argv[2]))
    print(report(rows, regressions))
    return 1 if regressions else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
