"""Google Cloud cost (budgets, waste and over-consumption alerts, live labels, cost per service) and RBAC (declared grants
against live IAM). Research Gate 68147, 68188, 69541, 69535.

Static cases run on a copy of the synthetic fixture in tests/fixtures/gcp, edited for the case. The live reviews read
recorded, synthetic gcloud, Asset Inventory and BigQuery JSON from tests/fixtures/gcp/live; no test calls Google Cloud.
"""
from __future__ import annotations

import copy
import datetime
import json
import pathlib
import shutil
import sys
import tomllib

import pytest
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_otel_contract as occ  # noqa: E402
import cost_review as cr  # noqa: E402
import gcp_contract  # noqa: E402
import gcp_terraform as tf  # noqa: E402
import rbac_review as rr  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "gcp"
LIVE = FIXTURE / "live"
BUDGET = {"project": "example-project", "budget": "google_billing_budget.example_project"}
CONTRACT = {"cost": {"budget": [BUDGET]}}
DECLARED = tomllib.loads((FIXTURE / "contracts" / "rbac.toml").read_text())


def repo(tmp_path, edits=(), extra=None):
    dst = tmp_path / "repo"
    shutil.copytree(FIXTURE, dst)
    for name, old, new in edits:
        f = dst / name
        text = f.read_text()
        assert old in text, (name, old)
        f.write_text(text.replace(old, new))
    for name, text in (extra or {}).items():
        (dst / name).write_text(text)
    return dst


def cost_problems(tmp_path, edits=(), contract=None, extra=None):
    r = repo(tmp_path, edits, extra)
    return cr.problems(r, contract if contract is not None else CONTRACT, tf.load(r))[0]


# ── the Terraform reader additions ────────────────────────────────────────────────────────────────────────────────


def test_a_one_line_object_splits_into_its_fields():
    """`{ metric = "x", comparison = "y" }` on one line is two fields, so a per-entry comparison in a locals map can be read."""
    attrs, _ = tf.parse(' metric = "x", comparison = "COMPARISON_LT", threshold = 0.05 ')
    assert attrs == {"metric": '"x"', "comparison": '"COMPARISON_LT"', "threshold": "0.05"}


def test_a_for_each_policy_is_read_once_per_entry_with_its_values(tmp_path):
    """An alert policy with for_each over a literal locals map is read once per entry, each.key and each.value written in, so its comparison and metric are known per entry."""
    r = repo(tmp_path)
    [idle] = [x for x in tf.load(r) if x.address == "google_monitoring_alert_policy.idle"]
    bodies = idle.instances()
    assert len(bodies) == 2 and any('comparison      = "COMPARISON_LT"' in b and "run.googleapis.com/container/cpu/utilizations" in b
                                    for b in bodies)
    assert any('display_name = "idle: db"' in b for b in bodies)


# ── cost in CI ────────────────────────────────────────────────────────────────────────────────────────────────────


def test_a_project_with_a_budget_and_cost_alerts_as_code_passes(tmp_path):
    """A billable project whose budget filters on it, has an amount, 50%, 90% and forecasted 100% thresholds and a channel, plus an over-consumption alert and an idle alert per billable kind, passes (research 69541)."""
    r = repo(tmp_path)
    probs, report = cr.problems(r, CONTRACT, tf.load(r))
    assert probs == [] and any("logging.googleapis.com/billing/bytes_ingested" in line for line in report)


def test_a_repo_with_nothing_billable_has_no_cost_rules(tmp_path):
    """A repo whose Terraform holds no billable resource (only, say, a notification channel) needs no budget."""
    (tmp_path / "x.tf").write_text('resource "google_monitoring_notification_channel" "c" {\n  type = "email"\n}\n')
    assert cr.problems(tmp_path, {}, tf.load(tmp_path)) == ([], [])


def test_a_billable_repo_without_a_declared_budget_fails(tmp_path):
    """A repo with billable resources must name the budget of each project it deploys to: spend nobody budgets for warns nobody."""
    assert any("no [[cost.budget]]" in p for p in cost_problems(tmp_path, contract={}))


