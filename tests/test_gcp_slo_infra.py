"""Google Cloud SLOs, burn-rate alerts and infrastructure metrics, read from Terraform (Research Gate 69674, 69693).

Every case runs on a copy of the synthetic fixture in tests/fixtures/gcp (a Cloud Run service, a Cloud Run job fed by
Pub/Sub, a Cloud SQL instance), edited for the case. The live review reads recorded, synthetic Cloud Monitoring JSON;
no test calls Google Cloud.
"""
from __future__ import annotations

import copy
import datetime
import json
import pathlib
import shutil
import sys

import pytest
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_otel_contract as occ  # noqa: E402
import gcp_contract  # noqa: E402
import gcp_terraform as tf  # noqa: E402
import infra_metrics as im  # noqa: E402
import slo_check as sc  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "gcp"
METRIC_TEST = "tests/test_t.py::test_metric"
API = {"service": "api", "slo": "google_monitoring_slo.api_availability", "sli": "run.googleapis.com/request_count",
       "objective": 99.5, "window_days": 28}
NIGHTLY = {"service": "nightly", "slo": "google_monitoring_slo.nightly_success", "sli": "workload.googleapis.com/nightly.runs",
           "objective": 99.0, "window_days": 28, "tests": [METRIC_TEST]}
CONTRACT = {"signals": {"metrics": {"tests": [METRIC_TEST]}}, "slo": [API, NIGHTLY]}
NOW = datetime.datetime(2026, 10, 31, 12, 0, tzinfo=datetime.timezone.utc)


def repo(tmp_path, edits=(), extra=None):
    """A copy of the fixture with (file, old, new) edits applied and optional extra .tf files."""
    dst = tmp_path / "repo"
    shutil.copytree(FIXTURE, dst)
    for name, old, new in edits:
        f = dst / "terraform" / name
        text = f.read_text()
        assert text.count(old) >= 1, (name, old)
        f.write_text(text.replace(old, new))
    for name, text in (extra or {}).items():
        (dst / "terraform" / name).write_text(text)
    return dst


def slo_problems(tmp_path, edits=(), contract=None, extra=None):
    r = repo(tmp_path, edits, extra)
    return sc.problems(r, contract if contract is not None else CONTRACT, tf.load(r))[0]


def infra_problems(tmp_path, edits=(), extra=None):
    r = repo(tmp_path, edits, extra)
    return im.problems(r, CONTRACT, tf.load(r))[0]


def with_slo(**kw):
    c = copy.deepcopy(CONTRACT)
    c["slo"][0].update(kw)
    return c


# ── the Terraform reader ──────────────────────────────────────────────────────────────────────────────────────────


def test_a_brace_inside_a_string_does_not_end_the_block():
    """A `}` inside a quoted string (a filter or a display name) is text, not the end of the resource body, so the attributes after it are still read."""
    body = 'display_name = "odd } name"\ncombiner = "AND"\n'
    attrs, _ = tf.parse(body)
    assert attrs["combiner"] == '"AND"' and tf.block_body("{" + body + "}", 1) == body


def test_labels_resolve_through_locals_merge_and_provider_defaults(tmp_path):
    """A resource's service label is read from its own map, a local, merge(local, {...}), or the provider's default_labels (not for Cloud SQL or monitoring resources, which keep their own)."""
    extra = {"x.tf": 'resource "google_cloud_run_v2_service" "plain" {\n  name = "plain"\n}\n'
                     'resource "google_sql_database_instance" "bare" {\n  name = "bare"\n  settings {\n    tier = "x"\n  }\n}\n'}
    r = repo(tmp_path, [("main.tf", '  default_labels = {\n', '  default_labels = {\n    service       = "web"\n')], extra)
    res = {x.address: x for x in tf.load(r)}
    assert res["google_cloud_run_v2_service.plain"].service() == "web"          # provider default_labels
    assert res["google_sql_database_instance.bare"].service() is None          # defaults never reach user_labels
    assert res["google_sql_database_instance.db"].service() == "api"            # settings.user_labels = local.sql_labels
    assert res["google_monitoring_alert_policy.sql_saturation"].service() == "api"   # merge(local.api_labels, {...})
    assert res["google_monitoring_slo.api_availability"].service() == "api"


