"""otel_capture: a pytest plugin that records the telemetry a repo's own tests actually emit. (ci-kit, 2026-10-29)

Ported 2026-10-31 from client-a/ci-kit-fork 5864225 (Boldwright/ci-kit #12 and #15).

Why: a telemetry gate that reads a repo's declarations can be satisfied by a sentence. On 2026-10-28 a
scheduled job that queries Postgres shipped with no telemetry and passed, because the repo said it had no
runtime. Research Gate 66591: capture what the code emits during tests and assert on it, alongside breaking the
emitters. So ci-kit no longer takes a repo's word for what runs; it reads what its code did.

How: loaded with `-p otel_capture` (the `capture` step of the ci-kit action sets PYTEST_ADDOPTS). Before any
conftest.py or test module is imported it installs global OpenTelemetry providers with in-memory exporters for traces,
metrics and logs, and bridges Python logging into OpenTelemetry logs. A repo's code that later sets its own
global providers is ignored by the API (first one wins), every exporter environment variable is forced
to `none`, and the OTLP endpoints are removed, so nothing leaves the CI runner for the Collector, Google Cloud or
ClickHouse. At the end of the session it writes CI_KIT_CAPTURE_FILE (default telemetry-capture.json):

  {"capture": "ci-kit-otel", "version": 1,
   "spans":   [{"scope", "name", "kind", "attributes": {key: value or "<redacted>"}, "test": pytest node id}],
   "metrics": [{"scope", "name", "attribute_keys", "type", "unit"}],   # keys only: checked against the never-on-metrics list
   "logs":    [{"scope", "severity", "attribute_keys"}],
   "leaks":   [{"signal", "where", "key", "kind"}]}

Attribute values are kept only for the keys a check needs (ALLOW); every other value is "<redacted>", and log
bodies are never written, so test data cannot reach the artifact.

IDS ONLY (2026-10-30, Client A #14; Boldwright/ci-kit #15; Research Gate 69192): before redacting, every value the tests emitted is scanned (span
names and attributes, span event attributes such as exception.message, log bodies and attributes, metric attribute
values). A value that looks like client data is recorded in "leaks" as where it was and what kind it looked like,
never the value itself, so the check cannot become the leak. Kinds: a planted canary (otel-contract.toml
[privacy].canaries, or CI_KIT_CANARIES), an SSN, an EIN, an email address, and a key that carries
prompt or completion text.
"""
from __future__ import annotations

import json
import logging
import os
import re

ALLOW = {"db.system", "db.system.name", "server.address", "server.port", "db.namespace",
         "db.operation.name", "gen_ai.system", "gen_ai.provider.name", "gen_ai.operation.name",
         "gen_ai.request.model", "service.name", "error.type",
         # an id by construction (the tag standard puts only the client's id here, never a name), kept so
         # client_roster.py can prove each roster client was run by a test (Client A #36)
         "bw.tenant.id"}
CAPTURE_MARK = "ci-kit-otel"
# Shapes of client data: identity numbers (SSN, EIN) and email addresses. Identifiers we emit (slugs, run ids) match none.
# A UUID can: its 4th group may end in two digits and its 5th start with seven, so "...-ab12-1234567cdef0" reads as an
# EIN (obi-trading 2026-11-24, alert_id). Whole UUIDs are masked before the shapes are matched (see scan).
UUID = re.compile(r"(?<![0-9A-Za-z-])[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}(?![0-9A-Za-z-])")
PATTERNS = {
    "ssn": re.compile(r"(?<![\d-])\d{3}-\d{2}-\d{4}(?![\d-])"),
    "ein": re.compile(r"(?<![\d-])\d{2}-\d{7}(?![\d-])"),
    "email": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
}
# GenAI content keys (OTel semantic conventions): metadata such as model and token counts is fine, content never is.
CONTENT_KEY = re.compile(r"(^|\.)(prompt|completion|input\.messages|output\.messages|system_instructions)($|\.)")
_state: dict = {}


import pytest


