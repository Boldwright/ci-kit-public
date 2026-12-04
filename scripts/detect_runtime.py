"""detect_runtime: what in a repo runs on its own, and which of it touches a database or an LLM. (ci-kit, 2026-10-29)

Ported 2026-10-31 from client-a/ci-kit-fork 5864225 (Boldwright/ci-kit #12). Read from the repo itself, never
from its flags: repository flags cannot prove anything, so the gate derives what must be instrumented from the code
and workflows (Research Gate 66591: capture what the code emits in tests; Client A's runs 64966 and 64970 reached the same
finding before the engine framed questions scholarly, so they are not kept here).

Runs on its own (an "entrypoint" that must emit telemetry):
  * a script started by a workflow that is not plain PR/push CI: schedule, workflow_dispatch,
    repository_dispatch, workflow_run, release, deployment. `python path.py`, `python -m pkg.mod`.
  * a workflow step that deploys (az ... create/deploy, docker push, gcloud ... deploy, kubectl apply,
    terraform apply, helm upgrade): the repo runs somewhere, whatever its trigger.
  * a Dockerfile, and the script its CMD or ENTRYPOINT starts.
  * a systemd service unit (`*.service`) in the repo, and the script its ExecStart starts (Boldwright, 2026-11-04,
    obi-trading: 20 units deployed to a host by ops/deploy.py were invisible, so the repo read as running nothing).
    The script is read from the unit's WorkingDirectory, and a host path such as /opt/obi/ops/obi_health.py maps to the
    repo file it was copied from by its longest path suffix that exists in the repo. A unit whose ExecStart is not a
    Python script ci-kit can trace is reported as untraced, like a Dockerfile.
CI ON A TIMER (Boldwright, 2026-10-31): a workflow that also runs on pull_request or push and deploys nothing is the
repo's CI run again on a schedule (ci-kit's own weekly canaries). A script it starts is runtime only when it, or a repo
module it imports, uses a database or an LLM: CI tooling queries neither, and the 2026-10-28 job did.
A workflow that runs on schedule or dispatch with a database or LLM command inline in `run:` (not through an
entrypoint) is reported as untraced: nothing there can emit telemetry.

Uses a database (per entrypoint, over the entrypoint and the repo modules it imports, transitively):
  * an import of a database client (psycopg, asyncpg, sqlalchemy, pymysql, sqlite3, pyodbc, pymssql, redis, pymongo)
  * a string literal whose first word is a database CLI (psql, pg_dump, pg_restore, sqlcmd, mysql, mongosh,
    redis-cli, sqlite3): how the 2026-10-28 job hid from an import-only scan
  * a connection string (postgres://, mysql://, mongodb://, Server=...;Database=)
Calls an LLM: an import of an LLM client, or a literal naming a known LLM API host.
Comments and docstrings never count: only imports and string literals in code.

WORKING DIRECTORY (Boldwright/ci-kit, 2026-11-01): `python path.py` in a `run:` is read from the directory the step
runs in, the way the runner reads it: the step's `working-directory`, else its job's `defaults.run.working-directory`,
else the workflow's, else the workspace, with `..` normalised, and mapped through the job's actions/checkout `path`
when it checks the repo out below the workspace. n8n-platform's terraform.yml runs
`python3 ../../tools/plan_cost.py` from infra/terraform, which is tools/plan_cost.py, not a missing file (Research Gate
66591: derive what runs from the repo as it runs, never from a guess). `python -m pkg.mod` is looked up from the same
directory. A path that leaves the repo is reported as not in the repo, even when a file of that name exists outside it.
"""
from __future__ import annotations

import ast
import pathlib
import posixpath
import re

import yaml

RUNTIME_TRIGGERS = {"schedule", "workflow_dispatch", "repository_dispatch", "workflow_run", "release",
                    "deployment", "deployment_status"}
CI_TRIGGERS = {"pull_request", "pull_request_target", "push", "merge_group"}
# Boldwright deploys to Google Cloud: Cloud Run services and jobs, Cloud Functions, App Engine, and images pushed for them.
DEPLOY = re.compile(r"\baz\s+(?:webapp|functionapp|containerapp|staticwebapp|deployment|vm\s+run-command)\b"
                    r"|\bdocker\s+push\b|\bgcloud\s+(?:run|functions|app)\s+deploy\b"
                    r"|\bgcloud\s+run\s+(?:jobs\s+(?:deploy|create|update|execute)|services\s+(?:update|replace))\b"
                    r"|\bgcloud\s+builds\s+submit\b|\bkubectl\s+apply\b"
                    r"|\bterraform\s+apply\b|\bhelm\s+(?:upgrade|install)\b")