def test_a_label_map_from_a_variable_is_unresolved_not_guessed(tmp_path):
    """Labels from a variable cannot be read statically, so the resource's service is unknown and the check says so instead of guessing."""
    edits = [("main.tf", 'labels = {\n    service = "api"\n  }', "labels = var.api_labels")]
    probs = slo_problems(tmp_path, edits)
    assert any("google_cloud_run_v2_service.api has no literal `service` label" in p for p in probs)
    r = repo(tmp_path / "b", edits)
    [api] = [x for x in tf.load(r) if x.address == "google_cloud_run_v2_service.api"]
    assert api.labels() is None   # not the provider defaults alone: those would hide the unread map


def test_a_metric_named_through_a_for_each_locals_map_counts_as_named():
    """A filter built as "cloudsql.googleapis.com/${each.value.metric}" over a locals map of metric paths names each metric in that map."""
    text = 'filter = "metric.type = \\"cloudsql.googleapis.com/${each.value.metric}\\""\nx = { metric = "database/cpu/utilization" }'
    assert tf.mentions(text, "cloudsql.googleapis.com/database/cpu/utilization")
    assert not tf.mentions(text, "cloudsql.googleapis.com/database/memory/utilization")


def test_a_longer_metric_name_does_not_count_as_a_shorter_one():
    """An alert on cloudsql database/uptime does not cover database/up: a metric type is matched whole, never as a prefix."""
    assert not tf.mentions('filter = "metric.type = \\"cloudsql.googleapis.com/database/uptime\\""', "cloudsql.googleapis.com/database/up")
    assert tf.mentions('filter = "metric.type = \\"cloudsql.googleapis.com/database/up\\""', "cloudsql.googleapis.com/database/up")


def test_a_resource_reads_the_locals_it_references(tmp_path):
    """An alert policy whose for_each and labels come from locals is read together with those locals, so its metrics and its service are found."""
    r = repo(tmp_path)
    [p] = [x for x in tf.load(r) if x.address == "google_monitoring_alert_policy.api_saturation"]
    assert "container/instance_count" in p.text() and "container/instance_count" not in p.body


# ── SLOs ──────────────────────────────────────────────────────────────────────────────────────────────────────────


def test_services_with_complete_slos_and_burn_rate_alerts_pass(tmp_path):
    """A Cloud Run service and a Cloud Run job, each with an SLO in Terraform, two multi-window burn-rate policies (14.4 over 1h/5m, 6 over 6h/30m) and a proven SLI, pass (research 69674)."""
    r = repo(tmp_path)
    probs, report = sc.problems(r, CONTRACT, tf.load(r))
    assert probs == [] and any("14.4x 1h/5m, 6x 6h/30m" in line for line in report)


@pytest.mark.parametrize("kind", ["google_cloud_run_v2_job", "google_cloud_run_v2_service", "google_compute_instance"])
def test_a_running_service_with_no_slo_fails(tmp_path, kind):
    """Every service that runs (a Cloud Run service or job, a VM) needs an [[slo]]: an outage nobody has an objective for is never measured."""
    extra = {"x.tf": f'resource "{kind}" "solo" {{\n  name = "solo"\n  labels = {{\n    service = "solo"\n  }}\n}}\n'}
    assert any("service solo runs" in p and "no [[slo]] names it" in p for p in slo_problems(tmp_path, extra=extra))


@pytest.mark.parametrize("kw,words", [({"objective": 100}, "objective must be"), ({"objective": 0}, "objective must be"),
                                      ({"window_days": 0}, "window_days must be"), ({"window_days": 31}, "window_days must be")])
def test_an_objective_or_window_out_of_range_fails(tmp_path, kw, words):
    """An objective of 100% leaves no error budget and 0% means nothing; Cloud Monitoring's rolling window is 1 to 30 days."""
    assert any(words in p for p in slo_problems(tmp_path, contract=with_slo(**kw)))


def test_an_slo_that_is_not_in_the_terraform_fails(tmp_path):
    """The [[slo]] must name a google_monitoring_slo that exists in the repo's Terraform: an SLO only in a TOML file measures nothing."""
    assert any("not a google_monitoring_slo" in p for p in slo_problems(tmp_path, contract=with_slo(slo="google_monitoring_slo.gone")))
    assert any("not a google_monitoring_slo" in p for p in
               slo_problems(tmp_path / "b", contract=with_slo(slo="google_monitoring_alert_policy.api_fast_burn")))