@pytest.hookimpl(tryfirst=True)
def pytest_load_initial_conftests(early_config, parser, args):
    """Install before any conftest.py loads: a repo conftest that installs its own providers would otherwise
    win, its tests would pass reading their own telemetry, and the capture would stay empty (found 2026-10-29
    on Client A's platform repo, caught by this gate)."""
    _install()


def pytest_configure(config):
    _install()   # loaded some other way than -p: still install, if nothing ran first


def _install():
    if _state:
        return
    from opentelemetry import _logs, metrics, trace
    from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
    from opentelemetry.sdk._logs.export import InMemoryLogRecordExporter, SimpleLogRecordProcessor
    from opentelemetry.sdk.metrics import MeterProvider
    from opentelemetry.sdk.metrics.export import InMemoryMetricReader
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

    for var in ("OTEL_TRACES_EXPORTER", "OTEL_METRICS_EXPORTER", "OTEL_LOGS_EXPORTER"):
        os.environ[var] = "none"
    for var in ("OTEL_EXPORTER_OTLP_ENDPOINT", "OTEL_EXPORTER_OTLP_TRACES_ENDPOINT", "OTEL_EXPORTER_OTLP_METRICS_ENDPOINT",
                "OTEL_EXPORTER_OTLP_LOGS_ENDPOINT", "APPLICATIONINSIGHTS_CONNECTION_STRING"):
        os.environ.pop(var, None)

    spans = InMemorySpanExporter()
    tp = TracerProvider()
    tp.add_span_processor(SimpleSpanProcessor(spans))
    tp.add_span_processor(_test_of_span())
    trace.set_tracer_provider(tp)

    reader = InMemoryMetricReader()
    metrics.set_meter_provider(MeterProvider(metric_readers=[reader]))

    logs = InMemoryLogRecordExporter()
    lp = LoggerProvider()
    lp.add_log_record_processor(SimpleLogRecordProcessor(logs))
    _logs.set_logger_provider(lp)
    root = logging.getLogger()
    root.addHandler(LoggingHandler(level=logging.INFO, logger_provider=lp))
    if root.level == logging.NOTSET or root.level > logging.INFO:
        root.setLevel(logging.INFO)

    _state.update(spans=spans, reader=reader, logs=logs)


def _test_of_span():
    """A span processor that remembers which test was running when each span ended (Client A #34): the performance check
    compares only tests present in both base and head, so a PR that adds tests is not read as doing more work. Test
    ids only. Built lazily: the SDK is imported only once the plugin installs."""
    from opentelemetry.sdk.trace import SpanProcessor

    class TestOfSpan(SpanProcessor):
        def on_end(self, span):
            _state.setdefault("span_test", {})[(span.context.trace_id, span.context.span_id)] = _state.get("test", "")
    return TestOfSpan()


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_setup(item):
    _state["test"] = item.nodeid


@pytest.hookimpl(trylast=True)
def pytest_runtest_teardown(item, nextitem):
    _state["test"] = ""


def _value(key, value, redact=True):
    return value if key in ALLOW or not redact else "<redacted>"


def _canaries() -> list[str]:
    """Planted fake client values: CI_KIT_CANARIES (one per line), else otel-contract.toml [privacy].canaries in the
    directory pytest runs from."""
    env = [c for c in os.environ.get("CI_KIT_CANARIES", "").split("\n") if c.strip()]
    if env:
        return env
    try:
        import tomllib
        with open("otel-contract.toml", "rb") as fh:
            return [str(c) for c in tomllib.load(fh).get("privacy", {}).get("canaries", []) if str(c).strip()]
    except (OSError, ValueError):
        return []


