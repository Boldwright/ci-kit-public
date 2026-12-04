"""Telemetry is proven from captured signals, never from a repo's word (Boldwright/ci-kit #12 and #15).

Ported 2026-10-31 from client-a/ci-kit-fork 5864225 tests/test_telemetry_proof.py. Every test here cites the
research behind its rule (docs/research/): run 66591 (prove telemetry by capturing what the tests emit, beside breaking
the emitters), run 66559 (a required check must cover the step that produces the evidence, so a missing capture
fails), run 67924 and 67929 (diagnosability, and ids never on metrics), run 69192 (ids only: client values never reach
telemetry) and run 69441 (test clients). test_every_test_here_cites_its_research enforces that.

Client A's Azure Monitor route and in-tenant residency tests are not ported: Boldwright exports through its Collector to
Google Cloud and ClickHouse, and the Collector rules in test_checkers.py hold for runtime repos too (tested below).
"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import textwrap

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_otel_contract as occ  # noqa: E402
import detect_runtime as dr  # noqa: E402

T = "tests/test_tags.py"
NAMED = {"traces": "test_trace", "metrics": "test_metric", "logs": "test_log", "export": "test_export", "db": "test_db",
         "resource": "test_every_signal_carries_the_service_tags", "diagnosability": "test_an_injected_fault_is_diagnosable"}
TAGS_TEST = f"{T}::{NAMED['resource']}"
DIAG_TEST = f"{T}::{NAMED['diagnosability']}"
COLLECTOR = """
receivers: {otlp: {protocols: {http: {}}}}
exporters: {googlecloud: {}, clickhouse: {}}
service:
  pipelines:
    traces: {receivers: [otlp], exporters: [googlecloud, clickhouse]}
    metrics: {receivers: [otlp], exporters: [googlecloud, clickhouse]}
    logs: {receivers: [otlp], exporters: [googlecloud, clickhouse]}
"""
CONTRACT = ('[repo]\nname = "x"\nhas_database = {db}\ncalls_llm = false\nserves_pages = false\n'
            '[collector]\nconfig = "otel-collector.yaml"\nbackends = ["googlecloud", "clickhouse"]\n')
# Boldwright's signals, each naming a described test; resource lists the tag standard's section 1 tags.
SIGNALS = "".join(f'\n[signals.{s}]\ntests = ["{T}::{t}"]\n' for s, t in NAMED.items() if s not in ("resource", "diagnosability"))
RESOURCE = ('\n[signals.resource]\nattributes = ' + json.dumps(list(occ.REQUIRED_RESOURCE_ATTRIBUTES)) +
            f'\ntests = ["{TAGS_TEST}"]\n')
DIAGNOSABILITY = (f'\n[signals.diagnosability]\ntests = ["{DIAG_TEST}"]\n\n[signals.diagnosability.covers]\n' +
                  "".join(f'{r} = ["{DIAG_TEST}"]\n' for r in occ.DIAGNOSABILITY))
# Planted fake client values (ids only, ci-kit #15): the tests use them, telemetry must never carry them.
CANARIES = ["Canary Clientname", "987654.32", "900-12-3456"]
PRIVACY = "\n[privacy]\ncanaries = " + json.dumps(CANARIES) + "\n"
# Test clients (Client A #36): this fixture job does no per-client work, and keeps the kit's roster copy.
CLIENTS = "\n[clients]\nclient_work = false\n"
SCHEDULED = """
name: nightly
on:
  schedule: [{cron: "0 6 * * *"}]
  workflow_dispatch:
jobs:
  run:
    runs-on: ubuntu-latest
    steps:
      - run: python3 tools/job.py
"""
PR_ONLY = """
name: ci
on: [pull_request, push]
jobs:
  t:
    runs-on: ubuntu-latest
    steps:
      - run: python tools/job.py --self-test
