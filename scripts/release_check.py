"""release_check: what runs is versioned, recorded and can be rolled back (Client A #19, Research Gate 69646).

Ported 2026-10-31 from client-a/ci-kit-fork 5864225. Boldwright deploys to Google Cloud, so the deploys read are
detect_runtime.DEPLOY's (Cloud Run services and jobs, Cloud Functions, Cloud Build, docker push, terraform apply, helm,
kubectl), and an image named with --tag or --image only as :latest or a branch is refused like a docker push of one.
Every problem starts with [release], so a repo adopting it can exempt it for 14 days like a signal.

Runs inside otel-contract. Two levels, both detected from the repo, never declared:

Code that runs on its own (a scheduled job, a deploy; detect_runtime):
  * CHANGELOG.md exists with an "## Unreleased" section or a "## <version>" section
  * on a pull request (--changed), a change to a runtime file (an entrypoint or a file it imports) also changes
    CHANGELOG.md, or adds a fragment changelog.d/<name>.md (one file per PR, so open PRs never conflict on one shared
    file): what changed in production is written down where a person deciding a rollback looks first

A workflow that deploys (gcloud run deploy, gcloud builds submit, docker push, terraform apply, helm, kubectl ...):
  * it runs only for a release tag: triggered by `push: tags:` (or `release:`) with a semantic version pattern
    (v1.2.3 or <service>/v1.2.3, <service>-v1.2.3), or guarded by `startsWith(github.ref, 'refs/tags/')`; a deploy
    from a branch push or a bare workflow_dispatch is refused, so every deploy is a tagged, recorded build
  * docker push, and an image given to gcloud with --tag or --image, name a version tag, never only :latest or a
    branch name
  * otel-contract.toml [release].rollback_drill names a dated record (ops/manual/ or docs/) of the last rollback
    drill, no older than DRILL_MAX_DAYS, and [release].rollback names how to roll back (the command or runbook)

A systemd service in the repo (detect_runtime, Boldwright 2026-11-04) is deployed to a host, so it is held to the same
rules as a deploying workflow: a tag-triggered (or tag-guarded) workflow starts the services, with `systemctl` in its
`run:` or in a repo script it runs (an ops/deploy.py, say), and [release] names the rollback and a dated drill. A host
deployed by hand or by a script started outside GitHub Actions is refused: ci-kit cannot see that it ran from a tag.
"""
from __future__ import annotations

import datetime
import pathlib
import re
import sys

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import detect_runtime  # noqa: E402

TAG_GLOB = re.compile(r"v\[?0-9|v\*|v\d|\d+\.\*|\*\.\*")
DRILL_MAX_DAYS = 90
GUARD = re.compile(r"startsWith\(\s*github\.ref\s*,\s*'refs/tags/|github\.ref_type\s*==\s*'tag'")
LATEST_ONLY = re.compile(r"\bdocker\s+push\s+\S+:(latest|main|master)\b|\bdocker\s+push\s+[^\s:]+\s*$"
                         r"|--(?:tag|image)[=\s]+\S+:(?:latest|main|master)\b", re.M)


def _on(wf: dict) -> dict:
    on = wf.get("on", wf.get(True, {}))   # YAML 1.1 reads a bare `on:` key as True
    if isinstance(on, str):
        return {on: None}
    if isinstance(on, list):
        return {k: None for k in on}
    return on or {}


def _jobs_with_deploy(wf: dict) -> list[tuple[str, dict, list[str]]]:
    out = []
    for name, job in (wf.get("jobs") or {}).items():
        runs = [str(s.get("run", "")) for s in (job or {}).get("steps", []) or [] if isinstance(s, dict)]
        hits = [r for r in runs if detect_runtime.DEPLOY.search(r)]
        if hits:
            out.append((name, job or {}, hits))
    return out


def _tag_triggered(on: dict) -> bool:
    if "release" in on:
        return True
    push = on.get("push")
    if isinstance(push, dict) and push.get("tags"):
        tags = push["tags"] if isinstance(push["tags"], list) else [push["tags"]]
        return all(TAG_GLOB.search(str(t)) for t in tags)
    return False


def deploy_problems(root: pathlib.Path) -> tuple[list[str], bool]:
    """(problems, deploys) for workflows that deploy."""
    out, deploys = [], False
    wf_dir = root / ".github" / "workflows"
    for wf_path in sorted([*wf_dir.glob("*.yml"), *wf_dir.glob("*.yaml")]) if wf_dir.is_dir() else []:
        wf = yaml.safe_load(wf_path.read_text()) or {}
        on = _on(wf)
        for name, job, hits in _jobs_with_deploy(wf):
            deploys = True
            where = f"[release] {wf_path.name}: job {name}"
            guarded = GUARD.search(str(job.get("if", ""))) or any(
                GUARD.search(str(s.get("if", ""))) for s in job.get("steps", []) or [] if isinstance(s, dict)
                and detect_runtime.DEPLOY.search(str(s.get("run", ""))))
            if not _tag_triggered(on) and not guarded:
                out.append(f"{where} deploys without a release tag: trigger it on `push: tags: ['v*.*.*']` (or "
                           "<service>/v*.*.*), or guard the deploy with `if: startsWith(github.ref, 'refs/tags/')`, so "
                           "every deploy is a tagged build that can be named and rolled back")
            for r in hits:
                if LATEST_ONLY.search(r):
                    out.append(f"{where} pushes an image without a version tag (only :latest, a branch, or no tag): "
                               "push the release version, e.g. :${{ github.ref_name }}")
    return out, deploys