@pytest.mark.parametrize("budget,why", [
    ({"project": "example-project", "budget": "google_billing_budget.gone"}, "is not a google_billing_budget"),
    ({"project": "example-project", "budget": "google_monitoring_alert_policy.log_ingestion"}, "is not a google_billing_budget"),
    ({"budget": "google_billing_budget.example_project"}, "name the project id"),
])
def test_a_budget_declaration_that_names_nothing_real_fails(tmp_path, budget, why):
    """Each [[cost.budget]] names a project and a google_billing_budget that exists in the Terraform."""
    assert any(why in p for p in cost_problems(tmp_path, contract={"cost": {"budget": [budget]}}))


@pytest.mark.parametrize("old,new,why", [
    ('  budget_filter {\n    projects = ["projects/123456789012"]\n  }\n', "", "no budget_filter.projects"),
    ('  amount {\n    specified_amount {', '  amounts {\n    specified_amount {', "sets no amount"),
    ('  threshold_rules {\n    threshold_percent = 0.5\n  }\n  threshold_rules {\n    threshold_percent = 0.9\n  }\n', "", "has 1 threshold_rules"),
    ("threshold_percent = 0.5", "threshold_percent = 0", "each with a threshold_percent above 0"),
    ('    spend_basis       = "FORECASTED_SPEND"\n', "", "no FORECASTED_SPEND"),
    ("    monitoring_notification_channels = [google_monitoring_notification_channel.oncall.id]\n  }\n}\n\nlocals",
     "    schema_version = \"1.0\"\n  }\n}\n\nlocals", "notifies no monitoring channel"),
])
def test_a_budget_missing_a_part_fails(tmp_path, old, new, why):
    """A budget must filter on its project, set an amount, warn at two or more thresholds above 0 including a forecast, and notify a channel or topic (research 69541: actual and forecasted spend alerts)."""
    probs = cost_problems(tmp_path, [("terraform/cost.tf", old, new)])
    assert any(why in p for p in probs), probs


def test_an_over_consumption_alert_must_alert_above_a_usage_metric(tmp_path):
    """Over-consumption is an alert as code with COMPARISON_GT on a usage metric; an alert below one, or above a non-usage metric, does not count."""
    edits = [("terraform/cost.tf", '"COMPARISON_GT"\n      threshold_value = 5368709120', '"COMPARISON_LT"\n      threshold_value = 5368709120'),
             ("terraform/alerts.tf", 'instances = { metric = "container/instance_count", threshold = 40 }\n', "")]
    assert any("no over-consumption alert" in p for p in cost_problems(tmp_path, edits))


def test_each_billable_kind_needs_a_waste_alert_below_its_utilization(tmp_path):
    """A billable kind with a utilization metric (Cloud SQL here) needs an alert as code with COMPARISON_LT on it; a saturation alert above the same metric is not a waste alert."""
    edits = [("terraform/cost.tf", '    db  = { metric = "cloudsql.googleapis.com/database/cpu/utilization", resource = "cloudsql_database", comparison = "COMPARISON_LT" }\n', "")]
    probs = cost_problems(tmp_path, edits)
    assert any("google_sql_database_instance: no waste alert" in p for p in probs)
    assert not any("google_cloud_run_v2_service: no waste alert" in p for p in probs)


def test_a_vm_needs_its_own_waste_alert(tmp_path):
    """A Compute Engine VM is billable with a CPU utilization metric, so it needs its own idle alert."""
    extra = {"terraform/vm.tf": 'resource "google_compute_instance" "w" {\n  name = "w"\n}\n'}
    assert any("google_compute_instance: no waste alert" in p and "compute.googleapis.com/instance/cpu/utilization" in p
               for p in cost_problems(tmp_path, extra=extra))


# ── cost-review (live) ────────────────────────────────────────────────────────────────────────────────────────────


