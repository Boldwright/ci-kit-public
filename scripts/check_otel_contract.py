"""check_otel_contract: the repo's OpenTelemetry contract is complete and proven. 2026-10-28.

BoldWright rule process_otel_required_all_code. Reads otel-contract.toml and fails (exit 1) when:
  * a required signal is missing: traces, metrics, logs and export always; db when has_database;
    genai when calls_llm; web_rum when serves_pages
  * a [repo] flag is contradicted by the code: a database or LLM client imported, or page files
    present, while the flag says false (a page can be exempted only with a written reason)
  * a signal names no test, or names a test that does not exist in the repo
  * a signal names tests but no --junit results are given (named tests must be seen to run)
  * a named test did not run and pass in this CI run (failed, skipped or absent)
  * a named test is not proven to FAIL when its signal is broken (--proofs, from prove_signals.py
    in the repo's test job): a test that passes either way is the signal's word, not evidence
  * no_runtime_reason is declared but the repo has something that runs (a Dockerfile, Procfile,
    systemd unit, web framework or network client): that repo emits telemetry and must prove it
  * the Collector config has a traces, metrics or logs pipeline that does not export to every
    backend in [collector].backends

TAGS (2026-10-29, telemetry tag standard v1, AI Consulting doc claude/telemetry-tag-standard-2026-10-28.md):
  * `resource` is a required signal: [signals.resource] lists `attributes` that must include every
    tag in REQUIRED_RESOURCE_ATTRIBUTES (section 1 of the standard) and names described tests,
    proven like any signal, that every emitted signal carries them with a real service.version
  * high-cardinality keys (request or user ids, run ids, commit SHA, instance id) may not be listed
    in [signals.metrics].attributes (section 5)
  * every labelable google_* resource in the repo's Terraform carries the section 4 labels
    (service, env, namespace, owner, managed-by)

EXEMPTIONS (2026-10-29, Thor): a signal (or the collector) that is not built yet may be exempted for
at most 14 days by an [[exemptions]] entry with `signal`, a `reason` of 8+ words and `expires` (a TOML
date). Its problems are then reported as exempted, first on the Summary page, instead of failing.
Every exemption is tracked by a GitHub issue in the repo, to be fixed in a later PR: the check finds
the issue by a marker in its body, opens one when there is none (needs `issues: write`), and fails
when the issue was closed while the exemption is still in the file, when the exemption has expired,
when it runs more than 14 days out, or when no issue can be found or opened.

CAPTURE (2026-10-31, Boldwright/ci-kit #12 and #15, ported from client-a/ci-kit-fork 5864225; Research Gate
66591, 69192, 69441, 69619, 69741, 72219). What runs is detected from the repo, never declared (detect_runtime.py):
scripts started by scheduled, dispatched or deploying workflows, and container entrypoints. For each, and only when one
exists, the telemetry the repo's own tests emitted (otel_capture.py, the action's `capture` step, --capture) must hold
a span, a metric and a log record from the entrypoint's own code, a database client span when it uses a database and a
GenAI span when it calls an LLM. Fails too when:
  * no_runtime_reason is declared but an entrypoint is detected, or has_database / calls_llm is false but an entrypoint
    uses one (a psql call or a connection string counts, not only a driver import)
  * [capture] a deploy or container ci-kit cannot trace, a database or LLM command inline in a workflow, no capture or one
    not written by the plugin, or a captured metric with an id-like attribute key (D7 from what the tests emitted)
  * [privacy] fewer than 2 planted canaries of 8+ characters used in tests/ ([privacy].canaries)
  * [leak] the capture found a canary, an SSN or EIN shape, an email address or prompt or completion content in a
    span, span event, log or metric. Reported by place and kind only. Never exemptable: a leak is not unbuilt work
  * [clients] the test-client roster rules (client_roster.py); with client_work = false, D6 is not required
  * [telemetry] a root-logger OTel handler that does not filter the exporter's own loggers, or a force_flush with no
    timeout (telemetry_hygiene.py), checked in every repo
  * [mistakes] a mistakes.toml entry without a guard test that exists and passed (past_mistakes.py)
  * [changes] with --changed (the PR's files), a changed file that uses a database or an LLM with no matching span from
    its own module emitted during a test, or a changed page with no [signals.web_rum] test (change_signals.py)
RELEASES, LLM GATE, UX FLOOR (2026-10-31, ported from client-a/ci-kit-fork 5864225; Research Gate 69646, 69730,
69775). Fails too when:
  * [release] code that runs on its own has no CHANGELOG.md with an Unreleased or version section, or a PR changes
    runtime code without it; a deploying workflow runs without a semver release tag (v1.2.3 or <service>/v1.2.3),
    pushes or deploys only :latest or a branch, or has no [release].rollback and a dated drill within 90 days
  * [signals.llm_gate] code that calls an LLM names no tests that run its output through llm_gate.gate (citations
    exist, every figure is in the source it cites, a judge only flags); [leak] a GenAI span the tests emitted carries
    prompt, completion or message content (metadata only). Never exemptable
  * [ux] a built public page has noindex or no visible words in its server HTML; a page under the floor of 90 on
    deterministic Findability opens a quality-floor issue the next PR must fix or link (pr-summary)
Boldwright's backend rules stay as they are: the Collector routes every pipeline to every backend in [collector]. Client A's
Azure Monitor route and in-tenant residency rules are not ported. Each new section (capture, privacy, clients,
telemetry, mistakes, changes) can be exempted for up to 14 days by [[exemptions]], tracked by an issue, while a repo
adopts it.

    python check_otel_contract.py [--root DIR]                    # static checks
    python check_otel_contract.py [--root DIR] --junit junit.xml --proofs signal-proofs.json   # merge-gate
        [--capture telemetry-capture.json] [--changed changed.txt]   # default: $CI_KIT_OTEL_CAPTURE, $CI_KIT_OTEL_CHANGED

Prints a Markdown report (for the run's Summary page) with each signal, its tests and results, and
the post-deploy checks CI cannot cover.
"""
from __future__ import annotations

import datetime
import json
import os
import pathlib
import urllib.request
import re
import sys
import tomllib
import xml.etree.ElementTree as ET  # nosemgrep: use-defused-xml -- only reads junit.xml written by pytest in the same CI job

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import change_signals  # noqa: E402
import client_roster  # noqa: E402
import detect_runtime  # noqa: E402
import past_mistakes  # noqa: E402
import telemetry_hygiene  # noqa: E402
import llm_gate  # noqa: E402
import release_check  # noqa: E402
import ux_floor  # noqa: E402

