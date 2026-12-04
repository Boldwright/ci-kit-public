"""slo_check: every Google Cloud service a repo runs has an SLO and multi-window burn-rate alerts in Terraform.

Port of ci-kit-fork's slo_check.py (Client A #15) to Google Cloud and Terraform. Research Gate 69674 (SLO burn-rate
alerting; the Google SRE Workbook's multi-window, multi-burn-rate configuration). Called from check_otel_contract.py
through gcp_contract.py; problems start with "[slo]".

otel-contract.toml, one entry per SLO:

    [[slo]]
    service = "api"                                    # the `service` label of the Terraform resources it covers
    slo = "google_monitoring_slo.api_availability"     # the Terraform SLO resource
    sli = "run.googleapis.com/request_count"           # the metric type the SLI reads
    objective = 99.5                                   # percent good over the window
    window_days = 28
    tests = []                                         # for a metric the code emits: tests in [signals.metrics]

Fails when:
  * a service that runs (a Cloud Run service or job, a Cloud Function, a Compute Engine VM) has no [[slo]]
  * objective is not above 0 and below 100, or window_days is not 1 to 30 (Cloud Monitoring's rolling period)
  * `slo` is not a google_monitoring_slo in the repo's Terraform, its filters never name the SLI metric type, or its
    literal goal or rolling_period_days disagrees with the declaration
  * fewer than two multi-window burn-rate alert policies use select_slo_burn_rate on that SLO. A multi-window policy
    combines (AND) two or more select_slo_burn_rate conditions with one literal threshold above 1, its short lookback
    about a twelfth of its long one (1/24 to 1/6, the Workbook's pairing: the short window resets the alert soon after
    the burn stops), and notification channels; the two policies need different long windows (multi-burn-rate)
  * the SLI is a metric the code emits (anything but a Google platform metric) and the [[slo]] names no test, or a test
    that is not in [signals.metrics].tests, where it must pass in the run and fail when its emitter breaks.
    A platform metric (run.googleapis.com/..., cloudsql.googleapis.com/...) is emitted by Google; the scheduled
    infra-review proves that it has recent datapoints, as it does for every SLI.
"""
from __future__ import annotations

import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import gcp_terraform as tf  # noqa: E402

# Kinds that run code on their own, so each one's service needs an SLO.
RUNTIME_KINDS = ("google_cloud_run_v2_service", "google_cloud_run_service", "google_cloud_run_v2_job",
                 "google_cloudfunctions2_function", "google_compute_instance")
# Metrics Google emits for a resource. Anything else (workload.googleapis.com/, custom.googleapis.com/,
# prometheus.googleapis.com/, logging.googleapis.com/user/) is emitted by the repo's own code.
CODE_EMITTED = ("workload.googleapis.com/", "custom.googleapis.com/", "prometheus.googleapis.com/",
                "logging.googleapis.com/user/", "external.googleapis.com/")
MIN_POLICIES = 2
MAX_WINDOW_DAYS = 30
BURN = re.compile(r'select_slo_burn_rate\(\s*"([^"]+)"\s*,\s*"(\d+(?:\.\d+)?)([smhd])"\s*\)')
SECONDS = {"s": 1, "m": 60, "h": 3600, "d": 86400}
SLO_REF = re.compile(r"google_monitoring_slo\.([\w-]+)\.(?:id|name)\b")


def code_emitted(metric: str) -> bool:
    return str(metric).startswith(CODE_EMITTED)


def services(resources: list[tf.Resource]) -> tuple[dict[str, list[tf.Resource]], list[str]]:
    """{service label: runtime resources} and problems for runtime resources whose service label cannot be read."""
    out: dict[str, list[tf.Resource]] = {}
    bad = []
    for r in resources:
        if r.kind not in RUNTIME_KINDS:
            continue
        svc = r.service()
        if not svc:
            bad.append(f"{r.file}: {r.address} has no literal `service` label, so its SLO and metrics cannot be matched "
                       f"to it: write the label literally (or in a locals map)")
            continue
        out.setdefault(svc, []).append(r)
    return out, bad


def _conditions(policy: tf.Resource) -> list[dict]:
    """The select_slo_burn_rate conditions of an alert policy: {slo, seconds, threshold, raw window}."""
    out = []
    for cond in policy.blocks("conditions"):
        for th in [b for k, b in tf.parse(cond)[1] if k == "condition_threshold"]:
            a = tf.parse(th)[0]
            m = BURN.search(tf.unquote(a.get("filter")))
            if not m:
                continue
            ref = SLO_REF.search(m.group(1))
            out.append({"slo": ref.group(1) if ref else m.group(1).rsplit("/", 1)[-1],
                        "seconds": float(m.group(2)) * SECONDS[m.group(3)], "window": m.group(2) + m.group(3),
                        "threshold": tf.literal(a.get("threshold_value"))})
    return out


