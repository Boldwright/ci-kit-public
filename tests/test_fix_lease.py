"""scripts/fix_lease.py (ported from client-a-platform tools/fix_lease.py): claude-fixing gets an owner, a deadline and a cap (audit 2026-11-30, Research Gate 274177).
Each docstring is the rule its test holds."""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import fix_lease as fl  # noqa: E402

REPO = "client-a/platform"
NOW = dt.datetime(2026, 11, 30, 18, 0, tzinfo=dt.timezone.utc)
_span_exporter = None


@pytest.fixture
def spans():
    """In-memory spans, cleared per test (as in tests/test_fix_sync_root.py)."""
    global _span_exporter
    from opentelemetry import trace
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
    if _span_exporter is None:
        _span_exporter = InMemorySpanExporter()
        if not hasattr(trace.get_tracer_provider(), "add_span_processor"):   # the kit sets no SDK provider globally
            from opentelemetry.sdk.trace import TracerProvider
            trace.set_tracer_provider(TracerProvider())
        trace.get_tracer_provider().add_span_processor(SimpleSpanProcessor(_span_exporter))
    _span_exporter.clear()
    return _span_exporter.get_finished_spans


def ago(**kw) -> str:
    return fl.iso(NOW - dt.timedelta(**kw))


def labeled(name, at):
    return {"event": "labeled", "label": {"name": name}, "created_at": at}


def pr(n=10, labels=(fl.FIXING,), base="main", head="a" * 40, draft=False):
    return {"number": n, "title": f"PR {n}", "draft": draft, "labels": [{"name": x} for x in labels],
            "base": {"ref": base}, "head": {"sha": head}}


def lease_comment(owner, until, cid=5):
    return {"id": cid, "created_at": ago(minutes=30),
            "body": f'<!-- bw-fix-lease v1 {json.dumps({"owner": owner, "leased_until": until})} -->\nlease'}


def test_a_drop_nobody_has_claimed_yet_is_waiting():
    """claude-fixing went on 30 minutes ago and no session claimed it: waiting, inside the 2-hour claim window."""
    state, _ = fl.classify(pr(), [labeled(fl.FIXING, ago(minutes=30))], [], None, False, NOW)
    assert state == "waiting"


def test_a_drop_unclaimed_past_the_window_escalates():
    """Unclaimed for more than 2 hours: the silent stall the audit found (max 42.9 hours). It escalates to needs:thor."""
    state, why = fl.classify(pr(), [labeled(fl.FIXING, ago(hours=3))], [], None, False, NOW)
    assert state == "escalate" and "nobody claimed" in why


def test_a_claimed_drop_inside_its_lease_is_leased():
    """A session claimed it and its lease runs until a time still ahead: leased, even long after the drop."""
    state, why = fl.classify(pr(), [labeled(fl.FIXING, ago(hours=5))],
                             [lease_comment("session-1", fl.iso(NOW + dt.timedelta(minutes=10)))], None, False, NOW)
    assert state == "leased" and "session-1" in why


def test_a_lease_that_ran_out_is_expired():
    """A claimed lease whose time has passed with no heartbeat is expired: the session died or walked away."""
    state, _ = fl.classify(pr(), [labeled(fl.FIXING, ago(hours=1))],
                           [lease_comment("session-1", ago(minutes=1))], None, False, NOW)
    assert state == "expired"


def test_more_drops_than_the_cap_escalates_even_with_a_live_lease():
    """Dropped 4 times (cap 3): retries past the first buy little (RG 274177), so it goes to Thor however fresh the
    lease. #1466 was dropped 4 times in 14 days."""
    events = [labeled(fl.FIXING, ago(hours=h)) for h in (9, 6, 3, 1)]
    state, why = fl.classify(pr(), events, [lease_comment("s", fl.iso(NOW + dt.timedelta(minutes=30)))], None, False, NOW)
    assert state == "escalate" and "4 times" in why


def test_exactly_the_cap_is_still_allowed():
    """Three drops is at the cap, not over it."""
    events = [labeled(fl.FIXING, ago(minutes=m)) for m in (90, 60, 30)]
    assert fl.classify(pr(), events, [], None, False, NOW)[0] == "waiting"


