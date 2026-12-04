"""Fix proof: a PR that says "Fixes #n" carries a test that fails before the fix and passes after it.

Ported from client-a/ci-kit-fork #22, Research Gate 69573. Each end-to-end test builds a tiny git repo with a bug,
a fix commit and a test, and runs the real fix_proof against it. All data is synthetic.
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import fix_proof as fp  # noqa: E402

CMD = f"{sys.executable} -m pytest -q"
BUGGY = "def add(a, b):\n    return a - b\n"
FIXED = "def add(a, b):\n    return a + b\n"
REPRO = "from app import add\n\n\ndef test_add_adds():\n    assert add(2, 2) == 4\n"
ALWAYS = "def test_true():\n    assert True\n"


def sh(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


def repo(tmp_path, head_code=FIXED, head_test=REPRO, base_test=None):
    """A repo whose base has the bug, and whose head has head_code plus the head test file. Returns (root, base sha)."""
    r = tmp_path / "r"
    (r / "tests").mkdir(parents=True)
    sh(r, "init", "-q", "-b", "main")
    sh(r, "config", "user.email", "t@example.com")
    sh(r, "config", "user.name", "t")
    (r / "app.py").write_text(BUGGY)
    (r / "conftest.py").write_text("import sys, pathlib\nsys.path.insert(0, str(pathlib.Path(__file__).parent))\n")
    (r / "tests" / "test_other.py").write_text(ALWAYS)
    if base_test:
        (r / "tests" / "test_add.py").write_text(base_test)
    sh(r, "add", "-A")
    sh(r, "commit", "-q", "-m", "base")
    base = subprocess.run(["git", "rev-parse", "HEAD"], cwd=r, capture_output=True, text=True).stdout.strip()
    (r / "app.py").write_text(head_code)
    if head_test is not None:
        (r / "tests" / "test_add.py").write_text(head_test)
    sh(r, "add", "-A")
    sh(r, "commit", "-q", "-m", "fix")
    return r, base


@pytest.mark.parametrize("body,want", [
    ("Fixes #12", [12]), ("fixed #3 and fix #4", [3, 4]), ("Fix: Boldwright/n8n-platform#9", [9]),
    ("Fixes https://github.com/Boldwright/ci-kit/issues/11", [11]),
    ("Closes #36", []), ("Resolves #5", []), ("prefix #7", []), ("`Fixes #8` in code", []), ("hotfix #2", []),
])
def test_only_fix_keywords_mark_a_fix_pr(body, want):
    """Fix, Fixes and Fixed on an issue (by number, owner/repo#n or the issue's URL) mark a fix PR; Closes and Resolves mark finished work and need no proof; words that merely end in fix, and keywords inside code, do not count (research 69573)."""
    assert fp.fixed_issues(body) == want


def test_a_test_that_fails_on_base_and_passes_on_head_proves_the_fix(tmp_path):
    """A fix PR whose new test fails on the base code and passes on the head proves the fix, and the report names that test (research 69573: fail-to-pass, as in SWE-bench)."""
    r, base = repo(tmp_path)
    f2p, problems, report = fp.prove(base, "HEAD", r, CMD)
    assert problems == [] and f2p == ["tests/test_add.py::test_add_adds"]
    assert any("fail to pass" in line for line in report)


def test_a_test_that_passes_on_both_proves_nothing(tmp_path):
    """A new test that passes on the base too does not reproduce the bug, so the fix is not proven (research 69573)."""
    r, base = repo(tmp_path, head_test=ALWAYS.replace("test_true", "test_new"))
    _, problems, _ = fp.prove(base, "HEAD", r, CMD)
    assert any("fails on the base and passes on the head" in p for p in problems)


def test_a_test_that_fails_on_head_proves_nothing(tmp_path):
    """A new test that fails on the head too is broken, not a proof of the fix."""
    r, base = repo(tmp_path, head_code=BUGGY + "\n")
    _, problems, _ = fp.prove(base, "HEAD", r, CMD)
    assert problems


def test_a_fix_pr_that_changes_no_test_fails(tmp_path):
    """A fix PR that adds or changes no test file in a tests/ directory fails, telling the author to add a reproducing test."""
    r, base = repo(tmp_path, head_test=None)
    _, problems, _ = fp.prove(base, "HEAD", r, CMD)
    assert any("adds or changes no test file" in p for p in problems)


def test_a_changed_existing_test_counts(tmp_path):
    """A test the PR changes (not only one it adds) is run on both sides, so tightening an existing test proves a fix."""
    r, base = repo(tmp_path, base_test="from app import add\n\n\ndef test_add_adds():\n    assert add(2, 0) == 2\n")
    f2p, problems, _ = fp.prove(base, "HEAD", r, CMD)
    assert problems == [] and f2p


def test_a_flaky_test_cannot_prove_a_fix(tmp_path, monkeypatch):
    """Each side runs more than once and a test counts only when every run agrees, so a test that passes once and fails once on the base cannot prove the fix (research 69573: flakiness)."""
    calls = iter([{"tests/test_add.py::test_add_adds": "passed"}, {"tests/test_add.py::test_add_adds": "passed"},
                  {"tests/test_add.py::test_add_adds": "passed"}, {"tests/test_add.py::test_add_adds": "failed"}])
    monkeypatch.setattr(fp, "junit", lambda path: next(calls))
    r, base = repo(tmp_path)
    _, problems, _ = fp.prove(base, "HEAD", r, CMD)
    assert problems


def test_only_test_files_under_tests_count_as_changed(tmp_path):
    """Changed source files and helpers are not tests: only tests/**/test_*.py and *_test.py are run."""
    r, base = repo(tmp_path)
    assert fp.changed_tests(base, "HEAD", r) == ["tests/test_add.py"]


def nested_repo(tmp_path):
    """A repo like client-a-platform: the root's own tests/ plus a sub-project (tax-runner/) with its own app and tests/.
    The sub-project's test imports its app the way tax-runner's tests do, from the directory it runs in, so it only
    imports when run from tax-runner/. Returns (root, base sha)."""
    r = tmp_path / "r"
    (r / "tests").mkdir(parents=True)
    (r / "tax-runner" / "tests").mkdir(parents=True)
    sh(r, "init", "-q", "-b", "main")
    sh(r, "config", "user.email", "t@example.com")
    sh(r, "config", "user.name", "t")
    (r / "tests" / "test_other.py").write_text(ALWAYS)
    (r / "tax-runner" / "app.py").write_text(BUGGY)
    (r / "tax-runner" / "tests" / "test_old.py").write_text(ALWAYS)
    sh(r, "add", "-A")
    sh(r, "commit", "-q", "-m", "base")
    base = subprocess.run(["git", "rev-parse", "HEAD"], cwd=r, capture_output=True, text=True).stdout.strip()
    (r / "tax-runner" / "app.py").write_text(FIXED)
    (r / "tax-runner" / "tests" / "test_add.py").write_text(REPRO)
    sh(r, "add", "-A")
    sh(r, "commit", "-q", "-m", "fix")
    return r, base


def test_a_test_in_a_nested_tests_directory_counts_as_changed(tmp_path):
    """A test file in a tests/ directory at any depth (tax-runner/tests/test_x.py, client-a-platform PR #102) is a test the PR adds, the same as one in the repo root's tests/; a test_*.py outside any tests/ directory still is not."""
    r, base = nested_repo(tmp_path)
    assert fp.changed_tests(base, "HEAD", r) == ["tax-runner/tests/test_add.py"]
    assert fp.TEST_FILE.match("tests/test_x.py") and fp.TEST_FILE.match("a/b/tests/unit/x_test.py")
    assert not fp.TEST_FILE.match("tax-runner/test_x.py") and not fp.TEST_FILE.match("tax-runner/tests/helper.py")


def test_a_nested_test_runs_from_the_directory_that_holds_its_tests_folder(tmp_path):
    """A test under tax-runner/tests/ runs from tax-runner/, as the sub-project's own CI job runs it, so it imports the sub-project's code; its result is keyed by its path from the repo root."""
    r, _ = nested_repo(tmp_path)
    res, collected = fp.run_tests(r, ["tax-runner/tests/test_add.py"], CMD)
    assert collected and res == {"tax-runner/tests/test_add.py::test_add_adds": "passed"}


def test_a_nested_test_runs_alone_even_when_the_test_command_names_the_root_suite(tmp_path):
    """The consumer's test command names the repo root's suite ("python -m pytest -q tests"); in a sub-project that path is dropped, so only the changed nested file runs there, not the sub-project's whole suite (tax-runner has about 5,000 tests)."""
    r, _ = nested_repo(tmp_path)
    assert fp._command_for(CMD + " tests", r, "tax-runner") == CMD.split()
    res, _ = fp.run_tests(r, ["tax-runner/tests/test_add.py"], CMD + " tests")
    assert list(res) == ["tax-runner/tests/test_add.py::test_add_adds"]


def test_a_nested_test_is_read_back_when_the_root_is_given_as_a_relative_path(tmp_path, monkeypatch):
    """The action runs fix_proof with the default --root "." (a relative path); the nested test's junit report must still be written and read at one place, not written under tax-runner/ and looked for at the repo root."""
    r, _ = nested_repo(tmp_path)
    monkeypatch.chdir(r)
    res, _ = fp.run_tests(pathlib.Path("."), ["tax-runner/tests/test_add.py"], CMD)
    assert res == {"tax-runner/tests/test_add.py::test_add_adds": "passed"}


def test_a_fix_pr_with_a_nested_reproducing_test_is_proven(tmp_path):
    """A fix PR whose reproducing test lives in a sub-project's tests/ is proven when that test fails on the base and passes on the head, even with the consumer's repo-root test command ("pytest -q tests"), whose root path argument is dropped for the sub-project so only the changed file runs."""
    r, base = nested_repo(tmp_path)
    f2p, problems, _ = fp.prove(base, "HEAD", r, CMD + " tests")
    assert problems == [] and f2p == ["tax-runner/tests/test_add.py::test_add_adds"]


def test_the_command_passes_a_pr_that_fixes_nothing_and_proves_a_fix_pr(tmp_path, capsys):
    """The command exits 0 for a PR with no fix keyword, 0 for a proven fix, and 1 for an unproven one, printing the report."""
    r, base = repo(tmp_path)
    body = tmp_path / "b.md"
    body.write_text("Closes #1")
    assert fp.main(["--body-file", str(body)]) == 0 and "Not a fix PR" in capsys.readouterr().out
    body.write_text("Fixes #1")
    assert fp.main(["--body-file", str(body), "--base", base, "--root", str(r), "--test-command", CMD]) == 0
    assert "✅ 1 test(s) fail without the fix" in capsys.readouterr().out
    r2, base2 = repo(tmp_path / "x", head_test=None)
    assert fp.main(["--body-file", str(body), "--base", base2, "--root", str(r2), "--test-command", CMD]) == 1


def test_a_push_or_schedule_event_has_no_description_so_nothing_to_prove(tmp_path, monkeypatch, capsys):
    """On a push to main or the weekly run the event carries no pull request, so the job passes saying there is nothing to prove; merge-gate counts a skipped job as failed, so the job runs on every event instead of being skipped."""
    ev = tmp_path / "e.json"
    ev.write_text(json.dumps({"ref": "refs/heads/main"}))
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(ev))
    assert fp.main([]) == 0 and "Not a fix PR" in capsys.readouterr().out
    ev.write_text(json.dumps({"pull_request": {"body": "Fixes #4"}}))
    assert fp.main([]) == 1 and "--base is required" in capsys.readouterr().out