def test_an_slo_that_reads_another_metric_fails(tmp_path):
    """The Terraform SLO's filters must name the declared SLI metric, or its alerts read something else."""
    assert any("never names the SLI metric" in p for p in slo_problems(tmp_path, contract=with_slo(sli="run.googleapis.com/request_latencies")))


def test_an_slo_goal_or_window_that_disagrees_with_the_declaration_fails(tmp_path):
    """The SLO's literal goal and rolling_period_days must match the declared objective and window, so the contract and Cloud Monitoring agree."""
    assert any("goal 0.995 is not the declared objective 99.9%" in p for p in slo_problems(tmp_path, contract=with_slo(objective=99.9)))
    assert any("rolling_period_days 28 is not the declared window_days 7" in p
               for p in slo_problems(tmp_path / "b", contract=with_slo(window_days=7)))
    assert any("sets no goal" in p for p in slo_problems(tmp_path / "c", [("slo.tf", "  goal                = 0.995\n", "")]))


def test_one_burn_rate_policy_is_not_enough(tmp_path):
    """Fewer than two multi-window burn-rate policies fail: one window pair either pages late or pages on noise (the Workbook pairs a fast and a slow burn)."""
    edits = [("slo.tf", 'resource "google_monitoring_alert_policy" "api_slow_burn"', 'resource "google_monitoring_alert_policy_x" "api_slow_burn"')]
    assert any("1 multi-window burn-rate alert policy on google_monitoring_slo.api_availability" in p for p in slo_problems(tmp_path, edits))


def test_two_policies_with_the_same_long_window_are_one_burn_rate(tmp_path):
    """Two burn-rate policies over the same long window are one burn rate twice, not multi-burn-rate: they need different long windows."""
    edits = [("slo.tf", '\\"21600s\\"', '\\"3600s\\"'), ("slo.tf", '\\"1800s\\"', '\\"300s\\"')]
    assert any("multi-window burn-rate alert policies on google_monitoring_slo.api_availability" in p for p in slo_problems(tmp_path, edits))


@pytest.mark.parametrize("edits,why", [
    ([("slo.tf", '  conditions {\n    display_name = "burn rate over 5m above 14.4"', '  extra {\n    display_name = "burn rate over 5m above 14.4"')], "has one burn-rate window"),
    ([("slo.tf", 'display_name = "api: fast error budget burn"\n  combiner     = "AND"', 'display_name = "api: fast error budget burn"\n  combiner     = "OR"')], "use combiner = \"AND\""),
    ([("slo.tf", '\\"300s\\")"\n      comparison      = "COMPARISON_GT"\n      threshold_value = 14.4', '\\"300s\\")"\n      comparison      = "COMPARISON_GT"\n      threshold_value = 10')], "one literal threshold_value"),
    ([("slo.tf", "threshold_value = 14.4", "threshold_value = 1")], "above 1 is needed"),
    ([("slo.tf", '\\"300s\\"', '\\"3000s\\"')], "about a twelfth of the long one"),
    ([("slo.tf", '\\"300s\\"', '\\"60s\\"')], "about a twelfth of the long one"),
])
def test_a_policy_that_is_not_a_multi_window_burn_rate_alert_is_not_counted(tmp_path, edits, why):
    """A burn-rate policy counts only when it ANDs two or more windows at one literal rate above 1, with the short window 1/24 to 1/6 of the long one (SRE Workbook)."""
    probs = slo_problems(tmp_path, edits)
    assert any("api_fast_burn is not counted" in p and why in p for p in probs), probs


def test_a_burn_rate_policy_that_notifies_nobody_is_not_counted(tmp_path):
    """A burn-rate policy with no notification_channels pages nobody, so it does not count."""
    text = (FIXTURE / "terraform" / "slo.tf").read_text()
    start = text.index('resource "google_monitoring_alert_policy" "api_fast_burn"')
    cut = text.index("  notification_channels", start)
    edits = [("slo.tf", text[cut:text.index("\n", cut) + 1], "")]
    assert any("api_fast_burn is not counted" in p and "notifies nobody" in p for p in slo_problems(tmp_path, edits))


def test_a_burn_rate_alert_may_name_the_slo_by_its_literal_id(tmp_path):
    """select_slo_burn_rate on the SLO's literal resource name (ending in its slo_id) counts like a reference to the Terraform resource."""
    lit = '\\"projects/example-project/services/api/serviceLevelObjectives/api-availability\\"'
    edits = [("slo.tf", '\\"${google_monitoring_slo.api_availability.name}\\"', lit)]
    assert slo_problems(tmp_path, edits) == []


