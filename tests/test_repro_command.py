"""Every failed check prints one exact local command (or says why there is none), so an agent reproduces a CI failure
instead of guessing (Boldwright/ci-kit#100, agent harness layer H; client-a-platform#1108)."""
from __future__ import annotations

import pathlib
import re
import sys

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "agent"))
import repro_command as rc  # noqa: E402
import ci_red_guard as g  # noqa: E402


def test_a_failed_check_prints_the_exact_command_the_guard_will_require():
    """The line names a runnable command with the repo and base filled in, and the guard reads it back unchanged."""
    out = rc.line("fix-proof", "Owner/proj", "main")
    assert out == 'Reproduce locally: python $CI_KIT/scripts/fix_proof.py --base origin/main --test-command "python -m pytest -q"'
    m = g.REPRO_LINE.search("2026-11-16T22:01:00.0Z " + out)
    assert m and m.group(1) == out.split(": ", 1)[1]


def test_a_check_that_only_reads_github_says_so_instead_of_inventing_a_command():
    """socket and merge-gate cannot run locally: they print 'Cannot reproduce locally' with why, never a command."""
    for check in ("socket", "merge-gate", "some-new-check"):
        out = rc.line(check)
        assert out.startswith("Cannot reproduce locally:") and not g.REPRO_LINE.search(out)


def test_every_check_the_action_runs_has_a_line_and_the_action_prints_it_on_failure():
    """Each check name the action accepts has a local command or a stated reason, and the action's last step runs
    repro_command.py only when a step failed."""
    action = yaml.safe_load((ROOT / "action.yml").read_text())
    checks = set(re.findall(r"inputs\.check == '([a-z-]+)'", (ROOT / "action.yml").read_text())) - {"capture"}
    assert checks <= set(rc.LOCAL) | set(rc.REMOTE), sorted(checks - set(rc.LOCAL) - set(rc.REMOTE))
    last = action["runs"]["steps"][-1]
    assert last["if"] == "failure()" and "repro_command.py" in last["run"]
