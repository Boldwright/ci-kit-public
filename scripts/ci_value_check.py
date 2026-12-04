#!/usr/bin/env python3
"""ci_value_check: the before-and-after numbers a CI change is judged by, measured from the GitHub API. Read-only.

    python scripts/ci_value_check.py --repo OWNER/REPO [--days 7] [--workflow merge-gate] [--gate merge-gate] \
        [--ready-label ready-to-merge] [--fix-label claude-fixing] [--json row.json] > value.md

Why (cross-org CI plan, project doc claude/cross-org-ci-attack-plan-2026-11-30.md, item T1-0): ci_waste_report says where
the minutes go. It does not say how long a PR waits, which job holds the gate up, or whether a check still catches
anything. Every speed change in that plan names one of these numbers, its baseline and its target, so each change is
checked against the same measurement in every repo instead of a figure worked out by hand in one session:

1. Gate wall: run created to the gate job's completion, for code runs (p50, p90), green runs alone too.
2. Runner wait: job created to job started, by runner label set (p50, p90, max).
3. Critical path: per job, minutes from trigger to its last shard finishing (p50), and which job finished last before
   the gate, in green code runs.
4. Queue: last ready label to merge (p50, p90), split by whether the queue updated the branch; drops (the fix label put
   on by a bot) per ready label; merge-to-merge gap while another PR held the ready label.
5. Failures by job and head type (author commit, queue update, merge of main), so a faster gate that catches less shows.
6. Push runs on main: count, runner-minutes, failures, and how many were carried (no job but the gate's reporting ran).

Every figure is measured from the API at run time; nothing is estimated. `--json` also writes one row of the headline
numbers, for a scheduled job to keep a daily series.
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import os
import pathlib
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from ci_waste_report import api, minutes, paged, run_kind, when  # noqa: E402

BOTS = ("[bot]",)
WORKERS = 8   # API reads at once; the order of results does not depend on it


def pct(xs: list[float], q: float) -> float | None:
    """Linear-interpolated percentile, None for no data. Pure."""
    s = sorted(xs)
    if not s:
        return None
    k = (len(s) - 1) * q
    lo = int(k)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def base(name: str) -> str:
    """A job's name without its matrix suffix: 'performance (2/6)' -> 'performance'. Pure."""
    return name.split(" (")[0]


def head_type(run: dict) -> str:
    """'queue' for a head commit a bot made (the queue's update-branch), 'main-merge' for a person's merge of main,
    else 'author'. Pure."""
    hc = run.get("head_commit") or {}
    author = ((hc.get("author") or {}).get("name") or "")
    msg = (hc.get("message") or "").split("\n")[0]
    if any(b in author for b in BOTS):
        return "queue"
    if msg.startswith("Merge") and ("main" in msg or "master" in msg):
        return "main-merge"
    return "author"


def gate_done(jobs: list[dict], gate: str) -> dt.datetime | None:
    """When the gate job finished, or None. Pure."""
    g = [j for j in jobs if j.get("name") == gate and j.get("completed_at")]
    return when(g[0]["completed_at"]) if g else None


def gate_wall(run: dict, jobs: list[dict], gate: str) -> float | None:
    """Minutes from the run's creation to the gate job's completion. Pure."""
    done = gate_done(jobs, gate)
    return (done - when(run["created_at"])).total_seconds() / 60 if done else None


def waits_by_label(jobs_by_run: dict) -> dict[str, list[float]]:
    """{label set: [seconds from job created to started]} for every job that ran. Pure."""
    out: dict[str, list[float]] = collections.defaultdict(list)
    for js in jobs_by_run.values():
        for j in js or []:
            if j.get("conclusion") == "skipped" or not j.get("started_at") or not j.get("created_at"):
                continue
            out[",".join(j.get("labels") or [])].append((when(j["started_at"]) - when(j["created_at"])).total_seconds())
    return dict(out)


