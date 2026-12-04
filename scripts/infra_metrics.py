"""infra_metrics: each Google Cloud service declares, in Terraform, the metrics that find and explain a failure.

Port of ci-kit-fork's infra_metrics.py (Client A #16) to Google Cloud and Terraform. Research Gate 69693 (which metrics
find and diagnose failures: CPU, memory, instances, startup, request rate, latency histograms, errors, connection
pools, queue depth and job duration; durations as histograms, since percentiles cannot come from an average).
Called from check_otel_contract.py through gcp_contract.py; problems start with "[infra]".

Two halves.

In CI: for each service (the `service` label of its Terraform resources), every metric its resources call for is
covered by a google_monitoring_alert_policy or a google_monitoring_dashboard of that service. An alert policy belongs
to the service in its user_labels; a dashboard when its JSON carries a `service` label. What a resource calls for
(Google's metric types; ASPECTS below):
  * Cloud Run service: CPU, memory, instance count, startup latency, request count, request latency (a distribution),
    and errors (request_count split by response_code_class)
  * Cloud Run job: CPU, memory, running task attempts, failed executions, and job duration. Cloud Run publishes no
    execution duration metric, so the job's code emits one (a metric type holding "duration", custom or log-based)
  * Compute Engine VM: CPU, memory (agent.googleapis.com, which needs the Ops Agent: memory is not in the host view)
    and uptime
  * Cloud SQL: CPU, memory, connections (the server side of the connection pool) and database/up
  * Pub/Sub subscription and Cloud Tasks queue: queue depth
A kind this check does not know yet (a Cloud Function, a GKE cluster) is listed on the report, not failed.

Scheduled (`check: infra-review`), from a job signed in to Google Cloud with a read-only identity: every metric above
and every [[slo]] SLI has recent datapoints in Cloud Monitoring for the service's resource, and every alert policy the
Terraform names literally exists and is enabled. A metric whose datapoints stopped, an alert that was deleted or
disabled by hand, and a collection that failed or came back empty each fail the review.

    python infra_metrics.py --review --project P --policies policies.json [--hours 25] [--summary FILE]
        # reads the repo's Terraform and otel-contract.toml from the working directory; GCP_ACCESS_TOKEN in env
"""
from __future__ import annotations

import datetime
import json
import os
import pathlib
import re
import sys
import tomllib
import urllib.parse
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import gcp_terraform as tf  # noqa: E402
import slo_check  # noqa: E402

RUN = "run.googleapis.com/"
SQL = "cloudsql.googleapis.com/database/"
CUSTOM_DURATION = re.compile(r'"((?:workload|custom|prometheus|external)\.googleapis\.com/[^"\s\\]*duration[^"\s\\]*'
                             r'|logging\.googleapis\.com/user/[^"\s\\]*duration[^"\s\\]*)\\?"')
# kind -> (monitored resource type, resource label holding the resource's name), for the live review's filter
MONITORED = {"run_service": ("cloud_run_revision", "service_name"), "run_job": ("cloud_run_job", "job_name"),
             "vm": ("gce_instance", None), "sql": ("cloudsql_database", "database_id"),
             "subscription": ("pubsub_subscription", "subscription_id"), "queue": ("cloud_tasks_queue", "queue_id")}
KINDS = {"google_cloud_run_v2_service": "run_service", "google_cloud_run_service": "run_service",
         "google_cloud_run_v2_job": "run_job", "google_compute_instance": "vm", "google_sql_database_instance": "sql",
         "google_pubsub_subscription": "subscription", "google_cloud_tasks_queue": "queue"}
NOT_COVERED_YET = ("google_cloudfunctions2_function", "google_container_cluster",
                   "google_compute_region_instance_group_manager", "google_compute_instance_group_manager")
