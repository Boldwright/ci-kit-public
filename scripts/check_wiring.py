"""check_wiring: a script a pull request adds under scripts/ or tools/ must be run by something (Thor 2026-11-16: "a
one time setup script is not a fix, that's a note"; RFC "CI gates for fixes that are notes", PR B).

A new executable file whose path has a `scripts` or `tools` folder (any depth, e.g. tax-runner/tools/x.py) is wired
when it is reachable from a root:

  * roots: .github/workflows/*.yml and action.yml; hook configs (.claude/settings*.json, .githooks/, .husky/);
    Dockerfiles; systemd units and timers; crontabs; pyproject.toml entry points; package.json scripts; Makefiles.
  * reachable: a root, or a file already reached, names it by its file name (x.py, run.sh), imports it as a Python
    module (import x, from pkg.x import y, python -m pkg.x), or names the folder it sits in (a loader that globs
    tools/mutations.d/ reaches every file there).

Prose never wires anything (Thor's decision 1): Markdown (CLAUDE.md, SKILL.md, docs), tests and ops/manual/ are read
by people and agents, who may or may not run what they name, so they are never roots and never pass reach on. A
front door counts once a hook, an entrypoint or a workflow runs or enforces it. Matching by name is deliberately
generous (a shared file name counts as wired): the gate exists to catch a script nothing names at all.

    python check_wiring.py --base <sha> [--root DIR] [--pr N]

Prints a Markdown report. Report-only, then blocking, by gate_rollout (decision 2).
"""
from __future__ import annotations

import argparse
import fnmatch
import pathlib
import re
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import gate_rollout  # noqa: E402

CHECK = "wiring"
EXECUTABLE = (".py", ".sh", ".bash", ".ps1", ".js", ".mjs", ".cjs", ".ts")
TEXT = EXECUTABLE + (".yml", ".yaml", ".json", ".toml", ".cfg", ".ini", ".service", ".timer", ".conf", ".txt", "")
ROOT_GLOBS = (".github/workflows/*.yml", ".github/workflows/*.yaml", "action.yml", "action.yaml", "*/action.yml",
              "**/.claude/settings*.json", ".claude/settings*.json", ".githooks/*", ".husky/*", "**/Dockerfile*",
              "Dockerfile*", "**/*.service", "**/*.timer", "**/*cron*", "pyproject.toml", "**/pyproject.toml",
              "package.json", "**/package.json", "Makefile", "**/Makefile")
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", ".mypy_cache", ".pytest_cache"}


def prose(path: str) -> bool:
    """Files that never wire anything: Markdown, tests, ops/manual. Pure."""
    p = path.lower()
    parts = p.split("/")
    return (p.endswith((".md", ".rst", ".txt")) or "tests" in parts or "test" in parts
            or parts[-1].startswith("test_") or parts[-1].endswith("_test.py") or "ops/manual/" in p)


def in_scope(path: str) -> bool:
    """A new file the rule applies to: executable, under a scripts/ or tools/ folder, not a test or __init__. Pure."""
    parts = path.split("/")
    return (("scripts" in parts[:-1] or "tools" in parts[:-1]) and path.endswith(EXECUTABLE)
            and parts[-1] != "__init__.py" and not prose(path))


def is_root(path: str) -> bool:
    return any(fnmatch.fnmatch(path, g) for g in ROOT_GLOBS) and not path.endswith(".md")


def module_names(path: str) -> set:
    """Dotted names a Python file can be imported or run by: x, pkg.x, a.pkg.x for each suffix of its folder. Pure."""
    if not path.endswith(".py"):
        return set()
    parts = path[:-3].split("/")
    return {".".join(parts[i:]) for i in range(len(parts))}


FILE_REF = re.compile(r"[\w-]+\.(?:py|sh|bash|ps1|js|mjs|cjs|ts|json|toml|ya?ml|md)\b")   # data files a wired tool loads pass reach on; prose never does
FROM_IMPORT = re.compile(r"(?m)^[ \t]*from[ \t]+(\.*)([\w.]*)[ \t]+import[ \t]+(\([^)]*\)|[^\n#]+)")
IMPORT = re.compile(r"(?m)^\s*import\s+([\w.]+(?:\s*,\s*[\w.]+)*)")
RUN_MODULE = re.compile(r"-m\s+([\w.]+)")
DOT_FOLDER = re.compile(r"[\w-]+\.d\b")


