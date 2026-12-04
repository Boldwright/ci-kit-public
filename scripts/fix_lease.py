#!/usr/bin/env python3
"""Fix leases: `claude-fixing` gets an owner, a deadline and a cap, so no pull request waits on a fixer nobody runs.

    python scripts/fix_lease.py claim N --owner "<session link>"   # a session takes a dropped PR (45 minutes)
    python scripts/fix_lease.py heartbeat N                         # still on it: another 45 minutes
    python scripts/fix_lease.py release N                           # done or giving up: the lease ends
    python scripts/fix_lease.py sweep [--enforce] [--dry-run]       # a scheduled workflow, every 30 minutes

Ported from client-a/platform tools/fix_lease.py (2026-11-30). Kit changes: the gate run lookup is inline,
OpenTelemetry is used when installed and skipped when not, and the repo comes from --repo or GITHUB_REPOSITORY. A
repo whose bot never applies claude-fixing still gets the orphan and stranded-base lists.

Why (audit claude/client-a-ci-runaway-claude-fixing-audit-2026-11-30.md): the merge queue drops a failing PR to
`claude-fixing` and says an agent session fixes it, but nothing starts, tracks or times out that session. In 14 days
the label came off 69 times, every time by hand when a session happened to look (p90 5.1 hours, max 42.9).

The state lives on the pull request, nothing new to run:
- **Attempts** are GitHub's own history: each time `claude-fixing` was put on is one bounce (issue events).
- **A lease** is one comment carrying `<!-- bw-fix-lease v1 {...} -->` (owner, leased_until), written by `claim`
  and `heartbeat`, edited in place, never one comment per heartbeat.

The sweep sorts each open PR into one state and writes one "Fix line" issue, edited in place:
- leased: a session holds it and its lease has not run out.
- waiting: dropped less than 2 hours ago, nobody has claimed it yet.
- expired: a session claimed it and its lease ran out with no heartbeat.
- escalate: dropped more than 3 times, unclaimed for more than 2 hours, or the queue's App cannot update the branch
  (a workflow file). With --enforce: `claude-fixing` comes off, `needs:thor` goes on (the name Boldwright/ci-kit's
  pre_review_audit.py already uses for its 3-bounce cap) and one comment says why.
- orphan: queued before, merge-gate failed on its current head, and it carries neither label: out of the line, unseen.
- stranded-base: its base branch is already merged into main, so merging it lands nowhere (#1795, 2026-11-30).

Report-only until Thor turns on --enforce in fix-lease-sweep.yml, after a week of Fix line reports. The 45-minute
lease, the cap of 3 and the 2-hour claim window are starting values, not evidence: Research Gate 274177 found no study
of leases, caps or dead-letter queues for program-repair agents, and that retries past the first buy little
(49.00% resolved at one retry, 51.67% at five).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import os
import re
import subprocess
import sys
import time
import urllib.request

try:   # telemetry when the consumer installed it; the sweep never needs it to run
    from opentelemetry import metrics, trace
    from opentelemetry.trace import Status, StatusCode
except ImportError:  # pragma: no cover -- a consumer without OpenTelemetry
    metrics = trace = Status = StatusCode = None

GATE = "merge-gate"


def gate_run(runs: dict, head: str) -> dict | None:
    """The newest run of the gate whose head_sha is the PR's current head, or None. Pure."""
    mine = [r for r in runs.get("workflow_runs", []) if r.get("name") == GATE and r.get("head_sha") == head]
    return max(mine, key=lambda r: r.get("created_at", ""), default=None)

LABEL, FIXING, ESCALATE = "ready-to-merge", "claude-fixing", "needs:thor"
BASE = "main"
LEASE_MINUTES = 45
MAX_ATTEMPTS = 3
UNCLAIMED_HOURS = 2
MARK = re.compile(r"<!-- bw-fix-lease v1 (\{.*?\}) -->")
TITLE = "Fix line: pull requests waiting on a fix"
REFUSED = "could not be brought up to date"   # the merge queue's drop comment words for a refused branch update

logger = logging.getLogger(__name__)


class _Noop:
    """Stands in for a tracer, meter, span or counter when OpenTelemetry is not installed."""
    def __getattr__(self, name):
        return lambda *a, **k: self

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


