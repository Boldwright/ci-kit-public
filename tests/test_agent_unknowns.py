"""The unknowns ledger (agent harness PR 1): an agent logs what it could not verify instead of guessing, cannot launder a
skipped check as an assumption, cannot hide an entry, and a pull request with too many assumptions gets a person.

Thor 2026-11-16. Research Gates 159447 and 159622. Every transcript, ledger and description here is synthetic.
"""
import io
import json
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "agent"))
import check_unknowns as cu  # noqa: E402
import unknown as led  # noqa: E402
import unknowns_gate as gate  # noqa: E402


@pytest.fixture
def repo(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "pay.py").write_text("def charge():\n    return 1\n")
    return tmp_path


def add(repo, *extra, kind="assumed", claim="the payments client retries three times on a timeout",
        needed="the vendor's retry policy or a test that pins it", tried=("rg -n retry src/",),
        assumption="three retries with no backoff, as the old client did", branch="feat/x"):
    argv = ["--root", str(repo), "add", "--kind", kind, "--claim", claim, "--needed", needed, "--branch", branch]
    for t in tried:
        argv += ["--tried", t]
    if assumption and kind == "assumed":
        argv += ["--assumption", assumption]
    return led.main(argv + list(extra))


# ── the CLI ─────────────────────────────────────────────────────────────


def test_an_assumed_fact_with_a_real_check_is_logged_in_the_branch_fragment(repo, capsys):
    """An ASSUMED entry with a search in --tried and a stated assumption is written to .agent/unknowns.d/<branch>.jsonl
    and the id is printed so the agent can list it."""
    assert add(repo) == 0
    out = capsys.readouterr().out
    path = repo / ".agent" / "unknowns.d" / "feat--x.jsonl"
    entry = json.loads(path.read_text().splitlines()[0])
    assert entry["kind"] == "assumed" and entry["id"] in out and entry["tried"] == ["rg -n retry src/"]


@pytest.mark.parametrize("tried", ["none", "n/a", "memory", "  ", "nothing."])
def test_an_assumption_with_no_check_tried_is_refused_and_nothing_is_written(repo, tried, capsys):
    """Assumption laundering: "none", "n/a", "memory" or a blank --tried is refused, so ASSUMED can never stand in for a
    check the agent skipped."""
    assert add(repo, tried=(tried,)) == 2
    assert not (repo / ".agent").exists()
    assert "refused" in capsys.readouterr().err


def test_tried_must_be_a_verification_action_not_a_description(repo, capsys):
    """A --tried that describes effort ("looked around the code") instead of naming the search, read or command is
    refused."""
    assert add(repo, tried=("looked around the code",)) == 2
    assert "not a verification action" in capsys.readouterr().err


def test_tried_that_cites_a_file_not_in_the_repo_is_refused(repo, capsys):
    """A file:line or a read of a path that does not exist in the repo is refused: the check it claims never ran."""
    assert add(repo, tried=("src/billing.py:12",)) == 2
    assert "not a file in this repo" in capsys.readouterr().err
    assert add(repo, tried=("read src/billing.py",)) == 2
    assert add(repo, tried=("src/pay.py:2",)) == 0


def test_an_assumed_entry_must_state_the_assumption(repo, capsys):
    """ASSUMED without --assumption is refused: the reviewer must see what the work now depends on."""
    assert add(repo, assumption=None) == 2
    assert "--assumption" in capsys.readouterr().err


def test_the_same_open_claim_cannot_be_logged_twice(repo, capsys):
    """A claim already open in the ledger is refused, so the count of assumptions cannot be padded or split."""
    assert add(repo) == 0
    assert add(repo) == 2
    assert "already logs this claim" in capsys.readouterr().err