def refs(text: str) -> set:
    """Every name in text a file can be reached by: file names, imported or -m modules (with each imported member as
    pkg.member, and relative imports by their last part), and dotted folders like mutations.d. Pure."""
    out = set(FILE_REF.findall(text)) | set(DOT_FOLDER.findall(text)) | set(RUN_MODULE.findall(text))
    for line in IMPORT.findall(text):
        out.update(x.strip() for x in line.split(","))
    for dots, mod, members in FROM_IMPORT.findall(text):
        members = [m.split(" as ")[0].strip() for m in members.strip("()").replace("\n", ",").split(",")]
        members = [m for m in members if m.isidentifier()]
        if mod:
            out.add(mod)
            out.update(f"{mod}.{m}" for m in members)
        if dots:
            out.update(members if not mod else [mod.rsplit(".", 1)[-1]])
    return out


def reached_by(path: str, found: set) -> bool:
    """True when one of found names the file at path. Pure."""
    parts = path.split("/")
    if parts[-1] in found or module_names(path) & found:
        return True
    return len(parts) > 1 and parts[-2] in found and parts[-2].endswith(".d")


def names(text: str, path: str) -> bool:
    return reached_by(path, refs(text))


def tree(root: pathlib.Path) -> dict:
    """path -> text for every text file in the repository (tracked or not, outside SKIP_DIRS)."""
    out = {}
    for p in root.rglob("*"):
        if not p.is_file() or SKIP_DIRS & set(p.relative_to(root).parts):
            continue
        rel = p.relative_to(root).as_posix()
        if p.suffix not in TEXT and not is_root(rel):
            continue
        try:
            if p.stat().st_size > 2_000_000:
                continue
            out[rel] = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
    return out


def reached(files: dict) -> set:
    """Every file reachable from the roots, never through prose. Pure."""
    seen = {p for p in files if is_root(p)}
    frontier = list(seen)
    candidates = [p for p in files if not prose(p) and p not in seen]
    while frontier:
        found = set().union(*(refs(files[p]) for p in frontier))
        frontier = [p for p in candidates if p not in seen and reached_by(p, found)]
        seen.update(frontier)
    return seen


def nearest_mention(files: dict, path: str) -> str | None:
    """A file (often prose) that names it, to show where the wiring was meant to be. Pure."""
    for p, text in sorted(files.items()):
        if p != path and names(text, path):
            return p
    return None


def unwired(added: list, files: dict) -> list:
    """[(path, nearest mention)] for each in-scope added file no root reaches. Pure."""
    r = reached(files)
    return [(p, nearest_mention(files, p)) for p in added if in_scope(p) and p in files and p not in r]


def added_files(base: str, root: pathlib.Path) -> list:
    out = subprocess.run(["git", "-C", str(root), "diff", "--name-only", "--diff-filter=A", f"{base}...HEAD"],
                         capture_output=True, text=True)
    if out.returncode:
        raise SystemExit(f"git diff against {base} failed: {out.stderr.strip()[:200]}")
    return [line for line in out.stdout.splitlines() if line]


def report(found: list, state: dict) -> str:
    lines = ["## Wiring: every new script is run by something", "",
             f"Rollout: {state['note']}.", ""]
    if not found:
        return "\n".join(lines + ["No new script under scripts/ or tools/ is unwired."])
    lines += ["| New file | Nothing runs it. Named only in |", "|---|---|"]
    lines += [f"| `{p}` | {('`' + m + '`') if m else 'nothing'} |" for p, m in found]
    lines += ["", "Wire each one from a workflow, a hook, a Dockerfile, a unit or timer, or an entrypoint, or call it "
                  "from code that is. A name in CLAUDE.md, a skill or a doc is a note, not wiring."]
    return "\n".join(lines)


def main(argv=None, get_state=gate_rollout.mode, flag=gate_rollout.flag) -> int:
    ap = argparse.ArgumentParser(prog="check_wiring.py")
    ap.add_argument("--base", required=True)
    ap.add_argument("--root", type=pathlib.Path, default=pathlib.Path("."))
    ap.add_argument("--pr", default="")
    a = ap.parse_args(argv)
    found = unwired(added_files(a.base, a.root), tree(a.root))
    state = get_state(CHECK)
    if found:
        flag(CHECK, a.pr)
    print(report(found, state))
    return gate_rollout.exit_code(found, state)


if __name__ == "__main__":
    sys.exit(main())