def host_services(entries: dict) -> list[str]:
    """Unit files of the systemd services detect_runtime found (their why reads "<unit>: systemd service")."""
    return sorted({info["why"].rsplit(":", 1)[0] for info in entries.values()
                   if str(info.get("why", "")).endswith(": systemd service")})


def _starts_services(root: pathlib.Path, run: str, cwd: str) -> bool:
    if "systemctl" in run:
        return True
    for m in detect_runtime.PY_FILE.finditer(run):
        f = root / detect_runtime._in_dir(cwd, m["path"])
        if f.is_file() and "systemctl" in f.read_text(errors="ignore"):
            return True
    return False


def host_problems(root: pathlib.Path, entries: dict) -> tuple[list[str], bool]:
    """(problems, hosted): systemd services must be deployed by a tag-triggered workflow ci-kit can read."""
    units = host_services(entries)
    if not units:
        return [], False
    wf_dir = root / ".github" / "workflows"
    for wf_path in sorted([*wf_dir.glob("*.yml"), *wf_dir.glob("*.yaml")]) if wf_dir.is_dir() else []:
        wf = yaml.safe_load(wf_path.read_text()) or {}
        tagged = _tag_triggered(_on(wf))
        for job in (wf.get("jobs") or {}).values():
            if not isinstance(job, dict):
                continue
            job_guard = bool(GUARD.search(str(job.get("if", ""))))
            for step in job.get("steps") or []:
                if not isinstance(step, dict) or not isinstance(step.get("run"), str):
                    continue
                if (tagged or job_guard or GUARD.search(str(step.get("if", "")))) and _starts_services(
                        root, step["run"], str(step.get("working-directory") or ".")):
                    return [], True
    shown = ", ".join(units[:3]) + (f" and {len(units) - 3} more" if len(units) > 3 else "")
    return [f"[release] {shown}: systemd services are deployed to a host, but no tag-triggered workflow deploys them: "
            "start them from a workflow that runs on `push: tags: ['v*.*.*']` (or guards the step with "
            "`if: startsWith(github.ref, 'refs/tags/')`) and runs systemctl, directly or through a repo script, so every "
            "host deploy is a tagged build that can be named and rolled back"], True


def drill_problems(root: pathlib.Path, contract: dict, today: datetime.date) -> list[str]:
    rel = (contract.get("release") or {})
    out = []
    if not str(rel.get("rollback") or "").strip():
        out.append("[release] rollback is missing: say how this service is rolled back (the command, or the runbook path)")
    drill = rel.get("rollback_drill")
    if not drill:
        return out + ["[release] rollback_drill is missing: name the dated record of the last rollback drill (a file "
                      "under ops/manual/ or docs/ whose name starts with its YYYY-MM-DD date)"]
    p = root / str(drill)
    m = re.match(r"(\d{4}-\d{2}-\d{2})", p.name)
    if not p.is_file():
        return out + [f"[release] rollback_drill names {drill}, which does not exist"]
    if not m:
        return out + [f"[release] rollback_drill {drill}: the file name must start with the drill's date (YYYY-MM-DD)"]
    age = (today - datetime.date.fromisoformat(m.group(1))).days
    if age > DRILL_MAX_DAYS:
        out.append(f"[release] the last rollback drill ({m.group(1)}) is {age} days old: drill again, at most every "
                   f"{DRILL_MAX_DAYS} days")
    return out


def is_fragment(path: str) -> bool:
    """A changelog fragment: a non-empty-named .md file directly in changelog.d/ (its README does not count)."""
    parts = path.split("/")
    return (len(parts) == 2 and parts[0] == "changelog.d" and parts[1].endswith(".md") and len(parts[1]) > 3
            and parts[1].lower() != "readme.md")


def changelog_problems(root: pathlib.Path, entries: dict, changed: list[str] | None) -> list[str]:
    cl = root / "CHANGELOG.md"
    if not cl.is_file():
        return ["[release] CHANGELOG.md is missing: code here runs on its own, so what changed in each release is written down "
                "(an \"## Unreleased\" section to start)"]
    text = cl.read_text(errors="ignore")
    if not re.search(r"^##\s+(\[?Unreleased\]?|\[?v?\d+\.\d+\.\d+)", text, re.M | re.I):
        return ["[release] CHANGELOG.md has no \"## Unreleased\" or \"## <version>\" section"]
    if changed is None:
        return []
    runtime = {f for info in entries.values() for f in info["files"]}
    touched = sorted(f for f in changed if f in runtime)
    if touched and "CHANGELOG.md" not in changed and not any(is_fragment(f) for f in changed):
        return [f"[release] this PR changes runtime code ({', '.join(touched[:3])}{' ...' if len(touched) > 3 else ''}) but not "
                "CHANGELOG.md: add a fragment changelog.d/<pr or topic>.md (or a line under ## Unreleased) saying "
                "what changes in production"]
    return []


def problems(root: pathlib.Path, contract: dict, entries: dict, changed: list[str] | None,
             today: datetime.date | None = None) -> list[str]:
    today = today or datetime.date.today()
    out = []
    if entries:
        out += changelog_problems(root, entries, changed)
    dp, deploys = deploy_problems(root)
    hp, hosted = host_problems(root, entries)
    out += dp + hp
    if deploys or hosted:
        out += drill_problems(root, contract, today)
    return out