"""
JOB = '''"""A job: runs psql only in its code, never in this docstring."""
import logging
import subprocess
from opentelemetry import metrics, trace

tracer = trace.get_tracer(__name__)
meter = metrics.get_meter(__name__)
log = logging.getLogger(__name__)
RUNS = meter.create_counter("job.runs")
DURATION = meter.create_histogram("job.duration", unit="s")


def run(query=lambda: None):
    with tracer.start_as_current_span("job.run"):
        with tracer.start_as_current_span("SELECT", kind=trace.SpanKind.CLIENT,
                                          attributes={"db.system.name": "postgresql", "server.address": "db.example"}):
            query()
        RUNS.add(1, {"outcome": "ok"})
        DURATION.record(0.1)
        log.info("job ran")


def live():
    subprocess.run(["psql", "-c", "select 1"], check=False)
'''


def repo(tmp_path, workflow=SCHEDULED, job=JOB, db=True, extra=None):
    (tmp_path / ".github" / "workflows").mkdir(parents=True)
    (tmp_path / ".github" / "workflows" / "w.yml").write_text(workflow)
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools" / "job.py").write_text(job)
    (tmp_path / "otel-collector.yaml").write_text(COLLECTOR)
    (tmp_path / "otel-contract.toml").write_text(CONTRACT.format(db=str(db).lower()) + SIGNALS + PRIVACY + RESOURCE
                                                 + DIAGNOSABILITY + CLIENTS)
    (tmp_path / "tests").mkdir(exist_ok=True)
    (tmp_path / "tests" / "test-clients.toml").write_bytes((ROOT / "clients" / "test-clients.toml").read_bytes())
    (tmp_path / "CHANGELOG.md").write_text("# Changelog\n\n## Unreleased\n- the job\n")   # releases, Client A #19
    (tmp_path / "tests" / "test_tags.py").write_text(
        "".join(f'def {t}():\n    """The {s} signal is emitted and carries what the contract says."""\n\n\n'
                for s, t in NAMED.items())
        + f"CLIENT = {CANARIES!r}  # planted fake client values\n")
    for name, body in (extra or {}).items():
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body)
    return tmp_path


def capture(tmp_path, spans=True, metrics=True, logs=True, db_span=True, scope="job", mark="ci-kit-otel"):
    cap = {"capture": mark, "version": 1, "spans": [], "metrics": [], "logs": [], "leaks": []}
    if spans:
        cap["spans"].append({"scope": f"tools.{scope}", "name": "job.run", "kind": "INTERNAL", "attributes": {}})
    if db_span:
        cap["spans"].append({"scope": scope, "name": "SELECT", "kind": "CLIENT",
                             "attributes": {"db.system.name": "postgresql", "server.address": "db.example"}})
    if metrics:
        cap["metrics"].append({"scope": scope, "name": "job.runs", "type": "Sum", "unit": "", "attribute_keys": ["outcome"]})
        cap["metrics"].append({"scope": scope, "name": "job.duration", "type": "Histogram", "unit": "s", "attribute_keys": []})
    if logs:
        cap["logs"].append({"scope": scope, "severity": "INFO", "attribute_keys": []})
    f = tmp_path / "capture.json"
    f.write_text(json.dumps(cap))
    return str(f)


def evidence(tmp_path):
    """{junit, proofs} for the repo's named tests: each ran and passed, and prove_signals.py showed each fails when
    its signal is broken."""
    junit = tmp_path / "junit.xml"
    junit.write_text("<testsuite>" + "".join(f'<testcase classname="tests.test_tags" name="{t}"/>' for t in NAMED.values())
                     + "</testsuite>")
    proofs = tmp_path / "proofs.json"
    proofs.write_text(json.dumps({"proofs": {s: {f"{T}::{t}": [f"{s} break 1"]} for s, t in NAMED.items()}, "problems": []}))
    return {"junit": str(junit), "proofs": str(proofs)}


# ── detection: what runs and what it touches comes from the repo, not its flags ──────────────

def test_a_script_started_by_a_scheduled_workflow_is_runtime(tmp_path):
    """A script a scheduled or dispatched workflow starts is detected as running on its own (research 66591: derive it, never trust a flag)."""
    found = dr.detect(repo(tmp_path))
    assert list(found["entrypoints"]) == ["tools/job.py"] and "schedule" in found["entrypoints"]["tools/job.py"]["why"]


def test_a_script_run_only_by_pull_request_ci_is_not_runtime(tmp_path):
    """A script that only PR and push CI runs is not a runtime entrypoint, so CI tooling needs no telemetry of its own (research 66591)."""
    assert dr.detect(repo(tmp_path, workflow=PR_ONLY))["entrypoints"] == {}


def test_ci_that_also_runs_on_a_timer_is_not_runtime_unless_it_touches_a_database(tmp_path):
    """A workflow that runs on pull requests and also weekly (ci-kit's own canaries) starts CI tooling, not runtime: a script it starts that touches no database or LLM is not an entrypoint, but one that runs psql is (research 66591: the 2026-10-28 job queried Postgres)."""
    timer = PR_ONLY.replace("on: [pull_request, push]", "on:\n  pull_request:\n  schedule: [{cron: '0 6 * * 1'}]")
    plain = repo(tmp_path / "a", workflow=timer, job="def main():\n    return 1\n")
    found = dr.detect(plain)
    assert found["entrypoints"] == {} and any("CI that also runs on a timer" in n for n in found["ci"])
    assert "tools/job.py" in dr.detect(repo(tmp_path / "b", workflow=timer))["entrypoints"]


def test_ci_on_a_timer_that_deploys_is_runtime(tmp_path):
    """A pull-request workflow that also runs on a timer and deploys is runtime whatever its scripts touch: what it deploys runs somewhere (research 66591)."""
    timer = PR_ONLY.replace("on: [pull_request, push]", "on:\n  push:\n  schedule: [{cron: '0 6 * * 1'}]").replace(
        "      - run: python tools/job.py --self-test", "      - run: python tools/job.py\n      - run: gcloud run deploy job --source .")
    assert "tools/job.py" in dr.detect(repo(tmp_path, workflow=timer, job="def main():\n    return 1\n"))["entrypoints"]


@pytest.mark.parametrize("command", ["gcloud run deploy web --source .", "gcloud run jobs deploy nightly --image x:v1",
                                     "gcloud functions deploy hook --gen2", "gcloud builds submit --tag x:v1 ."])
def test_a_google_cloud_deploy_with_no_traceable_entrypoint_is_untraced(tmp_path, command):
    """A workflow that deploys to Cloud Run, Cloud Functions or through Cloud Build, with no script ci-kit can trace, fails as untraced (research 66559: no silent gaps)."""
    wf = PR_ONLY.replace("python tools/job.py --self-test", command)
    problems, _ = occ.check(repo(tmp_path, workflow=wf))
    assert any(p.startswith("[capture] untraced:") and "deploys" in p for p in problems)


def test_a_psql_call_in_code_is_database_use_even_with_no_driver_import(tmp_path):
    """Calling the psql CLI from code counts as database use, the hole that let the 2026-10-28 job through an import-only scan (research 66591)."""
    info = dr.detect(repo(tmp_path))["entrypoints"]["tools/job.py"]
    assert any("runs psql" in e for e in info["db"])


def test_psql_named_only_in_a_docstring_or_comment_is_not_database_use(tmp_path):
    """A docstring or comment that mentions psql is not database use; only imports and string literals in code count (research 66591)."""
    job = '"""Mentions psql and postgres://x in prose only."""\n# psql in a comment\nfrom opentelemetry import trace\n'
    assert dr.detect(repo(tmp_path, job=job))["entrypoints"]["tools/job.py"]["db"] == []


def test_a_set_of_database_cli_names_is_not_database_use(tmp_path):
    """A set literal naming database CLIs (a lookup table such as detect_runtime's own) is not a command, while the same name as the first item of an argv list still is, so changing the detector does not read as running sqlite3 (research 66591)."""
    table = 'CLIS = frozenset({"psql", "sqlite3"})\nKNOWN = {"mysql"}\n'
    assert dr.detect(repo(tmp_path / "a", job=table))["entrypoints"]["tools/job.py"]["db"] == []
    argv = 'import subprocess\nsubprocess.run(["sqlite3", "x.db", ".tables"])\n'
    assert dr.detect(repo(tmp_path / "b", job=argv))["entrypoints"]["tools/job.py"]["db"] == ["tools/job.py runs sqlite3"]


def test_database_use_in_an_imported_repo_module_counts_for_the_entrypoint(tmp_path):
    """A database call hidden in a repo module the entrypoint imports is found by following imports (research 66591)."""
    found = dr.detect(repo(tmp_path, job="import helper\n", extra={"tools/helper.py": 'DSN = "postgresql://u@h/db"\n'}))
    assert any("tools/helper.py connection string" in e for e in found["entrypoints"]["tools/job.py"]["db"])


def test_a_database_command_inline_in_a_scheduled_workflow_is_untraced(tmp_path):
    """psql run inline in a scheduled workflow's run block is reported as untraced, since nothing there can emit telemetry (research 66591)."""
    wf = SCHEDULED.replace("python3 tools/job.py", 'psql "$DSN" -c "select 1"')
    problems, _ = occ.check(repo(tmp_path, workflow=wf), capture=capture(tmp_path))
    assert any(p.startswith("[capture] untraced: w.yml: a database command runs inline") for p in problems)


def test_a_container_entrypoint_is_runtime(tmp_path):
    """A Dockerfile's CMD that starts a Python script makes that script a runtime entrypoint (research 66591)."""
    found = dr.detect(repo(tmp_path, workflow=PR_ONLY, extra={"Dockerfile": 'FROM python:3.13\nCMD ["python", "tools/job.py"]\n'}))
    assert "tools/job.py" in found["entrypoints"]


# ── where a `run:` runs: step, job and workflow working-directory (Boldwright/ci-kit, 2026-11-01) ──

def _wd_workflow(step_wd=None, job_wd=None, top_wd=None, command="python3 ../../tools/job.py", checkout=None):
    """A scheduled workflow whose one step runs `command`, with a working-directory set at whichever levels are given."""
    top = f"defaults:\n  run:\n    working-directory: {top_wd}\n" if top_wd else ""
    job = f"    defaults:\n      run:\n        working-directory: {job_wd}\n" if job_wd else ""
    co = (f"      - uses: actions/checkout@0000000000000000000000000000000000000000\n        with:\n          path: {checkout}\n"
          if checkout else "")
    step = f"        working-directory: {step_wd}\n" if step_wd else ""
    return (f'name: nightly\non:\n  schedule: [{{cron: "0 6 * * *"}}]\n{top}jobs:\n  run:\n    runs-on: ubuntu-latest\n{job}'
            f"    steps:\n{co}      - run: {command}\n{step}")


def _found(tmp_path, wf):
    found = dr.detect(repo(tmp_path, workflow=wf))
    return list(found["entrypoints"]), [u for u in found["untraced"] if "not in the repo" in u]


def test_a_path_is_read_from_the_steps_working_directory(tmp_path):
    """A step that sets working-directory: infra/terraform and runs `python3 ../../tools/job.py` starts tools/job.py, the file the runner opens, and is not reported as missing (research 66591: what runs is derived from the repo as the runner reads it)."""
    assert _found(tmp_path, _wd_workflow(step_wd="infra/terraform")) == (["tools/job.py"], [])


def test_a_path_is_read_from_the_jobs_default_working_directory(tmp_path):
    """A job whose defaults.run.working-directory is infra/terraform runs `python3 ../../tools/job.py` as tools/job.py (research 66591)."""
    assert _found(tmp_path, _wd_workflow(job_wd="infra/terraform")) == (["tools/job.py"], [])


def test_a_path_is_read_from_the_workflows_default_working_directory(tmp_path):
    """A workflow whose top-level defaults.run.working-directory is infra/terraform, as in n8n-platform's terraform.yml, runs `python3 ../../tools/job.py` as tools/job.py instead of reporting ../../tools/job.py as not in the repo (research 66591)."""
    assert _found(tmp_path, _wd_workflow(top_wd="infra/terraform")) == (["tools/job.py"], [])


def test_the_step_wins_over_the_job_and_the_job_over_the_workflow(tmp_path):
    """The nearest working-directory wins, as on the runner: a step's beats its job's, and a job's beats the workflow's, so `python3 job.py` from tools/ is tools/job.py whichever outer default says otherwise (research 66591)."""
    assert _found(tmp_path / "a", _wd_workflow(step_wd="tools", job_wd="infra", top_wd="docs", command="python3 job.py"))[0] == ["tools/job.py"]
    assert _found(tmp_path / "b", _wd_workflow(job_wd="tools", top_wd="docs", command="python3 job.py"))[0] == ["tools/job.py"]


def test_dot_segments_in_the_directory_and_the_path_are_normalised(tmp_path):
    """`./infra/x/../terraform` with `python3 ./../../tools/./job.py` resolves to tools/job.py, never a path holding `.` or `..` (research 66591)."""
    assert _found(tmp_path, _wd_workflow(step_wd="./infra/x/../terraform", command="python3 ./../../tools/./job.py"))[0] == ["tools/job.py"]


def test_with_no_working_directory_paths_stay_relative_to_the_repo_root(tmp_path):
    """A step with no working-directory at any level reads `python3 ./tools/job.py` from the repo root, as before (research 66591)."""
    assert _found(tmp_path, _wd_workflow(command="python3 ./tools/job.py")) == (["tools/job.py"], [])


def test_a_path_that_leaves_the_repo_is_reported_as_not_in_the_repo(tmp_path):
    """`python3 ../../../tools/job.py` from infra/terraform climbs above the repo root, so it is reported as not in the repo even though tools/job.py exists inside it (research 66591: never credit a file the runner does not open)."""
    entries, missing = _found(tmp_path, _wd_workflow(step_wd="infra/terraform", command="python3 ../../../tools/job.py"))
    assert entries == [] and missing and "../tools/job.py, which is not in the repo" in missing[0]


def test_a_module_started_with_dash_m_is_looked_up_from_the_working_directory(tmp_path):
    """`python3 -m job` from working-directory tools starts tools/job.py, the module Python finds from that directory (research 66591)."""
    assert _found(tmp_path, _wd_workflow(step_wd="tools", command="python3 -m job"))[0] == ["tools/job.py"]


def test_a_repo_checked_out_below_the_workspace_maps_through_its_checkout_path(tmp_path):
    """A job that checks this repo out at kit/ and runs `python3 tools/job.py` from working-directory kit starts the repo's tools/job.py, as ci-kit's own performance job does (research 66591)."""
    assert _found(tmp_path, _wd_workflow(step_wd="kit", command="python3 tools/job.py", checkout="kit")) == (["tools/job.py"], [])


def test_a_no_runtime_reason_is_refused_when_something_runs_on_its_own(tmp_path):
    """A repo that declares no_runtime_reason while a scheduled workflow starts its script fails: what runs is detected, so the sentence cannot hide it (research 66591)."""
    r = repo(tmp_path, job="def main():\n    return 1\n")
    (r / "otel-contract.toml").write_text('[repo]\nname = "x"\nno_runtime_reason = "only CI scripts run here, inside other jobs"\n')
    problems, _ = occ.check(r)
    assert any("no_runtime_reason is declared, but the repo runs something (tools/job.py, which w.yml: runs on" in p
               for p in problems)


# ── the gate: proof comes from the capture of this run's tests ───────────────────────────────

def test_runtime_code_with_full_captured_telemetry_passes(tmp_path):
    """An entrypoint whose own code emitted spans, metrics, logs and a database client span in the tests passes (research 66591)."""
    problems, report = occ.check(repo(tmp_path), capture=capture(tmp_path), **evidence(tmp_path))
    assert problems == [] and any("✅ spans, metrics, logs, db span" in r for r in report)


def test_runtime_code_with_no_capture_fails(tmp_path):
    """Runtime code with no telemetry capture from this run fails: the evidence step is required, not optional (research 66559)."""
    problems, _ = occ.check(repo(tmp_path), **evidence(tmp_path))
    assert any(p.startswith("[capture] runtime code was found but its telemetry is unproven") for p in problems)


@pytest.mark.parametrize("missing, words", [("spans", "no span from its own code"), ("metrics", "no metric"), ("logs", "no log record")])
def test_each_missing_signal_from_the_entrypoint_fails(tmp_path, missing, words):
    """Traces, metrics and logs must each be captured from the entrypoint's own code; any one missing fails (research 66591)."""
    off = {missing: False, **({"db_span": False} if missing == "spans" else {})}
    problems, _ = occ.check(repo(tmp_path), capture=capture(tmp_path, **off))
    assert any(words in p for p in problems)


def test_database_use_without_a_database_client_span_fails(tmp_path):
    """An entrypoint that uses a database but emitted no CLIENT span with db.system.name and server.address fails (research 66591)."""
    problems, _ = occ.check(repo(tmp_path), capture=capture(tmp_path, db_span=False))
    assert any("no database client span" in p for p in problems)


def test_a_database_span_without_server_address_does_not_count(tmp_path):
    """A database span missing server.address does not prove the call, so it fails like no span at all (research 66591)."""
    f = pathlib.Path(capture(tmp_path))
    cap = json.loads(f.read_text())
    del cap["spans"][1]["attributes"]["server.address"]
    f.write_text(json.dumps(cap))
    assert any("no database client span" in p for p in occ.check(repo(tmp_path), capture=str(f))[0])


def test_telemetry_from_some_other_module_does_not_prove_the_entrypoint(tmp_path):
    """Spans, metrics and logs from an unrelated module do not count for the entrypoint (research 66559: no proof by proxy)."""
    problems, _ = occ.check(repo(tmp_path), capture=capture(tmp_path, scope="unrelated"))
    assert any("tools/job.py: no span" in p for p in problems)


def test_a_capture_not_written_by_the_ci_kit_plugin_fails(tmp_path):
    """A hand-written capture file without the plugin's mark is refused, so proof cannot be typed in (research 66559)."""
    problems, _ = occ.check(repo(tmp_path), capture=capture(tmp_path, mark="handmade"))
    assert any("not written by ci-kit's capture plugin" in p for p in problems)


def test_has_database_false_fails_when_runtime_code_uses_psql(tmp_path):
    """has_database = false fails when a runtime entrypoint runs psql, even with no driver import (research 66591)."""
    problems, _ = occ.check(repo(tmp_path, db=False), capture=capture(tmp_path))
    assert any("has_database = false, but runtime code uses it" in p for p in problems)


def test_runtime_code_still_needs_boldwrights_collector_route(tmp_path):
    """Boldwright's backend rules are kept for runtime code: a capture-proven entrypoint whose contract names no Collector config still fails, and one whose logs pipeline skips ClickHouse fails too (research 66591; Client A's Azure Monitor rule is not ported)."""
    r = repo(tmp_path)
    c = r / "otel-contract.toml"
    c.write_text(c.read_text().replace('[collector]\nconfig = "otel-collector.yaml"\n', "[collector]\n"))
    assert any(p.startswith("[collector] config is missing") for p in occ.check(r, capture=capture(tmp_path), **evidence(tmp_path))[0])
    r2 = repo(tmp_path / "b")
    (r2 / "otel-collector.yaml").write_text(COLLECTOR.replace("logs: {receivers: [otlp], exporters: [googlecloud, clickhouse]}",
                                                              "logs: {receivers: [otlp], exporters: [googlecloud]}"))
    problems, _ = occ.check(r2, capture=capture(tmp_path / "b"), **evidence(tmp_path / "b"))
    assert problems == ["otel-collector.yaml: the `logs` pipeline does not export to clickhouse"]


def test_google_cloud_and_clickhouse_exporters_are_not_refused_as_outside_a_tenant(tmp_path):
    """The OTLP exporter in runtime code and the googlecloud and clickhouse Collector exporters pass: Client A's in-tenant residency rule is Client A's, and Boldwright's backends are Google Cloud and ClickHouse (research 66591)."""
    job = JOB + "from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter  # noqa: F401\n"
    problems, _ = occ.check(repo(tmp_path, job=job), capture=capture(tmp_path), **evidence(tmp_path))
    assert problems == []


# ── the plugin, end to end: a real pytest run of a real repo ─────────────────────────────────

def _pytest_with_capture(repo_dir: pathlib.Path, test_body: str) -> pathlib.Path:
    (repo_dir / "tests").mkdir(exist_ok=True)
    (repo_dir / "tests" / "test_job.py").write_text(textwrap.dedent(test_body))
    out = repo_dir / "telemetry-capture.json"
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(ROOT / "scripts"), str(repo_dir / "tools")]),
           "CI_KIT_CAPTURE_FILE": str(out), "OTEL_TRACES_EXPORTER": "otlp",
           "OTEL_EXPORTER_OTLP_ENDPOINT": "http://collector.invalid:4318",
           "PYTEST_ADDOPTS": ""}   # in CI the outer run already carries -p otel_capture
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "otel_capture", "-p", "no:cacheprovider", "tests"],
                       cwd=repo_dir, env=env, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr
    return out