ROOT = pathlib.Path.cwd()   # the repository being checked (the caller's checkout)
ALWAYS = ("traces", "metrics", "logs", "export", "resource", "diagnosability")
# Telemetry tag standard v1, section 1: on every trace, metric and log.
REQUIRED_RESOURCE_ATTRIBUTES = ("service.name", "service.version", "deployment.environment.name", "service.namespace",
                                "vcs.repository.url.full", "vcs.ref.head.revision", "bw.component.kind", "bw.owner")
# Section 5: spans and logs only, never metric labels.
NEVER_ON_METRICS = ("service.instance.id", "vcs.ref.head.revision", "cicd.pipeline.run.id", "vcs.change.id",
                    "request.id", "user.id", "enduser.id", "order.id", "customer.id",
                    # D7 (diagnosability): at about 1,000 client organisations a tenant key alone uses half of the
                    # OTel Metrics SDK default limit of 2,000 series per metric, and series past the limit lose their
                    # attributes (Research Gate 67929). Tenant and trace context go on spans and logs; a per-tenant
                    # metric question is answered through exemplars or logs.
                    "bw.tenant.id", "bw.client", "trace_id", "span_id", "trace.id", "span.id")
# Diagnosability (2026-10-30, design doc claude/ci-kit-diagnosability-design-2026-10-30.md, Research Gate 67924 and
# 67929 plus the OpenTelemetry and Google Cloud pages it cites): a failure is traceable from telemetry alone to its host,
# tenant and file:line. [signals.diagnosability] names its tests like any signal (so they must pass in the run and fail
# under a break), and its covers table names which of those tests prove each requirement.
DIAGNOSABILITY = {
    "D1": "the injected fault's span ends with status ERROR and one exception event carrying exception.type, "
          "exception.message and exception.stacktrace",
    "D2": "the stack trace, or code.file.path + code.line.number + code.function.name, names the file and line where "
          "the test injected the fault",
    "D3": "the error log record carries the failing span's trace id and span id",
    "D4": "the error log holds a stack trace (stack_trace, exception or message) or a ReportedErrorEvent whose "
          "serviceContext.service is service.name, so Error Reporting groups it",
    "D5": "the resource says where it ran: host.name, or cloud.provider + cloud.platform + cloud.region + "
          "service.instance.id",
    "D6": "for a request with a tenant, bw.tenant.id is on the span and on the error log",
    "D7": "bw.tenant.id and trace or span ids never become metric attributes",
}
# Section 4: labels on Google Cloud resources. Types that take labels (Terraform google provider);
# any other google_* block that already has labels is checked too.
REQUIRED_LABELS = ("service", "env", "namespace", "owner", "managed-by",
                   # Cost attribution (2026-10-30, plan 38885bef subtask 2 item C, Research Gate 68147): billing only
                   # carries a label from the day it is applied, so it is required at deploy time. `tenant` is the
                   # client slug on a client's own resource and "shared" on a platform resource (labels cannot split a
                   # shared cost, telemetry does), and `cost-center` names the budget the cost is charged to.
                   "tenant", "cost-center")
# Google Cloud label format (Research Gate 68147, Google's labels page): keys 1 to 63 characters, starting with a
# letter, values up to 63, both lowercase letters, digits, underscores and dashes only. Checked on literal values.
LABEL_KEY = re.compile(r"[a-z][a-z0-9_-]{0,62}")
LABEL_VALUE = re.compile(r"[a-z0-9_-]{0,63}")
LABELABLE = ("google_cloud_run_v2_service", "google_cloud_run_v2_job", "google_cloud_run_service", "google_storage_bucket",
             "google_compute_instance", "google_compute_disk", "google_pubsub_topic", "google_pubsub_subscription",
             "google_secret_manager_secret", "google_bigquery_dataset", "google_artifact_registry_repository",
             "google_cloudfunctions2_function", "google_container_cluster", "google_redis_instance",
             "google_sql_database_instance", "google_monitoring_alert_policy", "google_monitoring_uptime_check_config",
             "google_monitoring_notification_channel")
# Where a type's resource labels live when it is not a top-level `labels`: Cloud SQL keeps them in
# settings.user_labels; monitoring resources use user_labels, and a notification channel's `labels`
# is channel config (an email address), never resource labels.
LABEL_ATTRS = {"google_sql_database_instance": ("settings.user_labels",),
               "google_monitoring_alert_policy": ("user_labels",),
               "google_monitoring_uptime_check_config": ("user_labels",),
               "google_monitoring_notification_channel": ("user_labels",)}
DEFAULT_LABEL_ATTRS = ("labels", "user_labels", "resource_labels")
LABEL_ATTRS["provider"] = ("default_labels",)
TF_RESOURCE = re.compile(r'^resource\s+"(google_[a-z0-9_]+)"\s+"([^"]+)"\s*\{', re.M)
WHEN = {"has_database": "db", "calls_llm": "genai", "serves_pages": "web_rum"}
PIPELINES = ("traces", "metrics", "logs")

# Code that contradicts a false flag. Checked on every non-test .py file.
DETECT = {
    "has_database": re.compile(r"^\s*(import|from)\s+(psycopg2?|asyncpg|sqlalchemy|pymysql|sqlite3)\b", re.M),
    "calls_llm": re.compile(r"^\s*(import|from)\s+(anthropic|openai|google\.genai|google\.generativeai|vertexai|litellm|cohere|mistralai)\b", re.M),
}
PAGE_GLOBS = ("**/*.html", "**/*.astro", "**/*.jsx", "**/*.tsx")
# Signs that a repo runs something (and so must emit telemetry), checked when it claims no runtime.
RUNTIME_FILES = ("**/Dockerfile", "**/Procfile", "**/*.service", "**/app.yaml", "**/cloudbuild.yaml")
RUNTIME_IMPORT = re.compile(
    r"^\s*(import|from)\s+(fastapi|flask|django|starlette|uvicorn|gunicorn|aiohttp|httpx|requests|urllib3|"
    r"supabase|boto3|google\.cloud|functions_framework|celery|apscheduler|websockets|grpc)\b", re.M)
