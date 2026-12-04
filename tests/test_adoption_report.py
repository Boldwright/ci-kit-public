"""The adoption report lists every requirement a repo owes, each with one status, detected from the repo (ci-kit #58).

Every test cites Research Gate 75419 (vacuous passes, detection against declaration, statuses with expiry). Fixtures are
synthetic: invented services, paths and pages, no client data.
"""
from __future__ import annotations

import datetime
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import adoption_report as ar  # noqa: E402

TODAY = datetime.date(2026, 11, 2)
CONTRACT = '[repo]\nname = "x"\nhas_database = false\ncalls_llm = false\nserves_pages = false\n'
SCHEDULED = """
name: nightly
on:
  schedule: [{cron: "0 6 * * *"}]
jobs:
  run:
    runs-on: ubuntu-latest
    steps:
      - run: python3 tools/job.py
"""
JOB = "import logging\nlogging.getLogger(__name__).info('ran')\n"
TEST = 'def test_job():\n    """The synthetic job runs once and logs that it ran."""\n'
CLOUD_RUN = '''
resource "google_cloud_run_v2_service" "web" {
  name     = "web"
  location = "us-central1"
  labels = { service = "web", env = "prod", namespace = "x", owner = "o", "managed-by" = "terraform", tenant = "shared", "cost-center" = "c" }
}
'''
UPTIME = '''
resource "google_monitoring_uptime_check_config" "pages" {
  display_name = "Uptime: {path}"
  http_check { path = "/webhook/{path}" }
}
'''
CI = """
name: ci
on: [pull_request]
jobs:
  tests:
    runs-on: ubuntu-latest
    steps:
      - run: python -m pytest -q
{jobs}
  merge-gate:
    if: always()
    needs: [{needs}]
    runs-on: ubuntu-latest
    steps:
      - uses: Boldwright/ci-kit@0000000000000000000000000000000000000000
        with: {{check: merge-gate}}
"""
KIT_JOB = """  {check}:
    runs-on: ubuntu-latest
    steps:
      - uses: Boldwright/ci-kit@0000000000000000000000000000000000000000
        with: {{check: {check}}}
"""


def n8n_export(respond: dict | None = None, extra: list | None = None) -> str:
    """A synthetic n8n export with a webhook at path `hello-page` and the given Respond to Webhook parameters."""
    nodes = [{"name": "Hook", "type": "n8n-nodes-base.webhook", "parameters": {"path": "hello-page", "responseMode": "responseNode"}}]
    if respond is not None:
        nodes.append({"name": "Answer", "type": "n8n-nodes-base.respondToWebhook", "parameters": respond})
    return json.dumps({"name": "synthetic page", "nodes": nodes + (extra or []), "connections": {}})


HTML_ANSWER = {"respondWith": "text", "responseBody": "=<!doctype html><html lang=\"en\"><body><h1>Hello</h1></body></html>"}


def repo(tmp_path, files: dict | None = None, contract: str = CONTRACT, workflow: str | None = None) -> pathlib.Path:
    (tmp_path / "tests").mkdir(parents=True, exist_ok=True)
    (tmp_path / "tests" / "test_x.py").write_text(TEST)
    (tmp_path / "otel-contract.toml").write_text(contract)
    if workflow:
        (tmp_path / ".github" / "workflows").mkdir(parents=True, exist_ok=True)
        (tmp_path / ".github" / "workflows" / "w.yml").write_text(workflow)
    for name, body in (files or {}).items():
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body)
    return tmp_path


def rows(r, **kw) -> dict:
    out = ar.report(r, today=TODAY, **kw)
    return {x["id"]: x for x in out if x["kind"] == "requirement"} | {"services": [x for x in out if x["kind"] == "service"]}


def capture(tmp_path, scope="tools.job") -> str:
    f = tmp_path / "cap.json"
    f.write_text(json.dumps({"capture": "ci-kit-otel", "version": 1, "leaks": [], "metrics": [], "logs": [],
                             "spans": [{"scope": scope, "name": "job.run", "kind": "INTERNAL", "attributes": {}}]}))
    return str(f)


