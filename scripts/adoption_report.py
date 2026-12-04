"""adoption_report: every requirement a repo owes ci-kit, each with one status, detected from the repo. (ci-kit #58)

A re-pin plan written from memory left out performance, the per-service plans and UX on 2026-11-01. This report lists,
for the repo it runs in, every requirement in the parity brief with one status and its evidence:

  * met: the detector or check that enforces it found nothing wrong, and it measured something
  * exempted: a tracked [[exemptions]] entry covers it, shown with its issue and expiry
  * not met: what is missing, in the words the blocking check prints
  * not applicable: only with the evidence of the scan that found nothing in scope

Research Gate 75419: no study measures vacuous passes or compares detection with self-declaration, and practitioner
designs refuse a pass from empty evidence, so the rules here are engineering rules, written down:
  * VACUOUS IS NOT MET. A performance check whose capture holds no span from the code that runs measured nothing, and a
    UX floor that scored no page while the repo serves screens checked nothing: both are not met, never met.
  * SCREENS ARE DETECTED, never declared: HTML files, web frameworks (Python imports, package.json dependencies), n8n
    workflow exports whose Respond to Webhook node answers with HTML or a text/html Content-Type, and HTML published to
    Google Cloud Storage by a GitHub workflow or an n8n HTTP Request node. Each needs the UX floor, real-user monitoring
    ([signals.web_rum]) and a synthetic check (a google_monitoring_uptime_check_config that names its path).
  * SERVICES are what the repo runs: detect_runtime entrypoints, deploy targets in workflows (gcloud run, run jobs,
    functions, docker push) and Terraform Cloud Run, Cloud Functions, Compute Engine, Cloud SQL and GKE resources. Each
    is listed with its SLO, performance budget, release tag, rollback and cost budget, or what is missing.
  * CHECKS RUN IN CI (security, pr-summary, fix-proof, socket, skips, n8n-expressions, planned-tests, merge-gate) are met
    only when wired to Boldwright/ci-kit in the repo's workflows and seen passing on the commit (--checks, or the GitHub
    check runs of GITHUB_SHA when GH_TOKEN is set). Wired but never seen passing is not met.
The rules themselves are not reimplemented: the OpenTelemetry contract's problems (check_otel_contract.check, which runs
the SLO, infrastructure, cost, RBAC, release, LLM gate and UX checks), check_merge_gate's required set and its `if:`
rule, check_test_descriptions and detect_runtime decide; this file routes their problems to requirements.

It is a report, not a gate: it exits 0 unless it cannot run (no such directory).

    python adoption_report.py [--root DIR] [--capture FILE] [--junit FILE] [--proofs FILE] [--checks FILE] [--json]

Requirement numbers 4, 5, 6, 7, 9 and 11 are the parity brief's (quoted in ci-kit #58); the others follow README order
and must be checked against the brief (claude/client-a-ci-kit-parity-gap-table-2026-10-30.md).
"""
from __future__ import annotations

import datetime
import json
import os
import pathlib
import re
import sys
import tomllib
import urllib.request

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import check_merge_gate as cmg  # noqa: E402
import check_otel_contract as occ  # noqa: E402
import check_test_descriptions as ctd  # noqa: E402
import cost_review  # noqa: E402
import detect_runtime  # noqa: E402
import gcp_terraform as tf  # noqa: E402
import infra_metrics  # noqa: E402
import release_check  # noqa: E402
import slo_check  # noqa: E402

MET, EXEMPTED, NOT_MET, NA = "met", "exempted", "not met", "not applicable"
MARK = {MET: "✅", EXEMPTED: "⚠️", NOT_MET: "❌", NA: "➖"}
# (id, requirement, what enforces it)
REQUIREMENTS = [
    ("1", "Every test has a plain-English description", "descriptions"),
    ("2", "Security scans (secrets, code, dependencies, CI configuration)", "security"),
    ("3", "OpenTelemetry contract: signals proven by tests, Collector route, ids only, test clients", "otel-contract"),
    ("4", "Performance testing of the code that runs", "performance"),
    ("5", "An SLO with burn-rate alerts for every service", "otel-contract [slo]"),
    ("6", "Infrastructure metrics covered for every service", "otel-contract [infra]"),
    ("7", "Release tag, CHANGELOG and rollback for every service", "otel-contract [release]"),
    ("8", "Least-privilege IAM, declared grants (RBAC)", "otel-contract [iam], [rbac]"),
    ("9", "Cost budget, cost alerts and cost labels", "otel-contract [cost], [labels]"),
    ("10", "PR summary, cited research and the technical report", "pr-summary"),
    ("11", "UX floor for every screen", "otel-contract [ux]"),
    ("11-rum", "Real-user monitoring for every screen", "otel-contract [signals.web_rum]"),
    ("11-synthetic", "A synthetic check for every screen", "Terraform uptime check"),
    ("12", "LLM output gate and GenAI telemetry", "otel-contract [signals.llm_gate], [signals.genai]"),
    ("13", "merge-gate requires the fixed set and runs after failures", "merge-gate"),
    ("x1", "A Fixes #n pull request proves its fix", "fix-proof"),
    ("x2", "Socket's pull-request dependency check", "socket"),
    ("x3", "Every skipped test is tracked and expires", "skips"),
    ("x4", "Planned tests are checked weekly", "planned-tests"),
    ("x5", "Every n8n expression parses the way n8n parses it", "n8n-expressions"),
]
TITLE = {r: t for r, t, _ in REQUIREMENTS}
# Problems from check_otel_contract.check, by their prefix. Anything else belongs to the contract itself (3).
ROUTES = (("[slo]", "5"), ("[infra]", "6"), ("[release]", "7"), ("[iam]", "8"), ("[rbac]", "8"), ("[cost]", "9"),
          ("[labels]", "9"), ("[ux]", "11"), ("[signals.web_rum]", "11-rum"), ("required signal [signals.web_rum]", "11-rum"),
          ("[repo] serves_pages", "11-rum"), ("[signals.llm_gate]", "12"), ("[signals.genai]", "12"),
          ("required signal [signals.genai]", "12"), ("[repo] calls_llm", "12"))