tracer = trace.get_tracer(__name__) if trace else _Noop()
_meter = metrics.get_meter(__name__) if metrics else _Noop()
RUNS = _meter.create_counter("fix_lease.runs", description="Sweeps, by outcome (pass, error)")
STATES = _meter.create_counter("fix_lease.prs", description="Pull requests a sweep sorted, by state")


def when(s: str) -> dt.datetime:
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def iso(t: dt.datetime) -> str:
    return t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def lease_of(comments: list[dict]) -> tuple[dict | None, int | None]:
    """The newest lease marker on the PR and its comment id, or (None, None). Pure."""
    for c in sorted(comments, key=lambda c: c.get("updated_at") or c.get("created_at") or "", reverse=True):
        m = MARK.search(c.get("body") or "")
        if m:
            try:
                return json.loads(m.group(1)), c.get("id")
            except ValueError:
                continue
    return None, None


def attempts(events: list[dict]) -> int:
    """How many times `claude-fixing` was put on: one bounce each. Pure."""
    return sum(1 for e in events if e.get("event") == "labeled" and (e.get("label") or {}).get("name") == FIXING)


def fixing_since(events: list[dict]) -> str | None:
    """When `claude-fixing` was last put on. Pure."""
    times = [e["created_at"] for e in events
             if e.get("event") == "labeled" and (e.get("label") or {}).get("name") == FIXING and e.get("created_at")]
    return max(times) if times else None


def was_queued(events: list[dict]) -> bool:
    """Whether the PR ever carried the queue's label or claude-fixing. Pure."""
    return any(e.get("event") == "labeled" and (e.get("label") or {}).get("name") in (LABEL, FIXING) for e in events)


def update_refused(comments: list[dict]) -> bool:
    """Whether the queue's newest drop comment says it could not update the branch. Pure."""
    drops = [c for c in comments if (c.get("body") or "").startswith("**Not merged yet")]
    newest = max(drops, key=lambda c: c.get("created_at") or "", default=None)
    return bool(newest and REFUSED in (newest.get("body") or ""))


def classify(pr: dict, events: list[dict], comments: list[dict], gate: str | None, base_merged: bool,
             now: dt.datetime) -> tuple[str, str]:
    """One PR's state and why, in plain words. Pure. gate is the conclusion of merge-gate on the current head."""
    labels = {lab.get("name") for lab in pr.get("labels", [])}
    if ESCALATE in labels:
        return "with-thor", f"`{ESCALATE}` is on"
    if pr.get("base", {}).get("ref") != BASE and base_merged:
        return "stranded-base", f"base `{pr['base']['ref']}` is already merged into {BASE}: retarget this PR to {BASE}"
    if FIXING in labels:
        n = attempts(events)
        if n > MAX_ATTEMPTS:
            return "escalate", f"dropped {n} times, over the cap of {MAX_ATTEMPTS}"
        if update_refused(comments):
            return "escalate", "the queue's App cannot update this branch (a workflow file): a person merges main in"
        lease, _ = lease_of(comments)
        if lease and lease.get("leased_until"):
            if when(lease["leased_until"]) > now:
                return "leased", f"{lease.get('owner') or 'a session'} until {lease['leased_until']} (attempt {n})"
            return "expired", f"{lease.get('owner') or 'a session'}'s lease ran out at {lease['leased_until']} (attempt {n})"
        since = fixing_since(events)
        if since and now - when(since) > dt.timedelta(hours=UNCLAIMED_HOURS):
            hours = (now - when(since)).total_seconds() / 3600
            return "escalate", f"nobody claimed it in {hours:.1f} hours (window {UNCLAIMED_HOURS})"
        return "waiting", f"dropped at {since}, not claimed yet (attempt {n})"
    if LABEL not in labels and was_queued(events) and gate == "failure":
        return "orphan", "it was queued, merge-gate failed on its current head, and it carries neither label"
    return "ok", ""


def report(rows: list[tuple[int, str, str, str]], now: dt.datetime, enforce: bool) -> str:
    """The Fix line issue body: every PR that needs someone, worst first. Pure."""
    order = ["escalate", "orphan", "stranded-base", "expired", "waiting", "leased", "with-thor"]
    shown = sorted((r for r in rows if r[1] in order), key=lambda r: (order.index(r[1]), r[0]))
    mode = "enforcing" if enforce else "report-only: nothing is relabelled"
    head = (f"Updated {iso(now)} by `tools/fix_lease.py sweep` ({mode}). Lease {LEASE_MINUTES} minutes, cap "
            f"{MAX_ATTEMPTS} drops, claim window {UNCLAIMED_HOURS} hours. Take one with "
            f"`python3 tools/fix_lease.py claim N --owner \"<session link>\"`.\n\n")
    if not shown:
        return head + "Nothing is waiting on a fix."
    lines = ["| PR | State | Why | Title |", "|---|---|---|---|"]
    lines += [f"| #{n} | {state} | {why} | {title[:70]} |" for n, state, why, title in shown]
    return head + "\n".join(lines)