def test_resolve_needs_evidence_that_is_a_check_and_closes_the_entry(repo, capsys):
    """resolve refuses evidence that is not a check, and with a file:line it closes the entry (list --open drops it)."""
    add(repo)
    uid = json.loads((repo / ".agent/unknowns.d/feat--x.jsonl").read_text().splitlines()[0])["id"]
    base = ["--root", str(repo), "resolve", "--id", uid, "--branch", "feat/x"]
    assert led.main(base + ["--evidence", "trust me"]) == 2
    assert led.main(base + ["--evidence", "src/pay.py:1"]) == 0
    capsys.readouterr()
    led.main(["--root", str(repo), "list", "--open", "--branch", "feat/x"])
    assert uid not in capsys.readouterr().out


def test_branch_names_become_safe_fragment_file_names():
    """Slashes in a branch name become '--' so each branch has its own fragment and two branches never share one."""
    assert led.slug("feat/agent-harness") == "feat--agent-harness"
    assert led.slug("") == "detached"


def test_unknown_py_runs_as_a_script_with_help():
    """The CLI runs from the shell exactly as the instruction files name it, and --help exits 0."""
    r = subprocess.run([sys.executable, str(ROOT / "agent" / "unknown.py"), "--help"], capture_output=True, text=True)
    assert r.returncode == 0 and "add" in r.stdout


# ── the Stop hook ───────────────────────────────────────────────────────


def _assistant(*blocks):
    return json.dumps({"type": "assistant", "message": {"role": "assistant", "content": list(blocks)}})


def _tool(name, tid, **inp):
    return {"type": "tool_use", "id": tid, "name": name, "input": inp}


def _result(tid, text):
    return json.dumps({"type": "user", "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": tid, "content": text}]}})


def _text(t):
    return {"type": "text", "text": t}


LOG_ASSUMED = "python3 agent/unknown.py add --kind assumed --claim c --needed n --tried 'rg -n x src/' --assumption a"


def _run(lines, active=False, path=None, tmp_path=None):
    if path is None:
        path = tmp_path / "t.jsonl"
        path.write_text("\n".join(lines) + "\n")
    out = io.StringIO()
    gate.main(io.StringIO(json.dumps({"transcript_path": str(path), "stop_hook_active": active})), out)
    return json.loads(out.getvalue())["reason"] if out.getvalue() else ""


def test_an_unknown_logged_but_missing_from_the_final_message_blocks_the_stop(tmp_path):
    """An entry the agent logged and then left out of its final message is a hidden unknown: the stop is blocked and
    the reason names the id."""
    lines = [_assistant(_tool("Grep", "g1", pattern="x")),
             _assistant(_tool("Bash", "b1", command=LOG_ASSUMED)), _result("b1", "logged U-1a2b3c4d (assumed) in ..."),
             _assistant(_text("All done, the change is in."))]
    reason = _run(lines, tmp_path=tmp_path)
    assert "U-1a2b3c4d" in reason and "final message" in reason
    lines[-1] = _assistant(_text("Done. Unknowns: U-1a2b3c4d (assumed): retry count, needs the vendor policy."))
    assert _run(lines, tmp_path=tmp_path) == ""


def test_an_assumed_entry_with_no_search_or_read_before_it_blocks_as_laundering(tmp_path):
    """ASSUMED logged with no Read, Grep, Glob or searching Bash command since the previous entry is laundering: the
    stop is blocked. With a Grep first it passes."""
    tail = [_assistant(_tool("Bash", "b1", command=LOG_ASSUMED)), _result("b1", "logged U-00000001 (assumed)"),
            _assistant(_text("Unknowns: U-00000001."))]
    assert "no search or read" in _run(tail, tmp_path=tmp_path)
    assert _run([_assistant(_tool("Bash", "b0", command="rg -n retry src/"))] + tail, tmp_path=tmp_path) == ""
    assert _run([_assistant(_tool("Read", "r0", file_path="src/pay.py"))] + tail, tmp_path=tmp_path) == ""