PY_FILE = re.compile(r"\bpython3?(?:\.\d+)?\s+(?:-[A-Za-z]+\s+)*(?P<path>[\w./-]+\.py)\b")
PY_MOD = re.compile(r"\bpython3?(?:\.\d+)?\s+(?:-[A-Za-z]+\s+)*-m\s+(?P<mod>[\w.]+)")
DB_CLIS = frozenset({"psql", "pg_dump", "pg_restore", "sqlcmd", "mysql", "mongosh", "redis-cli", "sqlite3"})
DB_CLI_IN_SHELL = re.compile(r"(?<![\w./-])(?:psql|pg_dump|pg_restore|sqlcmd|mysql|mongosh|redis-cli)(?![\w-])")
DB_URL = re.compile(r"\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?)://|Server=[^;\"']+;\s*Database=", re.I)
DB_MODULES = {"psycopg", "psycopg2", "asyncpg", "sqlalchemy", "pymysql", "sqlite3", "pyodbc", "pymssql",
              "redis", "pymongo"}
LLM_MODULES = {"anthropic", "openai", "litellm", "cohere", "mistralai", "vertexai", "google.genai",
               "google.generativeai"}
LLM_HOST = re.compile(r"api\.anthropic\.com|api\.openai\.com|\.openai\.azure\.com|generativelanguage\.googleapis\.com")
SKIP = {".git", ".venv", "venv", "node_modules", "tests", "test", "__pycache__", ".perf-base"}


def _triggers(wf: dict) -> set[str]:
    on = wf.get("on", wf.get(True))      # YAML 1.1 reads a bare `on:` key as True
    if isinstance(on, str):
        return {on}
    if isinstance(on, list):
        return set(on)
    return set(on or {})


def _default_dir(block) -> str | None:
    """The `defaults.run.working-directory` of a workflow or job, or None when it sets none."""
    run = ((block or {}).get("defaults") or {}).get("run") if isinstance(block, dict) else None
    wd = run.get("working-directory") if isinstance(run, dict) else None
    return wd if isinstance(wd, str) and wd.strip() else None


def _checkout_path(job: dict) -> str:
    """Where the job checks out this repository, relative to the workspace: the `path` of its first actions/checkout
    step that checks out this repository (no `repository`, or `${{ github.repository }}`), else the workspace itself."""
    for step in job.get("steps") or []:
        if not isinstance(step, dict) or not str(step.get("uses", "")).startswith("actions/checkout@"):
            continue
        w = step.get("with") or {}
        if str(w.get("repository") or "${{ github.repository }}").replace(" ", "") != "${{github.repository}}":
            continue
        return posixpath.normpath(str(w.get("path") or ".").removeprefix("./"))
    return "."


def _run_blocks(wf: dict) -> list[tuple[str, str]]:
    """(run text, directory it runs in) for every step, relative to the repo root: the step's working-directory, else
    the job's default, else the workflow's default, else the workspace; the runner reads each from the workspace, so
    it is mapped through the job's checkout path (ci-kit's performance job checks itself out at kit/)."""
    out = []
    top = _default_dir(wf)
    for job in (wf.get("jobs") or {}).values():
        if not isinstance(job, dict):
            continue
        job_dir = _default_dir(job) or top
        checkout = _checkout_path(job)
        for step in job.get("steps") or []:
            if isinstance(step, dict) and isinstance(step.get("run"), str):
                wd = step.get("working-directory")
                wd = wd if isinstance(wd, str) and wd.strip() else job_dir or "."
                out.append((step["run"], posixpath.relpath(_in_dir(".", wd), checkout)))
    return out


def _in_dir(cwd: str, path: str) -> str:
    """path as the runner reads it from cwd, relative to the repo root with `..` and `.` normalised. A path that leaves
    the repo keeps its leading `../` and an absolute path stays absolute, so detect() reports either as not in the repo."""
    if path.startswith("/"):
        return path
    return posixpath.normpath(posixpath.join(cwd.strip().removeprefix("./") or ".", path))