# ── every requirement, one status each ─────────────────────────────────────────────────────────────────────────

def test_every_requirement_is_listed_once_with_one_known_status(tmp_path):
    """The report has a row for each of the 13 requirements, the UX floor's RUM and synthetic parts, and x1 to x5, each with exactly one of met, exempted, not met or not applicable (research 75419)."""
    out = ar.report(repo(tmp_path), today=TODAY)
    reqs = [x for x in out if x["kind"] == "requirement"]
    assert [x["id"] for x in reqs] == [r for r, _, _ in ar.REQUIREMENTS]
    assert {x["status"] for x in reqs} <= {ar.MET, ar.EXEMPTED, ar.NOT_MET, ar.NA}


# ── vacuous is not met ─────────────────────────────────────────────────────────────────────────────────────────

def test_performance_with_no_telemetry_capture_is_not_met_even_when_its_check_passed(tmp_path):
    """A repo whose scheduled job runs, with the performance check wired and passing but no capture to compare, is reported not met as vacuous, never met: a check that measured nothing is not performance testing (research 75419)."""
    r = repo(tmp_path, {"tools/job.py": JOB, ".github/workflows/ci.yml": CI.format(jobs=KIT_JOB.format(check="performance"), needs="tests, performance")},
             workflow=SCHEDULED)
    got = rows(r, checks={"performance": "success"})["4"]
    assert got["status"] == ar.NOT_MET and any(m.startswith("vacuous:") for m in got["missing"])


def test_performance_with_spans_from_the_jobs_own_code_is_met(tmp_path):
    """The same repo with a capture holding a span from tools/job.py's own code, and the performance check passing, is met (research 75419)."""
    r = repo(tmp_path, {"tools/job.py": JOB, ".github/workflows/ci.yml": CI.format(jobs=KIT_JOB.format(check="performance"), needs="tests, performance")},
             workflow=SCHEDULED)
    assert rows(r, checks={"performance": "success"}, capture=capture(tmp_path))["4"]["status"] == ar.MET


def test_spans_from_another_module_do_not_make_performance_met(tmp_path):
    """A capture whose only span comes from an unrelated module is still vacuous for the job, so performance stays not met (research 75419)."""
    r = repo(tmp_path, {"tools/job.py": JOB}, workflow=SCHEDULED)
    got = rows(r, capture=capture(tmp_path, scope="unrelated"))["4"]
    assert any("holds no span from any entrypoint's own code" in m for m in got["missing"])


# ── screens are detected, never declared ───────────────────────────────────────────────────────────────────────

def test_an_n8n_export_answering_with_html_is_a_screen_that_needs_the_ux_floor(tmp_path):
    """An n8n workflow whose Respond to Webhook node returns an HTML body is a screen even though no page file exists and serves_pages is false, and a UX floor that scored no page for it is not met, never "no screens" (research 75419)."""
    got = rows(repo(tmp_path, {"workflows/hello.json": n8n_export(HTML_ANSWER)}))
    assert got["11"]["status"] == ar.NOT_MET and any("scored no page" in m for m in got["11"]["missing"])
    assert any("n8n webhook answering with HTML" in e for e in got["11"]["evidence"])


def test_a_text_html_content_type_makes_an_n8n_answer_a_screen(tmp_path):
    """A Respond to Webhook node whose body is an expression but whose Content-Type header is text/html is a screen too (research 75419)."""
    answer = {"respondWith": "text", "responseBody": "={{ $json.page }}",
              "options": {"responseHeaders": {"entries": [{"name": "Content-Type", "value": "text/html; charset=utf-8"}]}}}
    screens, _ = ar.detect_screens(repo(tmp_path, {"workflows/hello.json": n8n_export(answer)}))
    assert [s["kind"] for s in screens] == ["n8n webhook answering with HTML"] and screens[0]["probe"] == "hello-page"