def test_merge_gate_requires_fix_proof_and_a_skipped_one_fails():
    """fix-proof is in merge-gate's fixed set, so a repo cannot leave it out, and a skipped fix-proof job fails merge-gate like any other skipped check."""
    import check_merge_gate as cmg
    ok = {n: {"result": "success"} for n in (*cmg.REQUIRED, "pytest")}
    assert "fix-proof" in cmg.REQUIRED
    assert any("`fix-proof` is not in this merge-gate's needs" in p
               for p in cmg.problems({k: v for k, v in ok.items() if k != "fix-proof"}))
    assert cmg.problems({**ok, "fix-proof": {"result": "skipped"}}) == ["`fix-proof` did not pass (skipped)"]


def test_the_action_hands_fix_proof_the_pull_requests_base_and_the_repos_test_command():
    """The fix-proof step passes the pull request's base commit as --base and the repo's own test and setup commands through env, so the base run is the real base and no input reaches the shell inline."""
    import yaml
    act = yaml.safe_load((ROOT / "action.yml").read_text())
    [step] = [s for s in act["runs"]["steps"] if s.get("if") == "inputs.check == 'fix-proof'"]
    assert step["env"]["BASE_SHA"] == "${{ github.event.pull_request.base.sha }}"
    assert step["env"]["TEST_COMMAND"] == "${{ inputs.fix-proof-test-command }}"
    assert 'args+=(--base "$BASE_SHA")' in step["run"] and 'fix_proof.py" "${args[@]}"' in step["run"]
    assert "set -euo pipefail" in step["run"]


