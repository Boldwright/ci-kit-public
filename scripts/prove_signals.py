"""prove_signals: every test named as proof of a telemetry signal must FAIL when that signal is broken.
(ci-kit, 2026-10-28)

Why: check_otel_contract.py used to accept a signal when its named test existed and passed. A test
that asserts nothing (`assert True`) passed too, so a missing trace could merge on the test's word.
Switching OpenTelemetry off is no proof either: well-written tests turn it back on for themselves
(obi-trading's do), so only a change to the code that emits the signal can show a test watches it.

Each [signals.<name>] in otel-contract.toml lists the breaks that silence it, applied by this script,
never by the repo's own tooling:

    [[signals.traces.breaks]]
    file = "obs.py"                       # code that emits the signal; never a test file
    old  = "    tracing.db_span(kind, ...)\\n"
    new  = ""

For each signal it runs the named tests once unbroken (all must pass), then once per break on a
scratch copy of the repo (each named test is recorded as caught when it FAILS under that break).
Every named test must be caught by at least one of its signal's breaks. A break that stops the tests
from running at all (import or collection error) proves nothing and is rejected.

Runs inside the repo's own test job (it needs the repo's dependencies and services):

    python prove_signals.py --test-command "python -m pytest -q -p no:cacheprovider" --out proofs.json

Writes the proof (JSON, read by check_otel_contract.py) and a Markdown table for the run page.
Exit 1 on any unproven test, invalid break or unsupported test runner.
"""
from __future__ import annotations

import json
import pathlib
import shlex
import shutil
import subprocess
import sys
import tempfile
import tomllib
import xml.etree.ElementTree as ET  # nosemgrep: use-defused-xml -- only reads junit.xml written by pytest in this job

COPY_IGNORE = shutil.ignore_patterns(".git", "node_modules", ".venv", "venv", "__pycache__", ".pytest_cache",
                                     ".mypy_cache", ".terraform")


def is_test_file(rel: str) -> bool:
    p = pathlib.PurePosixPath(rel)
    n = p.name
    return ("tests" in p.parts or "test" in p.parts or n == "conftest.py" or n.startswith("test_")
            or n.endswith("_test.py") or ".test." in n or ".spec." in n)


def _test_key(classname: str, name: str) -> str:
    """junit (classname tests.test_x[.TestClass], name test_y[param]) -> tests/test_x.py::test_y"""
    parts = [p for p in classname.split(".") if not p[:1].isupper()]
    return "/".join(parts) + ".py::" + name.split("[", 1)[0]


def run_tests(workdir: pathlib.Path, command: list[str], tests: list[str]) -> tuple[dict[str, str], bool]:
    """({test: passed|failed|error|skipped}, collection_ok). A test whose cases disagree takes the worst."""
    junit = workdir / ".prove-signals-junit.xml"
    junit.unlink(missing_ok=True)
    subprocess.run([*command, *tests, f"--junitxml={junit}"], cwd=workdir, capture_output=True, text=True,
                   timeout=1800, check=False)
    if not junit.is_file():
        return {}, False
    rank = {"passed": 0, "skipped": 1, "failed": 2, "error": 3}
    out: dict[str, str] = {}
    root = ET.parse(junit).getroot()  # nosemgrep: use-defused-xml-parse -- written by pytest just now
    collection_ok = True
    for tc in root.iter("testcase"):
        err = tc.find("error")
        # pytest reports a module that cannot be imported as a testcase with no classname and an
        # error "collection failure": the tests never ran, so nothing about the signal is shown.
        if err is not None and (not tc.get("classname") or "collection failure" in (err.get("message") or "")):
            collection_ok = False
            continue
        key = _test_key(tc.get("classname", ""), tc.get("name", ""))
        if err is not None:
            st = "error"
        elif tc.find("failure") is not None:
            st = "failed"
        elif tc.find("skipped") is not None:
            st = "skipped"
        else:
            st = "passed"
        if rank[st] >= rank.get(out.get(key, "passed"), 0):
            out[key] = st
    return out, collection_ok