def test_a_json_answer_that_names_an_html_url_is_not_a_screen(tmp_path):
    """A webhook that answers with JSON holding a link to an .html file serves no screen itself, so it is not counted (research 75419: detection has false positives to avoid)."""
    answer = {"respondWith": "json", "responseBody": '={{ { url: "https://example.invalid/page.html" } }}'}
    assert ar.detect_screens(repo(tmp_path, {"workflows/hello.json": n8n_export(answer)}))[0] == []


def test_html_published_to_cloud_storage_by_a_workflow_is_a_screen(tmp_path):
    """An n8n HTTP Request node that uploads an .html object to Cloud Storage, and a GitHub workflow that copies HTML to a gs:// bucket, are both screens (research 75419)."""
    upload = {"name": "Upload", "type": "n8n-nodes-base.httpRequest",
              "parameters": {"method": "POST", "url": "https://storage.googleapis.com/upload/storage/v1/b/demo/o?uploadType=media&name=demo%2Fpage.html"}}
    wf = SCHEDULED.replace("python3 tools/job.py", "gsutil cp site/index.html gs://demo-bucket/index.html")
    screens, _ = ar.detect_screens(repo(tmp_path, {"workflows/up.json": n8n_export(None, [upload])}, workflow=wf))
    kinds = sorted(s["kind"] for s in screens)
    assert kinds == ["n8n workflow publishing HTML to Cloud Storage", "workflow publishing HTML to Cloud Storage"]
    assert next(s for s in screens if s["kind"].startswith("n8n"))["probe"] == "demo/page.html"


def test_a_web_framework_is_a_screen(tmp_path):
    """A Python module importing Flask, and a package.json depending on next, are screens with no HTML file in the repo (research 75419)."""
    screens, _ = ar.detect_screens(repo(tmp_path, {"app/web.py": "from flask import Flask\n", "site/package.json": '{"dependencies": {"next": "15.0.0"}}'}))
    assert sorted(s["kind"] for s in screens) == ["web framework (flask)", "web framework (next)"]


def test_a_screen_needs_real_user_monitoring_and_a_synthetic_check_that_names_its_path(tmp_path):
    """A screen with no [signals.web_rum] test is not met on RUM, and an uptime check that names a different path is not met on the synthetic check (research 75419)."""
    got = rows(repo(tmp_path, {"workflows/hello.json": n8n_export(HTML_ANSWER), "infra/main.tf": UPTIME.replace("{path}", "healthz")}))
    assert got["11-rum"]["status"] == ar.NOT_MET and "names no test" in got["11-rum"]["missing"][0]
    assert got["11-synthetic"]["status"] == ar.NOT_MET and "no uptime check names its path `hello-page`" in got["11-synthetic"]["missing"][0]


def test_an_uptime_check_on_the_screens_path_meets_the_synthetic_check(tmp_path):
    """An uptime check whose Terraform names the webhook path of the screen meets the synthetic check for it (research 75419)."""
    got = rows(repo(tmp_path, {"workflows/hello.json": n8n_export(HTML_ANSWER), "infra/main.tf": UPTIME.replace("{path}", "hello-page")}))
    assert got["11-synthetic"]["status"] == ar.MET


# ── services: each listed with what it has and what is missing ─────────────────────────────────────────────────

def test_a_service_with_no_slo_is_listed_per_service(tmp_path):
    """A Cloud Run service labelled `web` with no [[slo]] is listed in the services table with its SLO missing, and requirement 5 names it (research 75419)."""
    got = rows(repo(tmp_path, {"infra/main.tf": CLOUD_RUN}))
    web = next(s for s in got["services"] if s["service"] == "web")
    assert web["slo"].startswith("missing:") and web["status"] == ar.NOT_MET
    assert got["5"]["status"] == ar.NOT_MET and "web: no [[slo]] names web" in got["5"]["missing"]