def test_an_sli_the_code_emits_needs_a_proven_test(tmp_path):
    """When the SLI is a metric the code emits, the [[slo]] names tests from [signals.metrics], which must pass in the run and fail when the emitter breaks; an alert on a metric nobody emits never fires."""
    c = copy.deepcopy(CONTRACT)
    c["slo"][1]["tests"] = []
    assert any("names the tests that prove it is emitted" in p for p in slo_problems(tmp_path, contract=c))
    c["slo"][1]["tests"] = ["tests/test_t.py::test_other"]
    assert any("test_other is not in [signals.metrics].tests" in p for p in slo_problems(tmp_path / "b", contract=c))


@pytest.mark.parametrize("metric,emitted_by_code", [
    ("workload.googleapis.com/x.runs", True), ("custom.googleapis.com/x", True), ("prometheus.googleapis.com/x/counter", True),
    ("logging.googleapis.com/user/x_errors", True), ("run.googleapis.com/request_count", False),
    ("cloudsql.googleapis.com/database/up", False), ("logging.googleapis.com/log_entry_count", False),
])
def test_custom_and_log_based_metrics_are_the_codes_and_platform_metrics_are_googles(metric, emitted_by_code):
    """Custom, Prometheus and log-based metrics are emitted by the repo's code and need a proving test; Google's platform metrics do not."""
    assert sc.code_emitted(metric) is emitted_by_code


# ── infrastructure metrics ────────────────────────────────────────────────────────────────────────────────────────


def test_every_resource_with_full_metric_coverage_passes(tmp_path):
    """Cloud Run, Cloud Run job, Cloud SQL and Pub/Sub resources whose metrics are read by their service's alerts and dashboard pass (research 69693)."""
    r = repo(tmp_path)
    probs, report = im.problems(r, CONTRACT, tf.load(r))
    assert probs == [] and any("db pool | ✅ cloudsql.googleapis.com/database/postgresql/num_backends" in line for line in report)


@pytest.mark.parametrize("edits,aspect", [
    ([("alerts.tf", 'cpu       = { metric = "container/cpu/utilizations", threshold = 0.8 }\n', ""),
      ("cost.tf", '    api = { metric = "run.googleapis.com/container/cpu/utilizations", resource = "cloud_run_revision", comparison = "COMPARISON_LT" }\n', "")],
     "api.*cpu coverage"),
    ([("alerts.tf", '    connections = { metric = "database/postgresql/num_backends", threshold = 80 }\n', "")], "db.*db pool coverage"),
    ([("alerts.tf", 'pubsub.googleapis.com/subscription/num_undelivered_messages', 'pubsub.googleapis.com/topic/send_request_count')], "nightly_work.*queue depth"),
    ([("alerts.tf", '    up          = { metric = "database/up", threshold = 1 }\n', '    up          = { metric = "database/uptime", threshold = 1 }\n')], "db.*instances coverage"),
])
def test_a_resource_metric_no_alert_or_dashboard_reads_fails(tmp_path, edits, aspect):
    """Each metric a resource calls for (CPU, memory, instances, connections, queue depth, ...) must be read by an alert or dashboard of its service, or a failure there goes unseen."""
    import re
    probs = infra_problems(tmp_path, edits)
    assert any(re.search(aspect, p) for p in probs), probs


def test_errors_need_request_count_split_by_response_code(tmp_path):
    """A request-count tile is not an error metric: errors are covered only when request_count is split by response_code_class."""
    edits = [("dashboards/api.json", 'metric.label.\\"response_code_class\\"=\\"5xx\\"', "")]
    assert any("api has no errors coverage" in p and "split by response_code_class" in p for p in infra_problems(tmp_path, edits))


def test_a_job_needs_a_duration_metric_its_code_emits(tmp_path):
    """Cloud Run publishes no execution duration for jobs, so a job's duration is covered only by a custom or log-based metric holding "duration"."""
    edits = [("alerts.tf", "workload.googleapis.com/nightly.run.duration", "workload.googleapis.com/nightly.run.count")]
    assert any("nightly has no job duration coverage" in p for p in infra_problems(tmp_path, edits))