def test_a_branch_the_queue_cannot_update_escalates_at_once():
    """The queue's App cannot update a branch that changes a workflow file. No agent fixes that with the App token, so it
    escalates at once."""
    drop = {"created_at": ago(minutes=5), "body": "**Not merged yet, and being fixed.** The branch is behind `main` and "
            "could not be brought up to date: workflow permission"}
    state, _ = fl.classify(pr(), [labeled(fl.FIXING, ago(minutes=5))], [drop], None, False, NOW)
    assert state == "escalate"


def test_a_queued_pr_with_neither_label_and_a_red_head_is_an_orphan():
    """It was in the line, merge-gate failed on its head, and it has neither ready-to-merge nor claude-fixing: out of
    the line and unseen, which a crash between two label calls used to cause."""
    state, _ = fl.classify(pr(labels=()), [labeled(fl.LABEL, ago(hours=2))], [], "failure", False, NOW)
    assert state == "orphan"


def test_a_pr_never_queued_is_not_an_orphan():
    """A PR nobody has labelled is someone's work in progress, never an orphan, however red."""
    assert fl.classify(pr(labels=()), [], [], "failure", False, NOW)[0] == "ok"


def test_a_pr_whose_base_is_already_merged_is_stranded():
    """#1795 merged into feat/agent-view after that branch had landed on main, so its work never reached main. A PR
    whose base is already merged is flagged to be retargeted."""
    state, why = fl.classify(pr(labels=(), base="feat/agent-view"), [], [], None, True, NOW)
    assert state == "stranded-base" and "retarget" in why


def test_needs_thor_is_listed_and_never_touched_again():
    """A PR already escalated stays with Thor: the sweep lists it and changes nothing."""
    assert fl.classify(pr(labels=(fl.ESCALATE,)), [], [], None, False, NOW)[0] == "with-thor"


def test_the_report_lists_the_worst_first_and_says_it_is_report_only():
    """The Fix line issue puts escalations and orphans above waiting PRs and says when nothing is relabelled."""
    body = fl.report([(3, "waiting", "w", "t"), (9, "escalate", "e", "t"), (4, "orphan", "o", "t")], NOW, enforce=False)
    assert body.index("#9") < body.index("#4") < body.index("#3")
    assert "report-only" in body


def fake_github(prs, events=None, comments=None, gate=None, merged=(), calls=None, search=()):
    calls = calls if calls is not None else []

    def api(path, method="GET", fields=None):
        calls.append((method, path, fields))
        if method != "GET":
            return {"number": 77} if path.endswith("/issues") else {}
        if path.startswith(f"repos/{REPO}/pulls?"):
            return prs if "page=1" in path else []
        if "/events?" in path:
            return (events or {}).get(int(path.split("/issues/")[1].split("/")[0]), []) if "page=1" in path else []
        if "/comments?" in path:
            return (comments or {}).get(int(path.split("/issues/")[1].split("/")[0]), []) if "page=1" in path else []
        if "/compare/" in path:
            return {"ahead_by": 0 if path.rsplit("...", 1)[1] in merged else 3}
        if "/actions/runs?" in path:
            head = path.split("head_sha=")[1].split("&")[0]
            return {"workflow_runs": [{"name": "merge-gate", "head_sha": head, "status": "completed",
                                       "conclusion": gate, "created_at": "2026-11-30T17:00:00Z"}] if gate else []}
        if path.startswith("search/issues"):
            return {"items": [{"number": 55, "title": fl.TITLE}] if search else []}
        raise KeyError(path)
    return api, calls


def writes(calls):
    return [(m, p, f) for m, p, f in calls if m != "GET"]


def test_a_report_only_sweep_writes_the_fix_line_and_relabels_nothing():
    """Without --enforce the sweep only edits the Fix line issue: no label is added or removed on any PR."""
    api, calls = fake_github([pr(10)], events={10: [labeled(fl.FIXING, ago(hours=3))]}, search=True)
    rows = fl.sweep(REPO, api, now=NOW, log=lambda *_: None)
    assert [r[:2] for r in rows] == [(10, "escalate")]
    assert writes(calls) == [("PATCH", f"repos/{REPO}/issues/55", {"body": fl.report(rows, NOW, False)})]