RUN_JOB = '''
    import job
    def test_job_runs():
        """The job runs once and records a run."""
        job.run()
'''


def test_the_plugin_captures_what_a_real_test_run_emitted_and_the_gate_passes(tmp_path):
    """A real pytest run with the capture plugin records the job's spans, metric, log and database span, and the gate passes on it (research 66591)."""
    r = repo(tmp_path)
    cap = _pytest_with_capture(r, RUN_JOB)
    problems, _ = occ.check(r, capture=str(cap), **evidence(tmp_path))
    assert problems == []


def test_a_test_that_never_exercises_the_code_cannot_pass_the_gate(tmp_path):
    """A test that asserts nothing and never runs the job passes pytest but fails the gate, since nothing was emitted (research 66559)."""
    r = repo(tmp_path)
    cap = _pytest_with_capture(r, '''
        def test_nothing():
            """A test that checks nothing at all."""
            assert True
    ''')
    problems, _ = occ.check(r, capture=str(cap))
    assert any("tools/job.py: no span" in p for p in problems)


def test_the_plugin_wins_over_a_repo_that_sets_its_own_providers(tmp_path):
    """Code that installs its own tracer provider at import is still captured, so a repo cannot route around the capture (research 66559)."""
    job = JOB.replace("tracer = trace.get_tracer(__name__)",
                      "from opentelemetry.sdk.trace import TracerProvider\ntrace.set_tracer_provider(TracerProvider())\n"
                      "tracer = trace.get_tracer(__name__)")
    cap = json.loads(_pytest_with_capture(repo(tmp_path, job=job), RUN_JOB).read_text())
    assert any(s["name"] == "job.run" for s in cap["spans"])