def test_an_alert_of_another_service_does_not_cover_this_one(tmp_path):
    """Coverage belongs to a service through its alert's user_labels or dashboard labels: another service's CPU alert does not watch this one."""
    edits = [("alerts.tf", '  api_labels = {\n    service       = "api"', '  api_labels = {\n    service       = "billing"')]
    probs = infra_problems(tmp_path, edits)
    assert any("api has no cpu coverage" in p for p in probs) and any("db has no db pool coverage" in p for p in probs)


def test_a_dashboard_file_is_read_and_must_carry_the_service_label(tmp_path):
    """A dashboard's JSON file counts for the service its labels name; without that label its tiles cover nobody."""
    edits = [("dashboards/api.json", '"labels": {"service": "api"},', "")]
    assert any("api has no startup coverage" in p for p in infra_problems(tmp_path, edits))


def test_a_vm_without_memory_coverage_points_at_the_ops_agent(tmp_path):
    """A VM's memory is not in the host view: missing memory coverage names agent.googleapis.com memory and the Ops Agent."""
    extra = {"vm.tf": 'resource "google_compute_instance" "worker" {\n  name = "worker"\n  labels = {\n    service = "api"\n  }\n}\n'}
    probs = infra_problems(tmp_path, extra=extra)
    assert any("worker has no memory coverage" in p and "Ops Agent" in p for p in probs)


def test_kinds_the_check_does_not_know_yet_are_listed_not_passed_silently(tmp_path):
    """A Cloud Function or GKE cluster is named on the run page as not covered yet, so nobody reads silence as coverage."""
    extra = {"gke.tf": 'resource "google_container_cluster" "main" {\n  name = "main"\n}\n'}
    r = repo(tmp_path, extra=extra)
    assert any("not covered by this check yet" in line.lower() and "google_container_cluster.main" in line
               for line in im.problems(r, CONTRACT, tf.load(r))[1])


# ── the dated transition and the otel-contract hook ───────────────────────────────────────────────────────────────


def test_before_the_transition_date_problems_warn_and_from_it_they_fail(tmp_path):
    """New required checks fail every consumer on day one, so until REQUIRED_FROM they are printed as a dated warning; from that date they fail."""
    r = repo(tmp_path, [("alerts.tf", '    connections = { metric = "database/postgresql/num_backends", threshold = 80 }\n', "")])
    day = gcp_contract.REQUIRED_FROM["infra"]
    before, report = gcp_contract.problems(r, CONTRACT, day - datetime.timedelta(days=1))
    after, _ = gcp_contract.problems(r, CONTRACT, day)
    assert before == [] and any(f"from {day}" in line and "db pool" in line for line in report)
    assert any("db pool" in p for p in after)


def test_both_areas_switch_on_together_in_two_weeks():
    """The SLO and infrastructure-metric checks become required on the same announced date, at most about two weeks after this change."""
    assert {"slo", "infra"} <= set(gcp_contract.AREAS) and set(gcp_contract.AREAS) == set(gcp_contract.REQUIRED_FROM)
    assert all(d <= datetime.date(2026, 11, 16) for d in gcp_contract.REQUIRED_FROM.values())


def test_a_repo_without_google_terraform_has_nothing_to_check(tmp_path):
    """A repo with no google_* resources and no [[slo]] gets no SLO or infra problems and no report."""
    assert gcp_contract.problems(tmp_path, {}, datetime.date(2027, 1, 1)) == ([], [])


def _occ_repo(tmp_path, contract_extra=""):
    (tmp_path / "repo").mkdir()
    r = tmp_path / "repo"
    shutil.copytree(FIXTURE / "terraform", r / "terraform")
    (r / "otel-contract.toml").write_text('[repo]\nname = "x"\nno_runtime_reason = "a fixture with Terraform only and nothing that runs"\n'
                                          + contract_extra)
    return r


def test_the_otel_contract_fails_on_slo_and_infra_problems_and_shows_the_tables(tmp_path):
    """check_otel_contract runs the Google Cloud checks: after the transition a service with no [[slo]] fails the contract, and the SLO and metric tables are on the run page."""
    problems, report = occ.check(_occ_repo(tmp_path), today=datetime.date(2026, 12, 1))
    assert any(p.startswith("[slo] service api runs") for p in problems)
    assert any("Infrastructure metrics (Google Cloud" in line for line in report)


