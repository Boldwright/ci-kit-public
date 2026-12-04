"""junit_summary: turn pytest's junit.xml into the Markdown table GitHub shows on a run's Summary page.

  python -m pytest tests --junitxml=junit.xml; python ops/junit_summary.py junit.xml >> "$GITHUB_STEP_SUMMARY"
  python ops/junit_summary.py junit.xml --tests     # adds every test by name with its plain-English rule,
                                                    # one collapsed list per file (the "Unit tests" check run
                                                    # and PR comment, ops/pr_report.js)
  python ops/junit_summary.py junit.xml --tests --describe .
                                                    # also fills in descriptions junit.xml does not carry,
                                                    # read from the test sources under the given root
                                                    # terraform test: the comment above each run block
                                                    # pytest without a conftest hook: the test's docstring
                                                    # JS/TS (vitest, node:test): the test title itself
Each pytest test's description is its docstring, written into junit.xml as a "description" (or "doc")
property by the repo's conftest.py when it has that hook.
"""
from __future__ import annotations

import os
import pathlib
import re
import sys
import xml.etree.ElementTree as ET  # nosemgrep: use-defused-xml -- only reads junit.xml written by pytest in the same CI job
from collections import defaultdict


def _doc_url() -> str:
    repo, sha = os.getenv("GITHUB_REPOSITORY"), os.getenv("GITHUB_SHA")
    base = os.getenv("GITHUB_SERVER_URL", "https://github.com")
    return f"{base}/{repo}/blob/{sha}/docs/TESTING.md" if repo and sha else "docs/TESTING.md"


NO_RULE = "⚠️ no description found in the test source"
DESC_PROPS = ("description", "doc")   # conftest hooks in Boldwright repos use either name


def _description(tc, sources: dict | None = None) -> str:
    for prop in tc.iter("property"):
        if prop.get("name") in DESC_PROPS:
            return prop.get("value") or ""
    if sources is not None:
        return sources.get((tc.get("classname", ""), tc.get("name", ""))) or NO_RULE
    return ""


def _file_key(classname: str) -> str:
    """Terraform names a testcase's file in classname (tests/x.tftest.hcl); pytest gives a dotted module."""
    return classname if classname.endswith(".tftest.hcl") else classname.rsplit(".", 1)[-1]


def _ctd():
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    import check_test_descriptions
    return check_test_descriptions


def _python_file(root: pathlib.Path, tc) -> pathlib.Path | None:
    """The .py file a pytest testcase came from: its file attribute, else the longest dotted
    prefix of classname that is a file under root (tests.test_x.TestGroup -> tests/test_x.py)."""
    if (tc.get("file") or "").endswith(".py") and (root / tc.get("file")).is_file():
        return root / tc.get("file")
    parts = (tc.get("classname") or "").split(".")
    for k in range(len(parts), 0, -1):
        f = root.joinpath(*parts[:k]).with_suffix(".py")
        if f.is_file():
            return f
    return None


def source_rules(root: str, testcases) -> dict:
    """(classname, name) -> the rule for every testcase whose junit carries none, read from the source:
    terraform test: the comment above its run block (classname is the .tftest.hcl path, matched as a suffix
    because terraform writes it relative to its working directory). pytest: the test function's docstring,
    with any [parameter] suffix dropped. JS/TS (vitest, node:test): the title is the description, the same
    rule the descriptions check applies, so a title of more than one word is shown as the rule."""
    ctd = _ctd()
    base = pathlib.Path(root).resolve()
    tf_files = list(base.glob("**/*.tftest.hcl"))
    tf_cache, py_cache, found = {}, {}, {}
    for tc in testcases:
        cn, name = tc.get("classname", ""), tc.get("name", "")
        if cn.endswith(".tftest.hcl"):
            if cn not in tf_cache:
                tf_cache[cn] = {}
                for f in tf_files:
                    if f.as_posix().endswith("/" + cn.lstrip("./")):
                        tf_cache[cn].update({n: d for _l, n, d in ctd.hcl_tests(f) if d})
            doc = tf_cache[cn].get(name)
        elif (f := _python_file(base, tc)) is not None:
            if f not in py_cache:
                py_cache[f] = {n: d for _l, n, d in ctd.python_tests(f) if d}
            doc = py_cache[f].get(re.sub(r"\[.*\]$", "", name))
        else:
            doc = name if len(name.split()) > 1 else None
        if doc:
            found[(cn, name)] = " ".join(doc.split())
    return found


def summarize(path: str, tests: bool = False, describe: str | None = None) -> str:
    root = ET.parse(path).getroot()  # nosemgrep: use-defused-xml-parse -- trusted file, see the import
    sources = source_rules(describe, root.iter("testcase")) if describe else None
    files: dict = defaultdict(lambda: {"passed": 0, "failed": 0, "skipped": 0, "time": 0.0, "bad": [], "all": []})
    for tc in root.iter("testcase"):
        f = files[_file_key(tc.get("classname", "?"))]
        f["time"] += float(tc.get("time") or 0)
        if tc.find("failure") is not None or tc.find("error") is not None:
            f["failed"] += 1
            f["bad"].append(tc.get("name"))
            f["all"].append(("❌", tc.get("name"), _description(tc, sources)))
        elif tc.find("skipped") is not None:
            f["skipped"] += 1
            f["all"].append(("⏭️", tc.get("name"), _description(tc, sources)))
        else:
            f["passed"] += 1
            f["all"].append(("✅", tc.get("name"), _description(tc, sources)))
    tot = {k: sum(v[k] for v in files.values()) for k in ("passed", "failed", "skipped")}
    head = "✅ all tests passed" if not tot["failed"] else f"❌ {tot['failed']} failed"
    out = [f"## Test results: {head}", "",
           f"{tot['passed']} passed, {tot['failed']} failed, {tot['skipped']} skipped across {len(files)} files. "
           f"What each file proves: [docs/TESTING.md]({_doc_url()}).", "",
           "| File | Passed | Failed | Skipped | Seconds |", "|---|---:|---:|---:|---:|"]
    for name in sorted(files):
        f = files[name]
        out.append(f"| `{name}` | {f['passed']} | {f['failed']} | {f['skipped']} | {f['time']:.1f} |")
    bad = [(n, t) for n in sorted(files) for t in files[n]["bad"]]
    if bad:
        out += ["", "### Failures", *[f"- `{n}::{t}`" for n, t in bad]]
    if tests:
        described = sum(1 for n in files for _m, _t, d in files[n]["all"] if d and d != NO_RULE)
        total = sum(len(files[n]["all"]) for n in files)
        out += ["", "### Every test", "", f"{described} of {total} tests show the rule they guard."]
        for name in sorted(files):
            f = files[name]
            mark = "❌" if f["failed"] else "✅"
            out += ["", f"<details><summary>{mark} <code>{name}</code>: {f['passed']} passed, {f['failed']} failed</summary>", "",
                    *[f"- {m} `{t}`" + (f": {d}" if d else "") for m, t, d in f["all"]], "", "</details>"]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    args = sys.argv[2:]
    root = args[args.index("--describe") + 1] if "--describe" in args else None
    sys.stdout.write(summarize(sys.argv[1], tests="--tests" in args, describe=root))