def _module_path(root: pathlib.Path, mod: str, near: pathlib.Path | None) -> pathlib.Path | None:
    parts = mod.split(".")
    bases = [root] + ([near.parent] if near else [])
    for base in bases:
        for cand in (base.joinpath(*parts).with_suffix(".py"), base.joinpath(*parts, "__init__.py")):
            if cand.is_file():
                return cand
    return None


def _imports(tree: ast.AST) -> list[str]:
    mods = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods.append(node.module)
    return mods


def _code_strings(tree: ast.AST) -> list[str]:
    """String literals in code, leaving out docstrings and the members of set literals: a set of names (this file's
    DB_CLIS, a lookup table) is never a command or an argv, and read as one it made every change to this file
    "run sqlite3" (found 2026-10-31 porting change_signals)."""
    docs = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            body = getattr(node, "body", [])
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
                docs.add(id(body[0].value))
        if isinstance(node, ast.Set):
            docs.update(id(e) for e in node.elts)
    return [n.value for n in ast.walk(tree)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs]


def _uses(tree: ast.AST) -> tuple[list[str], list[str]]:
    """(database evidence, llm evidence) found in one parsed file."""
    db, llm = [], []
    for mod in _imports(tree):
        top = mod.split(".")[0]
        if top in DB_MODULES:
            db.append(f"imports {mod}")
        if mod in LLM_MODULES or top in LLM_MODULES:
            llm.append(f"imports {mod}")
    for s in _code_strings(tree):
        words = s.split()
        if words and pathlib.PurePath(words[0]).name in DB_CLIS:
            db.append(f"runs {words[0]}")
        if DB_URL.search(s):
            db.append("connection string")
        if LLM_HOST.search(s):
            llm.append("LLM API host")
    return db, llm


def closure(root: pathlib.Path, entry: pathlib.Path) -> list[pathlib.Path]:
    """The entrypoint and every repo module it imports, transitively."""
    seen, todo = [], [entry]
    while todo:
        f = todo.pop()
        if f in seen or not f.is_file():
            continue
        seen.append(f)
        try:
            tree = ast.parse(f.read_text())
        except SyntaxError:
            continue
        for mod in _imports(tree):
            p = _module_path(root, mod, f)
            if p and p not in seen:
                todo.append(p)
    return seen


def _unit_settings(text: str) -> dict[str, list[str]]:
    """Key -> values of a systemd unit file's [Service] section, with continuation lines joined."""
    out: dict[str, list[str]] = {}
    section, buf = None, ""
    for raw in text.splitlines():
        line = buf + raw.strip()
        if line.endswith("\\"):
            buf = line[:-1] + " "
            continue
        buf = ""
        if not line or line.startswith(("#", ";")):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1]
            continue
        if section == "Service" and "=" in line:
            k, v = line.split("=", 1)
            out.setdefault(k.strip(), []).append(v.strip())
    return out


def _repo_file_for_host_path(root: pathlib.Path, host_path: str) -> str | None:
    """The repo file a deployed host path was copied from: its longest path suffix that is a file in the repo."""
    parts = [p for p in posixpath.normpath(host_path).split("/") if p and p != "."]
    for i in range(len(parts)):
        rel = "/".join(parts[i:])
        if (root / rel).is_file() and not SKIP.intersection(parts[i:-1]):
            return rel
    return None


def _systemd_entrypoints(root: pathlib.Path) -> tuple[dict[str, str], list[str]]:
    """({repo path: why}, untraced) for every *.service unit in the repo (see the module docstring)."""
    entries, untraced = {}, []
    for unit in sorted(p for p in root.rglob("*.service") if p.is_file()
                       and not SKIP.intersection(p.relative_to(root).parts)):
        name = str(unit.relative_to(root))
        cfg = _unit_settings(unit.read_text(errors="replace"))
        starts = [c.lstrip("-@+!:") for c in cfg.get("ExecStart", []) if c.strip()]
        if not starts:
            continue        # a drop-in or a unit that starts nothing of its own
        wd = (cfg.get("WorkingDirectory") or ["/"])[-1].lstrip("-")
        found = False
        for cmd in starts:
            for m in PY_FILE.finditer(cmd):
                rel = _repo_file_for_host_path(root, posixpath.join(wd, m["path"]))
                if rel:
                    entries.setdefault(rel, f"{name}: systemd service")
                else:
                    untraced.append(f"{name}: systemd service starts {m['path']}, which is not in the repo")
                found = True
            for m in PY_MOD.finditer(cmd):
                rel = _repo_file_for_host_path(root, posixpath.join(wd, *m["mod"].split(".")) + ".py")
                if rel:
                    entries.setdefault(rel, f"{name}: systemd service")
                    found = True
        if not found:
            untraced.append(f"{name}: systemd service whose ExecStart is not a Python script ci-kit can trace")
    return entries, untraced


