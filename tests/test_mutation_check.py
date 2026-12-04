"""The mutation check runs its entries in parallel and, on a pull request, only the entries that change can affect.

A faster run must not be a weaker one: the same entries give the same results in any number of workers, an entry the
change can affect is never left out, and push and the weekly run still run every entry. All data is synthetic.
"""
from __future__ import annotations

import pathlib
import subprocess
import sys

import pytest
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import mutation_check as mc  # noqa: E402

CALC = "def add(a, b):\n    return a + b\n\n\ndef neg(a):\n    return -a\n"
TEST_CALC = ("import sys, pathlib\nsys.path.insert(0, str(pathlib.Path(__file__).parents[1] / 'scripts'))\n"
             "from calc import add\n\n\ndef test_add():\n    assert add(2, 2) == 4\n")
ENTRIES = [
    ("add subtracts", "scripts/calc.py", "return a + b", "return a - b", "tests/test_calc.py"),
    ("neg is identity (no test)", "scripts/calc.py", "return -a", "return a", "tests/test_calc.py"),
    ("add multiplies", "scripts/calc.py", "return a + b", "return a * b", "tests/test_calc.py"),
]


def make_repo(tmp_path):
    r = tmp_path / "r"
    (r / "scripts").mkdir(parents=True)
    (r / "tests").mkdir()
    (r / "scripts" / "calc.py").write_text(CALC)
    (r / "tests" / "test_calc.py").write_text(TEST_CALC)
    return r


def test_entries_give_the_same_results_in_order_with_one_worker_or_several(tmp_path, capsys):
    """Running entries in parallel workers changes nothing but time: the table lists every entry in its own order with the same result as one worker."""
    r = make_repo(tmp_path)
    assert mc.run(ENTRIES, root=r, jobs=1) == 1
    one = capsys.readouterr().out
    assert mc.run(ENTRIES, root=r, jobs=3) == 1
    three = capsys.readouterr().out
    assert one == three
    assert "### Mutation check: 1 of 3 breaks caught" in three  # add*2 == 4 too, so "multiplies" is a real miss
    names = [line.split(" | ")[0].lstrip("| ") for line in three.splitlines() if line.startswith("| ") and "`" in line]
    assert names == [e[0] for e in ENTRIES]


def test_a_missed_break_fails_and_all_caught_passes(tmp_path, capsys):
    """The run exits 1 when any break goes uncaught and 0 when every break is caught, in parallel as before."""
    r = make_repo(tmp_path)
    assert mc.run(ENTRIES[:1], root=r, jobs=2) == 0
    assert "1 of 1 breaks caught" in capsys.readouterr().out


def test_a_stale_anchor_fails_before_anything_runs(tmp_path, capsys):
    """An entry whose exact text is no longer in its file fails the run, so a moved guard is never silently skipped."""
    r = make_repo(tmp_path)
    assert mc.run([("gone", "scripts/calc.py", "return a / b", "x", "tests/test_calc.py")], root=r, jobs=2) == 1
    assert "anchor found 0 times" in capsys.readouterr().out


@pytest.mark.parametrize("changed,want", [
    ({"scripts/calc.py"}, ["calc"]),                          # its file changed
    ({"scripts/other.py"}, ["other"]),                        # its file changed, though no test imports it (action.yml, ci.yml)
    ({"tests/test_calc.py"}, ["calc"]),                       # its test file changed
    ({"scripts/helpers.py"}, ["helped"]),                     # a script its test imports changed
    ({"README.md"}, []),                                      # nothing an entry depends on
    ({"scripts/mutation_check.py"}, ["calc", "helped", "other"]),   # the runner itself: everything
    ({"requirements-dev.txt"}, ["calc", "helped", "other"]),
])
def test_a_pull_request_runs_every_entry_it_can_affect_and_no_others(tmp_path, changed, want):
    """An entry runs when its file or test file changed, or its test imports a changed script; a change to the runner or dev requirements runs all."""
    r = make_repo(tmp_path)
    (r / "tests" / "test_helped.py").write_text("from helpers import x\n")
    (r / "tests" / "test_other.py").write_text("import json\n")
    entries = [("calc", "scripts/calc.py", "a", "b", "tests/test_calc.py"),
               ("helped", "scripts/uses_helpers.py", "a", "b", "tests/test_helped.py"),
               ("other", "scripts/other.py", "a", "b", "tests/test_other.py")]
    assert [e[0] for e in mc.select(entries, changed, r)] == want