def test_slo_and_infra_problems_can_be_exempted_like_any_signal(tmp_path):
    """An [[exemptions]] entry for slo or infra hides exactly that area's problems, tracked by an issue like any signal."""
    exempt = ('[[exemptions]]\nsignal = "slo"\nreason = "the api SLO and its burn-rate alerts land in the next pull request"\n'
              'expires = 2026-12-10\n')
    tracker = lambda sig, e: {"number": 7, "state": "open", "url": "https://example.invalid/7", "created": False}  # noqa: E731
    problems, report = occ.check(_occ_repo(tmp_path, exempt), tracker=tracker, today=datetime.date(2026, 12, 1))
    assert not any(p.startswith("[slo]") for p in problems) and any("| slo |" in line for line in report)
    assert "slo" in occ.EXEMPTABLE and "infra" in occ.EXEMPTABLE
    assert occ._covers("[infra] service api: x", "infra") and not occ._covers("[slo] y", "infra")


# ── the live review (infra-review) ────────────────────────────────────────────────────────────────────────────────

LIVE = FIXTURE / "live"


def _live(tmp_path, edits=()):
    r = repo(tmp_path, edits)
    resources = tf.load(r)
    return resources, im.plan(resources, CONTRACT, "example-project"), im.declared_policies(resources)


def _results(queries, empty=()):
    ok, none = json.loads((LIVE / "timeseries-reporting.json").read_text()), json.loads((LIVE / "timeseries-empty.json").read_text())
    return {q["id"]: (none if q["metric"] in empty else ok) for q in queries}


def test_the_review_passes_when_every_metric_reports_and_every_policy_is_live(tmp_path):
    """Every planned metric with datapoints in the window and every literal alert policy present and enabled in Cloud Monitoring passes the scheduled review."""
    _, queries, declared = _live(tmp_path)
    policies = im.load_policies(LIVE / "policies.json")
    probs, report = im.review(queries, _results(queries), declared, policies)
    assert probs == [] and "✅ every declared metric reports" in report[-1]


def test_the_review_plans_one_scoped_query_per_metric_and_each_sli(tmp_path):
    """The review reads each covered metric for its own resource (Cloud SQL by project:instance) and each SLI, once each."""
    _, queries, _ = _live(tmp_path)
    filters = [q["filter"] for q in queries]
    assert len(filters) == len(set(filters))
    assert 'resource.labels.database_id = "example-project:example-pg"' in " ".join(filters)
    assert any(q["what"] == "SLI" and q["metric"] == "workload.googleapis.com/nightly.runs" for q in queries)
    assert any('resource.labels.service_name = "api"' in f and "request_count" in f for f in filters)


def test_a_metric_whose_datapoints_stopped_fails_the_review(tmp_path):
    """A declared metric with no datapoints in the review window fails: the alert on it can no longer fire."""
    _, queries, declared = _live(tmp_path)
    probs, _ = im.review(queries, _results(queries, empty={"workload.googleapis.com/nightly.runs"}), declared,
                         im.load_policies(LIVE / "policies.json"))
    assert any("no workload.googleapis.com/nightly.runs datapoints" in p for p in probs)


def test_a_query_that_could_not_be_read_fails_the_review(tmp_path):
    """A time series read that failed (HTTP 403, a timeout) fails the review, so a missing permission never looks like a healthy service."""
    _, queries, declared = _live(tmp_path)
    results = _results(queries)
    results[queries[0]["id"]] = {"error": "HTTPError: 403"}
    probs, _ = im.review(queries, results, declared, im.load_policies(LIVE / "policies.json"))
    assert any("could not read" in p and "403" in p for p in probs)


def test_a_deleted_or_disabled_alert_policy_fails_the_review(tmp_path):
    """An alert policy in the Terraform that is missing from Cloud Monitoring, or disabled there by hand, fails the review."""
    _, queries, declared = _live(tmp_path)
    live = im.load_policies(LIVE / "policies.json")
    gone = [p for p in live if p["displayName"] != "api: fast error budget burn"]
    off = [dict(p, enabled=False) if p["displayName"] == "nightly: slow error budget burn" else p for p in live]
    assert any("'api: fast error budget burn'" in p and "not in Cloud Monitoring" in p for p in im.review(queries, _results(queries), declared, gone)[0])
    assert any("'nightly: slow error budget burn'" in p and "disabled" in p for p in im.review(queries, _results(queries), declared, off)[0])