def live_dir(tmp_path, drop=(), write=None):
    d = tmp_path / "live"
    shutil.copytree(LIVE, d)
    for name in drop:
        (d / name).unlink()
    for name, text in (write or {}).items():
        (d / name).write_text(text)
    return d


def test_the_cost_review_passes_and_reports_cost_per_service(tmp_path):
    """Labelled billable resources and a live budget on the project pass, and the run page shows 30 days of net cost per service label, including the unlabelled share."""
    probs, report = cr.review(live_dir(tmp_path), "example-project")
    text = "\n".join(report)
    assert probs == [] and "| api | 84.20 USD | 84% |" in text and "| (no service label) | 3.75 USD | 4% |" in text
    assert "example-project monthly" in text


def test_a_live_resource_missing_a_cost_label_fails(tmp_path):
    """A billable resource made by hand, or whose label was removed after deploy, fails the review: billing carries a label only from the day it is applied (research 68147)."""
    res = json.loads((LIVE / "resources.json").read_text())
    del res[2]["labels"]["cost-center"]
    res[3]["labels"] = {}   # a Cloud Run revision is not billed on its own and is not checked
    probs, _ = cr.review(live_dir(tmp_path, write={"resources.json": json.dumps(res)}), "example-project")
    assert len(probs) == 1 and "sqladmin.googleapis.com/Instance example-pg is missing label(s) cost-center" in probs[0]


def test_a_deleted_resource_is_not_checked(tmp_path):
    """A resource Asset Inventory still lists as DELETED is not charged for, so its labels are not checked."""
    res = json.loads((LIVE / "resources.json").read_text())
    res.append({"assetType": "storage.googleapis.com/Bucket", "displayName": "old", "state": "DELETED", "labels": {}})
    assert cr.review(live_dir(tmp_path, write={"resources.json": json.dumps(res)}), "example-project")[0] == []


@pytest.mark.parametrize("name,content,words", [
    ("resources.json", None, "resources.json is missing"),
    ("resources.json", "", "resources.json is empty or not JSON"),
    ("resources.json", "[]", "resources.json holds nothing"),
    ("resources.json", '[{"assetType": "iam.googleapis.com/ServiceAccount"}]', "none billable"),
    ("cost.json", "", "cost.json is empty or not JSON"),
    ("cost.json", "[]", "cost.json holds nothing"),
    ("project.json", '{"projectId": "example-project"}', "no projectNumber"),
    ("budgets.json", "", "budgets.json is empty or not JSON"),
])
def test_a_failed_or_empty_cost_collection_fails_clearly(tmp_path, name, content, words):
    """Client A's cost review crashed on an empty collection; this one names the collection that failed or came back empty and fails, never reporting on nothing."""
    d = live_dir(tmp_path, drop=[name] if content is None else (), write={} if content is None else {name: content})
    with pytest.raises(cr.CollectionFailed, match=words):
        cr.review(d, "example-project")


def test_main_turns_a_failed_collection_into_a_failed_review(tmp_path, capsys):
    """The command exits 1 with the collection's name when a collection failed, instead of a traceback or a pass."""
    d = live_dir(tmp_path, write={"cost.json": ""})
    assert cr.main(["--dir", str(d), "--project", "example-project"]) == 1
    assert "cost.json is empty or not JSON" in capsys.readouterr().out


def test_no_live_budget_on_the_project_fails(tmp_path):
    """When budgets are collected, one with threshold rules must filter on the project's number; a budget on another project, or with no thresholds, does not count."""
    other = json.loads((LIVE / "budgets.json").read_text())
    other[0]["budgetFilter"]["projects"] = ["projects/999999999999"]
    assert any("no budget with threshold rules filters on project" in p
               for p in cr.review(live_dir(tmp_path, write={"budgets.json": json.dumps(other)}), "example-project")[0])
    bare = json.loads((LIVE / "budgets.json").read_text())
    bare[0]["thresholdRules"] = []
    assert any("no budget with threshold rules" in p
               for p in cr.review(live_dir(tmp_path / "b", write={"budgets.json": json.dumps(bare)}), "example-project")[0])