def test_a_repo_conftest_that_installs_its_own_providers_cannot_empty_the_capture(tmp_path):
    """A conftest.py that installs its own tracer and meter providers at import does not divert telemetry from the capture (research 66559: found 2026-10-29, tests passed while the capture stayed empty)."""
    r = repo(tmp_path)
    (r / "tests" / "conftest.py").write_text(
        "from opentelemetry import metrics, trace\n"
        "from opentelemetry.sdk.metrics import MeterProvider\n"
        "from opentelemetry.sdk.trace import TracerProvider\n"
        "trace.set_tracer_provider(TracerProvider())\n"
        "metrics.set_meter_provider(MeterProvider())\n")
    cap = _pytest_with_capture(r, RUN_JOB)
    problems, _ = occ.check(r, capture=str(cap), **evidence(tmp_path))
    assert problems == []


def test_the_capture_redacts_values_and_never_exports(tmp_path):
    """The capture keeps only allow-listed attribute values, writes no log bodies, forces every exporter to none and removes the OTLP endpoint, so nothing reaches the Collector from CI (research 66591)."""
    job = JOB.replace('attributes={"db.system.name": "postgresql", "server.address": "db.example"}',
                      'attributes={"db.system.name": "postgresql", "server.address": "db.example", "client.name": "Jane Doe"}')
    job = job.replace('log.info("job ran")', 'log.info("job ran for Jane Doe"); assert os.environ["OTEL_TRACES_EXPORTER"] == "none"; '
                      'assert "OTEL_EXPORTER_OTLP_ENDPOINT" not in os.environ')
    raw = _pytest_with_capture(repo(tmp_path, job="import os\n" + job), RUN_JOB).read_text()
    assert "Jane Doe" not in raw and '"client.name": "<redacted>"' in raw and '"server.address": "db.example"' in raw