def paged(api, path: str) -> list:
    """Every item of a list endpoint, paged by hand until a short page (#567)."""
    out, page = [], 1
    while True:
        got = api(f"{path}{'&' if '?' in path else '?'}per_page=100&page={page}")
        got = got if isinstance(got, list) else []
        out += got
        if len(got) < 100:
            return out
        page += 1


def base_is_merged(repo: str, base: str, api) -> bool:
    """A base branch other than main whose every commit is already on main. False when it cannot be read."""
    if base == BASE:
        return False
    try:
        return (api(f"repos/{repo}/compare/{BASE}...{base}") or {}).get("ahead_by", 1) == 0
    except Exception:  # noqa: BLE001
        return False


def gate_conclusion(repo: str, head: str, api) -> str | None:
    try:
        run = gate_run(api(f"repos/{repo}/actions/runs?head_sha={head}&per_page=50") or {}, head)
    except Exception:  # noqa: BLE001
        return None
    return (run or {}).get("conclusion")


def escalate(repo: str, number: int, why: str, api) -> None:
    """needs:thor on first, then claude-fixing off (never neither), then one comment."""
    api(f"repos/{repo}/issues/{number}/labels", "POST", {"labels": [ESCALATE]})
    api(f"repos/{repo}/issues/{number}/labels/{FIXING}", "DELETE")
    api(f"repos/{repo}/issues/{number}/comments", "POST", {"body": (
        f"**Needs Thor: {why}.**\n\nThe fix line stops retrying this one. `{ESCALATE}` replaces `{FIXING}`. "
        f"Fix it by hand or close it, then put `{LABEL}` back.")})


def sweep(repo: str, api, now: dt.datetime | None = None, enforce: bool = False, dry_run: bool = False,
          log=print) -> list[tuple[int, str, str, str]]:
    """Sort every open, non-draft PR, act on escalations when enforcing, and write the Fix line issue. One
    fix_lease.sweep span, counted in fix_lease.runs, each PR counted in fix_lease.prs by state."""
    now = now or dt.datetime.now(dt.timezone.utc)
    with tracer.start_as_current_span("fix_lease.sweep") as span:
        span.set_attribute("fix_lease.enforce", enforce)
        span.set_attribute("fix_lease.dry_run", dry_run)
        try:
            rows = []
            for pr in paged(api, f"repos/{repo}/pulls?state=open"):
                if pr.get("draft"):
                    continue
                n = pr["number"]
                labels = {lab.get("name") for lab in pr.get("labels", [])}
                base = pr.get("base", {}).get("ref", BASE)
                interesting = labels & {FIXING, ESCALATE} or base != BASE or LABEL not in labels
                if not interesting:
                    continue
                events = paged(api, f"repos/{repo}/issues/{n}/events")
                comments = paged(api, f"repos/{repo}/issues/{n}/comments") if labels & {FIXING} else []
                gate = gate_conclusion(repo, pr["head"]["sha"], api) if not labels & {FIXING, ESCALATE, LABEL} else None
                state, why = classify(pr, events, comments, gate, base_is_merged(repo, base, api), now)
                STATES.add(1, {"state": state})
                if state == "ok":
                    continue
                rows.append((n, state, why, pr.get("title") or ""))
                log(f"#{n} {state}: {why}")
                if enforce and not dry_run and state == "escalate":
                    escalate(repo, n, why, api)
            body = report(rows, now, enforce)
            if not dry_run:
                write_report(repo, body, api)
        except Exception as exc:
            span.record_exception(exc)
            if Status:
                span.set_status(Status(StatusCode.ERROR, type(exc).__name__))
            logger.exception("fix lease sweep failed: %s", type(exc).__name__)
            RUNS.add(1, {"outcome": "error"})
            raise
        span.set_attribute("fix_lease.waiting", len(rows))
        RUNS.add(1, {"outcome": "pass"})
    return rows