RUNTIME_JS = re.compile(r'"(express|fastify|next|koa|@hapi/hapi|hono|axios|node-fetch|@supabase/supabase-js)"\s*:')
SKIP_DIRS = {".git", ".venv", "venv", "node_modules", ".bin", "tests"}
MAX_EXEMPT_DAYS = 14
# Sections ported from Client A on 2026-10-31: each problem starts with [<section>], and each can be exempted while a repo
# adopts it. [leak] is not among them: a client value found in telemetry is a leak, not unbuilt work.
SECTIONS = ("capture", "privacy", "clients", "telemetry", "mistakes", "changes")
SECTIONS += ("release", "ux")   # releases and the UX floor (Research Gate 69646, 69775)
EXEMPTABLE = set(ALWAYS) | set(WHEN.values()) | {"collector", "labels", "iam"} | set(SECTIONS)
EXEMPTABLE |= {"llm_gate"}   # [signals.llm_gate], required of code that calls an LLM (Research Gate 69730)
# Google Cloud operations checks (gcp_contract.py): each area's problems start with "[area]".
GCP_AREAS = {"slo", "infra"}   # SLOs and burn-rate alerts (slo_check.py), infrastructure metrics (infra_metrics.py)
EXEMPTABLE |= GCP_AREAS
GCP_AREAS |= {"cost", "rbac"}   # budgets and cost alerts (cost_review.py), declared grants (rbac_review.py)
EXEMPTABLE |= GCP_AREAS
# RBAC (2026-10-30, plan 38885bef subtask 2 item R, Research Gate 68188). Static checks on Terraform IAM only: what a
# grant declares, never inherited or effective permissions or drift after deploy, which only a runtime review sees.
BASIC_ROLES = ("roles/owner", "roles/editor", "roles/viewer")
# Google lists the service account itself as the lowest grantable resource for these two roles: a grant on a project,
# folder or organisation reaches every service account under it.
SA_ROLES = ("roles/iam.serviceAccountUser", "roles/iam.serviceAccountTokenCreator")
WIDE_IAM = ("google_project_iam_", "google_folder_iam_", "google_organization_iam_")
IAM_BLOCK = re.compile(r'^(?:resource\s+"(google_[a-z0-9_]*_iam_(?:member|binding|policy))"|data\s+"(google_iam_policy)")'
                       r'\s+"([^"]+)"\s*\{', re.M)


def _mask(text: str) -> str:
    """text with every character inside a "string" (with \\ escapes) or a # or // comment turned into a space, newlines
    kept, so brace matching never counts a brace that only sits in a value or a comment (ci-kit #46)."""
    out, i, n = list(text), 0, len(text)
    while i < n:
        if text[i] == '"':
            i += 1
            while i < n and text[i] != '"' and text[i] != "\n":
                step = 2 if text[i] == "\\" else 1
                for j in range(i, min(i + step, n)):
                    out[j] = " "
                i += step
            i += 1
        elif text[i] == "#" or text.startswith("//", i):
            while i < n and text[i] != "\n":
                out[i] = " "
                i += 1
        else:
            i += 1
    return "".join(out)


def _block(text: str, start: int) -> str:
    """The body of the HCL block whose opening brace is at text[start-1], up to its matching brace.
    Braces inside strings and comments do not count (ci-kit #46)."""
    code, depth, i = _mask(text), 1, start
    while i < len(code) and depth:
        depth += {"{": 1, "}": -1}.get(code[i], 0)
        i += 1
    return text[start:i - 1]


def _top_level(body: str) -> list[tuple[str, int]]:
    """(block path, offset) of each line start in a resource body: '' at the top, 'settings' inside
    a top-level settings block, '?' anywhere deeper. Only labels at the right path are resource labels."""
    out, stack, pos = [], [], 0
    for line, code in zip(body.splitlines(keepends=True), _mask(body).splitlines(keepends=True)):
        out.append((".".join(stack), pos))
        opener = re.match(r"\s*([a-z_]+)\s*(?:=\s*)?\{", code)
        for ch in code:
            if ch == "{":
                stack.append(opener.group(1) if opener and len(stack) < 1 else "?")
                opener = None
            elif ch == "}" and stack:
                stack.pop()
        pos += len(line)
    return out


def _label_maps(body: str, kind: str = "") -> list[str]:
    """The text of the resource's own literal label map(s), the same ones _label_keys reads."""
    wanted, maps = LABEL_ATTRS.get(kind, DEFAULT_LABEL_ATTRS), []
    for path, start in _top_level(body):
        line = body[start:body.find("\n", start) if "\n" in body[start:] else len(body)]
        m = re.match(r"\s*([a-z_]+)\s*=\s*\{", line)
        if m and (f"{path}.{m.group(1)}" if path else m.group(1)) in wanted:
            maps.append(_block(body, start + m.end()))
    return maps


def _label_keys(body: str, kind: str = "") -> set[str] | None:
    """Keys of the resource's own label map(s), None when it has none. Nested blocks (a monitored
    resource's labels, a notification channel's config) are not resource labels."""
    wanted = LABEL_ATTRS.get(kind, DEFAULT_LABEL_ATTRS)
    found = None
    for path, start in _top_level(body):
        line = body[start:body.find("\n", start) if "\n" in body[start:] else len(body)]
        m = re.match(r"\s*([a-z_]+)\s*=\s*(\{|merge\(|local\.|var\.)", line)
        if not m or (f"{path}.{m.group(1)}" if path else m.group(1)) not in wanted:
            continue
        if m.group(2) != "{":
            return {"*"}   # labels come from a local or variable: checked where they are defined
        inner = _block(body, start + m.end())
        found = (found or set()) | set(re.findall(r'^\s*"?([a-z0-9_-]+)"?\s*=', inner, re.M))
    return found


PROVIDER = re.compile(r'^provider\s+"google(?:-beta)?"\s*\{', re.M)


def _default_labels(module: pathlib.Path) -> set[str]:
    """Keys of default_labels on the google provider(s) in one Terraform module (directory)."""
    keys: set[str] = set()
    for tf in module.glob("*.tf"):
        text = tf.read_text(errors="ignore")
        for m in PROVIDER.finditer(text):
            k = _label_keys(_block(text, m.end()), "provider")
            keys |= k or set()
    return keys


def label_format_problems(body: str) -> list[str]:
    """Literal label keys or values Google Cloud would refuse (or silently treat as different labels): uppercase,
    spaces, dots, over 63 characters, a key not starting with a letter, or an empty tenant."""
    out = []
    for m in re.finditer(r'^\s*"?([^"\s=#]+)"?\s*=\s*"([^"]*)"\s*$', body, re.M):
        key, value = m.group(1), m.group(2)
        if not LABEL_KEY.fullmatch(key):
            out.append(f"label key `{key}` is not a valid Google Cloud label key (lowercase letter first, then lowercase "
                       f"letters, digits, _ or -, at most 63 characters)")
        if "${" not in value and not LABEL_VALUE.fullmatch(value):
            out.append(f"label `{key}` value `{value}` is not a valid Google Cloud label value (lowercase letters, digits, "
                       f"_ or -, at most 63 characters)")
        if key == "tenant" and value == "":
            out.append("label `tenant` is empty: use the client slug, or \"shared\" for a platform resource")
    return out


