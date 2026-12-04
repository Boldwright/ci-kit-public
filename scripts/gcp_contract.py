"""gcp_contract: the Google Cloud operations checks, run from check_otel_contract.py on the repo's Terraform.

Each area's problems start with "[area]", so an [[exemptions]] entry with `signal = "<area>"` can exempt it like any
signal (at most 14 days, tracked by an issue).

DATED TRANSITION. Each area is new for every consumer. Until its REQUIRED_FROM date its problems are printed under a
warning on the run page and do not fail; from that date they fail. A consumer that cannot adopt in time adds an
exemption. A repo with no google_* Terraform resources has nothing to check.
All four areas (slo, infra, cost, rbac) fail from 2026-11-01 (Thor 2026-11-01 17:31 MT: RBAC and the rest must block).
The transition stays in the code for the next new area; a consumer that is not ready uses a tracked exemption.
"""
from __future__ import annotations

import datetime
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import gcp_terraform as tf  # noqa: E402
import infra_metrics  # noqa: E402
import slo_check  # noqa: E402

AREAS = {"slo": slo_check.problems, "infra": infra_metrics.problems}
REQUIRED_FROM = {"slo": datetime.date(2026, 11, 1), "infra": datetime.date(2026, 11, 1)}

# Cost and RBAC (cost_review.py, rbac_review.py; Research Gate 68147, 68188, 69541, 69535)
import cost_review  # noqa: E402
import rbac_review  # noqa: E402

AREAS |= {"cost": cost_review.problems, "rbac": rbac_review.problems}
REQUIRED_FROM |= {"cost": datetime.date(2026, 11, 1), "rbac": datetime.date(2026, 11, 1)}


def problems(root: pathlib.Path, contract: dict, today: datetime.date) -> tuple[list[str], list[str]]:
    """(problems that fail now, report lines). Problems of an area before its REQUIRED_FROM date go to the report."""
    resources = tf.load(root)
    if not resources and not contract.get("slo"):
        return [], []
    out, report, pending = [], [], []
    for area, check in AREAS.items():
        found, lines = check(root, contract, resources)
        report += lines
        if today < REQUIRED_FROM[area]:
            pending += [(area, p) for p in found]
        else:
            out += found
    if pending:
        report = [f"### ⚠️ Google Cloud checks not enforced yet ({len(pending)} problem(s) will fail from the date shown)", "",
                  *[f"- from {REQUIRED_FROM[a]}: {p}" for a, p in pending], ""] + report
    return out, report