def test_each_captured_span_names_the_test_that_emitted_it(tmp_path):
    """The capture tags every span with the pytest id of the test running when it ended, never any value, so client work is credited to the test that ran it (research 69441)."""
    cap = json.loads(_pytest_with_capture(repo(tmp_path), RUN_JOB).read_text())
    tests = {s["test"] for s in cap["spans"] if s["name"] == "job.run"}
    assert len(tests) == 1 and next(iter(tests)).endswith("::test_job_runs")


def test_the_report_lists_every_entrypoint(tmp_path):
    """With two scripts that run on their own, the report has a row for each and each is proven on its own, so the run page never hides one (research 69192: regression found 2026-10-30)."""
    two = SCHEDULED.replace("      - run: python3 tools/job.py", "      - run: python3 tools/job.py\n      - run: python3 tools/sweep.py")
    r = repo(tmp_path, workflow=two, extra={"tools/sweep.py": "import logging\nlogging.getLogger(__name__).info('sweep')\n"})
    problems, report = occ.check(r, capture=capture(tmp_path))
    assert any(line.startswith("| `tools/job.py` | w.yml:") for line in report)
    assert any(line.startswith("| `tools/sweep.py` | w.yml:") for line in report)
    assert any(p.startswith("[capture] tools/sweep.py: no span") for p in problems)


def test_a_repo_where_nothing_runs_on_its_own_needs_no_capture(tmp_path):
    """A repo whose workflows run only on pull requests and pushes is not asked for a capture, canaries or test clients, and the report says that was detected (research 66591)."""
    r = repo(tmp_path, workflow=PR_ONLY)
    (r / "otel-contract.toml").write_text(CONTRACT.format(db="true") + SIGNALS + RESOURCE + DIAGNOSABILITY)
    problems, report = occ.check(r, **evidence(tmp_path))
    assert problems == [] and any("Detected, not declared" in line for line in report)


# ── ids off metrics, from the capture (Boldwright D7, research 67929) ────────────────────────

@pytest.mark.parametrize("key", ["bw.tenant.id", "bw.client", "trace_id", "span.id", "client_id", "booking.uuid"])
def test_a_captured_metric_with_an_id_key_fails(tmp_path, key):
    """D7 from the capture: a metric the tests emitted with a tenant, trace, span or any other id-like key fails, declared or not (research 67929, research 67924)."""
    cap_path = capture(tmp_path)
    data = json.loads(pathlib.Path(cap_path).read_text())
    data["metrics"][0]["attribute_keys"] = ["result", key]
    pathlib.Path(cap_path).write_text(json.dumps(data))
    problems, _ = occ.check(repo(tmp_path), capture=cap_path, **evidence(tmp_path))
    assert [p for p in problems if p.startswith("[capture] metric job.runs")] and all(key in p for p in problems)


def test_bounded_metric_keys_pass():
    """Bounded keys such as a result, a region or a client type stay allowed on metrics, so the ban hits ids only (research 67929)."""
    for key in ("result", "cloud.region", "bw.client_type", "checkpoint.key_field"):
        assert occ.why_not_on_metrics(key) is None, key