# Exemption signals, by requirement (an unlisted signal is the contract's own, 3).
EXEMPT_ROUTES = {"slo": "5", "infra": "6", "release": "7", "iam": "8", "rbac": "8", "cost": "9", "labels": "9",
                 "ux": "11", "web_rum": "11-rum", "llm_gate": "12", "genai": "12"}
# Checks that only CI can run: met when wired and seen passing on the commit.
CI_CHECKS = {"2": "security", "10": "pr-summary", "x1": "fix-proof", "x2": "socket", "x3": "skips", "x4": "planned-tests",
             "x5": "n8n-expressions"}
KIT_ACTION = re.compile(r"^Boldwright/ci-kit@", re.I)
SKIP = {".git", ".venv", "venv", "node_modules", "tests", "test", "__pycache__", ".terraform", ".perf-base"}

# ── screens: detected, never declared ────────────────────────────────────────────────────────────────────────────
PY_WEB = re.compile(r"^\s*(?:import|from)\s+(flask|django|streamlit|gradio|starlette\.templating|fastapi\.templating|"
                    r"fastapi\.responses\s+import\s+HTMLResponse|jinja2)\b", re.M)
JS_WEB = re.compile(r'"(next|react-dom|vue|svelte|@sveltejs/kit|astro|nuxt|@remix-run/react|gatsby|@angular/core)"\s*:')
HTML_BODY = re.compile(r"<\s*(?:!doctype\s+html|html)\b", re.I)
GCS_HTML_RUN = re.compile(r"\b(?:gsutil|gcloud\s+storage)\b[^\n]*(?:\.html\b|text/html)[^\n]*\bgs://|"
                          r"\b(?:gsutil|gcloud\s+storage)\b[^\n]*\bgs://[^\n]*(?:\.html\b|text/html)", re.I)
GCS_HOST = re.compile(r"storage\.googleapis\.com/upload/", re.I)
UPTIME_KINDS = ("google_monitoring_uptime_check_config",)
# Services: Terraform kinds that run or hold a service (slo_check's runtime kinds plus Cloud SQL and GKE).
SERVICE_KINDS = (*slo_check.RUNTIME_KINDS, "google_sql_database_instance", "google_container_cluster")
DEPLOY_NAME = re.compile(r"\bgcloud\s+run\s+(?:jobs\s+(?:deploy|create|update)|deploy|services\s+(?:update|replace))\s+([\w.-]+)"
                         r"|\bgcloud\s+functions\s+deploy\s+([\w.-]+)|\bdocker\s+push\s+([^\s:]+)")
# A latency or duration metric type (request_latencies, a job duration metric), never the HCL `duration = "300s"` of a
# condition, which every alert policy has.
LATENCY = re.compile(r"(?:googleapis\.com|custom|workload)/[\w/.]*(?:latenc|duration)", re.I)


def _files(root: pathlib.Path, pattern: str):
    return sorted(p for p in root.glob(pattern) if p.is_file() and not SKIP.intersection(p.relative_to(root).parts))


def _rel(root: pathlib.Path, p: pathlib.Path) -> str:
    return p.relative_to(root).as_posix()


def _workflows(root: pathlib.Path) -> list[tuple[str, dict]]:
    d = root / ".github" / "workflows"
    out = []
    for f in sorted([*d.glob("*.yml"), *d.glob("*.yaml")]) if d.is_dir() else []:
        try:
            out.append((f.name, yaml.safe_load(f.read_text()) or {}))
        except yaml.YAMLError:
            continue
    return out


def _n8n_exports(root: pathlib.Path) -> list[tuple[str, dict]]:
    out = []
    for f in _files(root, "**/*.json"):
        try:
            wf = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(wf, dict) and isinstance(wf.get("nodes"), list) and "connections" in wf:
            out.append((_rel(root, f), wf))
    return out


