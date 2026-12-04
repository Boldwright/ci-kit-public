"""Wiring and gate rollout: a script a PR adds under scripts/ or tools/ must be run by a workflow, hook, Dockerfile,
unit or entrypoint, never only named in prose; each new gate is report-only until it has earned blocking (Thor
2026-11-16, RFC "CI gates for fixes that are notes", PR B, decisions 1 and 2)."""
from __future__ import annotations

import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_wiring as cw  # noqa: E402
import gate_rollout as gr  # noqa: E402

WF = ".github/workflows/ci.yml"


def test_a_script_a_workflow_runs_is_wired():
    """A workflow that runs tools/a.py wires it, and a.py's own call to b.sh wires b.sh too (reach is transitive)."""
    files = {WF: "steps:\n  - run: python tools/a.py --x\n", "tools/a.py": "subprocess.run(['bash', 'tools/b.sh'])\n",
             "tools/b.sh": "echo hi\n"}
    assert cw.unwired(["tools/a.py", "tools/b.sh"], files) == []


def test_a_hook_or_an_import_chain_wires_a_script():
    """A .claude/settings.json hook wires its script, and a module that script imports (absolute, from-import or
    relative) is wired through it."""
    files = {".claude/settings.json": '{"hooks": {"Stop": [{"command": "python3 tools/gate.py"}]}}',
             "tools/gate.py": "import helper\nfrom pkg import sub\nfrom .rel import x\n",
             "tools/helper.py": "", "tools/pkg/sub.py": "", "tools/rel.py": ""}
    assert cw.unwired(["tools/helper.py", "tools/pkg/sub.py", "tools/rel.py"], files) == []


def test_a_script_named_only_in_prose_or_tests_is_unwired():
    """A new script named only in CLAUDE.md, a skill, a doc or a test is unwired, and the report names where it was
    mentioned (decision 1: prose is a note, not wiring)."""
    files = {WF: "run: pytest\n", "CLAUDE.md": "Run `python3 tools/setup_once.py` first.\n",
             "tests/test_setup_once.py": "import setup_once\n", "tools/setup_once.py": "print(1)\n"}
    assert cw.unwired(["tools/setup_once.py"], files) == [("tools/setup_once.py", "CLAUDE.md")]


def test_prose_never_passes_reach_on():
    """A script a doc mentions cannot wire a second script by naming it: Markdown is never reached, so neither is what
    it names."""
    files = {WF: "run: cat docs/run.md\n", "docs/run.md": "python tools/x.py\n", "tools/x.py": ""}
    assert [p for p, _ in cw.unwired(["tools/x.py"], files)] == ["tools/x.py"]


def test_only_new_executables_under_scripts_or_tools_are_in_scope():
    """The rule covers executables in a scripts/ or tools/ folder at any depth, not tests, __init__ files or data."""
    assert cw.in_scope("tax-runner/tools/x.py") and cw.in_scope("scripts/run.sh")
    assert not cw.in_scope("tools/data.json") and not cw.in_scope("tools/__init__.py")
    assert not cw.in_scope("tools/tests/test_x.py") and not cw.in_scope("runner/x.py")


def test_a_loader_of_a_dotted_folder_wires_every_file_in_it():
    """A wired file that names tools/mutations.d (a glob loader) wires each entry file added there."""
    files = {WF: "run: python tools/mutation_check.py\n",
             "tools/mutation_check.py": "for p in glob.glob('tools/mutations.d/*.py'): load(p)\n",
             "tools/mutations.d/new_topic.py": "MUTATIONS = []\n"}
    assert cw.unwired(["tools/mutations.d/new_topic.py"], files) == []


def test_main_reads_the_pr_diff_and_reports_in_report_only_mode(tmp_path, capsys):
    """Against a real git diff, an unwired new script is reported and the pull request flagged, and the exit is 0
    while the gate is report-only."""
    g = lambda *a: subprocess.run(["git", "-C", str(tmp_path), *a], check=True, capture_output=True)
    g("init", "-q")
    g("config", "user.email", "t@example.com")
    g("config", "user.name", "t")
    (tmp_path / ".github/workflows").mkdir(parents=True)
    (tmp_path / WF).write_text("run: echo\n")
    g("add", "-A")
    g("commit", "-q", "-m", "base")
    base = subprocess.run(["git", "-C", str(tmp_path), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools/once.py").write_text("print(1)\n")
    g("add", "-A")
    g("commit", "-q", "-m", "head")
    flagged = []
    rc = cw.main(["--base", base, "--root", str(tmp_path), "--pr", "7"],
                 get_state=lambda c: {"mode": "report", "note": "3 flagged"},
                 flag=lambda c, n: flagged.append((c, n)))
    out = capsys.readouterr().out
    assert rc == 0 and "`tools/once.py`" in out and flagged == [("wiring", "7")]
    rc = cw.main(["--base", base, "--root", str(tmp_path)], get_state=lambda c: {"mode": "block", "note": "x"},
                 flag=lambda c, n: None)
    assert rc == 1


def test_the_gate_blocks_only_after_twenty_flagged_prs_at_eighty_percent_precision():
    """Report-only below 20 flagged pull requests, and below 80% precision; blocking from 20 at 80% or better."""
    assert gr.decide(19, 0) == "report"
    assert gr.decide(20, 4) == "block" and gr.decide(20, 5) == "report"
    assert gr.exit_code(["x"], {"mode": "block"}) == 1 and gr.exit_code(["x"], {"mode": "report"}) == 0
    assert gr.exit_code([], {"mode": "block"}) == 0


def test_rollout_counts_come_from_labels_and_unreadable_counts_never_block():
    """The counts are GitHub searches for the gate's label and audit-false-positive; when they cannot be read the gate
    stays report-only."""
    queries = []

    def get(path, token):
        queries.append(path)
        return {"total_count": 25 if "false-positive" not in path else 2}
    st = gr.mode("wiring", repo="o/r", token="t", get=get)
    assert st["mode"] == "block" and st["flagged"] == 25 and "gate%3Awiring" in queries[0]

    def broken(path, token):
        raise OSError("down")
    assert gr.mode("wiring", repo="o/r", token="t", get=broken)["mode"] == "report"
    assert gr.mode("wiring", repo="", token="")["mode"] == "report"
