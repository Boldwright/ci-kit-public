"""change_signals: a pull request's tests exercise what it changes (Client A #24, Research Gate 69619).

Ported 2026-10-31 from client-a/ci-kit-fork 5864225. Every problem starts with [changes], so a repo adopting it
can exempt it for 14 days like a signal.

The per-entrypoint proof (check_otel_contract.prove) asks that each entrypoint's code, somewhere, emitted its telemetry
in the tests. A PR can still change one database module and leave it untested while another module keeps the
entrypoint green. This check keys on the files the PR changed:

  * a changed source file that uses a database (driver import, a psql-style command, a connection string) needs a
    database CLIENT span (db.system.name or db.system, plus server.address) whose scope is that file's own module,
    emitted during a test
  * a changed source file that calls an LLM (client import, an LLM API host) needs a GenAI span from its own module,
    emitted during a test
  * a changed page file (html, astro, jsx, tsx) needs [signals.web_rum] in otel-contract.toml naming tests

The changed files come from --changed FILE (one path per line), which the action writes from the pull request's
file list. Without it (a push), nothing is checked here: the per-entrypoint proof still runs.
"""
from __future__ import annotations

import ast
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import detect_runtime  # noqa: E402

PAGE_SUFFIXES = (".html", ".astro", ".jsx", ".tsx")
SKIP = detect_runtime.SKIP


def _stem_in(scope: str, stem: str) -> bool:
    return (scope or "").split(".")[-1] == stem


def _from_a_test(span: dict) -> bool:
    return bool(span.get("test"))


def problems(root: pathlib.Path, changed: list[str], cap: dict | None, contract: dict) -> tuple[list[str], list[str]]:
    out, rows = [], []
    spans = (cap or {}).get("spans", [])
    for rel in sorted(set(changed)):
        p = root / rel
        parts = pathlib.PurePath(rel).parts
        if not p.is_file() or SKIP.intersection(parts):
            continue
        if p.suffix in PAGE_SUFFIXES:
            rum = ((contract.get("signals") or {}).get("web_rum") or {}).get("tests")
            if not rum:
                out.append(f"[changes] {rel} is a page this PR changes, but [signals.web_rum] names no test: add one that proves the "
                           "page's real-user telemetry")
            rows.append(f"| `{rel}` | page | {'✅ [signals.web_rum]' if rum else '❌ no web_rum test'} |")
            continue
        if p.suffix != ".py":
            continue
        try:
            tree = ast.parse(p.read_text(errors="ignore"))
        except SyntaxError:
            continue
        db, llm = detect_runtime._uses(tree)
        stem = p.stem
        if db:
            hit = [s for s in spans if _stem_in(s.get("scope", ""), stem) and s.get("kind") == "CLIENT" and _from_a_test(s)
                   and ((s.get("attributes") or {}).get("db.system.name") or (s.get("attributes") or {}).get("db.system"))
                   and (s.get("attributes") or {}).get("server.address")]
            if not hit:
                out.append(f"[changes] {rel} uses a database ({db[0]}) and this PR changes it, but no test emitted a database client "
                           f"span from {stem}'s own code: test the changed database path")
            rows.append(f"| `{rel}` | database ({db[0]}) | {'✅ db span from a test' if hit else '❌ none'} |")
        if llm:
            hit = [s for s in spans if _stem_in(s.get("scope", ""), stem) and _from_a_test(s)
                   and ((s.get("attributes") or {}).get("gen_ai.provider.name") or (s.get("attributes") or {}).get("gen_ai.system"))]
            if not hit:
                out.append(f"[changes] {rel} calls an LLM ({llm[0]}) and this PR changes it, but no test emitted a GenAI span from "
                           f"{stem}'s own code: test the changed LLM path")
            rows.append(f"| `{rel}` | LLM ({llm[0]}) | {'✅ GenAI span from a test' if hit else '❌ none'} |")
    report = []
    if rows:
        report = ["### What this PR changed, and the telemetry its tests emitted from it (Research Gate 69619)", "",
                  "| Changed file | Uses | Proven |", "|---|---|---|", *rows, ""]
    return out, report