def _header_values(params: dict, name: str) -> list[str]:
    """Values of a named header in an n8n node's options (Respond to Webhook) or headerParameters (HTTP Request)."""
    found = []
    for holder in ((params.get("options") or {}).get("responseHeaders") or {}, params.get("headerParameters") or {}):
        for e in (holder.get("entries") or holder.get("parameters") or []) if isinstance(holder, dict) else []:
            if isinstance(e, dict) and str(e.get("name", "")).lower() == name.lower():
                found.append(str(e.get("value", "")))
    return found


def _serves_html(node: dict) -> bool:
    """A Respond to Webhook node that answers with an HTML body or a text/html Content-Type."""
    if not str(node.get("type", "")).endswith("respondToWebhook"):
        return False
    p = node.get("parameters") or {}
    if any("text/html" in v.lower() for v in _header_values(p, "Content-Type")):
        return True
    return p.get("respondWith") in ("text", None) and bool(HTML_BODY.search(str(p.get("responseBody", ""))))


def _publishes_html(node: dict) -> bool:
    """An HTTP Request or Cloud Storage node that writes an .html object or text/html content to Cloud Storage."""
    t = str(node.get("type", ""))
    p = node.get("parameters") or {}
    if t.endswith("httpRequest") and GCS_HOST.search(str(p.get("url", ""))):
        url = str(p.get("url", ""))
        return bool(re.search(r"\.html\b", url)) or any("text/html" in v.lower() for v in _header_values(p, "Content-Type"))
    if "googleCloudStorage" in t:
        return bool(re.search(r"\.html\b|text/html", json.dumps(p), re.I))
    return False


def _webhook_paths(wf: dict) -> list[str]:
    return [str((n.get("parameters") or {}).get("path")) for n in wf.get("nodes") or []
            if str(n.get("type", "")).endswith(".webhook") and (n.get("parameters") or {}).get("path")]


def detect_screens(root: pathlib.Path, exports: list | None = None) -> tuple[list[dict], dict]:
    """([{where, kind, probe}], what was scanned). probe is the path a synthetic check must name, when one is known."""
    screens, scanned = [], {}
    pages = [p for g in occ.PAGE_GLOBS for p in _files(root, g)]
    scanned["page files"] = len(pages)
    screens += [{"where": _rel(root, p), "kind": "page file", "probe": None} for p in pages]
    py = [p for p in _files(root, "**/*.py") if PY_WEB.search(p.read_text(errors="ignore"))]
    scanned["Python files with a web framework"] = len(py)
    screens += [{"where": _rel(root, p), "kind": f"web framework ({PY_WEB.search(p.read_text(errors='ignore')).group(1)})",
                 "probe": None} for p in py]
    for pkg in _files(root, "**/package.json"):
        m = JS_WEB.search(pkg.read_text(errors="ignore"))
        if m:
            screens.append({"where": _rel(root, pkg), "kind": f"web framework ({m.group(1)})", "probe": None})
    exports = _n8n_exports(root) if exports is None else exports
    scanned["n8n workflow exports"] = len(exports)
    for rel, wf in exports:
        paths = _webhook_paths(wf)
        for n in wf.get("nodes") or []:
            if _serves_html(n):
                screens.append({"where": f"{rel} ({n.get('name')})", "kind": "n8n webhook answering with HTML",
                                "probe": paths[0] if len(paths) == 1 else (paths or [None])[0]})
            elif _publishes_html(n):
                obj = re.search(r"name=([^&\s\"]+\.html)", str((n.get("parameters") or {}).get("url", "")))
                screens.append({"where": f"{rel} ({n.get('name')})", "kind": "n8n workflow publishing HTML to Cloud Storage",
                                "probe": urllib.request.unquote(obj.group(1)) if obj else None})
    for name, wf in _workflows(root):
        for r, _cwd in detect_runtime._run_blocks(wf):
            for line in r.splitlines():
                if GCS_HTML_RUN.search(line):
                    screens.append({"where": f".github/workflows/{name}", "kind": "workflow publishing HTML to Cloud Storage",
                                    "probe": None})
    return screens, scanned


# ── what the repo's workflows wire to ci-kit ────────────────────────────────────────────────────────────────────
def kit_jobs(root: pathlib.Path) -> dict[str, list[dict]]:
    """{check: [{workflow, job, name, needs, if, triggers}]} for every job with a Boldwright/ci-kit step."""
    out: dict[str, list[dict]] = {}
    for wf_name, wf in _workflows(root):
        for job_id, job in (wf.get("jobs") or {}).items():
            if not isinstance(job, dict):
                continue
            for step in job.get("steps") or []:
                if isinstance(step, dict) and KIT_ACTION.match(str(step.get("uses", ""))):
                    check = str((step.get("with") or {}).get("check", ""))
                    needs = job.get("needs") or []
                    out.setdefault(check, []).append({
                        "workflow": wf_name, "job": job_id, "name": str(job.get("name") or job_id),
                        "needs": [needs] if isinstance(needs, str) else list(needs),
                        "triggers": sorted(map(str, detect_runtime._triggers(wf)))})
    return out


