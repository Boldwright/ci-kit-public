"""tools/pre-push: the local gate that runs the tests a push touches, on the pushed commit, with receipts by tree hash."""
from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]
_loader = importlib.machinery.SourceFileLoader("pre_push", str(ROOT / "tools" / "pre-push"))
_spec = importlib.util.spec_from_loader("pre_push", _loader)
pp = importlib.util.module_from_spec(_spec)
_loader.exec_module(pp)

SOURCES = {"tests/test_alpha.py": "import check_alpha\n", "tests/test_beta.py": "run('scripts/beta.sh')\n"}


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def make_repo(tmp_path):
    repo = tmp_path / "repo"
    (repo / "tests").mkdir(parents=True)
    (repo / "scripts").mkdir()
    git(tmp_path, "init", "-q", "-b", "main", str(repo))
    for k, v in (("user.name", "t"), ("user.email", "t@example.com")):
        git(repo, "config", k, v)
    (repo / "scripts" / "check_alpha.py").write_text("X = 1\n")
    (repo / "tests" / "test_alpha.py").write_text("import check_alpha\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "base")
    git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    return repo


def commit(repo, path, text, msg="change"):
    (repo / path).write_text(text)
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", msg)
    return git(repo, "rev-parse", "HEAD")


def test_a_changed_script_runs_only_the_tests_that_name_it():
    """A change to one script runs the tests that import or name it, not the whole suite."""
    assert pp.select_tests(["scripts/check_alpha.py"], SOURCES) == ["tests/test_alpha.py"]
    assert pp.select_tests(["scripts/beta.sh"], SOURCES) == ["tests/test_beta.py"]


def test_shared_files_and_unnamed_code_run_the_whole_suite():
    """A shared file (conftest, requirements, workflows, action.yml) or code no test names can break anything, so the whole suite runs."""
    for path in ("tests/conftest.py", "requirements-dev.txt", ".github/workflows/ci.yml", "action.yml", "scripts/orphan.py"):
        assert pp.select_tests([path], SOURCES) == pp.FULL, path
    naming_shared = {**SOURCES, "tests/test_gamma.py": "read('action.yml'); read('.github/workflows/ci.yml')\n"}
    for path in ("action.yml", ".github/workflows/ci.yml"):
        assert pp.select_tests([path], naming_shared) == pp.FULL, f"{path} is named by one test but is still shared"


def test_prose_no_test_names_runs_nothing_and_a_changed_test_runs_itself():
    """Markdown or docs no test reads need no tests; a changed test file always runs itself."""
    assert pp.select_tests(["docs/research/1-x.md", "README.md"], SOURCES) == []
    assert pp.select_tests(["tests/test_beta.py"], SOURCES) == ["tests/test_beta.py"]


def test_the_receipt_key_changes_with_the_tree_or_the_toolchain():
    """A receipt proves one tree under one Python and package set; a new tree or a new toolchain is a miss."""
    k = pp.receipt_key("a" * 40, "env1")
    assert k == pp.receipt_key("a" * 40, "env1")
    assert k != pp.receipt_key("b" * 40, "env1") and k != pp.receipt_key("a" * 40, "env2")


def test_a_receipt_covers_only_a_passing_run_of_enough_tests():
    """Only a passing receipt counts, and only when it ran the whole suite or every test this push needs."""
    assert pp.covered({"result": "pass", "scope": pp.FULL}, ["tests/test_x.py"])
    assert pp.covered({"result": "pass", "scope": ["tests/a.py", "tests/b.py"]}, ["tests/a.py"])
    assert not pp.covered({"result": "pass", "scope": ["tests/a.py"]}, ["tests/a.py", "tests/b.py"])
    assert not pp.covered({"result": "pass", "scope": ["tests/a.py"]}, pp.FULL)
    assert not pp.covered({"result": "fail", "scope": pp.FULL}, ["tests/a.py"])
    assert not pp.covered(None, ["tests/a.py"])


def test_deleted_refs_push_nothing_to_check():
    """git's pre-push stdin lists one ref per line; a branch delete (all-zero sha) has no commit to test."""
    stdin = f"refs/heads/a {'1' * 40} refs/heads/a {'2' * 40}\nrefs/heads/b {pp.ZERO} refs/heads/b {'3' * 40}\n"
    assert pp.pushed_commits(stdin) == ["1" * 40]


def test_a_failing_test_blocks_the_push_and_writes_no_receipt(tmp_path):
    """When the selected tests fail on the pushed commit the push is refused, and no receipt can later wave it through."""
    repo = make_repo(tmp_path)
    sha = commit(repo, "scripts/check_alpha.py", "X = 2\n")
    store = tmp_path / "store"
    ok, entry = pp.check_commit(str(repo), sha, "origin/main", store, "env", runner=lambda wt, scope: 1)
    assert not ok and entry["result"] == "fail" and entry["scope"] == 1
    assert not list(store.glob("*.json"))


def test_tests_run_on_the_pushed_commit_and_a_second_push_of_the_same_tree_uses_the_receipt(tmp_path):
    """The run sees the pushed commit's files in its own worktree; a later push of the same tree is passed by the receipt without running."""
    repo = make_repo(tmp_path)
    sha = commit(repo, "scripts/check_alpha.py", "X = 2\n")
    (repo / "scripts" / "check_alpha.py").write_text("X = 'unstaged'\n")
    seen = []

    def runner(wt, scope):
        seen.append((pathlib.Path(wt, "scripts", "check_alpha.py").read_text(), scope))
        return 0

    store = tmp_path / "store"
    ok, entry = pp.check_commit(str(repo), sha, "origin/main", store, "env", runner=runner)
    assert ok and not entry["cache_hit"] and seen == [("X = 2\n", ["tests/test_alpha.py"])]
    receipt = json.loads(next(store.glob("*.json")).read_text())
    assert receipt["result"] == "pass" and receipt["tree"] == git(repo, "rev-parse", f"{sha}^{{tree}}")
    git(repo, "commit", "-q", "--amend", "-m", "reworded, same tree")
    again = git(repo, "rev-parse", "HEAD")
    ok2, entry2 = pp.check_commit(str(repo), again, "origin/main", store, "env", runner=lambda wt, s: 1 / 0)
    assert ok2 and entry2["cache_hit"] and again != sha
    ok3, entry3 = pp.check_commit(str(repo), again, "origin/main", store, "other-env", runner=lambda wt, s: 0)
    assert ok3 and not entry3["cache_hit"]


def test_the_hook_shim_runs_the_tool():
    """.githooks/pre-push hands git's arguments and stdin to tools/pre-push, so `core.hooksPath .githooks` enables it."""
    shim = (ROOT / ".githooks" / "pre-push").read_text()
    assert 'tools/pre-push" "$@"' in shim and shim.startswith("#!/bin/sh")