def test_base_scopes_the_run_to_what_the_branch_changed(tmp_path, capsys):
    """With --base, only entries touched by the branch run, and the report says how many of all were checked."""
    r = make_repo(tmp_path)
    (r / "scripts" / "other.py").write_text("X = 1\n")
    (r / "tests" / "test_other.py").write_text("def test_nothing():\n    pass\n")
    for args in (["init", "-q", "-b", "main"], ["config", "user.email", "t@e"], ["config", "user.name", "t"],
                 ["add", "-A"], ["commit", "-q", "-m", "base"]):
        subprocess.run(["git", *args], cwd=r, check=True, capture_output=True)
    base = subprocess.run(["git", "rev-parse", "HEAD"], cwd=r, capture_output=True, text=True).stdout.strip()
    (r / "scripts" / "calc.py").write_text(CALC + "\n")
    subprocess.run(["git", "commit", "-qam", "touch calc"], cwd=r, check=True, capture_output=True)
    entries = [ENTRIES[0], ("other", "scripts/other.py", "X = 1", "X = 2", "tests/test_other.py")]
    assert mc.run(entries, root=r, jobs=2, base=base) == 0
    out = capsys.readouterr().out
    assert "1 of 1 breaks caught" in out and "Scoped to the 1 of 2 entries" in out


def test_ci_scopes_pull_requests_and_runs_everything_on_push_and_schedule():
    """ci-kit's mutation-check job passes the pull request's base (scoped) and nothing on push or the weekly run (all entries), with full history."""
    job = yaml.safe_load((ROOT / ".github/workflows/ci.yml").read_text())["jobs"]["mutation-check"]
    [checkout] = [s for s in job["steps"] if str(s.get("uses", "")).startswith("actions/checkout")]
    assert checkout["with"]["fetch-depth"] == 0
    [step] = [s for s in job["steps"] if s.get("name") == "Every break is caught by its test"]
    assert step["env"]["BASE_SHA"] == "${{ github.event.pull_request.base.sha }}"
    assert 'if [ -n "$BASE_SHA" ]; then args+=(--base "$BASE_SHA"); fi' in step["run"]


# A table-only edit of the runner (ci-kit #138, Research Gate 245526): adding entries to scripts/mutation_check.py ran
# all 834 entries (45 minutes on #135, run 45752934426), so an edit that changes only the MUTATIONS table and its
# string constants runs the entries it added or changed. Any other edit of the runner still runs everything.
RUNNER_SRC = ('"""synthetic runner"""\nimport sys\n\nT = "tests/test_calc.py"\n\n\ndef helper():\n    return 1\n\n\n'
              'MUTATIONS = [\n    ("add subtracts", "scripts/calc.py", "return a + b", "return a - b", T),\n'
              '    ("neg is identity", "scripts/calc.py", "return -a", "return a", T),\n]\n')


def git_repo(tmp_path):
    r = make_repo(tmp_path)
    (r / "scripts" / "mutation_check.py").write_text(RUNNER_SRC)
    for args in (["init", "-q", "-b", "main"], ["config", "user.email", "t@e"], ["config", "user.name", "t"],
                 ["add", "-A"], ["commit", "-q", "-m", "base"]):
        subprocess.run(["git", *args], cwd=r, check=True, capture_output=True)
    return r, subprocess.run(["git", "rev-parse", "HEAD"], cwd=r, capture_output=True, text=True).stdout.strip()


