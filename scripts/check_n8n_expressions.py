"""check_n8n_expressions: every n8n expression in a workflow export parses the way n8n parses it. (ci-kit #16, 2026-10-31)

Why: on 2026-10-30 Boldwright/n8n-platform PR #58 passed ci-kit and every repo test, then failed on its first
production run (deploy c0915cfd) with `invalid syntax`. Its Generate node's `={{ ... }}` held a JSON schema whose
`}}` came before the expression's real end; n8n ends an expression at the first `}}`, even inside a string or object
literal, so it parsed half an expression. Nothing in ci-kit read n8n expressions.

What it checks: in each workflow export (default `workflows/*.json`), every string under a node's `parameters` that
starts with `=` (n8n's expression marker, n8n-workflow isExpression) is handed to n8n's own expression code:
@n8n/tournament 1.7.1, the version n8n-workflow 2.31.3 in production n8n 2.31.5 runs, pinned with its lockfile in
scripts/n8n_expressions/. scripts/n8n_expressions/parse.js compiles each one the way n8n does and never runs it. A
value n8n would refuse is reported with its workflow, node, parameter path and position, plus a note when n8n closed
the expression at a `}}` the rest of the value runs past. A Code node's jsCode is JavaScript, not an expression: it
does not start with `=`, and n8n evaluates only values that do, so `{{` or `}}` inside it is never read.

A repo with no workflow exports passes with a note, so every repo can run the check.

    python check_n8n_expressions.py [--glob 'workflows/*.json'] [--root .]
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
PARSER_DIR = HERE / "n8n_expressions"
PARSER = PARSER_DIR / "parse.js"
DEFAULT_GLOB = "workflows/*.json"


def expressions(workflow) -> list[tuple[str, str, str]]:
    """(node name, parameter path, value) for every string under a node's parameters that starts with "=".
    Paths read like parameters.assignments.assignments[0].value."""
    out = []

    def walk(v, path, node):
        if isinstance(v, dict):
            for k, x in v.items():
                walk(x, f"{path}.{k}", node)
        elif isinstance(v, list):
            for i, x in enumerate(v):
                walk(x, f"{path}[{i}]", node)
        elif isinstance(v, str) and v.startswith("="):
            out.append((node, path, v))

    nodes = workflow.get("nodes") if isinstance(workflow, dict) else None
    for node in nodes or []:
        if isinstance(node, dict):
            walk(node.get("parameters") or {}, "parameters", str(node.get("name", "?")))
    return out


def ensure_parser() -> None:
    """Installs the pinned parser from its lockfile the first time (npm ci, no install scripts)."""
    if not shutil.which("node"):
        raise RuntimeError("node is not installed, so n8n expressions could not be checked")
    if (PARSER_DIR / "node_modules" / "@n8n" / "tournament").is_dir():
        return
    if not shutil.which("npm"):
        raise RuntimeError("npm is not installed, so n8n's expression parser could not be installed")
    r = subprocess.run(["npm", "ci", "--ignore-scripts", "--no-audit", "--no-fund", "--loglevel=error"],
                       cwd=PARSER_DIR, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"npm ci in {PARSER_DIR} failed: {r.stderr.strip()[-500:]}")


def n8n_verdicts(values: list[str]) -> list[dict | None]:
    """n8n's verdict on each value, in order: None when n8n compiles it, else what parse.js reports."""
    if not values:
        return []
    ensure_parser()
    r = subprocess.run(["node", str(PARSER)], input=json.dumps(values), capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"the n8n expression parser failed: {r.stderr.strip()[-500:]}")
    out = json.loads(r.stdout)
    if len(out) != len(values):
        raise RuntimeError(f"the n8n expression parser answered {len(out)} of {len(values)} expressions")
    return out


def line_col(text: str, offset: int) -> tuple[int, int]:
    before = text[:offset]
    return before.count("\n") + 1, offset - (before.rfind("\n") + 1) + 1


def describe(file: str, workflow: str, node: str, path: str, value: str, v: dict) -> str:
    """One line a person can act on: where n8n stops, what it says, and how to fix the PR #58 kind."""
    where = f'{file}: workflow "{workflow}", node "{node}", {path}'
    if v.get("at") is not None:
        line, col = line_col(value, v["at"])
        where += f", offset {v['at']} (line {line}, col {col})"
    msg = f"{where}: n8n says `{v.get('n8n')}`"
    if v.get("message") and v.get("message") != v.get("n8n"):
        msg += f" ({v['message']})"
    if v.get("cut"):
        msg += (f". n8n ends the expression opened at offset {v['open']} at the `}}}}` at offset {v['close']}, and the value "
                f"goes on past it: a `}}}}` inside a string or object literal ends an n8n expression early. Move the "
                f"literal out of the expression (into a Code node or the previous node's output), or split it: "
                f"`'}}' + '}}'` in a string, `}} }}` in code")
    return msg


def problems(root: pathlib.Path, pattern: str = DEFAULT_GLOB) -> tuple[list[str], int, int]:
    """(problems, workflow files read, expressions checked) for every export matching pattern under root."""
    files = sorted(p for p in root.glob(pattern) if p.is_file())
    bad, found = [], []
    for f in files:
        rel = f.relative_to(root).as_posix()
        try:
            wf = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            bad.append(f"{rel}: not a readable workflow export ({type(e).__name__}: {e})")
            continue
        name = str(wf.get("name", "?")) if isinstance(wf, dict) else "?"
        for node, path, value in expressions(wf):
            found.append((rel, name, node, path, value))
    for (rel, name, node, path, value), v in zip(found, n8n_verdicts([x[4] for x in found])):
        if v:
            bad.append(describe(rel, name, node, path, value, v))
    return bad, len(files), len(found)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=".", help="the repository root (default: the current directory)")
    ap.add_argument("--glob", default=os.environ.get("N8N_WORKFLOWS") or DEFAULT_GLOB,
                    help=f"workflow exports to read, relative to --root (default {DEFAULT_GLOB})")
    a = ap.parse_args(argv)
    t0 = time.monotonic()
    try:
        bad, files, n = problems(pathlib.Path(a.root), a.glob)
    except RuntimeError as e:   # fail closed: an expression nobody could check is not a passing one
        print(f"## n8n expressions\n\n❌ {e}")
        return 1
    took = time.monotonic() - t0
    print("## n8n expressions\n")
    if not files:
        print(f"✅ no n8n workflow exports match `{a.glob}` here: nothing to check")
        return 0
    print(f"{n} expressions in {files} workflow exports (`{a.glob}`), checked with n8n's own parser in {took:.1f} s\n")
    if not bad:
        print("✅ n8n parses every expression")
        return 0
    print(f"❌ {len(bad)} expression(s) n8n cannot parse:")
    print("\n".join(f"- {b}" for b in bad))
    return 1


if __name__ == "__main__":
    sys.exit(main())