@pytest.mark.parametrize("content", [None, "", "not json", '{"policies": []}'])
def test_a_failed_policy_collection_fails_clearly(tmp_path, content):
    """A missing, empty, unreadable or wrongly shaped policy list means `gcloud monitoring policies list` failed: the review stops and says so instead of reporting on nothing."""
    f = tmp_path / "policies.json"
    if content is not None:
        f.write_text(content)
    with pytest.raises(im.CollectionFailed):
        im.load_policies(f)


def test_an_empty_policy_list_or_an_empty_plan_fails_clearly(tmp_path):
    """No live alert policies while the Terraform declares some, or nothing to review at all, is a failed collection, never a pass."""
    _, queries, declared = _live(tmp_path)
    with pytest.raises(im.CollectionFailed, match="no alert policies at all"):
        im.review(queries, _results(queries), declared, [])
    with pytest.raises(im.CollectionFailed, match="nothing would be reviewed"):
        im.review([], {}, [], [])


def test_collect_reads_headers_over_the_window_and_records_failures(tmp_path):
    """Collection asks Cloud Monitoring for series headers over the last N hours, and a fetch that raises is recorded as that query's error, not dropped."""
    _, queries, _ = _live(tmp_path)
    seen = []

    def fetch(url):
        seen.append(url)
        if len(seen) == 2:
            raise TimeoutError("timed out")
        return {"timeSeries": [{}]}
    out = im.collect(queries[:3], fetch, "example-project", 25, NOW)
    assert "view=HEADERS" in seen[0] and "interval.startTime=2026-10-30T11%3A00%3A00Z" in seen[0]
    assert "projects/example-project/timeSeries" in seen[0]
    assert "error" in out[queries[1]["id"]] and "timeSeries" in out[queries[0]["id"]]


def test_the_review_without_an_access_token_fails_clearly(tmp_path, monkeypatch, capsys):
    """A sign-in that produced no access token fails the review with that reason instead of reading nothing."""
    r = repo(tmp_path)
    monkeypatch.delenv("GCP_ACCESS_TOKEN", raising=False)
    code = im.main(["--review", "--root", str(r), "--project", "example-project", "--policies", str(LIVE / "policies.json")])
    assert code == 1 and "GCP_ACCESS_TOKEN is empty" in capsys.readouterr().out


# ── the action ────────────────────────────────────────────────────────────────────────────────────────────────────

ACTION = yaml.safe_load((ROOT / "action.yml").read_text())
STEPS = [s for s in ACTION["runs"]["steps"] if "infra-review" in s.get("if", "")]


def test_infra_review_is_a_known_check():
    """The action's first step accepts infra-review, so a consumer's scheduled job is not refused as an unknown check."""
    assert "case \"$CHECK\" in infra-review) exit 0 ;; esac" in ACTION["runs"]["steps"][0]["run"]


def test_infra_review_signs_in_through_workload_identity_federation_never_a_key():
    """The review signs in with GitHub OIDC through Workload Identity Federation, from inputs, and never takes a key (credentials_json)."""
    [auth] = [s for s in STEPS if str(s.get("uses", "")).startswith("google-github-actions/auth@")]
    assert auth["with"] == {"workload_identity_provider": "${{ inputs.gcp-workload-identity-provider }}",
                            "service_account": "${{ inputs.gcp-service-account }}"}
    assert "credentials_json" not in (ROOT / "action.yml").read_text()


def test_infra_review_refuses_to_run_without_its_inputs():
    """Before signing in, the review fails with the names of the missing Google Cloud inputs."""
    run = STEPS[0]["run"]
    assert 'if [ -n "$missing" ]; then echo "infra-review needs these inputs:$missing' in run and "exit 1; fi" in run


def test_infra_review_masks_its_access_token():
    """The access token the review reads with is masked in the job log before anything can print it."""
    run = STEPS[-1]["run"]
    assert 'echo "::add-mask::$GCP_ACCESS_TOKEN"' in run
    assert run.index("::add-mask::") < run.index("infra_metrics.py")


def test_slo_infra_cost_and_rbac_all_fail_now_instead_of_warning():
    """SLO, infra metrics, cost and RBAC problems block a pull request from 2026-11-01: none of the four areas is still in its warning period."""
    assert set(gcp_contract.REQUIRED_FROM) == {"slo", "infra", "cost", "rbac"}
    assert all(d <= datetime.date(2026, 11, 1) for d in gcp_contract.REQUIRED_FROM.values()), gcp_contract.REQUIRED_FROM