def label_problems(root: pathlib.Path) -> list[str]:
    """Every labelable google_* resource carries the tag standard's section 4 labels, its own or the
    provider's default_labels. Provider defaults count only for top-level `labels`: whether they reach
    Cloud SQL settings.user_labels or monitoring user_labels is unverified, so those carry their own."""
    out, defaults = [], {}
    for tf in sorted(root.rglob("*.tf")):
        if SKIP_DIRS.intersection(tf.relative_to(root).parts) or ".terraform" in tf.parts:
            continue
        text = tf.read_text(errors="ignore")
        if tf.parent not in defaults:
            defaults[tf.parent] = _default_labels(tf.parent)
        for m in TF_RESOURCE.finditer(text):
            kind, name = m.group(1), m.group(2)
            body = _block(text, m.end())
            keys = _label_keys(body, kind)
            out += [f"[labels] {tf.relative_to(root)}: {kind}.{name} {p}" for lm in _label_maps(body, kind)
                    for p in label_format_problems(lm)]
            if keys is None and kind not in LABELABLE:
                continue
            if keys and "*" in keys:
                continue
            have = set(keys or set())
            if kind not in LABEL_ATTRS:
                have |= defaults[tf.parent]
            missing = [k for k in REQUIRED_LABELS if k not in have]
            if missing:
                out.append(f"[labels] {tf.relative_to(root)}: {kind}.{name} is missing label(s) {', '.join(missing)} (tag standard section 4)")
    return out


def iam_problems(root: pathlib.Path, contract: dict | None = None) -> list[str]:
    """Terraform IAM grants: no basic roles, no service account user or token creator granted above the service
    account, and no grant to an individual user unless [[iam_individual_grants]] names that member with a reason."""
    allowed, out = {}, []
    for e in (contract or {}).get("iam_individual_grants", []):
        if len(str(e.get("reason") or "").split()) < 8:
            out.append(f"[iam] [[iam_individual_grants]] {e.get('member')}: reason must say in 8+ words why this person "
                       f"is granted directly instead of through a group")
        else:
            allowed[str(e.get("member", ""))] = e
    for tf in sorted(root.rglob("*.tf")):
        if SKIP_DIRS.intersection(tf.relative_to(root).parts) or ".terraform" in tf.parts:
            continue
        text = tf.read_text(errors="ignore")
        for m in IAM_BLOCK.finditer(text):
            kind, name = m.group(1) or m.group(2), m.group(3)
            body, where = _block(text, m.end()), f"[iam] {tf.relative_to(root)}: {m.group(1) or m.group(2)}.{m.group(3)}"
            roles = re.findall(r'^\s*role\s*=\s*"([^"]+)"', body, re.M)
            for role in roles:
                if role in BASIC_ROLES:
                    out.append(f"{where} grants the basic role {role}: grant a predefined or custom role scoped to the job")
                if role in SA_ROLES and kind.startswith(WIDE_IAM):
                    out.append(f"{where} grants {role} on the whole {kind.split('_')[1]}: grant it on the one service "
                               f"account (google_service_account_iam_member)")
            out += [f"{where} grants to the individual {u}: grant to a group, or list the member in "
                    f"[[iam_individual_grants]] with a reason" for u in re.findall(r'"(user:[^"]+)"', body) if u not in allowed]
    return out


def diagnosability_problems(spec: dict, client_work: bool = True) -> list[str]:
    """Every requirement D1 to D7 is proven by at least one named test, and each of those tests is one the signal runs
    and break-proves (listed in its tests). A requirement nobody tests is the repo's word, not evidence. D6 (the
    tenant) is not required of a repo whose [clients] says client_work = false (Client A #36): client_roster proves from
    the capture that its tests emitted no tenant at all."""
    out, named, covers = [], set(spec.get("tests", [])), spec.get("covers") or {}
    for req, rule in DIAGNOSABILITY.items():
        tests = covers.get(req) or []
        if not tests and req == "D6" and not client_work:
            continue
        if not tests:
            out.append(f"[signals.diagnosability] {req} names no test in covers.{req}: add a described test that injects a "
                       f"fault and asserts {rule}")
        out += [f"[signals.diagnosability] covers.{req} names {t}, which is not in the signal's tests, so it is not seen "
                f"to run or to fail under a break" for t in tests if t not in named]
    out += [f"[signals.diagnosability] covers.{req} is not a requirement (use {', '.join(DIAGNOSABILITY)})"
            for req in covers if req not in DIAGNOSABILITY]
    return out


def exemption_marker(signal: str) -> str:
    return f"<!-- ci-kit:otel-exemption:{signal} -->"


def _covers(problem: str, signal: str) -> bool:
    """True when the problem belongs to the exempted signal (or to the collector, or to labels)."""
    if signal == "labels" or signal in SECTIONS:
        return problem.startswith(f"[{signal}]")
    if signal == "iam":
        return problem.startswith("[iam]")
    if signal in GCP_AREAS:
        return problem.startswith(f"[{signal}]")
    if signal == "collector":
        return problem.startswith("[collector]") or any(k in problem for k in (
            "` pipeline does not export to", "pipeline, so", ": backend exporter `"))
    return problem.startswith(f"[signals.{signal}]") or problem.startswith(f"required signal [signals.{signal}]")


def exemption_problems(c: dict, today: datetime.date) -> tuple[list[dict], list[str]]:
    """(valid exemptions, problems with the entries themselves)."""
    out, bad = [], []
    for e in c.get("exemptions", []):
        sig = str(e.get("signal", ""))
        where = f"[[exemptions]] {sig or '(no signal)'}"
        if sig not in EXEMPTABLE:
            bad.append(f"{where}: signal must be one of {', '.join(sorted(EXEMPTABLE))}")
            continue
        if len(str(e.get("reason", "")).split()) < 8:
            bad.append(f"{where}: reason must say in 8+ words why the signal is not built yet and what builds it")
            continue
        exp = e.get("expires")
        if isinstance(exp, datetime.datetime):
            exp = exp.date()
        if not isinstance(exp, datetime.date):
            bad.append(f"{where}: expires must be a TOML date (expires = 2026-11-12)")
            continue
        if exp < today:
            bad.append(f"{where}: expired {exp}. Build and prove the signal, or re-read and renew it for at most {MAX_EXEMPT_DAYS} days")
            continue
        if (exp - today).days > MAX_EXEMPT_DAYS:
            bad.append(f"{where}: expires {exp}, more than {MAX_EXEMPT_DAYS} days out")
            continue
        out.append({**e, "expires": exp})
    return out, bad