def critical_path(runs: list[dict], jobs_by_run: dict, gate: str) -> tuple[dict[str, list[float]], collections.Counter]:
    """Per job, minutes from trigger to its last shard finishing; and which job finished last before the gate.
    Green runs only. Pure."""
    done_at: dict[str, list[float]] = collections.defaultdict(list)
    last: collections.Counter = collections.Counter()
    for r in runs:
        js = jobs_by_run.get(r["id"]) or []
        t0 = when(r["created_at"])
        per: dict[str, dt.datetime] = {}
        for j in js:
            if j.get("conclusion") in ("skipped", None) or not j.get("completed_at") or j.get("name") == gate:
                continue
            b, end = base(j["name"]), when(j["completed_at"])
            per[b] = max(per.get(b, end), end)
        for b, end in per.items():
            done_at[b].append((end - t0).total_seconds() / 60)
        reporting = {n for n in per if n == "failure-summary"}
        cands = {b: e for b, e in per.items() if b not in reporting}
        if cands:
            last[max(cands, key=cands.get)] += 1
    return dict(done_at), last


def label_intervals(events: list[dict], label: str, end: str | None, now: dt.datetime) -> list[tuple[dt.datetime, dt.datetime]]:
    """(on, off) for each time the label was on the PR; still on runs to the PR's end or now. Pure."""
    out, on = [], None
    for e in sorted(events, key=lambda e: e.get("created_at", "")):
        name = (e.get("label") or {}).get("name")
        if name != label:
            continue
        if e.get("event") == "labeled" and on is None:
            on = when(e["created_at"])
        elif e.get("event") == "unlabeled" and on is not None:
            out.append((on, when(e["created_at"])))
            on = None
    if on is not None:
        out.append((on, when(end) if end else now))
    return out


def queue_numbers(prs: list[dict], events: dict[int, list[dict]], updated: set[int], ready: str, fix: str,
                  start: dt.datetime, now: dt.datetime) -> dict:
    """Label-to-merge split by queue update, drops per ready label, and the merge gap while another PR waited. Pure.
    A drop is the fix label put on by a bot; a person putting it on is not the queue dropping the PR."""
    with_upd, without, gaps = [], [], []
    ready_events = drops = 0
    merges = []
    intervals = {}
    for p in prs:
        evs = events.get(p["number"], [])
        intervals[p["number"]] = label_intervals(evs, ready, p.get("merged_at") or p.get("closed_at"), now)
        for e in evs:
            name = (e.get("label") or {}).get("name")
            if e.get("event") != "labeled" or when(e["created_at"]) < start:
                continue
            if name == ready:
                ready_events += 1
            elif name == fix and any(b in ((e.get("actor") or {}).get("login") or "") for b in BOTS):
                drops += 1
        if p.get("merged_at") and when(p["merged_at"]) >= start:
            merges.append((when(p["merged_at"]), p["number"]))
            ons = [a for a, _ in intervals[p["number"]] if a <= when(p["merged_at"])]
            if ons:
                m = (when(p["merged_at"]) - ons[-1]).total_seconds() / 60
                (with_upd if p["number"] in updated else without).append(m)
    merges.sort()
    for (t1, n1), (t2, _) in zip(merges, merges[1:]):
        mid = t1 + (t2 - t1) / 2   # a PR other than the one just merged held the ready label: the queue was busy
        if any(a <= mid < b for n, iv in intervals.items() if n != n1 for a, b in iv):
            gaps.append((t2 - t1).total_seconds() / 60)
    return {"label_to_merge_with_update_min": with_upd, "label_to_merge_without_update_min": without,
            "ready_events": ready_events, "drops": drops, "busy_merge_gap_min": gaps, "merged": len(merges)}


def failures(runs: list[dict], jobs_by_run: dict, gate: str) -> collections.Counter:
    """{(job, head type): failed runs} over code runs; the gate and failure-summary only report others. Pure."""
    out: collections.Counter = collections.Counter()
    for r in runs:
        failed = {base(j["name"]) for j in jobs_by_run.get(r["id"]) or [] if j.get("conclusion") == "failure"}
        for b in failed - {gate, "failure-summary"}:
            out[(b, head_type(r))] += 1
    return out


def carried(jobs: list[dict], gate: str) -> bool:
    """A push run that ran no job but the gate and its reporting jobs was carried, not re-tested. Pure."""
    ran = {base(j["name"]) for j in jobs if j.get("conclusion") not in ("skipped", None)}
    return bool(ran) and ran <= {gate, "failure-summary", "pr-summary", "tree-carry"}