def test_each_service_row_carries_slo_performance_release_rollback_and_cost(tmp_path):
    """Every service row has the five fields the issue asks for, and a scheduled script that deploys nothing says it is not deployed rather than missing a tag (research 75419)."""
    got = rows(repo(tmp_path, {"tools/job.py": JOB}, workflow=SCHEDULED))["services"]
    job = next(s for s in got if s["service"] == "tools/job.py")
    assert {"slo", "performance budget", "release tag", "rollback", "cost budget"} <= set(job)
    assert job["release tag"].startswith("not deployed")


# ── exempted, with its issue and expiry ────────────────────────────────────────────────────────────────────────

def test_an_exempted_signal_is_shown_with_its_expiry_and_issue(tmp_path):
    """A Cloud Run service whose SLO area is exempted until 2026-11-10 is reported exempted, with the expiry and the tracking issue the lookup found, not met and not hidden (research 75419: report each waiver with its end date)."""
    contract = CONTRACT + '\n[[exemptions]]\nsignal = "slo"\nreason = "the SLO and its burn-rate alerts land in the next pull request"\nexpires = 2026-11-10\n'
    got = rows(repo(tmp_path, {"infra/main.tf": CLOUD_RUN}, contract=contract),
               issue_lookup=lambda sig: {"number": 7, "state": "open", "url": "https://github.com/Boldwright/x/issues/7"})
    assert got["5"]["status"] == ar.EXEMPTED
    assert got["5"]["exemptions"][0]["expires"] == "2026-11-10" and got["5"]["exemptions"][0]["issue"].startswith("#7 (open)")
    assert "exempted slo until 2026-11-10" in ar.markdown(ar.report(repo(tmp_path / "b", {"infra/main.tf": CLOUD_RUN}, contract=contract), today=TODAY))


# ── not applicable only with evidence ──────────────────────────────────────────────────────────────────────────

def test_no_screens_is_not_applicable_with_the_scan_as_evidence(tmp_path):
    """A repo with no page, framework, HTML-serving n8n export or published HTML reports the UX floor not applicable, and the evidence names what was scanned (research 75419)."""
    got = rows(repo(tmp_path, {"workflows/hook.json": n8n_export({"respondWith": "json", "responseBody": "={{ {ok: true} }}"})}))
    assert got["11"]["status"] == ar.NA and "1 n8n workflow exports" in got["11"]["evidence"][0]


def test_not_applicable_is_never_given_without_evidence(tmp_path):
    """Every not-applicable row in the report carries evidence, and a row marked not applicable with no evidence is reported not met instead (research 75419: an empty evidence set never passes)."""
    for x in ar.report(repo(tmp_path), today=TODAY):
        if x["kind"] == "requirement" and x["status"] == ar.NA:
            assert x["evidence"] and all(e.strip() for e in x["evidence"]), x["id"]
    assert ar._row("11", ar.NA, [])["status"] == ar.NOT_MET


def test_a_repo_with_screens_is_never_not_applicable_on_ux(tmp_path):
    """A repo with one built HTML page is in scope for the UX floor, RUM and the synthetic check, so none of the three is not applicable (research 75419)."""
    got = rows(repo(tmp_path, {"site/index.html": "<html lang='en'><title>t</title><h1>Hi</h1></html>"}))
    assert all(got[k]["status"] != ar.NA for k in ("11", "11-rum", "11-synthetic"))


# ── checks that only CI runs, and merge-gate ───────────────────────────────────────────────────────────────────