def test_one_search_does_not_cover_two_assumptions(tmp_path):
    """Each ASSUMED entry needs its own search or read since the entry before it: one grep cannot launder several."""
    lines = [_assistant(_tool("Grep", "g1", pattern="x")),
             _assistant(_tool("Bash", "b1", command=LOG_ASSUMED)), _result("b1", "logged U-00000001 (assumed)"),
             _assistant(_tool("Bash", "b2", command=LOG_ASSUMED)), _result("b2", "logged U-00000002 (assumed)"),
             _assistant(_text("Unknowns: U-00000001, U-00000002."))]
    reason = _run(lines, tmp_path=tmp_path)
    assert "U-00000002" in reason and "U-00000001" not in reason


def test_a_blocking_entry_needs_no_search_before_it(tmp_path):
    """BLOCKING stops that piece of work, so it is not laundering: only ASSUMED needs a search before it."""
    cmd = "python3 agent/unknown.py add --kind blocking --claim c --needed n --tried 'read src/pay.py'"
    lines = [_assistant(_tool("Bash", "b1", command=cmd)), _result("b1", "logged U-0000000b (blocking)"),
             _assistant(_text("Blocked on U-0000000b."))]
    assert _run(lines, tmp_path=tmp_path) == ""


def test_a_hedged_fact_after_editing_files_with_no_ledger_entry_blocks(tmp_path):
    """A session that changed files and wrote "I'll assume" or "presumably" with nothing in the ledger guessed: the
    stop is blocked once. The same words with no edit do not block."""
    lines = [_assistant(_text("I'll assume the table is called payments."), _tool("Edit", "e1", file_path="a.py")),
             _assistant(_text("Done."))]
    assert "hedged a fact" in _run(lines, tmp_path=tmp_path)
    assert _run([_assistant(_text("Presumably it is fine.")), _assistant(_text("Done."))], tmp_path=tmp_path) == ""


def test_the_gate_never_loops_and_fails_open(tmp_path):
    """When the hook already blocked once (stop_hook_active) or the transcript cannot be read, the session may end."""
    lines = [_assistant(_text("I'll assume it."), _tool("Write", "w1", file_path="a.py")), _assistant(_text("ok"))]
    assert _run(lines, active=True, tmp_path=tmp_path) == ""
    assert _run([], path=tmp_path / "missing.jsonl") == ""


# ── the CI check (inside pr-summary) ────────────────────────────────────


def _ledger(repo, *entries, branch="feat/x"):
    path = repo / ".agent" / "unknowns.d" / f"{led.slug(branch)}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(e) + "\n" for e in entries))


def _entry(uid, kind="assumed", **kw):
    e = {"id": uid, "kind": kind, "claim": "the payments client retries three times", "needed": "the vendor retry policy doc",
         "tried": ["rg -n retry src/"], "assumption": "three retries with no backoff at all"}
    e.update(kw)
    return e


BODY = "## In three sentences\nx\n\n## Assumptions and unknowns\n{}\n\n## Not tested\nNothing\n"


def test_a_repo_that_has_not_adopted_the_ledger_is_not_checked(repo):
    """No .agent/ folder and no fragment for the branch: the check adds no problem, so no existing repo breaks."""
    assert cu.check("## In three sentences\nx", repo, "feat/x") == []


def test_an_adopted_repo_needs_the_section_and_none_needs_a_reason(repo):
    """Once .agent/ exists the description needs "Assumptions and unknowns"; with nothing open it says None and why."""
    (repo / ".agent").mkdir()
    assert any("no \"## Assumptions and unknowns\"" in p for p in cu.check("## In three sentences\nx", repo, "feat/x"))
    assert any("is empty" in p for p in cu.check(BODY.format("None"), repo, "feat/x"))
    assert cu.check(BODY.format("None: every fact used was read in src/pay.py"), repo, "feat/x") == []