# kind -> aspect -> (metric types that cover it, a word the same alert or dashboard must also hold, or None)
ASPECTS: dict[str, dict[str, tuple[tuple[str, ...], str | None]]] = {
    "run_service": {
        "cpu": ((RUN + "container/cpu/utilizations",), None),
        "memory": ((RUN + "container/memory/utilizations",), None),
        "instances": ((RUN + "container/instance_count",), None),
        "startup": ((RUN + "container/startup_latencies",), None),
        "request count": ((RUN + "request_count",), None),
        "latency histogram": ((RUN + "request_latencies",), None),
        "errors": ((RUN + "request_count",), "response_code_class"),
    },
    "run_job": {
        "cpu": ((RUN + "container/cpu/utilizations", RUN + "container/cpu/allocation_time"), None),
        "memory": ((RUN + "container/memory/utilizations", RUN + "container/memory/allocation_time"), None),
        "instances": ((RUN + "job/running_task_attempts", RUN + "job/running_executions"), None),
        "errors": ((RUN + "job/completed_execution_count", RUN + "job/completed_task_attempt_count"), "failed"),
        "job duration": ((), None),   # a custom or log-based metric: CUSTOM_DURATION
    },
    "vm": {
        "cpu": (("compute.googleapis.com/instance/cpu/utilization",), None),
        "memory": (("agent.googleapis.com/memory/percent_used",), None),
        "instances": (("compute.googleapis.com/instance/uptime",), None),
    },
    "sql": {
        "cpu": ((SQL + "cpu/utilization",), None),
        "memory": ((SQL + "memory/utilization",), None),
        "db pool": ((SQL + "postgresql/num_backends", SQL + "network/connections"), None),
        "instances": ((SQL + "up",), None),
    },
    "subscription": {"queue depth": (("pubsub.googleapis.com/subscription/num_undelivered_messages",
                                      "pubsub.googleapis.com/subscription/oldest_unacked_message_age"), None)},
    "queue": {"queue depth": (("cloudtasks.googleapis.com/queue/depth",), None)},
}
HINT = {("vm", "memory"): " (install the Ops Agent: guest memory is not in the host view)"}


class CollectionFailed(RuntimeError):
    """A live collection failed or came back empty, so the review would report on nothing."""


def _dashboards(resources: list[tf.Resource]) -> list[tuple[str | None, str]]:
    """(service, text) of each dashboard: its body plus a JSON file it loads with file(...)."""
    out = []
    for r in resources:
        if r.kind != "google_monitoring_dashboard":
            continue
        text = r.text()
        for path in re.findall(r'file\(\s*"(?:\$\{path\.module\}/)?([^"]+)"\s*\)', text):
            f = r.module.path / path
            if f.is_file():
                text += "\n" + f.read_text(errors="ignore")
        m = re.search(r'"?service"?\s*[:=]\s*"([^"$]+)"', text)
        out.append((m.group(1) if m else None, text))
    return out


def coverage(resources: list[tf.Resource]) -> dict[str, list[str]]:
    """{service: [text of each alert policy and dashboard that belongs to it]}"""
    out: dict[str, list[str]] = {}
    for r in resources:
        if r.kind == "google_monitoring_alert_policy" and r.service():
            out.setdefault(r.service(), []).append(r.text())
    for svc, text in _dashboards(resources):
        if svc:
            out.setdefault(svc, []).append(text)
    return out


def _covered(kind: str, aspect: str, texts: list[str]) -> str | None:
    """The metric type that covers this aspect in one of the texts, else None."""
    metrics, also = ASPECTS[kind][aspect]
    if kind == "run_job" and aspect == "job duration":
        for t in texts:
            m = CUSTOM_DURATION.search(t)
            if m:
                return m.group(1)
        return None
    for t in texts:
        for metric in metrics:
            if tf.mentions(t, metric) and (also is None or also in t):
                return metric
    return None


def inventory(resources: list[tf.Resource]) -> tuple[dict[str, list[tf.Resource]], list[str]]:
    """{service: resources of a known kind} and problems for those whose service label cannot be read."""
    out: dict[str, list[tf.Resource]] = {}
    bad = []
    for r in resources:
        if r.kind not in KINDS:
            continue
        svc = r.service()
        if not svc:
            bad.append(f"[infra] {r.file}: {r.address} has no literal `service` label, so its metrics cannot be matched to "
                       "a service: write the label literally (or in a locals map)")
            continue
        out.setdefault(svc, []).append(r)
    return out, bad


def problems(root: pathlib.Path, contract: dict, resources: list[tf.Resource]) -> tuple[list[str], list[str]]:
    inv, out = inventory(resources)
    cov = coverage(resources)
    rows = []
    for svc in sorted(inv):
        texts = cov.get(svc, [])
        for r in inv[svc]:
            kind = KINDS[r.kind]
            for aspect in ASPECTS[kind]:
                metric = _covered(kind, aspect, texts)
                if not metric:
                    names = " or ".join(ASPECTS[kind][aspect][0]) or ("a custom or log-based metric whose type holds "
                                                                       "\"duration\" (Cloud Run publishes none for jobs)")
                    also = ASPECTS[kind][aspect][1]
                    out.append(f"[infra] service {svc}: {r.address} has no {aspect} coverage: no alert policy or dashboard "
                               f"of service {svc} reads {names}{' split by ' + also if also else ''}{HINT.get((kind, aspect), '')}")
                rows.append(f"| {svc} | `{r.address}` | {aspect} | {'✅ ' + metric if metric else '❌'} |")
    later = sorted({r.address for r in resources if r.kind in NOT_COVERED_YET})
    report = ["### Infrastructure metrics (Google Cloud, Research Gate 69693)", "",
              "| Service | Resource | Covers | Metric in an alert or dashboard |", "|---|---|---|---|", *rows, ""] if rows else []
    if later:
        report += [f"Not covered by this check yet (its metrics are not checked): {', '.join(later)}", ""]
    return out, report