def _policy_shape(policy: tf.Resource, slo_name: str, slo_id: str | None) -> tuple[dict | None, str | None]:
    """(the policy's burn alert {long, short, rate}, None) when it is one multi-window burn-rate alert on this SLO,
    else (None, why not) — or (None, None) when it does not alert on this SLO at all."""
    conds = [c for c in _conditions(policy) if c["slo"] in (slo_name, slo_id)]
    if not conds:
        return None, None
    combiner = tf.literal(policy.attrs().get("combiner"))
    rates = {c["threshold"] for c in conds}
    if len(conds) < 2:
        return None, "has one burn-rate window: add a short window in the same policy (combiner AND)"
    if combiner != "AND":
        return None, f"combines its windows with {combiner or 'no combiner'}: use combiner = \"AND\" so both must burn"
    if len(rates) != 1 or not isinstance(next(iter(rates)), float):
        return None, "needs one literal threshold_value on every window (the burn rate)"
    rate = next(iter(rates))
    lo, sh = max(c["seconds"] for c in conds), min(c["seconds"] for c in conds)
    if rate <= 1:
        return None, f"alerts at burn rate {rate:g}: above 1 is needed (1 spends the budget exactly over the window)"
    if not 1 / 24 <= sh / lo <= 1 / 6:
        return None, (f"pairs {_human(lo)} with {_human(sh)}: the short window should be about a twelfth of the long one "
                      "(1h with 5m, 6h with 30m), so the alert resets soon after the burn stops")
    if not policy.attrs().get("notification_channels"):
        return None, "has no notification_channels, so it notifies nobody"
    return {"long": _human(lo), "short": _human(sh), "seconds": lo, "rate": rate}, None


def _human(seconds: float) -> str:
    """3600 -> 1h, 300 -> 5m, 90 -> 90s."""
    for unit, n in (("d", 86400), ("h", 3600), ("m", 60)):
        if seconds >= n and seconds % n == 0:
            return f"{seconds / n:g}{unit}"
    return f"{seconds:g}s"


def problems(root: pathlib.Path, contract: dict, resources: list[tf.Resource]) -> tuple[list[str], list[str]]:
    slos = contract.get("slo") or []
    metric_tests = set(((contract.get("signals") or {}).get("metrics") or {}).get("tests") or [])
    running, out = services(resources)
    out = [f"[slo] {p}" for p in out]
    by_addr = {r.address: r for r in resources}
    policies = [r for r in resources if r.kind == "google_monitoring_alert_policy"]
    rows = []
    for svc in sorted(running):
        if not any(s.get("service") == svc for s in slos):
            out.append(f"[slo] service {svc} runs ({', '.join(r.address for r in running[svc])}) but no [[slo]] names it: "
                       "declare its SLI, objective and window, with a google_monitoring_slo and burn-rate alerts")
            rows.append(f"| {svc} | none | | ❌ |")
    for s in slos:
        svc, sli = s.get("service"), str(s.get("sli") or "")
        where = f"[slo] {svc} ({sli or 'no sli'})"
        obj, win = s.get("objective"), s.get("window_days")
        if not isinstance(obj, (int, float)) or not 0 < obj < 100:
            out.append(f"{where}: objective must be a percentage above 0 and below 100 (100 leaves no error budget)")
        if not isinstance(win, int) or not 1 <= win <= MAX_WINDOW_DAYS:
            out.append(f"{where}: window_days must be 1 to {MAX_WINDOW_DAYS} (a Cloud Monitoring rolling period)")
        res = by_addr.get(str(s.get("slo") or ""))
        alerts: list[dict] = []
        if not res or res.kind != "google_monitoring_slo":
            out.append(f"{where}: slo names {s.get('slo')!r}, which is not a google_monitoring_slo in the repo's Terraform")
        else:
            text, a = res.text(), res.attrs()
            if not sli or not tf.mentions(text, sli):
                out.append(f"{where}: {res.address} never names the SLI metric {sli or '(none)'}, so it measures something else")
            goal, days = tf.literal(a.get("goal")), tf.literal(a.get("rolling_period_days"))
            if "goal" not in a:
                out.append(f"{where}: {res.address} sets no goal")
            elif isinstance(goal, float) and isinstance(obj, (int, float)) and abs(goal - obj / 100) > 1e-9:
                out.append(f"{where}: {res.address} goal {goal:g} is not the declared objective {obj}%")
            if isinstance(days, float) and isinstance(win, int) and days != win:
                out.append(f"{where}: {res.address} rolling_period_days {days:g} is not the declared window_days {win}")
            slo_id = tf.literal(a.get("slo_id"))
            for p in policies:
                shape, why = _policy_shape(p, res.name, slo_id if isinstance(slo_id, str) else None)
                if shape:
                    alerts.append(shape)
                elif why:
                    out.append(f"{where}: {p.address} is not counted as a multi-window burn-rate alert: it {why}")
            if len(alerts) < MIN_POLICIES or len({b["seconds"] for b in alerts}) < MIN_POLICIES:
                out.append(f"{where}: {len(alerts)} multi-window burn-rate alert polic{'y' if len(alerts) == 1 else 'ies'} "
                           f"on {res.address}: declare at least {MIN_POLICIES} google_monitoring_alert_policy resources "
                           "with select_slo_burn_rate and different long windows (the SRE Workbook pages at 14.4 over 1h "
                           "and 5m, and at 6 over 6h and 30m)")
        tests = list(s.get("tests") or [])
        if code_emitted(sli):
            if not tests:
                out.append(f"{where}: the SLI is a metric the code emits, so the [[slo]] names the tests that prove it is "
                           "emitted (an alert on a metric nobody emits never fires)")
            out += [f"{where}: test {t} is not in [signals.metrics].tests, so it is not seen to pass or to fail when the "
                    "emitter breaks" for t in tests if t not in metric_tests]
        proof = "emitted by Google (infra-review checks datapoints)" if not code_emitted(sli) else (", ".join(
            f"`{t.split('::')[-1]}`" for t in tests) or "❌ no test")
        rows.append(f"| {svc} | {sli} ≥ {obj}% over {win} days | "
                    f"{', '.join('%gx %s/%s' % (b['rate'], b['long'], b['short']) for b in alerts) or '❌'} | {proof} |")
    report = ["### Service level objectives (Google Cloud, Research Gate 69674)", "",
              "| Service | SLO | Multi-window burn alerts | SLI emitted |", "|---|---|---|---|", *rows, ""] if rows else []
    return out, report