def test_without_a_billing_account_budgets_are_reported_unchecked(tmp_path):
    """Without the billing-account input the review cannot list budgets: it says so on the run page and checks the rest."""
    probs, report = cr.review(live_dir(tmp_path, drop=["budgets.json"]), "example-project")
    assert probs == [] and any("Budgets not checked live" in line for line in report)


def test_the_billing_query_groups_net_cost_by_service_label_for_one_project():
    """The query sums cost plus credits per `service` label for the @project parameter over 30 days of partitions."""
    q = cr.sql("billing-proj.billing_export.gcp_billing_export_resource_v1_000000_000000_000000")
    assert "l.key = 'service'" in q and "UNNEST(credits)" in q and "project.id = @project" in q
    assert "INTERVAL 30 DAY" in q and "GROUP BY service" in q


@pytest.mark.parametrize("table", ["", "dataset.table", "p.d.t` WHERE 1=1; DROP TABLE x; --", "Bad_Project.d.t"])
def test_a_billing_table_name_that_is_not_project_dataset_table_is_refused(table):
    """The table name is pasted into SQL, so anything but PROJECT.DATASET.TABLE is refused before a query is built."""
    with pytest.raises(ValueError):
        cr.sql(table)


# ── RBAC in CI ────────────────────────────────────────────────────────────────────────────────────────────────────


def rbac_static(tmp_path, text=None, drop=False):
    r = repo(tmp_path)
    f = r / "contracts" / "rbac.toml"
    if drop:
        f.unlink()
    elif text is not None:
        f.write_text(text)
    return rr.problems(r, {}, tf.load(r))[0]


def test_a_complete_rbac_declaration_passes(tmp_path):
    """A declaration with a project scope and grants to service accounts and groups, each with a role and an 8+ word reason, passes."""
    assert rbac_static(tmp_path) == []


def test_a_repo_with_google_terraform_and_no_rbac_declaration_fails(tmp_path):
    """Without contracts/rbac.toml every live grant would be drift, and nothing could be told apart (research 68188, 69535)."""
    assert any("contracts/rbac.toml is missing" in p for p in rbac_static(tmp_path, drop=True))


def test_a_repo_without_google_terraform_needs_no_declaration(tmp_path):
    """A repo with no google_* resources has no grants to declare."""
    assert rr.problems(tmp_path, {}, []) == ([], [])


def test_a_declaration_that_does_not_parse_fails(tmp_path):
    """A declaration that is not valid TOML fails with the parser's reason."""
    assert any("does not parse" in p for p in rbac_static(tmp_path, text="scope = \n"))


GRANT = '[[grant]]\nmember = "{m}"\nrole = "{r}"\nreason = "{why}"\n'
WHY = "reads the nightly report bucket for the finance export it builds each morning"


@pytest.mark.parametrize("member,role,why,words", [
    ("user:someone@example.com", "roles/viewer.x", WHY, "individual user"),
    ("domain:example.com", "roles/storage.objectViewer", WHY, "member must be"),
    ("group:g@example.com", "roles/editor", WHY, "basic role"),
    ("group:g@example.com", "storage.objectViewer", WHY, "role must be"),
    ("group:g@example.com", "roles/storage.objectViewer", "needs it", "8+ words"),
])
def test_a_declared_grant_to_a_person_a_basic_role_or_without_a_reason_fails(tmp_path, member, role, why, words):
    """Grants go to groups, service accounts or Workload Identity principals, never one person (Thor's rule, research 68188), with a non-basic role and a reason."""
    text = 'scope = "projects/example-project"\n' + GRANT.format(m=member, r=role, why=why)
    assert any(words in p for p in rbac_static(tmp_path, text=text))