def test_ci_kits_own_ci_runs_fix_proof_on_every_event_with_full_history():
    """ci-kit's own fix-proof job has no if: (it passes by itself without a pull request), checks out the full history so the base commit is there, and merge-gate needs it."""
    import yaml
    wf = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text())
    job = wf["jobs"]["fix-proof"]
    assert "if" not in job and job["steps"][0]["with"]["fetch-depth"] == 0
    assert job["steps"][-1]["with"]["check"] == "fix-proof"
    assert {"fix-proof", "socket", "skips"} <= set(wf["jobs"]["merge-gate"]["needs"])




# ── JS/TS and Terraform tests (ci-kit #37) ────────────────────────────────────────────────────────────────────────
# The stand-in runners below behave like vitest and `terraform test`: they take the changed test files, write a junit
# report whose classname is the test file's path (as both tools do, checked against vitest 5.0.5 and terraform 1.17.1),
# and exit 1 when a test fails. They decide pass or fail from the code under test, so base and head differ for real.
STUB_JS = """import pathlib, sys
xml, files = sys.argv[1], sys.argv[2:]
code = pathlib.Path("src/app.js").read_text()
cases = "".join(f'<testcase classname="{f}" name="adds">' + ("" if "a + b" in code else '<failure message="no"/>') + "</testcase>"
                for f in files)
pathlib.Path(xml).write_text(f"<testsuites><testsuite>{cases}</testsuite></testsuites>")
sys.exit(0 if "a + b" in code else 1)
"""
STUB_TF = """#!/usr/bin/env python3
import pathlib, sys
args = sys.argv[1:]
if args[0] == "init":
    sys.exit(0)
xml = next(a.split("=", 1)[1] for a in args if a.startswith("-junit-xml="))
files = [a.split("=", 1)[1] for a in args if a.startswith("-filter=")]
ok = "* 2" in pathlib.Path("main.tf").read_text()
cases = "".join(f'<testcase classname="{f}" name="doubles">' + ("" if ok else '<failure message="no"/>') + "</testcase>"
                for f in files)
pathlib.Path(xml).write_text(f"<testsuites><testsuite>{cases}</testsuite></testsuites>")
sys.exit(0 if ok else 1)
"""