def detect(root: pathlib.Path) -> dict:
    """{"entrypoints": {path: {"why", "files", "db", "llm"}}, "untraced": [...], "notes": [...], "ci": [...]}"""
    entries: dict[str, str] = {}
    untraced, notes = [], []
    ci_timer: set[str] = set()      # started only by CI that also runs on a timer (see CI ON A TIMER)
    elsewhere: set[str] = set()     # started by something that is not CI
    ci: list[str] = []
    wf_dir = root / ".github" / "workflows"
    for wf_path in sorted([*wf_dir.glob("*.yml"), *wf_dir.glob("*.yaml")]) if wf_dir.is_dir() else []:
        wf = yaml.safe_load(wf_path.read_text()) or {}
        blocks = _run_blocks(wf)
        runs = [r for r, _ in blocks]
        trig = _triggers(wf) & RUNTIME_TRIGGERS
        deploys = [r for r in runs if DEPLOY.search(r)]
        if not trig and not deploys:
            continue
        why = f"{wf_path.name}: " + (f"runs on {', '.join(sorted(trig))}" if trig else "deploys")
        timer = bool(_triggers(wf) & CI_TRIGGERS) and not deploys
        started = []
        for r, cwd in blocks:
            started += [_in_dir(cwd, m["path"]) for m in PY_FILE.finditer(r)]
            for m in PY_MOD.finditer(r):
                base = _in_dir(cwd, ".")
                p = _module_path(root / base, m["mod"], None)
                if p and p.resolve().is_relative_to(root.resolve()):
                    started.append(str(p.resolve().relative_to(root.resolve())))
            if DB_CLI_IN_SHELL.search(r) or DB_URL.search(r):
                untraced.append(f"{wf_path.name}: a database command runs inline in `run:`, where nothing can emit telemetry")
            if LLM_HOST.search(r):
                untraced.append(f"{wf_path.name}: an LLM API is called inline in `run:`, where nothing can emit telemetry")
        for rel in started:
            entries.setdefault(rel, why)
            (ci_timer if timer else elsewhere).add(rel)
        if deploys:
            notes.append(f"{wf_path.name} deploys")
    for df in sorted(p for p in root.rglob("Dockerfile*") if not SKIP.intersection(p.relative_to(root).parts)):
        found = False
        for line in df.read_text().splitlines():
            if re.match(r"\s*(CMD|ENTRYPOINT)\b", line):
                for m in PY_FILE.finditer(line.replace('"', " ").replace(",", " ")):
                    entries.setdefault(m["path"], f"{df.relative_to(root)}: container entrypoint")
                    elsewhere.add(m["path"])
                    found = True
        if not found:
            untraced.append(f"{df.relative_to(root)}: container whose entrypoint is not a Python script ci-kit can trace")
    units, unit_untraced = _systemd_entrypoints(root)
    for rel, why in units.items():
        entries.setdefault(rel, why)
        elsewhere.add(rel)
    untraced += unit_untraced
    if notes and not entries:
        untraced += [f"{n}, but no traced entrypoint was found: start the deployed code from a Python script or a "
                     "Dockerfile ci-kit can trace" for n in notes]
    out = {}
    for rel, why in sorted(entries.items()):
        path = root / rel
        if rel == ".." or rel.startswith(("/", "../")) or not path.is_file():
            untraced.append(f"{why} starts {rel}, which is not in the repo")
            continue
        files = closure(root, path)
        db, llm = [], []
        for f in files:
            try:
                d, l = _uses(ast.parse(f.read_text()))
            except SyntaxError:
                continue
            db += [f"{f.relative_to(root)} {e}" for e in d]
            llm += [f"{f.relative_to(root)} {e}" for e in l]
        if rel in ci_timer and rel not in elsewhere and not db and not llm:
            ci.append(f"{rel}: CI that also runs on a timer ({why}), touching no database or LLM")
            continue
        out[rel] = {"why": why, "files": [str(f.relative_to(root)) for f in files], "db": db, "llm": llm}
    return {"entrypoints": out, "untraced": untraced, "notes": notes, "ci": ci}


if __name__ == "__main__":
    import json
    import sys
    print(json.dumps(detect(pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()), indent=1))