# ── the live review (infra-review) ────────────────────────────────────────────────────────────────────────────────


def plan(resources: list[tf.Resource], contract: dict, project: str) -> list[dict]:
    """The metrics the live review reads: one Cloud Monitoring time series filter per (resource, metric)."""
    inv, _ = inventory(resources)
    cov = coverage(resources)
    out, seen = [], set()

    def add(svc: str, what: str, metric: str, kind: str | None, name: str | None):
        rtype, label = MONITORED.get(kind or "", (None, None))
        flt = f'metric.type = "{metric}"'
        if rtype and not slo_check.code_emitted(metric):
            flt += f' AND resource.type = "{rtype}"'
            if name and label:
                flt += f' AND resource.labels.{label} = "{project + ":" + name if kind == "sql" else name}"'
            elif name and kind == "vm" and metric.startswith("compute.googleapis.com/"):
                flt += f' AND metric.labels.instance_name = "{name}"'
        if flt not in seen:
            seen.add(flt)
            out.append({"id": f"q{len(out) + 1:03d}", "service": svc, "what": what, "metric": metric, "filter": flt})

    for svc in sorted(inv):
        for r in inv[svc]:
            kind, name = KINDS[r.kind], tf.literal(r.attrs().get("name"))
            name = name if isinstance(name, str) else None
            for aspect, (metrics, _also) in ASPECTS[kind].items():
                metric = _covered(kind, aspect, cov.get(svc, [])) or (metrics[0] if metrics else None)
                if metric:
                    add(svc, f"{r.address} {aspect}", metric, kind, name)
    for s in contract.get("slo") or []:
        sli = str(s.get("sli") or "")
        if sli:
            # the service's one resource whose platform metrics share the SLI's domain (run.googleapis.com/ ...)
            same = [r for r in inv.get(s.get("service"), [])
                    if any(m.split("/")[0] == sli.split("/")[0] for a in ASPECTS[KINDS[r.kind]].values() for m in a[0])]
            r = same[0] if len(same) == 1 else None
            name = tf.literal(r.attrs().get("name")) if r else None
            add(str(s.get("service")), "SLI", sli, KINDS[r.kind] if r else None, name if isinstance(name, str) else None)
    return out


def declared_policies(resources: list[tf.Resource]) -> list[tuple[str, str]]:
    """(address, display_name) of every alert policy whose display name is literal (for_each names are not)."""
    out = []
    for r in resources:
        if r.kind == "google_monitoring_alert_policy" and "for_each" not in r.attrs() and "count" not in r.attrs():
            name = tf.literal(r.attrs().get("display_name"))
            if isinstance(name, str):
                out.append((r.address, name))
    return out


