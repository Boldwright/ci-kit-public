"""cost_review: every Google Cloud project a repo deploys to has a budget and cost alerts as code, and what it holds live
carries its cost labels.

Port of ci-kit-fork's azure_cost_review.py and its budget check (Client A #17) to Google Cloud and Terraform. Research
Gate 68147 (cost labels; billing data carries a label only from the day it is applied; resource-level cost needs the
detailed BigQuery export) and 69541 (budgets that alert on actual and forecasted spend; waste as a review target; no
figure for how well either catches over-consumption). The labels themselves are already required on every labelable
google_* resource by check_otel_contract.py (label_problems).

In CI ([cost], from check_otel_contract.py through gcp_contract.py), when the repo's Terraform has a billable resource:

    [[cost.budget]]                                   # otel-contract.toml, one per project the repo deploys to
    project = "my-project"
    budget = "google_billing_budget.my_project"       # the Terraform budget for it

  * at least one [[cost.budget]], each naming a google_billing_budget in the Terraform that filters on projects, sets
    an amount, has two or more threshold_rules with a threshold_percent above 0, one of them FORECASTED_SPEND, and
    notifies a monitoring channel or a Pub/Sub topic (all_updates_rule)
  * an over-consumption alert as code: a google_monitoring_alert_policy with COMPARISON_GT on a usage metric
    (OVERUSE: billable instance time, instance counts, log and metric ingestion, BigQuery bytes billed, storage bytes)
  * a waste alert as code for each billable kind that has a utilization metric (Cloud Run service, Cloud SQL, Compute
    Engine VM): COMPARISON_LT on its CPU utilization, so a resource paid for and left idle is seen

Scheduled (`check: cost-review`), from a job signed in with a read-only identity:

    gcloud asset search-all-resources --scope=projects/P --format=json > resources.json
    gcloud projects describe P --format=json > project.json
    gcloud billing budgets list --billing-account=B --format=json > budgets.json       # when billing-account is set
    bq --quiet --format=json query ... "$(python cost_review.py --sql TABLE)" > cost.json
    python cost_review.py --dir DIR --project P [--summary FILE]

Fails on: a live billable resource missing a required label (made by hand, or a label removed later); no live budget
covering the project when budgets were collected; and any collection that failed or came back empty (Client A's review
crashed on an empty collection: here it names the collection and why). Reported, not failed: cost per `service` label
over 30 days from the BigQuery billing export, including the cost no service label covers (support, some shared
charges cannot be labelled, Research Gate 68147 item 9).
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import gcp_terraform as tf  # noqa: E402

BILLABLE_KINDS = ("google_cloud_run_v2_service", "google_cloud_run_v2_job", "google_cloud_run_service",
                  "google_storage_bucket", "google_compute_instance", "google_compute_disk", "google_pubsub_topic",
                  "google_pubsub_subscription", "google_secret_manager_secret", "google_bigquery_dataset",
                  "google_artifact_registry_repository", "google_cloudfunctions2_function", "google_container_cluster",
                  "google_redis_instance", "google_sql_database_instance")
OVERUSE = ("run.googleapis.com/container/billable_instance_time", "run.googleapis.com/container/instance_count",
           "logging.googleapis.com/billing/bytes_ingested", "monitoring.googleapis.com/billing/bytes_ingested",
           "bigquery.googleapis.com/query/scanned_bytes_billed", "cloudsql.googleapis.com/database/disk/bytes_used",
           "storage.googleapis.com/storage/total_bytes", "compute.googleapis.com/instance_group/size")
WASTE = {"google_cloud_run_v2_service": "run.googleapis.com/container/cpu/utilizations",
         "google_cloud_run_service": "run.googleapis.com/container/cpu/utilizations",
         "google_sql_database_instance": "cloudsql.googleapis.com/database/cpu/utilization",
         "google_compute_instance": "compute.googleapis.com/instance/cpu/utilization"}
MIN_THRESHOLDS = 2
# Asset Inventory types of billable resources (the live counterpart of BILLABLE_KINDS)
BILLABLE_ASSETS = ("run.googleapis.com/Service", "run.googleapis.com/Job", "sqladmin.googleapis.com/Instance",
                   "compute.googleapis.com/Instance", "compute.googleapis.com/Disk", "storage.googleapis.com/Bucket",
                   "pubsub.googleapis.com/Topic", "pubsub.googleapis.com/Subscription", "bigquery.googleapis.com/Dataset",
                   "artifactregistry.googleapis.com/Repository", "secretmanager.googleapis.com/Secret",
                   "redis.googleapis.com/Instance", "container.googleapis.com/Cluster",
                   "cloudfunctions.googleapis.com/Function", "cloudfunctions.googleapis.com/CloudFunction")
TABLE = re.compile(r"[a-z][a-z0-9-]{4,28}[a-z0-9]\.[A-Za-z0-9_]{1,1024}\.[A-Za-z0-9_]{1,1024}")
DAYS = 30
NO_SERVICE = "(no service label)"


def _conditions(policy: tf.Resource) -> list[tuple[str, str]]:
    """(filter, comparison) of every threshold condition, for each for_each instance of the policy."""
    out = []
    for body in policy.instances():
        for cond in [b for k, b in tf.parse(body)[1] if k == "conditions"]:
            for th in [b for k, b in tf.parse(cond)[1] if k == "condition_threshold"]:
                a = tf.parse(th)[0]
                out.append((tf.unquote(a.get("filter")), str(tf.literal(a.get("comparison")) or "")))
    return out


def budget_problems(res: tf.Resource | None, where: str) -> list[str]:
    if res is None or res.kind != "google_billing_budget":
        return [f"{where}: is not a google_billing_budget in the repo's Terraform"]
    out = []
    filt = res.blocks("budget_filter")
    if not filt or "projects" not in tf.parse(filt[0])[0]:
        out.append(f"{where}: {res.address} has no budget_filter.projects, so it watches the whole billing account, not "
                   "this project")
    if not res.blocks("amount"):
        out.append(f"{where}: {res.address} sets no amount")
    rules = [tf.parse(b)[0] for b in res.blocks("threshold_rules")]
    pct = [tf.literal(r.get("threshold_percent")) for r in rules]
    if len(rules) < MIN_THRESHOLDS or not all(isinstance(p, float) and p > 0 for p in pct):
        out.append(f"{where}: {res.address} has {len(rules)} threshold_rules: declare at least {MIN_THRESHOLDS}, each with a "
                   "threshold_percent above 0 (for example 0.5, 0.9 and 1.0)")
    if not any(tf.literal(r.get("spend_basis")) == "FORECASTED_SPEND" for r in rules):
        out.append(f"{where}: {res.address} has no FORECASTED_SPEND threshold, so it warns only after the money is spent")
    upd = [tf.parse(b)[0] for b in res.blocks("all_updates_rule")]
    if not any(u.get("monitoring_notification_channels") or u.get("pubsub_topic") for u in upd):
        out.append(f"{where}: {res.address} notifies no monitoring channel or Pub/Sub topic (all_updates_rule): only "
                   "billing administrators would get its emails")
    return out


def problems(root: pathlib.Path, contract: dict, resources: list[tf.Resource]) -> tuple[list[str], list[str]]:
    billable = [r for r in resources if r.kind in BILLABLE_KINDS]
    if not billable:
        return [], []
    by_addr = {r.address: r for r in resources}
    out, rows = [], []
    budgets = (contract.get("cost") or {}).get("budget") or []
    if not budgets:
        out.append("[cost] the Terraform has billable resources but otel-contract.toml has no [[cost.budget]]: name the "
                   "google_billing_budget of each project the repo deploys to")
    for b in budgets:
        where = f"[cost] budget for {b.get('project') or '(no project)'} ({b.get('budget')})"
        found = budget_problems(by_addr.get(str(b.get("budget") or "")), where)
        if not b.get("project"):
            found.append(f"{where}: name the project id it covers")
        out += found
        rows.append(f"| budget | {b.get('project')} | `{b.get('budget')}` | {'✅' if not found else '❌'} |")
    conds = [(p, f, c) for p in resources if p.kind == "google_monitoring_alert_policy" for f, c in _conditions(p)]
    over = [(p, m) for p, f, c in conds if c == "COMPARISON_GT" for m in OVERUSE if tf.mentions(f, m)]
    if not over:
        out.append("[cost] no over-consumption alert as code: add a google_monitoring_alert_policy with COMPARISON_GT on a "
                   f"usage metric ({', '.join(OVERUSE[:4])}, ...)")
    rows += [f"| over-consumption | | `{p.address}` | ✅ {m} |" for p, m in over[:5]]
    for kind in sorted({r.kind for r in billable if r.kind in WASTE}):
        metric = WASTE[kind]
        hit = next((p for p, f, c in conds if c == "COMPARISON_LT" and tf.mentions(f, metric)), None)
        if not hit:
            out.append(f"[cost] {kind}: no waste alert as code: add an alert policy with COMPARISON_LT on {metric}, so a "
                       "resource paid for and left idle is seen")
        rows.append(f"| waste | {kind} | {'`' + hit.address + '`' if hit else ''} | {'✅' if hit else '❌'} {metric} |")
    report = ["### Cost: budgets and cost alerts as code (Google Cloud, Research Gate 68147, 69541)", "",
              "| Rule | For | Terraform | Result |", "|---|---|---|---|", *rows, ""]
    return out, report


# ── the live review (cost-review) ─────────────────────────────────────────────────────────────────────────────────


class CollectionFailed(RuntimeError):
    """A command that writes a collection failed or wrote nothing, so the review would report on nothing."""


def _load(d: pathlib.Path, name: str, what: str, empty_ok: bool = False):
    """One collection. Missing, empty or unreadable means the command that writes it failed: stop and say which."""
    f = d / name
    if not f.is_file():
        raise CollectionFailed(f"{name} is missing: `{what}` did not run")
    text = f.read_text().strip()
    try:
        data = json.loads(text)
    except ValueError:
        raise CollectionFailed(f"{name} is empty or not JSON: `{what}` failed, so this review would report on nothing") from None
    if not empty_ok and data in ([], {}, None):
        raise CollectionFailed(f"{name} holds nothing: `{what}` returned no rows, which a project with billable resources "
                               "never does (wrong project or table, export not enabled, or the identity cannot read it)")
    return data


def sql(table: str) -> str:
    """Net cost per `service` label over DAYS days for one project (@project), from the BigQuery billing export."""
    if not TABLE.fullmatch(table or ""):
        raise ValueError(f"billing-export-table {table!r} is not PROJECT.DATASET.TABLE")
    return (
        "SELECT IFNULL((SELECT l.value FROM UNNEST(labels) AS l WHERE l.key = 'service'), '" + NO_SERVICE + "') AS service,\n"
        "  ROUND(SUM(cost) + SUM(IFNULL((SELECT SUM(c.amount) FROM UNNEST(credits) AS c), 0)), 2) AS net_cost,\n"
        "  ANY_VALUE(currency) AS currency\n"
        f"FROM `{table}`\n"
        "WHERE project.id = @project\n"
        f"  AND DATE(_PARTITIONTIME) >= DATE_SUB(CURRENT_DATE(), INTERVAL {DAYS} DAY)\n"
        "GROUP BY service\nORDER BY net_cost DESC")


def review(d: pathlib.Path, project: str) -> tuple[list[str], list[str]]:
    from check_otel_contract import REQUIRED_LABELS  # the same labels the Terraform must carry
    resources = _load(d, "resources.json", "gcloud asset search-all-resources")
    out, rows = [], []
    if not isinstance(resources, list):
        raise CollectionFailed("resources.json is not a list of resources")
    billable = [r for r in resources if r.get("assetType") in BILLABLE_ASSETS and r.get("state") != "DELETED"]
    if not billable:
        raise CollectionFailed(f"Asset Inventory returned {len(resources)} resource(s) and none billable: the scope or the "
                               "identity's roles/cloudasset.viewer is wrong, or the project is empty")
    for r in billable:
        missing = [k for k in REQUIRED_LABELS if k not in (r.get("labels") or {})]
        if missing:
            out.append(f"{r.get('assetType')} {r.get('displayName') or r.get('name')} is missing label(s) {', '.join(missing)}: "
                       "its cost cannot be attributed from the day it was created (made by hand, or a label removed)")
    if (d / "budgets.json").is_file():
        number = str((_load(d, "project.json", "gcloud projects describe") or {}).get("projectNumber") or "")
        if not number:
            raise CollectionFailed("project.json has no projectNumber, so the budgets cannot be matched to the project")
        budgets = _load(d, "budgets.json", "gcloud billing budgets list", empty_ok=True)
        mine = [b for b in budgets if f"projects/{number}" in ((b.get("budgetFilter") or {}).get("projects") or [])
                and b.get("thresholdRules")]
        if not mine:
            out.append(f"no budget with threshold rules filters on project {project} (projects/{number}): its spend "
                       "warns nobody")
        rows += [f"Budget covering {project}: " + (", ".join(b.get("displayName") or b.get("name", "") for b in mine) or "❌ none"), ""]
    else:
        rows += ["Budgets not checked live: no billing-account input (the budget in Terraform is checked in CI).", ""]
    cost = _load(d, "cost.json", "bq query on the billing export")
    total = sum(float(c.get("net_cost") or 0) for c in cost)
    rows += ["Net cost per `service` label, last 30 days (BigQuery billing export; reported, a person decides):", "",
             "| Service | Net cost | Share |", "|---|---|---|"]
    for c in cost:
        v = float(c.get("net_cost") or 0)
        rows.append(f"| {c.get('service')} | {v:,.2f} {c.get('currency') or ''} | {v / total:.0%} |" if total else
                    f"| {c.get('service')} | {v:,.2f} {c.get('currency') or ''} | |")
    report = ["## Google Cloud cost review", "", f"{len(billable)} billable resource(s) in {project}.", "", *rows, "",
              "✅ every billable resource carries its cost labels and a budget covers the project" if not out
              else f"❌ {len(out)} problem(s):", *[f"- {p}" for p in out]]
    return out, report


def main(argv: list[str]) -> int:
    if "--sql" in argv:
        print(sql(argv[argv.index("--sql") + 1]))
        return 0
    project = argv[argv.index("--project") + 1]
    try:
        problems_, report = review(pathlib.Path(argv[argv.index("--dir") + 1]), project)
    except CollectionFailed as exc:
        problems_, report = [str(exc)], ["## Google Cloud cost review", "", f"❌ {exc}"]
    text = "\n".join(report) + "\n"
    print(text)
    if "--summary" in argv:
        with open(argv[argv.index("--summary") + 1], "a") as fh:
            fh.write(text)
    return 1 if problems_ else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