def write_report(repo: str, body: str, api) -> None:
    """Edit the one open Fix line issue in place, or open it the first time."""
    found = api(f"search/issues?q={urllib.request.quote(f'repo:{repo} is:issue is:open in:title \"{TITLE}\"')}") or {}
    mine = [i for i in found.get("items", []) if i.get("title") == TITLE]
    if mine:
        api(f"repos/{repo}/issues/{mine[0]['number']}", "PATCH", {"body": body})
    else:
        api(f"repos/{repo}/issues", "POST", {"title": TITLE, "body": body})


def lease_body(lease: dict) -> str:
    """The lease comment. Pure."""
    return (f"<!-- bw-fix-lease v1 {json.dumps(lease, sort_keys=True)} -->\n**Fix lease:** "
            + (f"{lease['owner']} is on this until {lease['leased_until']}." if lease.get("leased_until")
               else "released, nobody is on this."))


def set_lease(repo: str, number: int, api, owner: str | None, minutes: int | None,
              now: dt.datetime | None = None) -> dict:
    """claim (owner and minutes), heartbeat (minutes, keeps the owner) or release (neither): one comment, edited."""
    now = now or dt.datetime.now(dt.timezone.utc)
    comments = paged(api, f"repos/{repo}/issues/{number}/comments")
    old, cid = lease_of(comments)
    lease = {"owner": owner or (old or {}).get("owner"),
             "leased_until": iso(now + dt.timedelta(minutes=minutes)) if minutes else None}
    if cid:
        api(f"repos/{repo}/issues/comments/{cid}", "PATCH", {"body": lease_body(lease)})
    else:
        api(f"repos/{repo}/issues/{number}/comments", "POST", {"body": lease_body(lease)})
    return lease


def gh(path: str, method: str = "GET", fields: dict | None = None):
    """GitHub REST: the job's GITHUB_TOKEN in a workflow, the session's `gh api` otherwise."""
    if os.environ.get("GITHUB_TOKEN") and os.environ.get("GITHUB_ACTIONS"):
        req = urllib.request.Request(f"https://api.github.com/{path}", method=method,  # nosemgrep: dynamic-urllib-use-detected -- fixed GitHub API host
                                     data=json.dumps(fields).encode() if fields is not None else None,
                                     headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
                                              "Accept": "application/vnd.github+json",
                                              "X-GitHub-Api-Version": "2022-11-28"})
        with urllib.request.urlopen(req, timeout=30) as r:  # nosemgrep: dynamic-urllib-use-detected -- fixed GitHub API host
            raw = r.read()
        return json.loads(raw) if raw else {}
    out = subprocess.run(["gh", "api", "-X", method, path, "--input", "-"] if fields is not None
                         else ["gh", "api", "-X", method, path],
                         input=json.dumps(fields) if fields is not None else None,
                         capture_output=True, text=True, timeout=120)
    if out.returncode:
        raise RuntimeError(f"gh api {method} {path} failed: {(out.stderr.strip().splitlines() or ['?'])[-1][:200]}")
    return json.loads(out.stdout or "{}")


def main(argv=None, api=gh) -> int:
    global GATE
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", ""))
    ap.add_argument("--gate", default=GATE, help="the required workflow's name")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("claim")
    c.add_argument("number", type=int)
    c.add_argument("--owner", required=True)
    for name in ("heartbeat", "release"):
        sub.add_parser(name).add_argument("number", type=int)
    s = sub.add_parser("sweep")
    s.add_argument("--enforce", action="store_true", help="relabel escalations needs:thor (off: report only)")
    s.add_argument("--dry-run", action="store_true", help="print the states, write nothing")
    a = ap.parse_args(argv)
    GATE = a.gate
    if a.cmd == "claim":
        print(json.dumps(set_lease(a.repo, a.number, api, a.owner, LEASE_MINUTES)))
        return 0
    if a.cmd == "heartbeat":
        print(json.dumps(set_lease(a.repo, a.number, api, None, LEASE_MINUTES)))
        return 0
    if a.cmd == "release":
        print(json.dumps(set_lease(a.repo, a.number, api, None, None)))
        return 0
    start = time.monotonic()
    rows = sweep(a.repo, api, enforce=a.enforce, dry_run=a.dry_run)
    print(f"fix lease sweep: {len(rows)} PR(s) need someone, done in {time.monotonic() - start:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