def test_a_declaration_needs_a_scope_and_no_duplicates(tmp_path):
    """The declaration names the project, folder or organisation the review searches, and each grant once."""
    g = GRANT.format(m="group:g@example.com", r="roles/storage.objectViewer", why=WHY)
    probs = rbac_static(tmp_path, text='scope = "example-project"\n' + g + g)
    assert any("scope must be" in p for p in probs) and any("declared twice" in p for p in probs)


# ── rbac-review (live) ────────────────────────────────────────────────────────────────────────────────────────────


def live_iam(edit=None):
    data = json.loads((LIVE / "iam-search.json").read_text())
    if edit:
        edit(data)
    return data


def test_live_iam_matching_the_declaration_passes_and_service_agents_are_counted_not_compared():
    """Live IAM that holds exactly the declared grants passes; the service agents Google grants itself are counted on the report, not failed."""
    probs, report = rr.review(live_iam(), DECLARED)
    assert probs == [] and any("3 of them Google service agents" in line for line in report)


def test_a_hand_grant_nobody_declared_fails():
    """A grant made by hand in the console (here a service account given storage admin) is drift and fails the weekly review."""
    def add(d):
        d[0]["policy"]["bindings"].append({"role": "roles/storage.admin",
                                           "members": ["serviceAccount:nightly@example-project.iam.gserviceaccount.com"]})
    assert any("roles/storage.admin" in p and "does not declare" in p for p in rr.review(live_iam(add), DECLARED)[0])


def test_the_default_compute_service_account_is_not_a_service_agent():
    """The Compute Engine default service account is the project's, not Google's, so its grants (often Editor) are compared and fail when undeclared."""
    def add(d):
        d[0]["policy"]["bindings"].append({"role": "roles/editor",
                                           "members": ["serviceAccount:123456789012-compute@developer.gserviceaccount.com"]})
    assert any("123456789012-compute@developer" in p for p in rr.review(live_iam(add), DECLARED)[0])


def test_a_live_grant_to_a_person_fails_even_when_declared():
    """A live grant to an individual user fails on its own, whatever the declaration says."""
    def add(d):
        d[0]["policy"]["bindings"].append({"role": "roles/run.admin", "members": ["user:someone@example.com"]})
    decl = copy.deepcopy(DECLARED)
    decl["grant"].append({"member": "user:someone@example.com", "role": "roles/run.admin", "reason": WHY})
    assert any("never one person" in p for p in rr.review(live_iam(add), decl)[0])


def test_a_declared_grant_that_is_gone_fails():
    """A declared grant that Google Cloud no longer holds fails, so the declaration cannot drift from reality either."""
    def drop(d):
        d.pop(1)
    assert any("nightly-db-password is not in Google Cloud" in p for p in rr.review(live_iam(drop), DECLARED)[0])


def test_a_single_project_policy_from_get_iam_policy_is_read_as_the_scope():
    """`gcloud projects get-iam-policy` output (one policy, no resource names) is read as the scope's own resource."""
    policy = json.loads((LIVE / "iam-policy.json").read_text())
    decl = copy.deepcopy(DECLARED)
    decl["grant"] = [g for g in decl["grant"] if "resource" not in g]
    assert rr.review(policy, decl)[0] == []


@pytest.mark.parametrize("content", [None, "", "not json"])
def test_a_failed_iam_collection_fails_clearly(tmp_path, content):
    """A missing, empty or unreadable IAM collection means the search failed: the review stops and says so."""
    f = tmp_path / "live.json"
    if content is not None:
        f.write_text(content)
    with pytest.raises(rr.CollectionFailed):
        rr.load_live(f)


@pytest.mark.parametrize("live", [[], [{"resource": "x", "policy": {}}], {"bindings": []}, "nope"])
def test_an_iam_collection_with_no_bindings_fails_clearly(live):
    """Every project has bindings, so a collection with none means the identity could not see them: the review fails instead of passing on nothing."""
    with pytest.raises(rr.CollectionFailed):
        rr.review(live, DECLARED)