def summarize(runs: list[dict], jobs_by_run: dict, workflow: str, gate: str, queue: dict) -> dict:
    """The headline numbers, one JSON-safe dict. Pure."""
    mine = [r for r in runs if r.get("name") == workflow]
    code = [r for r in mine if r.get("event") == "pull_request" and r["id"] in jobs_by_run
            and run_kind({**r, "name": gate}, jobs_by_run[r["id"]], gate).endswith(":code")
            and r.get("conclusion") in ("success", "failure")]
    walls = [w for r in code if (w := gate_wall(r, jobs_by_run[r["id"]], gate)) is not None]
    green = [w for r in code if r["conclusion"] == "success" and (w := gate_wall(r, jobs_by_run[r["id"]], gate)) is not None]
    push = [r for r in mine if r.get("event") == "push" and r.get("head_branch") in ("main", "master") and r["id"] in jobs_by_run]
    waits = waits_by_label({r["id"]: jobs_by_run.get(r["id"]) for r in mine})
    r2 = lambda x: None if x is None else round(x, 2)  # noqa: E731
    q = queue
    return {
        "code_runs": len(code), "code_failed": sum(r["conclusion"] == "failure" for r in code),
        "gate_wall_p50_min": r2(pct(walls, .5)), "gate_wall_p90_min": r2(pct(walls, .9)),
        "gate_wall_green_p50_min": r2(pct(green, .5)), "gate_wall_green_p90_min": r2(pct(green, .9)),
        "runner_wait_s": {k: {"n": len(v), "p50": r2(pct(v, .5)), "p90": r2(pct(v, .9)), "max": r2(max(v))} for k, v in waits.items()},
        "runner_min_all": r2(sum(minutes(j) for r in mine for j in jobs_by_run.get(r["id"]) or [])),
        "push_runs": len(push), "push_failed": sum(r.get("conclusion") == "failure" for r in push),
        "push_carried": sum(carried(jobs_by_run[r["id"]], gate) for r in push),
        "push_runner_min": r2(sum(minutes(j) for r in push for j in jobs_by_run[r["id"]])),
        "merged": q.get("merged", 0), "ready_events": q.get("ready_events", 0), "drops": q.get("drops", 0),
        "label_to_merge_update_p50_min": r2(pct(q.get("label_to_merge_with_update_min", []), .5)),
        "label_to_merge_update_p90_min": r2(pct(q.get("label_to_merge_with_update_min", []), .9)),
        "label_to_merge_no_update_p50_min": r2(pct(q.get("label_to_merge_without_update_min", []), .5)),
        "busy_merge_gap_p50_min": r2(pct(q.get("busy_merge_gap_min", []), .5)),
        "busy_merge_gap_p90_min": r2(pct(q.get("busy_merge_gap_min", []), .9)),
    }