def test_an_enforcing_sweep_adds_needs_thor_before_it_takes_claude_fixing_off():
    """With --enforce, an escalation gets needs:thor first, then loses claude-fixing (never neither), then one
    comment, and the Fix line still updates."""
    api, calls = fake_github([pr(10)], events={10: [labeled(fl.FIXING, ago(hours=3))]}, search=True)
    fl.sweep(REPO, api, now=NOW, enforce=True, log=lambda *_: None)
    w = writes(calls)
    assert w[0] == ("POST", f"repos/{REPO}/issues/10/labels", {"labels": [fl.ESCALATE]})
    assert w[1] == ("DELETE", f"repos/{REPO}/issues/10/labels/{fl.FIXING}", None)
    assert w[2][1] == f"repos/{REPO}/issues/10/comments" and "Needs Thor" in w[2][2]["body"]
    assert w[3][1] == f"repos/{REPO}/issues/55"


def test_the_first_sweep_opens_the_fix_line_issue():
    """With no open Fix line issue, the sweep opens one with the fixed title."""
    api, calls = fake_github([])
    fl.sweep(REPO, api, now=NOW, log=lambda *_: None)
    assert writes(calls) == [("POST", f"repos/{REPO}/issues", {"title": fl.TITLE, "body": fl.report([], NOW, False)})]


def test_a_dry_run_writes_nothing_even_when_enforcing():
    """--dry-run prints the states and sends no write, --enforce or not."""
    api, calls = fake_github([pr(10)], events={10: [labeled(fl.FIXING, ago(hours=3))]})
    fl.sweep(REPO, api, now=NOW, enforce=True, dry_run=True, log=lambda *_: None)
    assert writes(calls) == []


def test_drafts_and_queued_prs_are_not_read():
    """Drafts are skipped, and a PR in the line (ready-to-merge, base main) is the queue's business: neither has its
    events read."""
    api, calls = fake_github([pr(10, draft=True), pr(11, labels=(fl.LABEL,))])
    fl.sweep(REPO, api, now=NOW, log=lambda *_: None)
    assert not any("/events?" in p for _, p, _ in calls)


def test_a_stranded_pr_is_found_from_its_merged_base():
    """A PR into a branch already merged into main is listed as stranded-base."""
    api, _ = fake_github([pr(1795, labels=(), base="feat/agent-view")], merged=("feat/agent-view",))
    assert [r[:2] for r in fl.sweep(REPO, api, now=NOW, log=lambda *_: None)] == [(1795, "stranded-base")]


def test_a_sweep_records_its_span_and_a_failure_ends_it_in_error(spans):
    """One fix_lease.sweep span per run. A GitHub error is never swallowed: the sweep raises and its span carries the
    error, so a sweeper that stops working shows in Application Insights."""
    api, _ = fake_github([])
    fl.sweep(REPO, api, now=NOW, dry_run=True, log=lambda *_: None)
    assert [s.name for s in spans()] == ["fix_lease.sweep"]

    def broken(path, method="GET", fields=None):
        raise RuntimeError("HTTP 502")
    with pytest.raises(RuntimeError):
        fl.sweep(REPO, broken, now=NOW, log=lambda *_: None)
    from opentelemetry.trace import StatusCode
    assert spans()[-1].status.status_code == StatusCode.ERROR


def test_a_claim_writes_one_lease_comment_and_a_heartbeat_edits_it():
    """claim posts the lease comment with owner and a 45-minute deadline. heartbeat edits that same comment, keeping
    the owner, so a long fix never writes one comment per heartbeat."""
    calls = []

    def api(path, method="GET", fields=None):
        calls.append((method, path, fields))
        if method == "GET":
            return [] if not any(m == "POST" for m, _, _ in calls) else [lease_comment("s1", "x", cid=9)]
        return {}
    lease = fl.set_lease(REPO, 10, api, "s1", fl.LEASE_MINUTES, now=NOW)
    assert lease == {"owner": "s1", "leased_until": fl.iso(NOW + dt.timedelta(minutes=45))}
    assert writes(calls)[0][1] == f"repos/{REPO}/issues/10/comments"
    fl.set_lease(REPO, 10, api, None, fl.LEASE_MINUTES, now=NOW)
    assert writes(calls)[1][0:2] == ("PATCH", f"repos/{REPO}/issues/comments/9")
    assert '"owner": "s1"' in writes(calls)[1][2]["body"]