def collect(queries: list[dict], fetch, project: str, hours: float, now: datetime.datetime) -> dict[str, dict]:
    """{query id: the Cloud Monitoring timeSeries.list response, or {"error": why}}. fetch(url) -> parsed JSON."""
    start = (now - datetime.timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
    end = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    out = {}
    for q in queries:
        url = (f"https://monitoring.googleapis.com/v3/projects/{urllib.parse.quote(project)}/timeSeries?"
               + urllib.parse.urlencode({"filter": q["filter"], "interval.startTime": start, "interval.endTime": end,
                                         "view": "HEADERS", "pageSize": "1"}))
        try:
            out[q["id"]] = fetch(url)
        except Exception as exc:  # noqa: BLE001 -- any failure to read is a failed collection, reported by the review
            out[q["id"]] = {"error": f"{type(exc).__name__}: {getattr(exc, 'code', '') or exc}"}
    return out


def load_policies(path: pathlib.Path) -> list[dict]:
    """`gcloud monitoring policies list --format=json`. A missing, empty or unreadable file means the command failed."""
    if not path.is_file():
        raise CollectionFailed(f"{path.name} is missing: `gcloud monitoring policies list` did not run")
    try:
        data = json.loads(path.read_text().strip())
    except ValueError:
        raise CollectionFailed(f"{path.name} is empty or not JSON: `gcloud monitoring policies list` failed, so this "
                               "review would report on nothing") from None
    if not isinstance(data, list):
        raise CollectionFailed(f"{path.name} is not a list of alert policies")
    return data


def review(queries: list[dict], results: dict[str, dict], declared: list[tuple[str, str]],
           live_policies: list[dict]) -> tuple[list[str], list[str]]:
    if not queries:
        raise CollectionFailed("the Terraform declares no service this review knows (Cloud Run, Compute Engine, Cloud SQL, "
                               "Pub/Sub, Cloud Tasks) and otel-contract.toml no [[slo]]: nothing would be reviewed")
    if declared and not live_policies:
        raise CollectionFailed("Cloud Monitoring returned no alert policies at all while the Terraform declares "
                               f"{len(declared)}: the identity cannot list them (roles/monitoring.viewer) or the project "
                               "is wrong")
    out, rows = [], []
    for q in queries:
        r = results.get(q["id"])
        if r is None or "error" in r:
            out.append(f"{q['service']}: could not read {q['metric']} ({(r or {}).get('error', 'not collected')}): "
                       "the review cannot say whether it reports")
            rows.append(f"| {q['service']} | {q['what']} | `{q['metric']}` | ❌ not read |")
            continue
        n = len(r.get("timeSeries") or [])
        if not n:
            hint = HINT.get(("vm", "memory"), "") if q["metric"].startswith("agent.googleapis.com/memory") else ""
            out.append(f"{q['service']}: {q['what']}: no {q['metric']} datapoints in the review window{hint}")
        rows.append(f"| {q['service']} | {q['what']} | `{q['metric']}` | {'✅ reporting' if n else '❌ none'} |")
    live = {p.get("displayName"): p for p in live_policies}
    for addr, name in declared:
        p = live.get(name)
        if p is None:
            out.append(f"alert policy {name!r} ({addr}) is in the Terraform but not in Cloud Monitoring: apply it, or "
                       "find who deleted it")
        elif p.get("enabled") is False:
            out.append(f"alert policy {name!r} ({addr}) is disabled in Cloud Monitoring, so it cannot fire")
        rows.append(f"| alerts | `{addr}` | {name} | {'❌ missing' if p is None else ('❌ disabled' if p.get('enabled') is False else '✅ enabled')} |")
    report = ["## Google Cloud infrastructure metrics review", "", "| Service | What | Metric or policy | Live |",
              "|---|---|---|---|", *rows, "",
              "✅ every declared metric reports and every declared alert policy is live" if not out
              else f"❌ {len(out)} problem(s):", *[f"- {p}" for p in out]]
    return out, report


def _fetch(token: str):
    def fetch(url: str):
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})  # nosemgrep: dynamic-urllib-use-detected -- fixed Monitoring API host
        with urllib.request.urlopen(req, timeout=60) as r:  # nosec B310 -- https Cloud Monitoring API only  # nosemgrep: dynamic-urllib-use-detected
            return json.load(r)
    return fetch


def main(argv: list[str]) -> int:
    root = pathlib.Path(argv[argv.index("--root") + 1]) if "--root" in argv else pathlib.Path.cwd()
    project = argv[argv.index("--project") + 1]
    hours = float(argv[argv.index("--hours") + 1]) if "--hours" in argv else 25.0
    contract_path = root / "otel-contract.toml"
    contract = tomllib.loads(contract_path.read_text()) if contract_path.is_file() else {}
    resources = tf.load(root)
    try:
        policies = load_policies(pathlib.Path(argv[argv.index("--policies") + 1]))
        token = os.environ.get("GCP_ACCESS_TOKEN", "")
        if not token:
            raise CollectionFailed("GCP_ACCESS_TOKEN is empty: the sign-in step did not produce an access token")
        queries = plan(resources, contract, project)
        results = collect(queries, _fetch(token), project, hours, datetime.datetime.now(datetime.timezone.utc))
        problems_, report = review(queries, results, declared_policies(resources), policies)
    except CollectionFailed as exc:
        problems_, report = [str(exc)], ["## Google Cloud infrastructure metrics review", "", f"❌ {exc}"]
    text = "\n".join(report) + "\n"
    print(text)
    if "--summary" in argv:
        with open(argv[argv.index("--summary") + 1], "a") as fh:
            fh.write(text)
    return 1 if problems_ else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
