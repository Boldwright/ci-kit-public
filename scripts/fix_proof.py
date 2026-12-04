"""fix_proof: a pull request that says it fixes an issue carries a test that fails before the fix and passes after it.

Ported from client-a/ci-kit-fork #22 (its PR #38), Research Gate 69573, so every Boldwright repo enforces the
fail-to-pass rule the same way. It is a heuristic, not proof the fix is right: weak tests admit wrong patches
(Defects4J, SWE-bench), so review still judges correctness.

A fix PR is one whose description uses GitHub's fix keywords on an issue: "Fix #n", "Fixes #n", "Fixed #n" (also
owner/repo#n and the issue's URL). "Closes" and "Resolves" mark finished work, not a bug fix, so they are not asked for proof.

For a fix PR:
  1. The test files the PR adds or changes are found from git diff base...head: Python (test_*.py and *_test.py in a
     tests/ directory at any depth, so tests/test_x.py and tax-runner/tests/test_x.py both count), JS and TS (*.test.js|ts|jsx|tsx|mjs|cjs and *.spec.*, outside node_modules) and Terraform
     (*.tftest.hcl). Python runs through --test-command (pytest), JS through --js-test-command (vitest by default, its
     junit report), Terraform through `terraform test -junit-xml` in the module that holds the test (ci-kit #37).
  2. Their tests run on the head commit, and again on the base commit with the head's versions of those test files
     copied in (the base code, the new tests). Each Python test runs from its own project root, the directory that
     holds its tests/ folder (the repo root for tests/test_x.py, tax-runner/ for tax-runner/tests/test_x.py), the
     way a sub-project's own CI job runs it. Path arguments in --test-command name the repo root's tests, so a
     sub-project run drops them and runs only the changed files (ported from ci-kit-fork #53).
  3. At least one test must fail on the base and pass on the head. That test reproduces the bug; one that passes on
     both proves nothing about it, and one that fails on head is broken.
A test that cannot even be collected on the base (it imports a name the fix adds) counts as failing there, as in
SWE-bench; the report marks it, because a reviewer should check it reproduces the bug and not only the new name.
Each side runs RERUNS times and a test counts only when every run agrees, so a flaky test cannot prove a fix.

    python fix_proof.py --base SHA [--head HEAD] [--body-file FILE] [--test-command "python -m pytest -q"]
                        [--js-test-command "npx vitest run --reporter=junit --outputFile={junit}"] [--terraform terraform]

Exit 0 when the PR is not a fix PR or the proof holds, 1 otherwise. Prints a Markdown report.
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import shutil
import subprocess  # nosec B404 -- runs git and the repo's own test command, fixed argv
import sys
import tempfile
import xml.etree.ElementTree as ET  # nosemgrep: use-defused-xml -- reads junit.xml this script's own pytest run wrote

# GitHub also links an issue by its URL ("Fixes https://github.com/o/r/issues/5"), so that form is a fix PR too.
FIX = re.compile(r"(?i)(?<![\w-])fix(?:e[sd])?:?\s+(?:(?:[\w.-]+/[\w.-]+)?#|https://github\.com/[\w.-]+/[\w.-]+/issues/)(\d+)\b")
# A Python test is test_*.py or *_test.py in a tests/ directory at any depth: client-a-platform keeps the tax runner's
# tests in tax-runner/tests/ beside the platform's own tests/ (client-a-platform PR #102).
TEST_FILE = re.compile(r"^(?:.*/)?tests/(?:.*/)?(?:test_[^/]*|[^/]*_test)\.py$")
# JS and TS tests by vitest's and jest's default names, anywhere outside node_modules (ci-kit #37).
JS_TEST = re.compile(r"^(?!(?:.*/)?node_modules/)(?:.*/)?[^/]+\.(?:test|spec)\.[cm]?[jt]sx?$")
TF_TEST = re.compile(r"(?:^|/)[^/]+\.tftest\.hcl$")
JS_COMMAND = "npx vitest run --reporter=junit --outputFile={junit}"
# A junit classname that is already a file path (vitest, terraform test) is kept as the file, not turned into a .py path.
PATH_CLASS = re.compile(r"/|\.(?:[cm]?[jt]sx?|hcl)$")
RERUNS = 2


def fixed_issues(body: str) -> list[int]:
    """Issue numbers the description says it fixes (fix keywords only, outside code)."""
    text = re.sub(r"```.*?```|`[^`]*`", "", body or "", flags=re.S)
    return sorted({int(n) for n in FIX.findall(text)})


def git(*args: str, cwd: str | pathlib.Path = ".") -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout  # nosec B603 B607

def project_root(name: str) -> str:
    """The directory a test runs from: the one holding the first tests/ folder on its path ("." for tests/...)."""
    parts = pathlib.PurePosixPath(name).parts
    i = parts.index("tests")
    return str(pathlib.PurePosixPath(*parts[:i])) if i else "."


def _command_for(command: str, cwd: pathlib.Path, project: str) -> list[str]:
    """The test command for one project root. At the repo root it is used as given; in a sub-project its path
    arguments (like the "tests" in "python -m pytest -q tests", which name the repo root's suite) are dropped, so the
    sub-project runs only the changed files and not its whole suite again."""
    argv = command.split()
    if project == ".":
        return argv
    return [a for a in argv if a.startswith("-") or os.path.isabs(a) or not (cwd / a).exists()]



def kind(name: str) -> str | None:
    """Which runner a changed file's tests need: python, js, terraform, or None when it is not a test file."""
    if TEST_FILE.match(name):
        return "python"
    if JS_TEST.match(name):
        return "js"
    if TF_TEST.search(name):
        return "terraform"
    return None


def changed_tests(base: str, head: str, cwd: str | pathlib.Path = ".") -> list[str]:
    names = git("diff", "--name-only", "--diff-filter=AM", f"{base}...{head}", cwd=cwd).split()
    return sorted(n for n in names if kind(n))


def junit(path: pathlib.Path, prefix: str = "") -> dict[str, str]:
    """nodeid-like key (file::name) -> passed / failed / skipped, from a junit.xml. prefix is the directory the runner
    ran in, so a path the runner reports relative to a package or module becomes relative to the repo."""
    out = {}
    if not path.is_file():
        return out
    for tc in ET.parse(path).getroot().iter("testcase"):  # nosemgrep: use-defused-xml-parse -- junit.xml from this script's own test run
        cls, name = tc.get("classname", ""), tc.get("name", "")
        f = tc.get("file") or (cls if PATH_CLASS.search(cls) else cls.replace(".", "/") + ".py")
        if prefix and prefix != ".":
            f = f"{prefix}/{f}"
        state = "passed"
        if tc.find("failure") is not None or tc.find("error") is not None:
            state = "failed"
        elif tc.find("skipped") is not None:
            state = "skipped"
        out[f"{f}::{name}"] = state
    return out


def run_tests(cwd: pathlib.Path, files: list[str], command: str) -> tuple[dict[str, str], bool]:
    """(results, collected): run the given test files RERUNS times; a test keeps a state only if every run agrees.
    Each file runs from its project root (project_root), and its results are keyed by its path from the repo root.
    collected is False when pytest could not collect the files of some project root at all (exit 2, 4 or 5)."""
    cwd = cwd.resolve()  # the junit path must be absolute: pytest runs in a sub-directory and would write it there
    groups: dict[str, list[str]] = {}
    for f in files:
        groups.setdefault(project_root(f), []).append(f)
    runs = []
    collected = True
    for i in range(RERUNS):
        res: dict[str, str] = {}
        for n, (proj, fs) in enumerate(sorted(groups.items())):
            xml = cwd / f".fix-proof-{i}-{n}.xml"
            xml.unlink(missing_ok=True)
            rel = [f if proj == "." else str(pathlib.PurePosixPath(f).relative_to(proj)) for f in fs]
            r = subprocess.run([*_command_for(command, cwd, proj), "-p", "no:cacheprovider", f"--junitxml={xml}",  # nosec B603
                                *rel], cwd=cwd / proj, capture_output=True, text=True, timeout=1800)
            got = junit(xml)
            if r.returncode in (2, 3, 4, 5) and not got:
                collected = False
            # pytest names a test from its rootdir: the project root, or a parent when an ini file there wins
            res.update({k if proj == "." or k.startswith(f"{proj}/") else f"{proj}/{k}": v for k, v in got.items()})
        runs.append(res)
    keys = set().union(*runs) if runs else set()
    agreed = {k: runs[0].get(k) for k in keys if all(r.get(k) == runs[0].get(k) for r in runs)}
    return {k: v for k, v in agreed.items() if v}, collected


def _agree(runs: list[dict[str, str]]) -> dict[str, str]:
    keys = set().union(*runs) if runs else set()
    return {k: runs[0][k] for k in keys if runs[0].get(k) and all(r.get(k) == runs[0].get(k) for r in runs)}


def _package_dir(root: pathlib.Path, f: str) -> str:
    """The nearest directory above a JS test that holds a package.json (the repo root when none does)."""
    d = pathlib.PurePosixPath(f).parent
    while str(d) not in ("", ".") and not (root / d / "package.json").is_file():
        d = d.parent
    return str(d) if str(d) else "."


def _module_dir(f: str) -> str:
    """The Terraform module a .tftest.hcl belongs to: the directory holding its tests/ folder, else its own directory."""
    parts = pathlib.PurePosixPath(f).parts
    if "tests" in parts[:-1]:
        i = len(parts) - 2 - parts[:-1][::-1].index("tests")
        return str(pathlib.PurePosixPath(*parts[:i])) if i else "."
    return str(pathlib.PurePosixPath(f).parent) or "."


def run_js(cwd: pathlib.Path, files: list[str], command: str) -> tuple[dict[str, str], bool]:
    """Run changed JS/TS tests per package with the junit reporter in command ({junit} is the report path)."""
    runs, collected = [], True
    groups: dict[str, list[str]] = {}
    for f in files:
        groups.setdefault(_package_dir(cwd, f), []).append(f)
    for i in range(RERUNS):
        res: dict[str, str] = {}
        for pkg, fs in groups.items():
            xml = cwd / f".fix-proof-js-{i}.xml"
            xml.unlink(missing_ok=True)
            rel = [str(pathlib.PurePosixPath(f).relative_to(pkg)) if pkg != "." else f for f in fs]
            argv = [a.replace("{junit}", str(xml)) for a in command.split()] + rel
            r = subprocess.run(argv, cwd=cwd / pkg, capture_output=True, text=True, timeout=1800,  # nosec B603
                               env={**os.environ, "JEST_JUNIT_OUTPUT_FILE": str(xml)})
            got = junit(xml, pkg)
            if r.returncode not in (0, 1) and not got:
                collected = False
            res.update(got)
        runs.append(res)
    return _agree(runs), collected


def run_terraform(cwd: pathlib.Path, files: list[str], terraform: str) -> tuple[dict[str, str], bool]:
    """Run changed .tftest.hcl files with `terraform test -junit-xml` in the module each belongs to."""
    runs, collected = [], True
    groups: dict[str, list[str]] = {}
    for f in files:
        groups.setdefault(_module_dir(f), []).append(f)
    for i in range(RERUNS):
        res: dict[str, str] = {}
        for mod, fs in groups.items():
            xml = cwd / f".fix-proof-tf-{i}.xml"
            xml.unlink(missing_ok=True)
            subprocess.run([terraform, "init", "-input=false", "-backend=false"], cwd=cwd / mod,  # nosec B603
                           capture_output=True, text=True, timeout=1800)
            filters = [f"-filter={pathlib.PurePosixPath(f).relative_to(mod) if mod != '.' else f}" for f in fs]
            r = subprocess.run([terraform, "test", f"-junit-xml={xml}", *filters], cwd=cwd / mod,  # nosec B603
                               capture_output=True, text=True, timeout=1800)
            got = junit(xml, mod)
            if r.returncode not in (0, 1) and not got:
                collected = False
            res.update(got)
        runs.append(res)
    return _agree(runs), collected


def run_all(cwd: pathlib.Path, files: list[str], command: str, js_command: str, terraform: str) -> tuple[dict, bool]:
    """Every changed test file run by the runner its kind needs. collected is False when any runner collected nothing."""
    by: dict[str, list[str]] = {}
    for f in files:
        by.setdefault(kind(f) or "", []).append(f)
    res, collected = {}, True
    for k, fs in by.items():
        if k == "python":
            got, ok = run_tests(cwd, fs, command)
        elif k == "js":
            got, ok = run_js(cwd, fs, js_command)
        else:
            got, ok = run_terraform(cwd, fs, terraform)
        res.update(got)
        collected = collected and ok
    return res, collected


def prove(base: str, head: str, root: pathlib.Path, command: str, js_command: str = JS_COMMAND,
          terraform: str = "terraform") -> tuple[list[str], list[str], list[str]]:
    """(fail_to_pass tests, problems, report lines) for the PR's changed test files."""
    files = changed_tests(base, head, root)
    if not files:
        return [], ["the PR says it fixes an issue but adds or changes no test file (Python in a tests/ directory at any depth, JS/TS "
                    "*.test.* or *.spec.*, or Terraform *.tftest.hcl): add a test that fails without the fix"], []
    head_res, _ = run_all(root, files, command, js_command, terraform)
    work = pathlib.Path(tempfile.mkdtemp(prefix="fix-proof-"))
    try:
        git("worktree", "add", "--detach", str(work / "base"), base, cwd=root)
        b = work / "base"
        for f in files:
            (b / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(root / f, b / f)
        # A worktree has no installed node_modules: the base runs with the head's (its own lockfile may differ).
        for pkg in {_package_dir(root, f) for f in files if kind(f) == "js"}:
            if (root / pkg / "node_modules").is_dir() and not (b / pkg / "node_modules").exists():
                (b / pkg / "node_modules").symlink_to(root / pkg / "node_modules", target_is_directory=True)
        base_res, base_collected = run_all(b, files, command, js_command, terraform)
    finally:
        subprocess.run(["git", "worktree", "remove", "--force", str(work / "base")], cwd=root,  # nosec B603 B607
                       capture_output=True, check=False)
        shutil.rmtree(work, ignore_errors=True)
    f2p, rows = [], []
    for k in sorted(head_res):
        h = head_res[k]
        bres = base_res.get(k, "failed" if not base_collected else "missing")
        if h == "passed" and bres == "failed":
            f2p.append(k)
        note = " (not collected on base: check it reproduces the bug, not only a new name)" if not base_collected else ""
        rows.append(f"| `{k}` | {bres}{note} | {h} | {'✅ fail to pass' if k in f2p else ''} |")
    problems = [] if f2p else [
        "no test the PR adds or changes fails on the base and passes on the head: write one that reproduces the bug "
        "(it must fail without the fix, every run)"]
    report = ["| Test | Base (with the new tests) | Head | |", "|---|---|---|---|", *rows]
    return f2p, problems, report


def body_from_event() -> str:
    p = os.environ.get("GITHUB_EVENT_PATH")
    if p and pathlib.Path(p).is_file():
        return ((json.loads(pathlib.Path(p).read_text()).get("pull_request") or {}).get("body")) or ""
    return ""


def main(argv: list[str]) -> int:
    def arg(name, default=None):
        return argv[argv.index(name) + 1] if name in argv else default
    body = pathlib.Path(arg("--body-file")).read_text() if arg("--body-file") else body_from_event()
    issues = fixed_issues(body)
    lines = ["## Fix proof (a fix PR carries a test that fails before the fix)", ""]
    if not issues:
        print("\n".join(lines + ["Not a fix PR (no \"Fixes #n\" in the description): nothing to prove.", ""]))
        return 0
    base = arg("--base")
    if not base:
        print("\n".join(lines + ["❌ --base is required for a fix PR"]))
        return 1
    f2p, problems, report = prove(base, arg("--head", "HEAD"), pathlib.Path(arg("--root", ".")),
                                  arg("--test-command", "python -m pytest -q"),
                                  arg("--js-test-command") or JS_COMMAND, arg("--terraform") or "terraform")
    lines += [f"Fixes {', '.join('#' + str(n) for n in issues)}.", "", *report, ""]
    lines += [f"✅ {len(f2p)} test(s) fail without the fix and pass with it"] if not problems else \
        ["❌ not proven:", *[f"- {p}" for p in problems]]
    print("\n".join(lines))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