def check_runs_from_api(repo: str, sha: str, token: str, api: str = "https://api.github.com") -> dict[str, str]:
    """{check run name: conclusion} for a commit, read with the job token (checks: read). Read only."""
    out, page = {}, 1
    while True:
        req = urllib.request.Request(f"{api}/repos/{repo}/commits/{sha}/check-runs?per_page=100&page={page}",  # nosemgrep: dynamic-urllib-use-detected -- fixed GitHub API host
                                     headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(req, timeout=30) as r:  # nosec B310 -- https GitHub API only  # nosemgrep: dynamic-urllib-use-detected
            batch = json.load(r).get("check_runs") or []
        for c in batch:
            out.setdefault(c.get("name"), c.get("conclusion") or c.get("status"))
        if len(batch) < 100:
            return out
        page += 1


def issue_lookup_from_api(repo: str, token: str, api: str = "https://api.github.com"):
    """lookup(signal) -> {number, state, url} or None: the exemption's tracking issue, found by check_otel_contract's
    marker. Read only: unlike the contract's tracker, it never opens an issue."""
    cache: list[dict] | None = None

    def lookup(signal: str) -> dict | None:
        nonlocal cache
        if cache is None:
            cache, page = [], 1
            while True:
                req = urllib.request.Request(f"{api}/repos/{repo}/issues?state=all&per_page=100&page={page}",  # nosemgrep: dynamic-urllib-use-detected -- fixed GitHub API host
                                             headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"})
                with urllib.request.urlopen(req, timeout=30) as r:  # nosec B310 -- https GitHub API only  # nosemgrep: dynamic-urllib-use-detected
                    batch = json.load(r)
                cache += [i for i in batch if "pull_request" not in i]
                if len(batch) < 100:
                    break
                page += 1
        hits = [i for i in cache if occ.exemption_marker(signal) in (i.get("body") or "")]
        hits.sort(key=lambda i: (i.get("state") != "open", i["number"]))
        return {"number": hits[0]["number"], "state": hits[0]["state"], "url": hits[0]["html_url"]} if hits else None
    return lookup


# ── the report ──────────────────────────────────────────────────────────────────────────────────────────────────
def _route(problem: str) -> str:
    return next((req for prefix, req in ROUTES if problem.startswith(prefix)), "3")


def _row(req: str, status: str, evidence: list[str], missing: list[str] | None = None, exemptions: list[dict] | None = None):
    """One requirement's row. Not applicable is only ever said with the evidence of what was scanned (Research Gate 75419:
    an empty evidence set never passes), so one without evidence is reported not met."""
    if status == NA and not [e for e in evidence if str(e).strip()]:
        status, missing = NOT_MET, ["reported not applicable with no evidence of what was scanned, so it is not shown as such"]
    return {"kind": "requirement", "id": req, "requirement": TITLE[req],
            "enforced_by": next(c for r, _, c in REQUIREMENTS if r == req),
            "status": status, "evidence": evidence, "missing": missing or [], "exemptions": exemptions or []}


def _ci_check(req: str, check: str, jobs: dict, results: dict | None, sha: str) -> dict:
    wired = jobs.get(check) or []
    if not wired:
        return _row(req, NOT_MET, [], [f"no job in .github/workflows runs Boldwright/ci-kit with `check: {check}`"])
    where = ", ".join(f"{j['workflow']} job `{j['job']}`" for j in wired)
    if results is None:
        return _row(req, NOT_MET, [f"wired: {where}"], [f"no check results were read, so `{check}` was never seen passing "
                                                         "(pass --checks, or set GH_TOKEN and GITHUB_SHA)"])
    seen = {j["name"]: results.get(j["name"]) for j in wired if j["name"] in results}
    on = f" on {sha[:7]}" if sha else ""
    if any(v == "success" for v in seen.values()):
        return _row(req, MET, [f"wired: {where}; passed{on}"])
    if check == "planned-tests" and all(v == "skipped" for v in seen.values()) and seen:
        return _row(req, NOT_MET, [f"wired: {where}"], [f"`{check}` was skipped{on}: it runs on its weekly schedule, so read "
                                                        "the last scheduled run's result"])
    if seen:
        return _row(req, NOT_MET, [f"wired: {where}"], [f"`{check}` {', '.join(sorted({str(v) for v in seen.values()}))}{on}"])
    return _row(req, NOT_MET, [f"wired: {where}"], [f"`{check}` did not run{on}"])


def services(root: pathlib.Path, contract: dict, found: dict, resources: list, problems: list[str], cap: dict | None,
             today: datetime.date) -> list[dict]:
    """Every service the repo runs, with its SLO, performance budget, release tag, rollback and cost budget."""
    slos = contract.get("slo") or []
    rel_cfg = contract.get("release") or {}
    dep_problems, _ = release_check.deploy_problems(root)
    drill = release_check.drill_problems(root, contract, today)
    cost = [p for p in problems if p.startswith("[cost]")]
    budgets = (contract.get("cost") or {}).get("budget") or []
    policies = [r for r in resources if r.kind == "google_monitoring_alert_policy"]
    out: list[dict] = []

    def slo_for(names: list[str]) -> tuple[str | None, dict | None]:
        s = next((s for s in slos if s.get("service") in names), None)
        if not s:
            return f"no [[slo]] names {names[0]}", None
        bad = [p for p in problems if p.startswith(f"[slo] {s.get('service')} (")]
        return (bad[0] if bad else None), s

    def release_for(wfs: list[str]) -> str | None:
        bad = [p for p in dep_problems if any(p.startswith(f"[release] {w}:") for w in wfs)]
        return bad[0] if bad else None

    rollback_missing = drill[0] if drill else None
    budget_missing = (cost[0] if cost else None) if budgets else "no [[cost.budget]] in otel-contract.toml"
    budget_ok = ", ".join(str(b.get("project")) for b in budgets)

    def add(name, kind, where, names, wfs, perf_missing, release_ok, deployed=True):
        slo_missing, s = slo_for(names)
        rel_missing = release_for(wfs) if deployed else None
        fields = {
            "slo": ("missing: " + slo_missing) if slo_missing else f"{s['sli']} ≥ {s.get('objective')}% over {s.get('window_days')} days",
            "performance budget": ("missing: " + perf_missing) if perf_missing else "✅",
            "release tag": ("missing: " + rel_missing) if rel_missing else release_ok,
            "rollback": ("missing: " + rollback_missing) if rollback_missing and deployed else (
                str(rel_cfg.get("rollback")) if rel_cfg.get("rollback") else "not deployed: nothing to roll back"),
            "cost budget": ("missing: " + budget_missing) if budget_missing else f"budget for {budget_ok}",
        }
        missing = [f"{k}: {v[len('missing: '):]}" for k, v in fields.items() if v.startswith("missing: ")]
        out.append({"kind": "service", "service": name, "what": kind, "where": where, **fields,
                    "status": NOT_MET if missing else MET, "missing": missing})

    host_bad, _ = release_check.host_problems(root, found["entrypoints"])
    for rel, info in found["entrypoints"].items():
        wf = info["why"].split(":", 1)[0]
        if info["why"].endswith(": systemd service"):
            add(rel, "systemd service", info["why"], [pathlib.PurePath(rel).stem, rel], [], None if any(
                s for s in (cap or {}).get("spans", []) if occ._scope_in(s.get("scope", ""), {pathlib.PurePath(rel).stem}))
                else ("no span from its own code in the capture, so the performance check compares nothing" if cap
                      else "no telemetry capture, so the performance check measured nothing"),
                ("missing: " + host_bad[0][len("[release] "):]) if host_bad else "tag-triggered host deploy")
            continue
        deploys = wf in {n.split(" ")[0] for n in found["notes"]}
        own = [s for s in (cap or {}).get("spans", []) if occ._scope_in(s.get("scope", ""), {pathlib.PurePath(rel).stem})]
        perf = None if own else ("no span from its own code in the capture, so the performance check compares nothing"
                                 if cap else "no telemetry capture, so the performance check measured nothing")
        add(rel, "script that runs on its own", info["why"], [pathlib.PurePath(rel).stem, rel], [wf], perf,
            "tag-triggered deploy" if deploys else "not deployed: runs from the repo in GitHub Actions", deploys)
    for wf_name, wf in _workflows(root):
        for r, _ in detect_runtime._run_blocks(wf):
            for m in DEPLOY_NAME.finditer(r):
                name = next(g for g in m.groups() if g)
                if any(s["service"] == name for s in out) or "$" in name:
                    continue
                add(name, "deploy target", f".github/workflows/{wf_name}", [name], [wf_name],
                    None if any(LATENCY.search(str(s.get("sli", ""))) for s in slos if s.get("service") == name)
                    else "no latency SLO for it", "tag-triggered deploy")
    tf_wfs = [n for n, wf in _workflows(root) if any("terraform apply" in r for r, _ in detect_runtime._run_blocks(wf))]
    seen: set[str] = set()
    for res in resources:
        if res.kind not in SERVICE_KINDS:
            continue
        label = res.service()
        key = f"{label or res.address} ({res.kind})"
        if key in seen:
            continue
        seen.add(key)
        names = [n for n in (label, res.name, res.address) if n]
        latency = any(LATENCY.search(str(s.get("sli", ""))) for s in slos if s.get("service") in names) or any(
            LATENCY.search(p.text()) and (p.service() in names) for p in policies)
        add(label or res.address, res.kind, res.file, names, tf_wfs,
            None if latency else "no latency SLO or latency alert names it", "tag-triggered deploy")
    return out


def report(root: pathlib.Path, capture: str | None = None, junit: str | None = None, proofs: str | None = None,
           checks: dict | None = None, sha: str = "", issue_lookup=None, today: datetime.date | None = None) -> list[dict]:
    """Every requirement (kind requirement) and every service (kind service), each with one status."""
    today = today or datetime.date.today()
    contract_path = root / "otel-contract.toml"
    contract = tomllib.loads(contract_path.read_text()) if contract_path.is_file() else {}
    found = detect_runtime.detect(root)
    resources = tf.load(root)
    problems, _ = occ.check(root, junit, proofs, None, today, capture=capture)
    problems = [p for p in problems if not (p.startswith("[[exemptions]]") and ": no issue tracker" in p)]
    cap, _why = occ.load_capture(capture)
    exemptions, _bad = occ.exemption_problems(contract, today)
    by_req: dict[str, list[str]] = {}
    for p in problems:
        if p.startswith("[[exemptions]]"):
            sig = p.split()[1].rstrip(":")
            by_req.setdefault(EXEMPT_ROUTES.get(sig, "3"), []).append(p)
        else:
            by_req.setdefault(_route(p), []).append(p)
    ex_by_req: dict[str, list[dict]] = {}
    for e in exemptions:
        try:
            issue = issue_lookup(e["signal"]) if issue_lookup else None
        except Exception as exc:  # noqa: BLE001 -- an unread issue is reported as unread, never as tracked
            issue = {"number": "?", "state": f"not read: {type(exc).__name__}", "url": ""}
        ex_by_req.setdefault(EXEMPT_ROUTES.get(e["signal"], "3"), []).append({
            "signal": e["signal"], "expires": str(e["expires"]), "reason": e.get("reason", ""),
            "issue": (f"#{issue['number']} ({issue['state']}) {issue['url']}" if issue else
                      "not looked up (no GH_TOKEN)" if issue_lookup is None else "no tracking issue found")})
    exports = _n8n_exports(root)
    screens, scanned = detect_screens(root, exports)
    svc = services(root, contract, found, resources, problems, cap, today)
    jobs = kit_jobs(root)
    rows: list[dict] = []

    def judged(req, evidence, extra_missing=(), na_evidence=None, vacuous=None):
        missing = list(by_req.get(req, [])) + list(extra_missing) + ([f"vacuous: {vacuous}"] if vacuous else [])
        ex = ex_by_req.get(req, [])
        if missing:
            return _row(req, NOT_MET, evidence, missing, ex)
        if ex:
            return _row(req, EXEMPTED, evidence, [], ex)
        if na_evidence:
            return _row(req, NA, na_evidence)
        return _row(req, MET, evidence)

    # 1 descriptions: run here, the same rules the descriptions check runs
    total, bad = 0, []
    for f in ctd.find_files(root):
        n, b = ctd.problems(f, root)
        total, bad = total + n, bad + b
    rows.append(_row("1", MET, [f"every one of {total} tests has a description"]) if total and not bad else
                _row("1", NOT_MET, [f"{total} tests found"], bad[:20] or ["no tests found: a repository with code needs tests"]))
    rows.append(_ci_check("2", CI_CHECKS["2"], jobs, checks, sha))
    # 3 the contract itself
    rows.append(judged("3", [f"{len(found['entrypoints'])} entrypoint(s) detected: " + (", ".join(found["entrypoints"]) or "none")],
                       [] if contract else ["otel-contract.toml is missing"]))
    # 4 performance: never met on nothing measured
    runs = bool(found["entrypoints"]) or bool(svc)
    perf_missing = [f"{s['service']}: {s['performance budget'][len('missing: '):]}" for s in svc
                    if s["performance budget"].startswith("missing: ")]
    vac = None
    if found["entrypoints"] and cap is None:
        vac = "no telemetry capture was given, so the performance check compared no spans: it measured nothing"
    elif found["entrypoints"] and not any(occ._scope_in(s.get("scope", ""), {pathlib.PurePath(r).stem})
                                          for s in cap.get("spans", []) for r in found["entrypoints"]):
        vac = "the capture holds no span from any entrypoint's own code, so the performance check compared nothing"
    perf_wired = _ci_check("4", "performance", jobs, checks, sha)
    rows.append(judged("4", perf_wired["evidence"], perf_wired["missing"] + perf_missing,
                       None if runs else ["detect_runtime found no entrypoint, no workflow deploys, and the Terraform "
                                          "holds no " + ", ".join(SERVICE_KINDS)], vac))
    # 5, 7, 9 per service; 6 and 8 from Terraform
    no_svc = None if svc else ["no service: detect_runtime found no entrypoint, no workflow deploys a named target, and "
                               "the Terraform holds none of " + ", ".join(SERVICE_KINDS)]
    for req, field in (("5", "slo"), ("7", "release tag"), ("9", "cost budget")):
        per = [f"{s['service']}: {s[field][len('missing: '):]}" for s in svc if s[field].startswith("missing: ")]
        if req == "7":
            per += [f"{s['service']}: rollback: {s['rollback'][len('missing: '):]}" for s in svc if s["rollback"].startswith("missing: ")]
        na = no_svc
        if req == "9" and not [r for r in resources if r.kind in cost_review.BILLABLE_KINDS] and not by_req.get("9"):
            na = ["the Terraform holds no billable resource (" + ", ".join(cost_review.BILLABLE_KINDS[:4]) + ", ...)"]
            per = []
        if ex_by_req.get(req):
            per = []   # the area is exempted: its per-service lines are the exempted problems, shown in the services table
        listed_already = by_req.get(req, [])
        per = [p for p in per if not any(p.endswith(q) for q in listed_already)]
        rows.append(judged(req, [f"{len(svc)} service(s) listed below"], per, na))
    inv, _ = infra_metrics.inventory(resources)
    rows.append(judged("6", [f"{sum(len(v) for v in inv.values())} resource(s) whose metrics are required"], [],
                       None if inv or by_req.get("6") else ["the Terraform holds no resource infra_metrics covers "
                                                           "(Cloud Run, Compute Engine, Cloud SQL, Pub/Sub, Cloud Tasks)"]))
    iam = [r for r in resources if "_iam_" in r.kind]
    rows.append(judged("8", [f"{len(iam)} IAM resource(s) in Terraform"], [],
                       None if resources or by_req.get("8") else ["the repo has no google_* Terraform resource"]))
    rows.append(_ci_check("10", CI_CHECKS["10"], jobs, checks, sha))
    # 11: screens, detected
    na_screens = None if screens else ["no screen found: " + ", ".join(f"{v} {k}" for k, v in scanned.items())
                                       + ", none serving or publishing HTML"]
    listed = [f"{s['where']}: {s['kind']}" for s in screens]
    spec = contract.get("pages") or {}
    scored = [p for p in (root / spec.get("dir", ".")).rglob("*.html")
              if not {".git", "node_modules", "tests"} & set(p.relative_to(root).parts)] if screens else []
    rows.append(judged("11", listed[:20], [], na_screens,
                       None if not screens or scored else f"{len(screens)} screen(s) found but the UX floor scored no page "
                       "(it reads built HTML under [pages].dir; HTML an n8n webhook or a workflow serves is never scored)"))
    rum = ((contract.get("signals") or {}).get("web_rum") or {}).get("tests")
    rows.append(judged("11-rum", listed[:20], [] if rum or not screens or by_req.get("11-rum") else
                       ["[signals.web_rum] names no test: every screen needs real-user monitoring proven by a test"], na_screens))
    uptime = [r for r in resources if r.kind in UPTIME_KINDS]
    module_text = {r.module.path: "\n".join(f.read_text(errors="ignore") for f in r.module.path.glob("*.tf")) for r in uptime}
    unprobed = []
    for s in screens:
        if not uptime:
            unprobed.append(f"{s['where']}: no google_monitoring_uptime_check_config in the Terraform")
        elif s["probe"] and not any(s["probe"] in t for t in module_text.values()):
            unprobed.append(f"{s['where']}: no uptime check names its path `{s['probe']}`")
    rows.append(judged("11-synthetic", [f"{len(uptime)} uptime check(s): " + ", ".join(r.address for r in uptime)],
                       unprobed, na_screens))
    # 12 LLM
    llm = [f"{r}: {i['llm'][0]}" for r, i in found["entrypoints"].items() if i["llm"]]
    m = occ.DETECT["calls_llm"].search("\n".join(p.read_text(errors="ignore") for p in occ._code_files(root)))
    if m:
        llm.append(f"code imports `{m.group(0).strip()}`")
    n8n_llm = [rel for rel, wf in exports if any(re.search(r"lmChat|openAi|anthropic|mistral|gemini|googleGemini",
                                                           str(n.get("type", "")), re.I) for n in wf.get("nodes") or [])]
    llm += [f"{rel}: an LLM node" for rel in n8n_llm[:5]] + ([f"... and {len(n8n_llm) - 5} more exports"] if len(n8n_llm) > 5 else [])
    if (contract.get("repo") or {}).get("calls_llm"):
        llm.append("otel-contract.toml says calls_llm = true")
    gate = ((contract.get("signals") or {}).get("llm_gate") or {}).get("tests")
    rows.append(judged("12", llm[:10], [] if gate or not llm or by_req.get("12") else
                       ["[signals.llm_gate] names no test: LLM output goes through llm_gate before use"],
                       None if llm else ["no LLM found: no entrypoint imports an LLM client or names an LLM API host, no "
                                         "code imports one, no n8n export has an LLM node, and calls_llm is not true"]))
    # 13 merge-gate: check_merge_gate's own rules on the wiring
    gates = jobs.get("merge-gate") or []
    if not gates:
        rows.append(_row("13", NOT_MET, [], ["no job runs Boldwright/ci-kit with `check: merge-gate`"]))
    else:
        g = gates[0]
        wired = cmg.problems({n: {"result": "success"} for n in g["needs"]})
        wired += cmg.gate_job_problem((root / ".github" / "workflows" / g["workflow"]).read_text(), g["job"])
        seen = _ci_check("13", "merge-gate", jobs, checks, sha)
        rows.append(_row("13", NOT_MET if wired or seen["status"] != MET else MET,
                         [f"{g['workflow']} job `{g['job']}` needs {', '.join(g['needs']) or 'nothing'}"] + seen["evidence"][1:],
                         wired + seen["missing"]))
    for req in ("x1", "x2", "x3", "x4"):
        rows.append(_ci_check(req, CI_CHECKS[req], jobs, checks, sha))
    if exports:
        rows.append(_ci_check("x5", CI_CHECKS["x5"], jobs, checks, sha))
    else:
        rows.append(_row("x5", NA, ["no n8n workflow export (a JSON file with nodes and connections) in the repo"]))
    order = [r for r, _, _ in REQUIREMENTS]
    rows.sort(key=lambda r: order.index(r["id"]))
    return rows + svc


def markdown(rows: list[dict], repo: str = "") -> str:
    reqs = [r for r in rows if r["kind"] == "requirement"]
    svc = [r for r in rows if r["kind"] == "service"]
    counts = {s: sum(r["status"] == s for r in reqs) for s in (MET, EXEMPTED, NOT_MET, NA)}
    out = [f"## Adoption report{' for ' + repo if repo else ''}", "",
           " · ".join(f"{MARK[s]} {s}: {n}" for s, n in counts.items()), "",
           "| # | Requirement | Status | Evidence or what is missing |", "|---|---|---|---|"]
    for r in reqs:
        why = r["missing"] if r["status"] == NOT_MET else r["evidence"]
        ex = [f"exempted {e['signal']} until {e['expires']}, issue {e['issue']}" for e in r["exemptions"]]
        cell = "; ".join([*why[:3], *ex]) + (f" (+{len(why) - 3} more)" if len(why) > 3 else "")
        out.append(f"| {r['id']} | {r['requirement']} | {MARK[r['status']]} {r['status']} | {cell.replace('|', '/')} |")
    out += ["", "### Services the repo runs", ""]
    if svc:
        out += ["| Service | What | SLO | Performance budget | Release tag | Rollback | Cost budget |", "|---|---|---|---|---|---|---|"]
        out += [f"| `{s['service']}` | {s['what']} | {s['slo']} | {s['performance budget']} | {s['release tag']} | "
                f"{s['rollback']} | {s['cost budget']} |".replace("\n", " ") for s in svc]
    else:
        out.append("None detected.")
    owed = [r for r in reqs if r["status"] in (NOT_MET, EXEMPTED)]
    out += ["", "### What this repo still owes (one planned-test issue each)", ""]
    for r in owed:
        items = r["missing"] or [f"exemption for {e['signal']} expires {e['expires']} ({e['issue']})" for e in r["exemptions"]]
        out.append(f"- [ ] **{r['id']} {r['requirement']}** ({r['status']}, enforced by `{r['enforced_by']}`)")
        out += [f"  - {m}" for m in items]
    if not owed:
        out.append("Nothing.")
    out += ["", "Numbers 4, 5, 6, 7, 9 and 11 are the parity brief's; the others follow ci-kit's README order. Exit status "
            "is 0: this is a report, not a gate."]
    return "\n".join(out) + "\n"


def main(argv: list[str]) -> int:
    def arg(flag, env=None):
        return argv[argv.index(flag) + 1] if flag in argv else (os.environ.get(env) or None if env else None)
    root = pathlib.Path(arg("--root") or ".").resolve()
    if not root.is_dir():
        print(f"adoption-report cannot run: {root} is not a directory", file=sys.stderr)
        return 2
    repo, token, sha = os.environ.get("GITHUB_REPOSITORY", ""), os.environ.get("GH_TOKEN", ""), os.environ.get("GITHUB_SHA", "")
    api = os.environ.get("GITHUB_API_URL", "https://api.github.com")
    checks = None
    if arg("--checks"):
        checks = json.loads(pathlib.Path(arg("--checks")).read_text())
    elif repo and token and sha:
        try:
            checks = check_runs_from_api(repo, sha, token, api)
        except Exception as exc:  # noqa: BLE001 -- unread results are reported as unseen, never as passed
            print(f"::warning::check runs of {sha[:7]} could not be read ({type(exc).__name__})", file=sys.stderr)
    lookup = issue_lookup_from_api(repo, token, api) if repo and token else None
    rows = report(root, capture=arg("--capture", "CI_KIT_OTEL_CAPTURE"), junit=arg("--junit"), proofs=arg("--proofs"),
                  checks=checks, sha=arg("--sha") or sha, issue_lookup=lookup)
    print(json.dumps(rows, indent=1, ensure_ascii=False) if "--json" in argv else markdown(rows, repo or root.name))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