def test_main_fails_on_a_missing_declaration_and_on_declaration_problems(tmp_path, capsys):
    """The scheduled review exits 1 when the declaration is missing, and when it declares a grant to a person."""
    live = tmp_path / "live.json"
    live.write_text((LIVE / "iam-search.json").read_text())
    assert rr.main(["--live", str(live), "--declared", str(tmp_path / "none.toml")]) == 1
    bad = tmp_path / "rbac.toml"
    bad.write_text((FIXTURE / "contracts" / "rbac.toml").read_text().replace(
        "group:platform-oncall@example.com", "user:oncall@example.com"))
    assert rr.main(["--live", str(live), "--declared", str(bad)]) == 1
    assert "individual user" in capsys.readouterr().out
    short = tmp_path / "short.toml"   # live IAM matches; only the declaration is wrong
    short.write_text((FIXTURE / "contracts" / "rbac.toml").read_text().replace(
        "the on-call group tunes alert policies and snoozes during an incident they are handling", "on-call"))
    assert rr.main(["--live", str(live), "--declared", str(short)]) == 1
    assert "8+ words" in capsys.readouterr().out


# ── the hook, the transition and the action ───────────────────────────────────────────────────────────────────────


def test_cost_and_rbac_run_in_the_otel_contract_and_can_be_exempted(tmp_path):
    """After the transition a billable repo without a budget or a declaration fails the contract; an exemption for cost or rbac hides exactly that area."""
    r = tmp_path / "repo"
    shutil.copytree(FIXTURE / "terraform", r / "terraform")
    (r / "otel-contract.toml").write_text('[repo]\nname = "x"\nno_runtime_reason = "a fixture with Terraform only and nothing that runs"\n')
    day = datetime.date(2026, 12, 1)
    problems, _ = occ.check(r, today=day)
    assert any(p.startswith("[cost]") for p in problems) and any(p.startswith("[rbac]") for p in problems)
    assert {"cost", "rbac"} <= occ.EXEMPTABLE and {"cost", "rbac"} <= occ.GCP_AREAS
    before, _ = gcp_contract.problems(r, {}, gcp_contract.REQUIRED_FROM["cost"] - datetime.timedelta(days=1))
    assert not any(p.startswith(("[cost]", "[rbac]")) for p in before)


ACTION = yaml.safe_load((ROOT / "action.yml").read_text())


def _steps(check):
    return [s for s in ACTION["runs"]["steps"] if f"inputs.check == '{check}'" in s.get("if", "")]


@pytest.mark.parametrize("check", ["cost-review", "rbac-review"])
def test_each_review_is_known_signs_in_without_a_key_and_checks_its_inputs(check):
    """cost-review and rbac-review are accepted check names, sign in through Workload Identity Federation from inputs (never a key), and fail first on missing inputs."""
    assert "case \"$CHECK\" in cost-review|rbac-review) exit 0 ;; esac" in ACTION["runs"]["steps"][0]["run"]
    steps = _steps(check)
    [auth] = [s for s in steps if str(s.get("uses", "")).startswith("google-github-actions/auth@")]
    assert set(auth["with"]) == {"workload_identity_provider", "service_account"}
    assert f'echo "{check} needs these inputs:$missing' in steps[0]["run"] and "exit 1; fi" in steps[0]["run"]


def test_the_cost_review_builds_its_query_through_the_validated_sql_and_a_parameter():
    """The billing table reaches SQL only through cost_review.py --sql (which validates it) and the project only as a query parameter."""
    run = _steps("cost-review")[-1]["run"]
    assert 'sql=$(python "$KIT/scripts/cost_review.py" --sql "$BILLING_EXPORT_TABLE")' in run
    assert '--parameter="project:STRING:$GCP_PROJECT" "$sql"' in run


def test_the_rbac_review_searches_the_declared_scope():
    """The live IAM search runs on the scope the declaration names, so the review compares like with like."""
    run = _steps("rbac-review")[-1]["run"]
    assert 'gcloud asset search-all-iam-policies --scope="$scope"' in run and "get('scope','')" in run