def commit(r, text):
    (r / "scripts" / "mutation_check.py").write_text(text)
    subprocess.run(["git", "commit", "-qam", "edit"], cwd=r, check=True, capture_output=True)


def entries_of(r):
    import runpy
    return runpy.run_path(str(r / "scripts" / "mutation_check.py"))["MUTATIONS"]


def test_a_table_only_edit_of_the_runner_runs_only_the_entries_it_added_or_changed(tmp_path):
    """Adding an entry and the string constant it uses, and editing another entry, runs those two and not the unchanged one."""
    r, base = git_repo(tmp_path)
    commit(r, RUNNER_SRC.replace('T = "tests/test_calc.py"\n', 'T = "tests/test_calc.py"\nU = "tests/test_calc.py"\n')
           .replace('"return a", T)', '"return +a", T)')
           .replace("]\n", '    ("add multiplies", "scripts/calc.py", "return a + b", "return a * b", U),\n]\n'))
    before = mc.base_entries(base, r)
    assert before is not None and len(before) == 2
    picked = mc.select(entries_of(r), {"scripts/mutation_check.py"}, r, before)
    assert [m[0] for m in picked] == ["neg is identity", "add multiplies"]


def test_a_changed_constant_reruns_every_entry_that_uses_it(tmp_path):
    """Editing a string constant changes the entries built from it, so each of them runs."""
    r, base = git_repo(tmp_path)
    commit(r, RUNNER_SRC.replace('T = "tests/test_calc.py"', 'T = "tests/test_calc.py tests/test_calc.py"'))
    picked = mc.select(entries_of(r), {"scripts/mutation_check.py"}, r, mc.base_entries(base, r))
    assert [m[0] for m in picked] == ["add subtracts", "neg is identity"]


@pytest.mark.parametrize("edit", [
    lambda s: s.replace("return 1", "return 2"),                       # the runner's own code
    lambda s: s.replace("import sys\n", "import sys\nimport os\n"),     # an import
    lambda s: s.replace('T = "tests/test_calc.py"', "T = 3"),          # a constant that is not a string
])
def test_any_other_edit_of_the_runner_still_runs_everything(tmp_path, edit):
    """When the runner's code outside the table changes, there is no base table to compare with and every entry runs."""
    r, base = git_repo(tmp_path)
    commit(r, edit(RUNNER_SRC))
    assert mc.base_entries(base, r) is None
    ents = [("a", "scripts/calc.py", "x", "y", "tests/test_calc.py"), ("b", "scripts/other.py", "x", "y", "t.py")]
    assert mc.select(ents, {"scripts/mutation_check.py"}, r, None) == ents


def test_a_table_edit_with_another_shared_file_still_runs_everything(tmp_path):
    """A table-only runner edit that also changes requirements-dev.txt or conftest.py runs every entry."""
    r, base = git_repo(tmp_path)
    ents = entries_of(r)
    for other in ("requirements-dev.txt", "tests/conftest.py"):
        assert mc.select(ents, {"scripts/mutation_check.py", other}, r, set(map(tuple, ents))) == ents


def test_an_unreadable_base_runs_everything(tmp_path):
    """A base commit git cannot find gives no table to compare with, so every entry runs."""
    r, _ = git_repo(tmp_path)
    assert mc.base_entries("0" * 40, r) is None


def test_base_scopes_a_table_only_runner_edit_end_to_end(tmp_path, capsys):
    """With --base, a branch that only adds an entry to the runner runs that entry, and the report says 1 of 3."""
    r, base = git_repo(tmp_path)
    commit(r, RUNNER_SRC.replace("]\n", '    ("add multiplies", "scripts/calc.py", "return a + b", "return a * b", T),\n]\n'))
    assert mc.run(entries_of(r), root=r, jobs=1, base=base) == 1   # add*2 == 4, so "multiplies" is a real miss
    out = capsys.readouterr().out
    assert "Scoped to the 1 of 3 entries" in out and "add multiplies" in out and "add subtracts" not in out
