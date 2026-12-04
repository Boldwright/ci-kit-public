"""check_test_descriptions: every test says, in plain English, the rule it guards. (ci-kit, 2026-10-28)

BoldWright rule process_ci_self_documenting_tests_actions_only_proof. A test without a usable
description fails merge-gate.

  Python (pytest)   the test function's docstring
  JS/TS (vitest, jest, node:test, mocha)   the title string of it(...) / test(...)
  Terraform (terraform test)   the # or // comment lines directly above each top-level
                               run "name" { block in a *.tftest.hcl file. A run block has no
                               description attribute, so the comment is the description. A blank
                               line ends it, so a section header does not describe the runs below
                               its first one. Divider characters (--- === ###) are not words.

A description has at least MIN_WORDS words and is not a placeholder. Test files are found under
the repository root by the patterns below; directories in SKIP are ignored.

    python check_test_descriptions.py [--root DIR] [FILE ...]
"""
from __future__ import annotations

import ast
import pathlib
import re
import sys

MIN_WORDS = 5
PLACEHOLDERS = {"todo", "tbd", "test", "tests", "xxx", "fixme", "describe me", "works", "it works"}
PY_GLOBS = ("**/test_*.py", "**/*_test.py")
JS_GLOBS = ("**/*.test.js", "**/*.test.mjs", "**/*.test.cjs", "**/*.test.ts", "**/*.test.tsx",
            "**/*.spec.js", "**/*.spec.ts", "**/*.spec.tsx")
HCL_GLOBS = ("**/*.tftest.hcl",)
SKIP = {".git", "node_modules", "venv", ".venv", ".bin", "dist", "build", ".terraform", "site-packages"}
# it("title", ...), test.skip('title', ...), it.each(...)("title") is not matched (rare; titles are templates)
HCL_RUN = re.compile(r'^run\s+"([^"]+)"\s*\{')
HCL_COMMENT = re.compile(r"^\s*(?:#|//)(.*)$")
DIVIDER = " -=#*~_\u2500\u2501\u2550"
JS_TITLE = re.compile(r"""(?<![\w.$])(?:it|test)(?:\.(?:only|skip|todo|concurrent|fails|sequential))?\s*\(\s*(['"`])((?:\\.|(?!\1).)*)\1""", re.S)


def _bad(doc: str) -> str | None:
    d = " ".join(doc.split())
    if not d:
        return "no description (say the rule this test guards)"
    if d.lower().strip(" .") in PLACEHOLDERS or len(d.split()) < MIN_WORDS:
        return f"description too short to say what rule it guards: {d!r}"
    return None


def _rel(path: pathlib.Path, root: pathlib.Path) -> str:
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


def python_tests(path: pathlib.Path):
    """(line, name, docstring) for each test function in a Python file."""
    tree = ast.parse(path.read_text(), filename=str(path))
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
            yield node.lineno, node.name, ast.get_docstring(node) or ""


def js_tests(path: pathlib.Path):
    """(line, title, title) for each it()/test() call in a JS/TS file. The title is the description."""
    text = path.read_text(errors="ignore")
    for m in JS_TITLE.finditer(text):
        line = text.count("\n", 0, m.start()) + 1
        yield line, m.group(2), m.group(2)


def hcl_tests(path: pathlib.Path):
    """(line, run name, comment above it) for each top-level run block in a .tftest.hcl file."""
    lines = path.read_text(errors="ignore").splitlines()
    for i, text in enumerate(lines):
        m = HCL_RUN.match(text)
        if not m:
            continue
        doc, j = [], i - 1
        while j >= 0 and (c := HCL_COMMENT.match(lines[j])):
            doc.insert(0, c.group(1).strip(DIVIDER))
            j -= 1
        yield i + 1, m.group(1), " ".join(d for d in doc if d)


def _finder(path: pathlib.Path):
    if path.name.endswith(".tftest.hcl"):
        return hcl_tests
    return python_tests if path.suffix == ".py" else js_tests


def problems(path: pathlib.Path, root: pathlib.Path | None = None) -> tuple[int, list[str]]:
    """(number of tests found, one line per test whose description is missing or too short)."""
    root = root or path.parent
    finder = _finder(path)
    out, n = [], 0
    for line, name, doc in finder(path):
        n += 1
        why = _bad(doc)
        if why:
            out.append(f"{_rel(path, root)}:{line} {name[:60]}: {why}")
    return n, out


def find_files(root: pathlib.Path) -> list[pathlib.Path]:
    files = {p for g in PY_GLOBS + JS_GLOBS + HCL_GLOBS for p in root.glob(g)
             if p.is_file() and not SKIP.intersection(p.relative_to(root).parts)}
    return sorted(files)


def main(argv: list[str]) -> int:
    root = pathlib.Path.cwd()
    if "--root" in argv:
        i = argv.index("--root")
        root = pathlib.Path(argv[i + 1]).resolve()
        argv = argv[:i] + argv[i + 2:]
    files = [pathlib.Path(a).resolve() for a in argv] or find_files(root)
    total, bad = 0, []
    for f in files:
        n, b = problems(f, root)
        total += n
        bad += b
    if total == 0:
        print("no tests found: a repository with code needs tests before it can merge")
        return 1
    if bad:
        print(f"{len(bad)} of {total} tests have no usable description:")
        print("\n".join(f"  {b}" for b in bad))
        return 1
    print(f"every one of {total} tests in {len(files)} files has a description")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