def test_the_plugin_records_metric_attribute_keys_so_an_id_on_a_metric_fails_the_gate(tmp_path):
    """A real pytest run whose job adds bw.tenant.id to a counter is caught from the capture, which keeps the key and never the value (research 67929, research 66591)."""
    job = JOB.replace('RUNS.add(1, {"outcome": "ok"})', 'RUNS.add(1, {"outcome": "ok", "bw.tenant.id": "tenant-7f3a"})')
    r = repo(tmp_path, job=job)
    cap = _pytest_with_capture(r, RUN_JOB)
    raw = cap.read_text()
    assert '"bw.tenant.id"' in raw and "tenant-7f3a" not in raw
    problems, _ = occ.check(r, capture=str(cap), **evidence(tmp_path))
    assert any("metric job.runs" in p and "bw.tenant.id" in p for p in problems)


# ── ids only: client values never reach telemetry (ci-kit #15, research 69192) ───────────────

def _leaky_run(tmp_path, job):
    r = repo(tmp_path, job=job)
    cap = _pytest_with_capture(r, RUN_JOB)
    problems, _ = occ.check(r, capture=str(cap), **evidence(tmp_path))
    return cap.read_text(), problems


def test_a_planted_client_name_in_a_log_body_fails_and_is_never_written(tmp_path):
    """A job that logs a planted fake client name fails the gate, and the capture records where and what kind, never the name (research 69192)."""
    raw, problems = _leaky_run(tmp_path, JOB.replace('log.info("job ran")', 'log.info("job ran for Canary Clientname")'))
    assert any(p.startswith("[leak]") and "(body) carries canary #1" in p for p in problems)
    assert "Canary Clientname" not in raw and not any("Canary Clientname" in p for p in problems)


def test_an_ssn_shaped_span_attribute_fails_and_is_never_written(tmp_path):
    """An SSN-shaped value on a span attribute fails as kind ssn; neither the capture nor the message holds it (research 69192)."""
    job = JOB.replace('"server.address": "db.example"}', '"server.address": "db.example", "client.ref": "123-45-6789"}')
    raw, problems = _leaky_run(tmp_path, job)
    assert any("attribute client.ref carries ssn" in p for p in problems)
    assert "123-45-6789" not in raw and not any("123-45-6789" in p for p in problems)


def test_a_client_email_in_an_exception_message_fails(tmp_path):
    """An exception message recorded on a span (exception.message) is scanned too: an email address in it fails (research 69192)."""
    job = JOB.replace('        RUNS.add(1, {"outcome": "ok"})', '        trace.get_current_span().record_exception(ValueError("bad input from jane@example.com"))\n        RUNS.add(1, {"outcome": "ok"})')
    raw, problems = _leaky_run(tmp_path, job)
    assert any("event exception: attribute exception.message carries email" in p for p in problems)
    assert "jane@example.com" not in raw


def test_a_canary_on_a_metric_attribute_value_fails(tmp_path):
    """A planted amount used as a metric attribute value fails: metrics are scanned like spans and logs (research 69192)."""
    raw, problems = _leaky_run(tmp_path, JOB.replace('RUNS.add(1, {"outcome": "ok"})', 'RUNS.add(1, {"outcome": "ok", "result": "987654.32"})'))
    assert any(p.startswith("[leak] metric job.runs: attribute result carries canary #2") for p in problems)
    assert "987654.32" not in raw


def test_prompt_or_completion_content_on_a_span_fails(tmp_path):
    """GenAI spans carry metadata only: a gen_ai.prompt attribute with text fails as llm-content (research 69192)."""
    job = JOB.replace('"server.address": "db.example"}', '"server.address": "db.example", "gen_ai.prompt": "Summarise the booking"}')
    _, problems = _leaky_run(tmp_path, job)
    assert any("attribute gen_ai.prompt carries llm-content" in p for p in problems)


def test_identifiers_pass_the_scan():
    """Ids Boldwright does send (uuids, slugs, run and booking references, counts, durations, models, dates) are not mistaken for client data (research 69192)."""
    import otel_capture as oc
    for key, value in [("span_uuid", "3f2a9c1e4b7d4e0f9a8b6c5d4e3f2a1b"), ("bw.tenant.id", "syn-grooming-001"),
                       ("booking.ref", "B2026-000123"), ("count", 42), ("duration_ms", 1234.5),
                       ("gen_ai.request.model", "claude-opus-5-5"), ("gen_ai.usage.input_tokens", 812),
                       ("ended_at", "2026-10-30T15:26:51Z"), ("n8n.workflow.id", "wo0t4maMQk4wTEVR"),
                       ("batch.ref", "4302-555-12-34567")]:
        assert oc.scan("span", "span x", key, value, ["Canary Clientname"]) == [], key


def test_a_uuid_is_never_read_as_an_ein():
    """A UUID whose 4th group ends in two digits and whose 5th starts with seven (here ...-9d12-1234567abcde) is an id, not
    an EIN: obi-trading's alert_id did this at random (2026-11-24). A real EIN, SSN or email next to a UUID is still found (research 69192)."""
    import otel_capture as oc
    uid = "3f2a9c1e-77b4-4c0e-9d12-1234567abcde"
    assert oc.PATTERNS["ein"].search(uid), "the example must be one the bare EIN shape matches"
    for value in (uid, uid.upper(), f"alert {uid} placed", [uid, "x"]):
        assert oc.scan("log", "log from svc", "alert_id", value, []) == [], value
    kinds = lambda v: {r["kind"] for r in oc.scan("log", "log from svc", "(body)", v, [])}  # noqa: E731
    assert kinds(f"alert {uid} for 12-3456789") == {"ein"}
    assert kinds(f"{uid} 123-45-6789 a@b.co") == {"ssn", "email"}
    assert kinds("prefix-3f2a9c1e-77b4-4c0e-9d12-1234567abcde") == {"ein"}   # not a whole UUID: still scanned


def test_fewer_than_two_canaries_fails(tmp_path):
    """Code that runs on its own plants at least two fake client values, so the scan has something real to look for (research 69192)."""
    r = repo(tmp_path)
    c = r / "otel-contract.toml"
    c.write_text(c.read_text().replace(PRIVACY, '\n[privacy]\ncanaries = ["Canary Clientname"]\n'))
    problems, _ = occ.check(r, capture=capture(tmp_path))
    assert any(p.startswith("[privacy] canaries lists 1 value(s)") for p in problems)


