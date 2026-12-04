#!/usr/bin/env python3
"""ci_waste_report: where a repo's CI time goes, and how long PRs wait on a fixer. Read-only.

    python scripts/ci_waste_report.py --repo OWNER/REPO [--days 14] [--gate merge-gate] [--label claude-fixing] \
        [--jobs 400] [--trees 15] > report.md

Why (client-a/platform audit, project doc claude/client-a-ci-runaway-claude-fixing-audit-2026-11-30.md): the
waste was not where it was assumed. Description edits and labels cost 0.6%; main's push run re-testing a tree the PR had
just passed cost 19%, queue updates re-running the whole gate 29%, and a bot's fix label had no worker behind it. This
prints the same four measurements for any repo, so each adoption PR starts from its own numbers, not client-a-platform's:

1. Runs in the window by workflow, event and conclusion (Actions runs API, paged by day).
2. Runner-minutes by workflow and event, from job start and end times, for up to --jobs runs (newest first). The
   gate's pull_request runs are split into code runs and description-edit runs (an edit run skips its `scope` job, or
   has no job that ran besides the gate's own reporting jobs).
3. Identical-tree re-runs on main: for up to --trees of the gate's push runs, whether the merge commit's tree equals
   its second parent's tree (the tested PR head). Every identical one is a run a tree carry would skip.
4. Fix-label episodes: how often --label went on, how long it stayed (median, p90, max) and who took it off.

Every figure is measured from the API at run time; nothing is estimated. GH_TOKEN (or a signed-in gh CLI) reads it.
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import os
import statistics
import subprocess
import sys
import urllib.request

REPORTING = ("merge-gate", "failure-summary", "pr-summary")   # jobs an edit run still runs


def when(s: str) -> dt.datetime:
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def minutes(job: dict) -> float:
    """A job's runner-minutes from start to end; 0 for a skipped or unfinished job. Pure."""
    if job.get("conclusion") == "skipped" or not job.get("started_at") or not job.get("completed_at"):
        return 0.0
    return max(0.0, (when(job["completed_at"]) - when(job["started_at"])).total_seconds() / 60)


def run_kind(run: dict, jobs: list[dict] | None, gate: str) -> str:
    """'<workflow> <event>', with the gate's pull_request runs split into ':code' and ':edit'. Pure."""
    kind = f"{run.get('name')} {run.get('event')}"
    if run.get("name") != gate or run.get("event") != "pull_request" or jobs is None:
        return kind
    ran = {j["name"].split(" (")[0] for j in jobs if j.get("conclusion") not in ("skipped", None)}
    scope = [j for j in jobs if j.get("name") == "scope"]
    edit = (scope and all(j.get("conclusion") == "skipped" for j in scope)) or (not scope and ran <= set(REPORTING))
    return kind + (":edit" if edit else ":code")


def minutes_by_kind(runs: list[dict], jobs: dict, gate: str) -> dict[str, tuple[int, float]]:
    """{kind: (runs with jobs read, runner-minutes)}. Pure."""
    out: dict[str, list] = collections.defaultdict(lambda: [0, 0.0])
    for r in runs:
        js = jobs.get(r["id"])
        if js is None:
            continue
        k = run_kind(r, js, gate)
        out[k][0] += 1
        out[k][1] += sum(minutes(j) for j in js)
    return {k: (v[0], v[1]) for k, v in out.items()}


def episodes(events: list[dict], label: str, closed_at: str | None, now: dt.datetime) -> list[tuple[float, str]]:
    """(hours on, how it ended) for each time the label went on: 'removed by <login>', 'closed with it on' or 'still on'.
    Pure."""
    out, on = [], None
    for e in sorted(events, key=lambda e: e.get("created_at", "")):
        name = (e.get("label") or {}).get("name")
        if e.get("event") == "labeled" and name == label:
            on = when(e["created_at"])
        elif e.get("event") == "unlabeled" and name == label and on:
            out.append(((when(e["created_at"]) - on).total_seconds() / 3600, f"removed by {(e.get('actor') or {}).get('login')}"))
            on = None
    if on:
        end = when(closed_at) if closed_at else now
        out.append(((end - on).total_seconds() / 3600, "closed with it on" if closed_at else "still on"))
    return out


def pct(xs: list[float], q: float) -> float:
    s = sorted(xs)
    return s[min(len(s) - 1, int(q * len(s)))] if s else 0.0