def prove(root: pathlib.Path, command: list[str]) -> tuple[list[str], dict, list[str]]:
    """(problems, proofs, report). proofs = {signal: {test: [names of breaks that made it fail]}}."""
    problems: list[str] = []
    contract = root / "otel-contract.toml"
    if not contract.is_file():
        return ["otel-contract.toml is missing"], {}, []
    c = tomllib.loads(contract.read_text())
    signals = {k: v for k, v in c.get("signals", {}).items() if v.get("tests")}
    if not signals:
        return [], {}, ["No signal names a test, so there is nothing to prove (check_otel_contract.py decides whether that is allowed)."]
    if not any("pytest" in part for part in command):
        return [f"the test command must run pytest (got {' '.join(command)}): other runners are not supported yet, so the proof cannot run"], {}, []

    all_tests = sorted({t for s in signals.values() for t in s["tests"]})
    baseline, ok = run_tests(root, command, all_tests)
    if not ok:
        problems.append("the named tests could not be collected unbroken")
    for t in all_tests:
        if baseline.get(t) != "passed":
            problems.append(f"{t} does not pass unbroken ({baseline.get(t, 'did not run')}), so failing under a break would prove nothing")

    proofs: dict[str, dict[str, list[str]]] = {}
    report = ["## Signal proofs: every named test fails when its signal is broken", "",
              "| Signal | Test | Caught by break |", "|---|---|---|"]
    for sig, spec in signals.items():
        tests = spec["tests"]
        proofs[sig] = {t: [] for t in tests}
        breaks = spec.get("breaks", [])
        if not breaks:
            problems.append(f"[signals.{sig}] has no [[signals.{sig}.breaks]]: name the code change that silences it, so its tests can be shown to catch that")
        for i, b in enumerate(breaks, 1):
            name = f"{sig} break {i} ({b.get('file')})"
            rel, old, new = str(b.get("file", "")), b.get("old"), b.get("new", "")
            src = root / rel
            if not rel or is_test_file(rel):
                problems.append(f"{name}: a break must change the code that emits the signal, never a test file")
                continue
            if not src.is_file() or not isinstance(old, str) or src.read_text().count(old) != 1:
                problems.append(f"{name}: `old` must appear exactly once in {rel} (the code moved: update the break)")
                continue
            if new == old:
                problems.append(f"{name}: `new` is the same as `old`, so nothing is broken")
                continue
            with tempfile.TemporaryDirectory(prefix="prove-signals-") as tmp:
                work = pathlib.Path(tmp) / "repo"
                shutil.copytree(root, work, ignore=COPY_IGNORE, symlinks=True)
                f = work / rel
                f.write_text(f.read_text().replace(old, new))
                results, ok = run_tests(work, command, tests)
            if not ok:
                problems.append(f"{name}: the tests could not even be collected with this break, which proves nothing about the signal")
                continue
            for t in tests:
                if results.get(t) == "failed":
                    proofs[sig][t].append(name)
        for t in tests:
            caught = proofs[sig][t]
            report.append(f"| {sig} | `{t.split('::', 1)[-1]}` | {'✅ ' + '; '.join(caught) if caught else '❌ never failed'} |")
            if breaks and not caught:
                problems.append(f"[signals.{sig}] {t} still passes with every break of {sig} applied: it does not prove the signal")
    report += ["", "✅ every named test is proven to catch its signal breaking" if not problems
               else f"❌ {len(problems)} problem(s):", *[f"- {p}" for p in problems]]
    return problems, proofs, report


def main(argv: list[str]) -> int:
    root = pathlib.Path(argv[argv.index("--root") + 1]).resolve() if "--root" in argv else pathlib.Path.cwd()
    command = shlex.split(argv[argv.index("--test-command") + 1]) if "--test-command" in argv else \
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"]
    out = argv[argv.index("--out") + 1] if "--out" in argv else None
    problems, proofs, report = prove(root, command)
    print("\n".join(report))
    if out:
        pathlib.Path(out).write_text(json.dumps({"problems": problems, "proofs": proofs}, indent=2))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