def test_a_short_or_unplanted_canary_fails(tmp_path):
    """A canary under 8 characters could match by chance, and one no test file uses proves nothing: both fail (research 69192)."""
    r = repo(tmp_path)
    c = r / "otel-contract.toml"
    c.write_text(c.read_text().replace(json.dumps(CANARIES), json.dumps(["Smith", "Never Planted Value", CANARIES[0]])))
    problems, _ = occ.check(r, capture=capture(tmp_path))
    assert any("canary #1 is shorter than 8 characters" in p for p in problems)
    assert any("canary #2 appears in no file under tests/" in p for p in problems)


def test_a_capture_without_the_ids_only_scan_fails(tmp_path):
    """A capture written before the scan existed (no leaks list) is refused, so an old plugin cannot pass silently (research 69192)."""
    cap_path = capture(tmp_path)
    data = json.loads(pathlib.Path(cap_path).read_text())
    del data["leaks"]
    pathlib.Path(cap_path).write_text(json.dumps(data))
    problems, _ = occ.check(repo(tmp_path), capture=cap_path)
    assert any("has no ids-only scan" in p for p in problems)


# ── adopting: each new section can be exempted for 14 days, a found leak never ────────────────

TODAY = occ.datetime.date(2026, 10, 31)
REASON = "the capture step is added to this repo's pytest job in the next pull request"


class _Tracker:
    def __call__(self, signal, e):
        return {"number": 7, "state": "open", "url": "https://github.com/Boldwright/x/issues/7", "created": False}


@pytest.mark.parametrize("section", ["capture", "privacy", "clients"])
def test_a_new_section_can_be_exempted_while_a_repo_adopts_it(tmp_path, section):
    """A consumer that cannot meet a new section on its next re-pin exempts it for at most 14 days with a reason and a tracked issue, the way unbuilt signals are exempted, and only that section's problems are lifted (research 66559)."""
    r = repo(tmp_path)
    c = r / "otel-contract.toml"
    text = c.read_text().replace(PRIVACY, "").replace(CLIENTS, "")
    c.write_text(text + f'\n[[exemptions]]\nsignal = "{section}"\nreason = "{REASON}"\nexpires = 2026-11-10\n')
    problems, report = occ.check(r, tracker=_Tracker(), today=TODAY, **evidence(tmp_path))
    assert not any(p.startswith(f"[{section}]") for p in problems)
    assert {s for s in ("capture", "privacy", "clients") if s != section} <= {p[1:p.index("]")] for p in problems}
    assert any(line.startswith(f"| {section} | 2026-11-10 |") for line in report)


def test_a_leak_found_in_the_capture_cannot_be_exempted(tmp_path):
    """leak is not an exemptable section: a client value found in telemetry is a leak to fix, not unbuilt work (research 69192)."""
    assert "leak" not in occ.EXEMPTABLE
    data = json.loads(pathlib.Path(capture(tmp_path)).read_text())
    data["leaks"] = [{"signal": "log", "where": "log from job", "key": "(body)", "kind": "email"}]
    (tmp_path / "leaky.json").write_text(json.dumps(data))
    r = repo(tmp_path)
    c = r / "otel-contract.toml"
    c.write_text(c.read_text() + f'\n[[exemptions]]\nsignal = "privacy"\nreason = "{REASON}"\nexpires = 2026-11-10\n')
    problems, _ = occ.check(r, tracker=_Tracker(), today=TODAY, capture=str(tmp_path / "leaky.json"), **evidence(tmp_path))
    assert any(p.startswith("[leak] log from job") for p in problems)


# ── the research stays attached to the rules ─────────────────────────────────────────────────