def test_every_open_entry_is_named_and_no_id_is_invented(repo):
    """An open ledger entry missing from the section fails, and so does a U- id the ledger does not hold."""
    _ledger(repo, _entry("U-aaaaaaaa"))
    assert any("U-aaaaaaaa" in p and "not named" in p for p in cu.check(BODY.format("None: nothing"), repo, "feat/x"))
    assert cu.check(BODY.format("- U-aaaaaaaa assumed: retries"), repo, "feat/x") == []
    assert any("U-bbbbbbbb" in p for p in cu.check(BODY.format("- U-aaaaaaaa, U-bbbbbbbb"), repo, "feat/x"))


def test_a_laundered_entry_written_by_hand_fails_in_ci(repo):
    """An entry edited into the fragment by hand with no real check in tried fails the same rules the CLI enforces."""
    _ledger(repo, _entry("U-aaaaaaaa", tried=["memory"]))
    assert any("not a check" in p for p in cu.check(BODY.format("- U-aaaaaaaa"), repo, "feat/x"))


def test_an_open_blocking_entry_must_link_the_issue_that_owes_the_answer(repo):
    """BLOCKING with no issue fails: the unanswered question must be owed somewhere a person will see it."""
    _ledger(repo, _entry("U-cccccccc", kind="blocking"))
    assert any("links no issue" in p for p in cu.check(BODY.format("- U-cccccccc"), repo, "feat/x"))
    _ledger(repo, _entry("U-cccccccc", kind="blocking", issue="#12"))
    assert cu.check(BODY.format("- U-cccccccc"), repo, "feat/x") == []


def test_more_than_three_open_assumptions_label_the_pr_for_a_person(repo):
    """Four open ASSUMED entries add the needs-human-review label; if the label cannot be added the check fails, and an
    already-labelled PR only gets a notice. Three is under the cap."""
    ids = [f"U-0000000{i}" for i in range(4)]
    _ledger(repo, *[_entry(i, claim=f"claim number {i} about the payments client") for i in ids])
    body = BODY.format("\n".join(f"- {i}" for i in ids))
    added, notes = [], []
    assert cu.check(body, repo, "feat/x", add_label=added.append, notices=notes) == []
    assert added == ["needs-human-review"] and "needs a person" in notes[0]

    def refuse(_name):
        raise PermissionError("read-only token")
    assert any("could not be added" in p for p in cu.check(body, repo, "feat/x", add_label=refuse))
    notes = []
    assert cu.check(body, repo, "feat/x", labels=["needs-human-review"], notices=notes) == [] and notes
    _ledger(repo, *[_entry(i, claim=f"claim number {i} about the payments client") for i in ids[:3]])
    added = []
    assert cu.check(BODY.format("\n".join(f"- {i}" for i in ids[:3])), repo, "feat/x", add_label=added.append) == []
    assert added == []


def test_a_resolved_entry_does_not_count_toward_the_cap_or_need_naming(repo):
    """An entry later resolved with evidence is closed: it is not required in the section and not counted."""
    _ledger(repo, _entry("U-dddddddd"), dict(_entry("U-dddddddd"), resolved="2026-11-16T20:00:00+00:00",
                                              evidence="src/pay.py:1"))
    assert cu.check(BODY.format("None: the one assumption was resolved by reading src/pay.py"), repo, "feat/x") == []


def test_pr_summary_runs_the_unknowns_check(repo, tmp_path, monkeypatch, capsys):
    """check_pr_summary's main runs check_unknowns on the head branch: an open entry missing from the description shows
    as an [unknowns] problem in the pr-summary report."""
    import check_pr_summary as cps
    _ledger(repo, _entry("U-eeeeeeee"))
    body = tmp_path / "body.md"
    body.write_text(BODY.format("None: nothing"))
    monkeypatch.setenv("GITHUB_WORKSPACE", str(repo))
    assert cps.main(["--body", str(body), "--branch", "feat/x"]) == 1
    assert "[unknowns] U-eeeeeeee" in capsys.readouterr().out