def report(repo: str, days: int, runs: list[dict], jobs: dict, gate: str, trees: list[tuple[str, bool]],
           eps: list[tuple[int, float, str]], label: str) -> str:
    """The markdown report. Pure."""
    lines = [f"# CI waste report: {repo}, last {days} days", ""]
    by = collections.Counter((r.get("name"), r.get("event"), r.get("conclusion")) for r in runs)
    lines += ["## Runs by workflow, event and conclusion", "", "| Runs | Workflow | Event | Conclusion |", "|---|---|---|---|"]
    lines += [f"| {n} | {w} | {e} | {c} |" for (w, e, c), n in by.most_common()]
    mk = minutes_by_kind(runs, jobs, gate)
    total = sum(m for _, m in mk.values()) or 1.0
    lines += ["", f"## Runner-minutes ({sum(n for n, _ in mk.values())} runs with jobs read)", "",
              "| Kind | Runs | Runner-minutes | Share |", "|---|---|---|---|"]
    lines += [f"| {k} | {n} | {m:.0f} | {100 * m / total:.1f}% |" for k, (n, m) in sorted(mk.items(), key=lambda x: -x[1][1])]
    same = sum(1 for _, s in trees if s)
    lines += ["", "## Identical-tree re-runs on main", "",
              f"{same} of {len(trees)} sampled {gate} push runs re-tested a tree identical to the PR head it merged"
              " (a tree carry would skip them)." if trees else f"No {gate} push run on main in the window."]
    hours = [h for _, h, _ in eps]
    ended = collections.Counter(how for _, _, how in eps)
    lines += ["", f"## `{label}` episodes", ""]
    if eps:
        lines += [f"{len(eps)} times on {len({n for n, _, _ in eps})} PRs. Hours on: median {statistics.median(hours):.1f}, "
                  f"p90 {pct(hours, 0.9):.1f}, max {max(hours):.1f}.", "",
                  "| How it ended | Count |", "|---|---|"] + [f"| {how} | {n} |" for how, n in ended.most_common()]
    else:
        lines.append(f"`{label}` was not put on any PR in the window.")
    return "\n".join(lines) + "\n"


def api(path: str):
    """GitHub REST: GH_TOKEN over HTTPS when set, else the gh CLI."""
    if os.environ.get("GH_TOKEN"):
        req = urllib.request.Request(f"{os.environ.get('GITHUB_API_URL', 'https://api.github.com')}/{path}",  # nosemgrep: dynamic-urllib-use-detected -- fixed GitHub API host
                                     headers={"Authorization": f"Bearer {os.environ['GH_TOKEN']}",
                                              "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(req, timeout=30) as r:  # nosec B310 -- the GitHub API host only  # nosemgrep: dynamic-urllib-use-detected -- fixed GitHub API host
            return json.load(r)
    out = subprocess.run(["gh", "api", path], capture_output=True, text=True, timeout=120)
    if out.returncode:
        raise RuntimeError(f"gh api {path}: {out.stderr.strip()[-200:]}")
    return json.loads(out.stdout or "{}")


def paged(path: str, key: str | None = None, cap: int = 10) -> list:
    """Every item of a list endpoint, paged by hand until a short page (next-page links can be refused by a proxy)."""
    out = []
    for page in range(1, cap + 1):
        got = api(f"{path}{'&' if '?' in path else '?'}per_page=100&page={page}")
        got = got.get(key, []) if key else got
        out += got
        if len(got) < 100:
            break
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", ""), required=not os.environ.get("GITHUB_REPOSITORY"))
    ap.add_argument("--days", type=int, default=14)
    ap.add_argument("--gate", default="merge-gate")
    ap.add_argument("--label", default="claude-fixing")
    ap.add_argument("--jobs", type=int, default=400, help="read job timings for at most this many runs, newest first")
    ap.add_argument("--trees", type=int, default=15, help="check at most this many of the gate's push runs on main")
    a = ap.parse_args(argv)
    now = dt.datetime.now(dt.timezone.utc)
    start = now - dt.timedelta(days=a.days)
    runs = []
    for d in range(a.days + 1):   # by day: the runs search caps one query at 1,000 results
        day = (start + dt.timedelta(days=d)).date().isoformat()
        runs += paged(f"repos/{a.repo}/actions/runs?created={day}", "workflow_runs")
    runs = [r for r in runs if r.get("conclusion") != "skipped"]
    runs.sort(key=lambda r: r.get("created_at", ""), reverse=True)
    jobs = {}
    for r in runs[:a.jobs]:
        try:
            jobs[r["id"]] = api(f"repos/{a.repo}/actions/runs/{r['id']}/attempts/{r.get('run_attempt', 1)}/jobs?per_page=100").get("jobs", [])
        except Exception:  # noqa: BLE001 -- a run whose jobs cannot be read is left out of the minutes, never guessed
            jobs[r["id"]] = None
    trees = []
    for r in [r for r in runs if r.get("name") == a.gate and r.get("event") == "push" and r.get("head_branch") in ("main", "master")][:a.trees]:
        c = api(f"repos/{a.repo}/commits/{r['head_sha']}")
        ps = [p["sha"] for p in c.get("parents", [])]
        if len(ps) == 2:
            trees.append((r["head_sha"], c["commit"]["tree"]["sha"] == api(f"repos/{a.repo}/commits/{ps[1]}")["commit"]["tree"]["sha"]))
    eps = []
    for p in paged(f"repos/{a.repo}/pulls?state=all&sort=updated&direction=desc", cap=5):
        if p.get("updated_at", "") < start.isoformat():
            break
        evs = paged(f"repos/{a.repo}/issues/{p['number']}/events")
        eps += [(p["number"], h, how) for h, how in episodes(evs, a.label, p.get("closed_at"), now)]
    sys.stdout.write(report(a.repo, a.days, runs, jobs, a.gate, trees, eps, a.label))
    return 0


if __name__ == "__main__":
    sys.exit(main())