def report(repo: str, days: int, head: dict, done_at: dict, last: collections.Counter, fails: collections.Counter) -> str:
    """The markdown report. Pure."""
    f = lambda x: "n/a" if x is None else f"{x:.1f}"  # noqa: E731
    L = [f"# CI value check: {repo}, last {days} days", "",
         "| Measure | Value |", "|---|---|",
         f"| Code runs (failed) | {head['code_runs']} ({head['code_failed']}) |",
         f"| Gate wall p50 / p90, code runs | {f(head['gate_wall_p50_min'])} / {f(head['gate_wall_p90_min'])} min |",
         f"| Gate wall p50 / p90, green code runs | {f(head['gate_wall_green_p50_min'])} / {f(head['gate_wall_green_p90_min'])} min |",
         f"| Merged / ready labels / drops | {head['merged']} / {head['ready_events']} / {head['drops']} |",
         f"| Label to merge with a queue update, p50 / p90 | {f(head['label_to_merge_update_p50_min'])} / {f(head['label_to_merge_update_p90_min'])} min |",
         f"| Label to merge with no update, p50 | {f(head['label_to_merge_no_update_p50_min'])} min |",
         f"| Merge gap while a PR waited, p50 / p90 | {f(head['busy_merge_gap_p50_min'])} / {f(head['busy_merge_gap_p90_min'])} min |",
         f"| Push runs on main (failed, carried) | {head['push_runs']} ({head['push_failed']}, {head['push_carried']}) |",
         f"| Push runner-minutes | {f(head['push_runner_min'])} |", "",
         "## Runner wait (job created to started)", "", "| Labels | Jobs | p50 s | p90 s | max s |", "|---|---|---|---|---|"]
    L += [f"| {k or '(none)'} | {v['n']} | {f(v['p50'])} | {f(v['p90'])} | {f(v['max'])} |"
          for k, v in sorted(head["runner_wait_s"].items(), key=lambda kv: -kv[1]["n"])]
    L += ["", "## Critical path (green code runs)", "", "| Job | Done at p50 min | Last before the gate |", "|---|---|---|"]
    L += [f"| {b} | {f(pct(v, .5))} | {last.get(b, 0)} |" for b, v in sorted(done_at.items(), key=lambda kv: -(pct(kv[1], .5) or 0))]
    L += ["", "## Failures by job and head type (code runs)", "", "| Job | Head | Runs |", "|---|---|---|"]
    L += [f"| {b} | {h} | {n} |" for (b, h), n in fails.most_common()] or ["| none | | |"]
    return "\n".join(L) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", ""), required=not os.environ.get("GITHUB_REPOSITORY"))
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--workflow", default="merge-gate", help="the workflow that holds the gate job")
    ap.add_argument("--gate", default="merge-gate", help="the required gate job's name")
    ap.add_argument("--ready-label", default="ready-to-merge")
    ap.add_argument("--fix-label", default="claude-fixing")
    ap.add_argument("--jobs", type=int, default=600, help="read job timings for at most this many runs, newest first")
    ap.add_argument("--json", help="also write the headline numbers as one JSON row here")
    a = ap.parse_args(argv)
    now = dt.datetime.now(dt.timezone.utc)
    start = now - dt.timedelta(days=a.days)
    runs = []
    for d in range(a.days + 1):   # by day: the runs search caps one query at 1,000 results
        day = (start + dt.timedelta(days=d)).date().isoformat()
        runs += paged(f"repos/{a.repo}/actions/runs?created={day}", "workflow_runs")
    runs = [r for r in runs if when(r["created_at"]) >= start and r.get("name") == a.workflow and r.get("conclusion") != "skipped"]
    runs.sort(key=lambda r: r.get("created_at", ""), reverse=True)
    def read_jobs(r):
        try:
            return r["id"], api(f"repos/{a.repo}/actions/runs/{r['id']}/attempts/{r.get('run_attempt', 1)}/jobs?per_page=100").get("jobs", [])
        except Exception:  # noqa: BLE001 -- a run whose jobs cannot be read is left out, never guessed
            return r["id"], None

    with ThreadPoolExecutor(WORKERS) as pool:
        jobs = {i: js for i, js in pool.map(read_jobs, runs[:a.jobs]) if js is not None}
    updated = set()
    for r in runs:
        if head_type(r) == "queue":
            updated |= {p["number"] for p in r.get("pull_requests") or []}
    prs = []
    for p in paged(f"repos/{a.repo}/pulls?state=all&sort=updated&direction=desc", cap=5):
        if p.get("updated_at", "") < start.isoformat():
            break
        prs.append(p)
    with ThreadPoolExecutor(WORKERS) as pool:
        events = dict(pool.map(lambda p: (p["number"], paged(f"repos/{a.repo}/issues/{p['number']}/events")), prs))
    by_branch = {p["head"]["ref"]: p["number"] for p in prs}
    for r in runs:   # a bot's update-branch run often carries no pull_requests entry: map it by branch
        if head_type(r) == "queue" and r.get("head_branch") in by_branch:
            updated.add(by_branch[r["head_branch"]])
    queue = queue_numbers(prs, events, updated, a.ready_label, a.fix_label, start, now)
    head = summarize(runs, jobs, a.workflow, a.gate, queue)
    green = [r for r in runs if r["id"] in jobs and r.get("event") == "pull_request" and r.get("conclusion") == "success"
             and run_kind({**r, "name": a.gate}, jobs[r["id"]], a.gate).endswith(":code")]
    done_at, last = critical_path(green, jobs, a.gate)
    code = [r for r in runs if r["id"] in jobs and r.get("event") == "pull_request"
            and run_kind({**r, "name": a.gate}, jobs[r["id"]], a.gate).endswith(":code")]
    sys.stdout.write(report(a.repo, a.days, head, done_at, last, failures(code, jobs, a.gate)))
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps({"repo": a.repo, "at": now.isoformat(), "days": a.days, **head}, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