def test_every_test_here_cites_its_research():
    """Every test in this file names the research run its rule comes from, and that research is saved in docs/research (Thor 2026-10-28)."""
    import ast
    runs = ("66591", "66559", "67924", "67929", "69192", "69441")
    tree = ast.parse(pathlib.Path(__file__).read_text())
    for fn in (n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")):
        if fn.name == "test_every_test_here_cites_its_research":
            continue
        assert any(f"research {r}" in (ast.get_docstring(fn) or "") for r in runs), fn.name
    for run in runs:
        assert list((ROOT / "docs" / "research").glob(f"{run}-*.md")), run


# ── the action: the evidence step is wired and required ──────────────────────────────────────

def _action_steps():
    import yaml
    return yaml.safe_load((ROOT / "action.yml").read_text())["runs"]["steps"]


def test_the_capture_step_loads_only_the_plugin_into_the_repos_pytest_run():
    """The capture step puts only otel_capture on the path and adds -p otel_capture to the repo's own pytest run, keeping the job's Python (research 66591)."""
    steps = _action_steps()
    step = next(s for s in steps if s.get("if") == "inputs.check == 'capture'")
    run = step["run"]
    assert 'cp "$KIT/scripts/otel_capture.py" "$dir/"' in run and "PYTEST_ADDOPTS=-p otel_capture" in run
    assert "$KIT/scripts${" not in run and "CI_KIT_CAPTURE_FILE=" in run
    setup = next(s for s in steps if "setup-python" in s.get("uses", ""))
    assert "inputs.check != 'capture'" in setup["if"]
    assert "capture|" in next(s for s in steps if s.get("name") == "Known check")["run"]


def test_signal_proof_runs_never_overwrite_the_jobs_capture():
    """The signal-proofs step, which reruns the tests under breaks in the same job, points the capture plugin at a scratch file first, so the uploaded telemetry-capture.json is the clean run's, never a broken one's (research 66559)."""
    run = next(s for s in _action_steps() if s.get("if") == "inputs.check == 'signal-proofs'" and "run" in s)["run"]
    scratch = 'export CI_KIT_CAPTURE_FILE="$RUNNER_TEMP/signal-proofs/scratch-capture.json"'
    assert scratch in run and run.index(scratch) < run.index("prove_signals.py")


def test_the_contract_check_reads_the_capture_and_lets_the_checker_judge_a_missing_one():
    """otel-contract downloads the telemetry-capture artifact and hands it to the checker; a missing one is judged by the checker, which fails runtime code without it (research 66559)."""
    steps = [s for s in _action_steps() if s.get("if") == "inputs.check == 'otel-contract'"]
    dl = next(s for s in steps if "download-artifact" in s.get("uses", "") and s["with"].get("name") == "telemetry-capture")
    assert dl.get("continue-on-error") is True
    names = [s.get("name") for s in steps]
    hand = next(s for s in steps if "CI_KIT_OTEL_CAPTURE=" in s.get("run", ""))
    assert names.index(hand["name"]) < names.index(next(s["name"] for s in steps if "check_otel_contract.py" in s.get("run", "")))


def test_the_checker_reads_the_capture_and_changed_files_the_action_hands_it(tmp_path, monkeypatch, capsys):
    """check_otel_contract.py reads the capture and the PR's changed files from CI_KIT_OTEL_CAPTURE and CI_KIT_OTEL_CHANGED when no flag is given, so the contract step itself is unchanged (research 66559)."""
    r = repo(tmp_path)
    monkeypatch.setenv("CI_KIT_OTEL_CAPTURE", capture(tmp_path, mark="handmade"))
    (tmp_path / "changed.txt").write_text("tools/job.py\n")
    monkeypatch.setenv("CI_KIT_OTEL_CHANGED", str(tmp_path / "changed.txt"))
    monkeypatch.delenv("GH_TOKEN", raising=False)
    assert occ.main(["--root", str(r)]) == 1
    out = capsys.readouterr().out
    assert "not written by ci-kit's capture plugin" in out and "[changes] tools/job.py uses a database" in out


# ── systemd services (Boldwright, 2026-11-04: obi-trading's 20 units read as running nothing) ──────────────

UNIT = """[Unit]
Description=Collector

[Service]
WorkingDirectory=/opt/obi
ExecStart=/opt/obi/venv/bin/python3 tools/job.py
Restart=always
"""


def test_a_systemd_service_in_the_repo_is_runtime(tmp_path):
    """A *.service unit whose ExecStart runs a repo script makes that script a runtime entrypoint, read from the unit's WorkingDirectory (Boldwright 2026-11-04; research 66591, 83939)."""
    found = dr.detect(repo(tmp_path, workflow=PR_ONLY, extra={"systemd/obi-collector.service": UNIT}))
    assert found["entrypoints"]["tools/job.py"]["why"] == "systemd/obi-collector.service: systemd service"
    assert found["entrypoints"]["tools/job.py"]["db"]


def test_a_host_path_maps_to_the_repo_file_by_its_longest_suffix(tmp_path):
    """An absolute host path such as /opt/obi/tools/job.py maps to the repo file it was copied from, tools/job.py, not to a file elsewhere with the same name (research 66591, 83939)."""
    unit = UNIT.replace("python3 tools/job.py", "python /opt/obi/tools/job.py")
    found = dr.detect(repo(tmp_path, workflow=PR_ONLY, extra={"deploy/x.service": unit, "job.py": "print(1)\n"}))
    assert "tools/job.py" in found["entrypoints"] and "job.py" not in found["entrypoints"]


def test_a_service_starting_a_module_with_dash_m_is_runtime(tmp_path):
    """`python -m tools.job` in ExecStart is looked up from the unit's WorkingDirectory like a script path (research 66591, 83939)."""
    unit = UNIT.replace("python3 tools/job.py", "python3 -m tools.job")
    found = dr.detect(repo(tmp_path, workflow=PR_ONLY, extra={"x.service": unit}))
    assert "tools/job.py" in found["entrypoints"]


def test_a_service_whose_script_is_not_in_the_repo_is_untraced(tmp_path):
    """A unit that starts a Python script the repo does not hold is reported, never silently dropped (research 66591, 83939)."""
    unit = UNIT.replace("tools/job.py", "gone.py")
    found = dr.detect(repo(tmp_path, workflow=PR_ONLY, extra={"x.service": unit}))
    assert any("x.service: systemd service starts gone.py, which is not in the repo" in u for u in found["untraced"])


def test_a_service_that_does_not_run_python_is_untraced(tmp_path):
    """A unit whose ExecStart is a binary ci-kit cannot trace is reported as untraced, like a Dockerfile's (research 66591, 83939)."""
    unit = UNIT.replace("/opt/obi/venv/bin/python3 tools/job.py", "/usr/bin/caddy run")
    found = dr.detect(repo(tmp_path, workflow=PR_ONLY, extra={"x.service": unit}))
    assert "x.service: systemd service whose ExecStart is not a Python script ci-kit can trace" in found["untraced"]


def test_a_drop_in_or_timer_starts_nothing_of_its_own(tmp_path):
    """A timer, or a unit with no ExecStart (a drop-in-style file), adds no entrypoint and no untraced line (research 66591, 83939)."""
    found = dr.detect(repo(tmp_path, workflow=PR_ONLY, extra={
        "a.service": "[Service]\nEnvironment=X=1\n", "a.timer": "[Timer]\nOnCalendar=hourly\n"}))
    assert found["entrypoints"] == {} and found["untraced"] == []


def test_execstart_prefixes_and_continuation_lines_are_read(tmp_path):
    """systemd's ExecStart prefixes (-, @, +, !) and backslash continuation lines do not hide the script (research 66591, 83939)."""
    unit = UNIT.replace("ExecStart=/opt/obi/venv/bin/python3 tools/job.py", "ExecStart=-/opt/obi/venv/bin/python3 \\\n  tools/job.py")
    found = dr.detect(repo(tmp_path, workflow=PR_ONLY, extra={"x.service": unit}))
    assert "tools/job.py" in found["entrypoints"]


def test_a_unit_under_a_skipped_directory_is_not_read(tmp_path):
    """A unit under tests/ (a fixture) is not a service the repo runs (research 66591, 83939)."""
    found = dr.detect(repo(tmp_path, workflow=PR_ONLY, extra={"tests/fixtures/x.service": UNIT}))
    assert found["entrypoints"] == {}


def test_a_relative_script_is_read_from_the_units_working_directory(tmp_path):
    """With WorkingDirectory=/opt/obi/tools, `python3 job.py` is tools/job.py, not a root job.py of the same name (research 66591, 83939)."""
    unit = UNIT.replace("WorkingDirectory=/opt/obi", "WorkingDirectory=/opt/obi/tools").replace("tools/job.py", "job.py")
    found = dr.detect(repo(tmp_path, workflow=PR_ONLY, extra={"x.service": unit, "job.py": "print(1)\n"}))
    assert list(found["entrypoints"]) == ["tools/job.py"]