def git_repo(r, base_files, head_files):
    r.mkdir(parents=True)
    sh(r, "init", "-q", "-b", "main")
    sh(r, "config", "user.email", "t@example.com")
    sh(r, "config", "user.name", "t")
    for files in (base_files, head_files):
        for name, text in files.items():
            (r / name).parent.mkdir(parents=True, exist_ok=True)
            (r / name).write_text(text)
        sh(r, "add", "-A")
        sh(r, "commit", "-q", "-m", "c")
        if files is base_files:
            base = subprocess.run(["git", "rev-parse", "HEAD"], cwd=r, capture_output=True, text=True).stdout.strip()
    return base


@pytest.mark.parametrize("name,want", [
    ("tests/test_a.py", "python"), ("web/tests/app.test.ts", "js"), ("src/x.spec.jsx", "js"), ("a.test.mjs", "js"),
    ("infra/tests/main.tftest.hcl", "terraform"), ("web/node_modules/pkg/a.test.js", None), ("src/app.ts", None),
    ("main.tf", None), ("tests/helpers.py", None),
])
def test_js_ts_and_terraform_test_files_are_recognised_as_tests(name, want):
    """A Fixes #n PR in a JS, TS or Terraform repo has its *.test.* / *.spec.* or *.tftest.hcl file counted as a test (not node_modules, not source)."""
    assert fp.kind(name) == want


def test_a_junit_classname_that_is_a_path_stays_the_file_and_is_made_repo_relative(tmp_path):
    """vitest and terraform test report the test file's path as the classname, relative to where they ran, so fix-proof keys the result by that file under the package or module directory."""
    xml = tmp_path / "j.xml"
    xml.write_text('<testsuites><testsuite><testcase classname="tests/a.test.js" name="adds"/>'
                   '<testcase classname="tests.test_b" name="t"><failure/></testcase></testsuite></testsuites>')
    assert fp.junit(xml, "web") == {"web/tests/a.test.js::adds": "passed", "web/tests/test_b.py::t": "failed"}
    assert fp.junit(xml) == {"tests/a.test.js::adds": "passed", "tests/test_b.py::t": "failed"}