def scan(signal: str, where: str, key: str, value, canaries: list[str]) -> list[dict]:
    """Leak records for one value: where it was and what kind of client data it looked like, never the value."""
    out = []
    if key and CONTENT_KEY.search(key) and value not in (None, ""):
        out.append({"signal": signal, "where": where, "key": key, "kind": "llm-content"})
    text = value if isinstance(value, str) else " ".join(map(str, value)) if isinstance(value, (list, tuple)) else str(value)
    for i, c in enumerate(canaries):
        if c in text:
            out.append({"signal": signal, "where": where, "key": key, "kind": f"canary #{i + 1}"})
    shapes = UUID.sub(" ", text)   # a UUID is an identifier we emit, never an identity number
    for kind, rx in PATTERNS.items():
        if rx.search(shapes):
            out.append({"signal": signal, "where": where, "key": key, "kind": kind})
    return out


def leaks() -> list[dict]:
    """Every client-looking value the tests emitted, by place and kind (see scan)."""
    if not _state:
        return []
    canaries, out = _canaries(), []
    for s in _state["spans"].get_finished_spans():
        where = f"span {s.name}"
        out += scan("span", where, "(span name)", s.name, canaries)
        for k, v in (s.attributes or {}).items():
            out += scan("span", where, k, v, canaries)
        for ev in s.events or []:
            for k, v in (ev.attributes or {}).items():
                out += scan("span", f"{where} event {ev.name}", k, v, canaries)
    data = _state["reader"].get_metrics_data()
    for rm in (data.resource_metrics if data else []):
        for sm in rm.scope_metrics:
            for m in sm.metrics:
                for dp in getattr(m.data, "data_points", []) or []:
                    for k, v in (dp.attributes or {}).items():
                        out += scan("metric", f"metric {m.name}", k, v, canaries)
    for lg in _state["logs"].get_finished_logs():
        rec = lg.log_record
        where = f"log from {lg.instrumentation_scope.name if lg.instrumentation_scope else '?'}"
        out += scan("log", where, "(body)", rec.body, canaries)
        for k, v in (rec.attributes or {}).items():
            out += scan("log", where, k, v, canaries)
    seen, unique = set(), []
    for x in out:
        t = tuple(sorted(x.items()))
        if t not in seen:
            seen.add(t)
            unique.append(x)
    return unique


def snapshot(redact: bool = True) -> dict:
    """Everything captured so far, in the artifact's shape. Tests in the same process may read real
    values with redact=False; the artifact written at the end of the session is always redacted."""
    out = {"capture": CAPTURE_MARK, "version": 1, "spans": [], "metrics": [], "logs": [], "leaks": leaks()}
    if not _state:
        return out
    for s in _state["spans"].get_finished_spans():
        out["spans"].append({"scope": s.instrumentation_scope.name if s.instrumentation_scope else "",
                             "name": s.name, "kind": s.kind.name,
                             "attributes": {k: _value(k, v, redact) for k, v in (s.attributes or {}).items()},
                             "status": s.status.status_code.name,
                             "test": _state.get("span_test", {}).get((s.context.trace_id, s.context.span_id), ""),
                             "duration_ms": round(((s.end_time or 0) - (s.start_time or 0)) / 1e6, 3)})
    data = _state["reader"].get_metrics_data()
    for rm in (data.resource_metrics if data else []):
        for sm in rm.scope_metrics:
            for m in sm.metrics:
                keys = sorted({k for dp in getattr(m.data, "data_points", []) or [] for k in (dp.attributes or {})})
                # type (Sum, Histogram, Gauge) and unit: the infrastructure check needs histograms, not averages (Client A #16)
                out["metrics"].append({"scope": sm.scope.name, "name": m.name, "attribute_keys": keys,
                                       "type": type(m.data).__name__, "unit": m.unit or ""})
    for lg in _state["logs"].get_finished_logs():
        rec = lg.log_record
        out["logs"].append({"scope": lg.instrumentation_scope.name if lg.instrumentation_scope else "",
                            "severity": rec.severity_text or "",
                            "attribute_keys": sorted((rec.attributes or {}).keys())})
    return out


def pytest_sessionfinish(session, exitstatus):
    path = os.environ.get("CI_KIT_CAPTURE_FILE", "telemetry-capture.json")
    with open(path, "w") as fh:
        json.dump(snapshot(redact=True), fh, indent=1, sort_keys=True, default=str)