def github_tracker(repo: str, token: str, api: str = "https://api.github.com"):
    """tracker(signal, exemption) -> {number, state, url, created}: finds the exemption's issue by its
    marker (open or closed), or opens it. Raises when the API refuses (no issues: write, no repo)."""
    def call(method: str, path: str, body: dict | None = None):
        req = urllib.request.Request(f"{api}/{path}", method=method,  # nosemgrep: dynamic-urllib-use-detected -- fixed GitHub API host
                                     data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                                              "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:  # nosec B310 -- https GitHub API only  # nosemgrep: dynamic-urllib-use-detected
            return json.load(r)

    def find(marker: str) -> list[dict]:
        found, page = [], 1
        while True:
            batch = call("GET", f"repos/{repo}/issues?state=all&per_page=100&page={page}")
            found += [i for i in batch if "pull_request" not in i and marker in (i.get("body") or "")]
            if len(batch) < 100:
                return found
            page += 1

    def pick(found: list[dict]) -> dict | None:
        """The lowest-numbered open issue, else the newest closed one (so a closed owner still fails)."""
        open_ = sorted((i for i in found if i["state"] == "open"), key=lambda i: i["number"])
        if open_:
            return open_[0]
        return max(found, key=lambda i: i["number"]) if found else None

    def tracker(signal: str, e: dict) -> dict:
        marker = exemption_marker(signal)
        hit = pick(find(marker))
        if hit:
            return {"number": hit["number"], "state": hit["state"], "url": hit["html_url"], "created": False}
        body = (f"{marker}\n\nThe OpenTelemetry contract exempts **{signal}** until **{e['expires']}**.\n\n"
                f"Reason: {e['reason']}\n\nFix in a later PR: build the {signal} signal, name its described tests in "
                f"otel-contract.toml, prove them with signal-proofs, then remove the [[exemptions]] entry and close "
                f"this issue with that PR. The check fails if this issue is closed while the exemption is still there.")
        mine = call("POST", f"repos/{repo}/issues", {"title": f"OTel exemption: {signal} not built yet (expires {e['expires']})", "body": body})
        # Two runs can open one each at the same moment: keep the lowest-numbered open one, close our own copy.
        owner = pick(find(marker)) or mine
        if owner["number"] != mine["number"]:
            call("PATCH", f"repos/{repo}/issues/{mine['number']}", {"state": "closed", "state_reason": "not_planned",
                                                                    "body": f"Duplicate of #{owner['number']} (opened by a concurrent run).\n\n{body}".replace(marker, "")})
            return {"number": owner["number"], "state": owner["state"], "url": owner["html_url"], "created": False}
        return {"number": mine["number"], "state": mine["state"], "url": mine["html_url"], "created": True}
    return tracker


CAPTURE_MARK = "ci-kit-otel"
ID_LIKE = re.compile(r"(\.|_)(id|uuid)$")
MIN_CANARIES = 2
MIN_CANARY_CHARS = 8


def _scope_in(scope: str, stems: set[str]) -> bool:
    """A tracer, meter or logger named after a module (`__name__`) belongs to that module's file."""
    return (scope or "").split(".")[-1] in stems


def why_not_on_metrics(key: str) -> str | None:
    """Why a captured metric may not carry this attribute key, or None when it may: the section 5 list, or any key that
    ends like an id (.id, _id, .uuid, _uuid)."""
    if key in NEVER_ON_METRICS or ID_LIKE.search(key):
        return ("high-cardinality keys (tenant, trace, span, run, instance and other ids) go on spans and logs only: a "
                "per-id series passes the SDK's 2,000-series limit and loses its labels (Research Gate 67929)")
    return None


def metric_key_problems(cap: dict) -> list[str]:
    """D7 from what the tests emitted: no captured metric carries a high-cardinality key."""
    out = []
    for m in cap.get("metrics", []):
        for k in m.get("attribute_keys", []):
            why = why_not_on_metrics(k)
            if why:
                out.append(f"[capture] metric {m['name']} (from {m['scope']}) was emitted with attribute {k} in this "
                           f"run's tests: {why}")
    return out


def privacy_problems(root: pathlib.Path, c: dict) -> list[str]:
    """Ids only (Boldwright/ci-kit #15, Research Gate 69192): code that runs on its own plants fake client values in its
    tests, so the capture can prove they never reach telemetry. Each canary is long enough not to match by chance, and
    appears in a test file (a canary no test uses proves nothing)."""
    canaries = [str(x) for x in (c.get("privacy") or {}).get("canaries", [])]
    if len(canaries) < MIN_CANARIES:
        return [f"[privacy] canaries lists {len(canaries)} value(s): plant at least {MIN_CANARIES} fake client values "
                "(a name, an amount, an SSN-shaped id) in test data and list them, so the capture proves they never "
                "reach a span, log or metric"]
    tests_text = "\n".join(p.read_text(errors="ignore") for p in root.glob("tests/**/*")
                            if p.is_file() and p.suffix in (".py", ".json", ".csv", ".txt", ".yaml", ".yml", ".toml"))
    out = []
    for i, cv in enumerate(canaries, start=1):
        if len(cv) < MIN_CANARY_CHARS:
            out.append(f"[privacy] canary #{i} is shorter than {MIN_CANARY_CHARS} characters: it could match ordinary text by chance")
        elif cv not in tests_text:
            out.append(f"[privacy] canary #{i} appears in no file under tests/: plant it in the test data the code under test reads")
    return out


def leak_problems(cap: dict) -> list[str]:
    """Every client-looking value the capture found, by place and kind. The value itself is never printed."""
    if "leaks" not in cap:
        return ["[capture] the capture has no ids-only scan (it predates ci-kit #15): re-run with this kit's capture plugin"]
    return [f"[leak] {x['where']}: attribute {x['key']} carries {x['kind']} ({x['signal']}). Telemetry carries ids only: "
            "send the field's identifier, never the client's value" for x in cap["leaks"]]


def load_capture(path: str | None) -> tuple[dict | None, str | None]:
    """(capture, None) or (None, why it cannot be used)."""
    if not path:
        return None, ("no capture was given (--capture): the pytest job must run ci-kit's `capture` step before its tests "
                      "and upload telemetry-capture.json as the telemetry-capture artifact")
    try:
        data = json.loads(pathlib.Path(path).read_text())
    except (OSError, ValueError) as exc:
        return None, f"the capture cannot be read ({exc})"
    if not isinstance(data, dict) or data.get("capture") != CAPTURE_MARK:
        return None, "the capture was not written by ci-kit's capture plugin"
    return data, None


def prove(rel: str, info: dict, cap: dict) -> list[str]:
    """What this entrypoint's code failed to emit in this run's tests. Empty means proven."""
    own = {pathlib.PurePath(rel).stem}
    near = {pathlib.PurePath(f).stem for f in info["files"]}
    missing = []
    if not any(_scope_in(s["scope"], own) for s in cap.get("spans", [])):
        missing.append(f"{rel}: no span from its own code was captured (name the tracer after the module and exercise it in a test)")
    if not any(_scope_in(m["scope"], own) for m in cap.get("metrics", [])):
        missing.append(f"{rel}: no metric from its own code was captured")
    if not any(_scope_in(lg["scope"], own) for lg in cap.get("logs", [])):
        missing.append(f"{rel}: no log record from its own code was captured")
    if info["db"]:
        db = [s for s in cap.get("spans", []) if _scope_in(s["scope"], near) and s.get("kind") == "CLIENT"
              and (s["attributes"].get("db.system.name") or s["attributes"].get("db.system"))
              and s["attributes"].get("server.address")]
        if not db:
            missing.append(f"{rel} uses a database ({info['db'][0]}) but no database client span "
                           f"(kind CLIENT with db.system.name and server.address) was captured")
    if info["llm"]:
        gen = [s for s in cap.get("spans", []) if _scope_in(s["scope"], near)
               and (s["attributes"].get("gen_ai.provider.name") or s["attributes"].get("gen_ai.system"))]
        if not gen:
            missing.append(f"{rel} calls an LLM ({info['llm'][0]}) but no GenAI span was captured")
    return missing


def capture_problems(root: pathlib.Path, c: dict, entries: dict, capture: str | None) -> tuple[list[str], list[str], dict | None, bool]:
    """(problems, report, capture, client_work) for code that runs on its own (ci-kit #12, #15; Client A #36)."""
    problems, report = [], ["| Runs on its own | Why | Uses | Captured from its code |", "|---|---|---|---|"]
    cap, why = load_capture(capture)
    if cap is None:
        problems.append(f"[capture] runtime code was found but its telemetry is unproven: {why}")
    for rel, info in entries.items():
        uses = ", ".join(k for k in ("db", "llm") if info[k]) or "none"
        missing = prove(rel, info, cap) if cap else ["no capture"]
        problems += [f"[capture] {m}" for m in missing if cap]
        mark = "✅ spans, metrics, logs" + (", db span" if info["db"] else "") + (", GenAI span" if info["llm"] else "") \
            if not missing else "❌ " + "; ".join(missing)
        report.append(f"| `{rel}` | {info['why']} | {uses} | {mark} |")
    report.append("")
    if cap:
        problems += metric_key_problems(cap)
        problems += leak_problems(cap)
    problems += privacy_problems(root, c)
    client_problems, client_report, client_work = client_roster.check(root, c, cap)
    return problems + client_problems, report + client_report, cap, client_work


def github_api(token: str, api: str = "https://api.github.com"):
    """call(method, path, body=None) -> the decoded JSON of one GitHub REST call with the job token."""
    def call(method: str, path: str, body: dict | None = None):
        req = urllib.request.Request(f"{api}/{path}", method=method,  # nosemgrep: dynamic-urllib-use-detected -- fixed GitHub API host
                                     data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                                              "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:  # nosec B310 -- https GitHub API only  # nosemgrep: dynamic-urllib-use-detected
            return json.load(r)
    return call


def _code_files(root: pathlib.Path):
    for p in root.rglob("*.py"):
        if not SKIP_DIRS.intersection(p.relative_to(root).parts):
            yield p


def _test_exists(root: pathlib.Path, test_id: str) -> bool:
    path, _, name = test_id.partition("::")
    f = root / path
    return bool(name) and f.is_file() and re.search(rf"^\s*(async\s+)?def {re.escape(name)}\(", f.read_text(), re.M) is not None


def junit_results(path: str) -> dict[str, str]:
    """{ "tests/test_x.py::test_name": "passed" | "failed" | "skipped" }. Parametrized cases fold
    into their function: one failed or skipped case makes the function failed or skipped."""
    out: dict[str, str] = {}
    rank = {"passed": 0, "skipped": 1, "failed": 2}
    root = ET.parse(path).getroot()  # nosemgrep: use-defused-xml-parse -- trusted file, see the import
    for tc in root.iter("testcase"):
        mod = tc.get("classname", "").split(".")
        # classname "tests.test_x" or "tests.test_x.TestClass"
        file_parts = [p for p in mod if not p[:1].isupper()]
        tid = "/".join(file_parts) + ".py::" + tc.get("name", "").split("[", 1)[0]
        if tc.find("failure") is not None or tc.find("error") is not None:
            st = "failed"
        elif tc.find("skipped") is not None:
            st = "skipped"
        else:
            st = "passed"
        if rank[st] >= rank.get(out.get(tid, "passed"), 0):
            out[tid] = st
    return out


def check(root: pathlib.Path = ROOT, junit: str | None = None, proofs: str | None = None,
          tracker=None, today: datetime.date | None = None, *, capture: str | None = None,
          changed: list[str] | None = None, issue_api=None, repo_name: str = "") -> tuple[list[str], list[str]]:
    """Returns (problems, report_lines). An empty problems list means the contract is met.
    tracker(signal, exemption) finds or opens the exemption's GitHub issue (see github_tracker). capture is this run's
    telemetry-capture.json and changed the files a pull request changes (None on a push). issue_api(method, path, body)
    files a quality-floor issue in repo_name for a page under the UX floor (github_api)."""
    problems: list[str] = []
    contract_path = root / "otel-contract.toml"
    if not contract_path.is_file():
        return [f"{contract_path.name} is missing: every repo declares its telemetry contract"], []
    c = tomllib.loads(contract_path.read_text())
    repo, signals = c.get("repo", {}), c.get("signals", {})

    found = detect_runtime.detect(root)   # what runs on its own, read from workflows, containers and code (ci-kit #12)
    entries = found["entrypoints"]
    problems += [f"[capture] untraced: {u}" for u in found["untraced"]]
    no_runtime = str(repo.get("no_runtime_reason", "")).strip()
    if "no_runtime_reason" in repo and len(no_runtime.split()) < 5:
        problems.append("[repo] no_runtime_reason must say in a sentence why this repo runs nothing that could emit telemetry")
    if no_runtime:
        runs = [str(p.relative_to(root)) for g in RUNTIME_FILES for p in root.glob(g)
                if not SKIP_DIRS.intersection(p.relative_to(root).parts)]
        runs += [f"{rel}, which {info['why']}" for rel, info in entries.items()]
        m = RUNTIME_IMPORT.search("\n".join(p.read_text(errors="ignore") for p in _code_files(root)))
        if m:
            runs.append(f"`{m.group(0).strip()}`")
        for pkg in root.glob("**/package.json"):
            if not SKIP_DIRS.intersection(pkg.relative_to(root).parts):
                j = RUNTIME_JS.search(pkg.read_text(errors="ignore"))
                if j:
                    runs.append(f"{pkg.relative_to(root)} depends on {j.group(1)}")
        if runs:
            problems.append(f"[repo] no_runtime_reason is declared, but the repo runs something ({runs[0]}): remove it and prove traces, metrics, logs and export")
    # A repo that ships nothing that runs (CI tooling, docs) declares why; it still cannot hide a
    # database, LLM client or page behind a false flag.
    required = [] if no_runtime else list(ALWAYS)
    required += [sig for flag, sig in WHEN.items() if repo.get(flag)]
    for sig in required:
        if sig not in signals:
            problems.append(f"required signal [{'signals.' + sig}] is missing from otel-contract.toml")

    sources = "\n".join(p.read_text(errors="ignore") for p in _code_files(root))
    for flag, rx in DETECT.items():
        m = rx.search(sources)
        if m and not repo.get(flag):
            problems.append(f"[repo] {flag} = false, but the code has `{m.group(0).strip()}`: set it true and add [signals.{WHEN[flag]}]")
    for flag, key in (("has_database", "db"), ("calls_llm", "llm")):
        used = [f"{rel}: {info[key][0]}" for rel, info in entries.items() if info[key]]
        if used and not repo.get(flag):
            problems.append(f"[repo] {flag} = false, but runtime code uses it ({used[0]}): set it true and add [signals.{WHEN[flag]}]")
    if not repo.get("serves_pages"):
        exempt = {}
        for e in c.get("page_exemptions", []):
            if not str(e.get("reason", "")).strip():
                problems.append(f"[[page_exemptions]] {e.get('path')} has no reason: say why this page needs no web RUM")
            exempt[e.get("path")] = e
        pages = [p for g in PAGE_GLOBS for p in root.glob(g) if not SKIP_DIRS.intersection(p.relative_to(root).parts)]
        unexempt = [p for p in pages if str(p.relative_to(root)) not in exempt]
        if unexempt:
            problems.append(f"[repo] serves_pages = false, but the repo has page files ({unexempt[0].relative_to(root)}): add [signals.web_rum] or a [[page_exemptions]] entry with a reason")

    if "resource" in signals:
        attrs = signals["resource"].get("attributes", [])
        missing = [a for a in REQUIRED_RESOURCE_ATTRIBUTES if a not in attrs]
        if missing:
            problems.append(f"[signals.resource] attributes is missing {', '.join(missing)}: every signal carries the tag standard's section 1 tags")
    run_report: list[str] = []
    client_work = (c.get("clients") or {}).get("client_work", True) is not False
    cap = None
    if entries:   # ci-kit #12, #15: code that runs on its own is proven from what its tests emitted
        cp, run_report, cap, client_work = capture_problems(root, c, entries, capture)
        problems += cp
    else:
        run_report = ["Nothing here runs on its own (no scheduled, dispatched or deploying workflow starts a script, no "
                      "container), so no telemetry capture is required. Detected, not declared.",
                      *[f"- {n}" for n in found["ci"]], ""]
    if "diagnosability" in signals:
        problems += diagnosability_problems(signals["diagnosability"], client_work)
    bad_metric = [a for a in (signals.get("metrics") or {}).get("attributes", []) if a in NEVER_ON_METRICS]
    if bad_metric:
        problems.append(f"[signals.metrics] attributes lists {', '.join(bad_metric)}: high-cardinality keys go on spans and logs only (tag standard section 5)")
    problems += label_problems(root)
    problems += iam_problems(root, c)
    problems += telemetry_hygiene.problems(root)   # telemetry never feeds on itself (Research Gate 72219)
    # Google Cloud operations checks on the repo's Terraform (gcp_contract.py; Research Gate 69674, 69693)
    import gcp_contract  # noqa: E402  (scripts/, next to this file)
    gcp_problems, gcp_report = gcp_contract.problems(root, c, today or datetime.date.today())
    problems += gcp_problems

    results = junit_results(junit) if junit else {}
    # Past mistakes (Client A #23, Research Gate 69741): each stays guarded by a test that passed; a PR near one is shown it
    mp, mistakes_report = past_mistakes.problems(root, changed, results if junit else None, _test_exists)
    problems += mp
    changes_report: list[str] = []
    if changed is not None:   # change-aware (Client A #24, Research Gate 69619): a PR's tests exercise what it changes
        if cap is None and capture:
            cap, _ = load_capture(capture)
        cp, changes_report = change_signals.problems(root, changed, cap, c)
        problems += cp
    # Releases (Client A #19, Research Gate 69646): a CHANGELOG for code that runs on its own, tagged deploys, a recent drill
    problems += release_check.problems(root, c, entries, changed, today)
    # LLM gate (Client A #20, Research Gate 69730): code that calls an LLM gates its output; GenAI spans carry metadata only
    if entries:
        problems += llm_gate.contract_problems(c, entries, cap)
    # UX floor (Client A #21, Research Gate 69775): built public pages are findable; a page under 90 files an issue
    page_files = [p for g in PAGE_GLOBS for p in root.glob(g) if not SKIP_DIRS.intersection(p.relative_to(root).parts)]
    under: list = []
    ux_problems, ux_report = ux_floor.problems(root, c, bool(page_files), under)
    problems += ux_problems
    if under:   # under the floor: not this PR's failure, an issue the next PR must fix (pr-summary)
        if issue_api and repo_name:
            problems += ux_floor.file_floor_issues(under, repo_name, issue_api)
        ux_report += [f"Under the quality floor of {ux_floor.FLOOR}: " + ", ".join(f"`{pg}` {sc}" for pg, sc, _ in under)
                      + (" (quality-floor issue filed for the next PR)" if issue_api and repo_name
                         else " (not filed: no repository token)"), ""]
    named = any(spec.get("tests") for spec in signals.values())
    if named and not junit:
        problems.append("signals name tests but no test results (--junit) were given: a named test must be seen to run and pass in this run")
    proof = {}
    if named:
        if not proofs or not pathlib.Path(proofs).is_file():
            problems.append("signals name tests but there is no signal proof (prove_signals.py in the test job): each named test must be shown to fail when its signal is broken")
        else:
            data = json.loads(pathlib.Path(proofs).read_text())
            proof = data.get("proofs", {})
            problems += [f"signal proof: {p}" for p in data.get("problems", [])]
    report = ["## OpenTelemetry contract", "", *run_report, *mistakes_report, *changes_report, *ux_report,
              "| Signal | Proven by | Result | Fails when the signal breaks |", "|---|---|---|---|"]
    post: list[str] = []
    for sig, spec in signals.items():
        tests = spec.get("tests", [])
        if not tests:
            problems.append(f"[signals.{sig}] names no test: every signal is proven by a described test")
        for t in tests:
            if not _test_exists(root, t):
                problems.append(f"[signals.{sig}] names {t}, which does not exist")
                res = "missing"
            elif junit:
                res = results.get(t, "did not run")
                if res != "passed":
                    problems.append(f"[signals.{sig}] {t} {res} in this run: the signal is not proven")
            else:
                res = "exists"
            mark = {"passed": "✅", "exists": "✅"}.get(res, "❌")
            caught = (proof.get(sig) or {}).get(t) or []
            if named and proofs and not caught and not any(t in p for p in problems):
                problems.append(f"[signals.{sig}] {t} is not proven to fail when {sig} breaks: it is the signal's word, not evidence")
            report.append(f"| {sig} | `{t.split('::', 1)[1] if '::' in t else t}` | {mark} {res} | {'✅ ' + caught[0] if caught else '❌ not proven'} |")
        post += [f"{sig}: {p}" for p in spec.get("post_deploy", [])]

    col = c.get("collector", {})
    cfg_path = root / col.get("config", "")
    backends = col.get("backends", [])
    if no_runtime and not col:
        report += ["", f"No runtime: {no_runtime}"]
    elif not col.get("config") or not cfg_path.is_file():
        problems.append("[collector] config is missing: name the Collector config that routes every signal")
    elif not backends:
        problems.append("[collector] backends is empty: name the backends every signal must reach")
    else:
        cfg = yaml.safe_load(cfg_path.read_text()) or {}
        pipes = (cfg.get("service") or {}).get("pipelines") or {}
        defined = set((cfg.get("exporters") or {}).keys())
        for b in backends:
            if b not in defined:
                problems.append(f"{cfg_path.name}: backend exporter `{b}` is not configured")
        for pipe in PIPELINES:
            exp = (pipes.get(pipe) or {}).get("exporters") or []
            missing = [b for b in backends if b not in exp]
            if pipe not in pipes:
                problems.append(f"{cfg_path.name}: no `{pipe}` pipeline, so {pipe} reach no backend")
            elif missing:
                problems.append(f"{cfg_path.name}: the `{pipe}` pipeline does not export to {', '.join(missing)}")
        report += ["", f"Collector `{col['config']}` sends traces, metrics and logs to: {', '.join(backends)}."]

    if post:
        report += ["", "### Not tested in CI (post-deploy checks)", *[f"- {p}" for p in post]]
    if gcp_report:
        report += ["", *gcp_report]
    exempt_report: list[str] = []
    exemptions, entry_problems = exemption_problems(c, today or datetime.date.today())
    if exemptions or entry_problems:
        exempt_report = ["## ⚠️ Exempted signals (not built yet, each tracked by an issue)", "",
                         "| Signal | Expires | Issue | Problems exempted | Reason |", "|---|---|---|---|---|"]
    for e in exemptions:
        sig = e["signal"]
        covered = [p for p in problems if _covers(p, sig)]
        if tracker is None:
            entry_problems.append(f"[[exemptions]] {sig}: no issue tracker (GH_TOKEN with issues: write and GITHUB_REPOSITORY): every exemption needs an issue")
            issue = "none"
        else:
            try:
                t = tracker(sig, e)
            except Exception as exc:  # noqa: BLE001 -- any failure to track it means it is not tracked
                entry_problems.append(f"[[exemptions]] {sig}: its issue could not be found or opened ({type(exc).__name__}): give the job issues: write")
                t = None
            if t and t["state"] != "open":
                entry_problems.append(f"[[exemptions]] {sig}: issue #{t['number']} is closed but the exemption is still in otel-contract.toml: remove it, or reopen the issue if the signal is not built")
            issue = f"[#{t['number']}]({t['url']}){' (opened by this run)' if t['created'] else ''}" if t else "none"
        problems = [p for p in problems if not _covers(p, sig)]
        exempt_report.append(f"| {sig} | {e['expires']} | {issue} | {len(covered)} | {e['reason']} |")
    problems += entry_problems
    if exempt_report:
        exempt_report.append("")
    report = exempt_report + report
    report += ["", "✅ contract met" + (" (with the exemptions above)" if exemptions else "") if not problems
               else f"❌ {len(problems)} problem(s):", *[f"- {p}" for p in problems]]
    return problems, report


def main(argv: list[str]) -> int:
    junit = argv[argv.index("--junit") + 1] if "--junit" in argv else None
    proofs = argv[argv.index("--proofs") + 1] if "--proofs" in argv else None
    root = pathlib.Path(argv[argv.index("--root") + 1]).resolve() if "--root" in argv else ROOT
    # The action's capture step sets these, so the contract step needs no new arguments (ci-kit #12, Client A #24).
    capture = argv[argv.index("--capture") + 1] if "--capture" in argv else os.environ.get("CI_KIT_OTEL_CAPTURE") or None
    changed_file = argv[argv.index("--changed") + 1] if "--changed" in argv else os.environ.get("CI_KIT_OTEL_CHANGED") or None
    changed = None
    if changed_file:
        changed = [ln.strip() for ln in pathlib.Path(changed_file).read_text().splitlines() if ln.strip()]
    repo, token = os.environ.get("GITHUB_REPOSITORY", ""), os.environ.get("GH_TOKEN", "")
    tracker = github_tracker(repo, token, os.environ.get("GITHUB_API_URL", "https://api.github.com")) if repo and token else None
    api = github_api(token, os.environ.get("GITHUB_API_URL", "https://api.github.com")) if repo and token else None
    problems, report = check(root, junit, proofs, tracker, capture=capture, changed=changed, issue_api=api, repo_name=repo)
    print("\n".join(report))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