@pytest.mark.parametrize("f,mod", [("tests/a.tftest.hcl", "."), ("infra/terraform/tests/x.tftest.hcl", "infra/terraform"),
                                   ("infra/x.tftest.hcl", "infra"), ("a.tftest.hcl", ".")])
def test_a_terraform_test_runs_in_the_module_that_holds_its_tests_folder(f, mod):
    """terraform test runs in a module's root and reads tests/ there, so a test file's module is the directory above its tests/ folder."""
    assert fp._module_dir(f) == mod


def test_a_js_fix_pr_is_proven_by_a_test_that_fails_on_base_and_passes_on_head(tmp_path):
    """A JS test in a package folder that fails on the buggy base and passes on the fixed head proves the fix, keyed by its repo path (ci-kit #37)."""
    stub = tmp_path / "stub_js.py"
    stub.write_text(STUB_JS)
    test = "import { add } from '../src/app.js'\ntest('adds', () => expect(add(2, 2)).toBe(4))\n"
    base = git_repo(tmp_path / "r", {"web/package.json": "{}", "web/src/app.js": "export const add = (a, b) => a - b\n"},
                    {"web/src/app.js": "export const add = (a, b) => a + b\n", "web/tests/app.test.js": test})
    f2p, problems, _ = fp.prove(base, "HEAD", tmp_path / "r", CMD, js_command=f"{sys.executable} {stub} {{junit}}")
    assert problems == [] and f2p == ["web/tests/app.test.js::adds"]


def test_a_js_test_that_passes_on_both_sides_proves_nothing(tmp_path):
    """A JS test that also passes on the base does not reproduce the bug, so a fix PR with only that test fails."""
    stub = tmp_path / "stub_js.py"
    stub.write_text(STUB_JS)
    fixed = "export const add = (a, b) => a + b\n"
    base = git_repo(tmp_path / "r", {"web/package.json": "{}", "web/src/app.js": fixed},
                    {"web/src/app.js": fixed + "// tidy\n", "web/tests/app.test.js": "test('adds')\n"})
    f2p, problems, _ = fp.prove(base, "HEAD", tmp_path / "r", CMD, js_command=f"{sys.executable} {stub} {{junit}}")
    assert f2p == [] and problems


def test_a_terraform_fix_pr_is_proven_by_a_tftest_that_fails_on_base_and_passes_on_head(tmp_path):
    """A .tftest.hcl in a module's tests/ folder that fails on the base and passes on the head proves the fix, run in that module (ci-kit #37)."""
    stub = tmp_path / "terraform"
    stub.write_text(STUB_TF)
    stub.chmod(0o755)
    base = git_repo(tmp_path / "r", {"infra/main.tf": 'output "d" { value = var.n * 3 }\n'},
                    {"infra/main.tf": 'output "d" { value = var.n * 2 }\n',
                     "infra/tests/d.tftest.hcl": 'run "doubles" { command = plan }\n'})
    f2p, problems, _ = fp.prove(base, "HEAD", tmp_path / "r", CMD, terraform=str(stub))
    assert problems == [] and f2p == ["infra/tests/d.tftest.hcl::doubles"]


def test_the_action_hands_fix_proof_the_js_and_terraform_runners():
    """The fix-proof step passes the repo's JS test command and terraform binary through env, defaulting to vitest's junit reporter and terraform."""
    import yaml
    act = yaml.safe_load((ROOT / "action.yml").read_text())
    [step] = [s for s in act["runs"]["steps"] if s.get("if") == "inputs.check == 'fix-proof'"]
    assert step["env"]["JS_TEST_COMMAND"] == "${{ inputs.fix-proof-js-test-command }}"
    assert step["env"]["TERRAFORM"] == "${{ inputs.fix-proof-terraform }}"
    assert 'args+=(--js-test-command "$JS_TEST_COMMAND")' in step["run"] and 'args+=(--terraform "$TERRAFORM")' in step["run"]
    assert "{junit}" in act["inputs"]["fix-proof-js-test-command"]["default"]