def test_a_ci_check_is_met_only_when_wired_and_seen_passing(tmp_path):
    """security is not met when no job runs it, not met when wired but no check results were read, and met when wired and its check run passed (research 75419: never met on nothing seen)."""
    assert rows(repo(tmp_path / "a"))["2"]["status"] == ar.NOT_MET
    r = repo(tmp_path / "b", {".github/workflows/ci.yml": CI.format(jobs=KIT_JOB.format(check="security"), needs="tests, security")})
    unseen = rows(r)["2"]
    assert unseen["status"] == ar.NOT_MET and "never seen passing" in unseen["missing"][0]
    assert rows(r, checks={"security": "success"})["2"]["status"] == ar.MET
    assert rows(r, checks={"security": "failure"})["2"]["status"] == ar.NOT_MET


def test_merge_gate_missing_a_required_check_is_not_met_in_merge_gates_own_words(tmp_path):
    """A merge-gate whose needs leave out fix-proof is not met with check_merge_gate's own problem text, even when its run passed (research 75419)."""
    r = repo(tmp_path, {".github/workflows/ci.yml": CI.format(jobs="", needs="tests")})
    got = rows(r, checks={"merge-gate": "success"})["13"]
    assert got["status"] == ar.NOT_MET and any("`fix-proof` is not in this merge-gate's needs" in m for m in got["missing"])


def test_the_report_is_not_a_gate_and_prints_markdown_or_json(tmp_path, capsys, monkeypatch):
    """main exits 0 on a repo that meets almost nothing, prints the Markdown table with counts, and with --json a list whose rows have a kind and a status (research 75419)."""
    for k in ("GH_TOKEN", "GITHUB_REPOSITORY", "GITHUB_SHA", "CI_KIT_OTEL_CAPTURE"):
        monkeypatch.delenv(k, raising=False)
    r = repo(tmp_path, {"infra/main.tf": CLOUD_RUN})
    assert ar.main(["--root", str(r)]) == 0
    md = capsys.readouterr().out
    assert md.startswith("## Adoption report") and "❌ not met:" in md and "### Services the repo runs" in md
    assert ar.main(["--root", str(r), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert all({"kind", "status"} <= set(x) for x in data)
    assert ar.main(["--root", str(tmp_path / "missing")]) == 2


# ── the action ─────────────────────────────────────────────────────────────────────────────────────────────────

def test_the_action_runs_the_report_and_never_fails_on_what_it_finds():
    """action.yml knows check: adoption-report and runs adoption_report.py onto the run page; the step has no failing exit of its own (research 75419: a report, not a gate)."""
    import yaml
    steps = yaml.safe_load((ROOT / "action.yml").read_text())["runs"]["steps"]
    assert 'case "$CHECK" in adoption-report) exit 0 ;; esac' in next(s for s in steps if s.get("name") == "Known check")["run"]
    step = next(s for s in steps if s.get("if") == "inputs.check == 'adoption-report'" and "adoption_report.py" in s.get("run", ""))
    assert 'adoption_report.py' in step["run"] and "GITHUB_STEP_SUMMARY" in step["run"]


def test_every_test_here_cites_its_research():
    """Every test in this file names Research Gate 75419, and its record is saved in docs/research (Thor 2026-10-28)."""
    import ast
    tree = ast.parse(pathlib.Path(__file__).read_text())
    for fn in (n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")):
        if fn.name != "test_every_test_here_cites_its_research":
            assert "research 75419" in (ast.get_docstring(fn) or ""), fn.name
    assert list((ROOT / "docs" / "research").glob("75419-*.md"))



def test_a_systemd_service_is_a_service_row_that_owes_a_tagged_host_deploy(tmp_path):
    """A systemd unit's script is listed as a systemd service, and without a tag-triggered deploy its release tag is missing (Boldwright 2026-11-04; research 75419, 83939)."""
    unit = "[Service]\nWorkingDirectory=/opt/x\nExecStart=/opt/x/venv/bin/python3 tools/job.py\n"
    got = rows(repo(tmp_path, {"tools/job.py": JOB, "systemd/x.service": unit}))["services"]
    job = next(s for s in got if s["service"] == "tools/job.py")
    assert job["what"] == "systemd service" and job["release tag"].startswith("missing: ")
