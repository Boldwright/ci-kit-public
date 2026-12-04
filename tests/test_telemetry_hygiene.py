"""Telemetry can never feed on itself or stop the process it measures (Client A 2026-10-31 runner incident, research 72219).

Ported 2026-10-31 from client-a/ci-kit-fork 5864225: Boldwright's exporters log under google, urllib3 and
opentelemetry, so those are the loggers a root handler must filter."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import telemetry_hygiene as th  # noqa: E402

UNFILTERED = '''import logging
from opentelemetry.sdk._logs import LoggingHandler
logging.getLogger().addHandler(LoggingHandler(level=logging.INFO, logger_provider=lp))
'''
FILTERED = '''import logging
from opentelemetry.sdk._logs import LoggingHandler
SDK = ("google", "urllib3", "requests", "opentelemetry")
h = LoggingHandler(level=logging.INFO, logger_provider=lp)
h.addFilter(lambda r: r.levelno >= logging.WARNING or not r.name.startswith(SDK))
logging.getLogger().addHandler(h)
'''


def repo(tmp_path, text, name="tools/runner.py"):
    p = tmp_path / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    return tmp_path


def test_a_root_logger_otel_handler_without_an_sdk_filter_fails(tmp_path):
    """An OpenTelemetry LoggingHandler on the root logger with no filter for the exporter's own loggers fails, because each upload logs and the logs feed themselves (research 72219: Microsoft warns against the root logger)."""
    assert any("root logger" in p for p in th.problems(repo(tmp_path, UNFILTERED)))


def test_a_root_handler_that_filters_google_urllib3_and_opentelemetry_passes(tmp_path):
    """The same handler passes when the file filters the google, urllib3 and opentelemetry loggers that Boldwright's exporters log under, the remedy the run found documented (research 72219)."""
    assert th.problems(repo(tmp_path, FILTERED)) == []


def test_a_filter_that_misses_one_sdk_logger_still_fails(tmp_path):
    """A filter that names google and urllib3 but not opentelemetry still fails, because the OTel SDK's own logs loop the same way; one that names azure instead of google fails too (research 72219)."""
    assert th.problems(repo(tmp_path, FILTERED.replace(', "opentelemetry"', ""))) != []
    assert th.problems(repo(tmp_path / "az", FILTERED.replace('"google"', '"azure"'))) != []


def test_a_handler_on_a_named_logger_passes_without_a_filter(tmp_path):
    """Attaching the handler to the application's own named logger passes with no filter, Microsoft's first recommendation (research 72219)."""
    text = UNFILTERED.replace("logging.getLogger().addHandler", 'logging.getLogger("boldwright").addHandler')
    assert th.problems(repo(tmp_path, text)) == []


def test_configure_azure_monitor_without_a_logger_name_fails(tmp_path):
    """configure_azure_monitor() without logger_name= attaches to the root logger and fails; with logger_name= it passes (research 72219)."""
    bad = "from azure.monitor.opentelemetry import configure_azure_monitor\nconfigure_azure_monitor()\n"
    good = "from azure.monitor.opentelemetry import configure_azure_monitor\nconfigure_azure_monitor(logger_name='boldwright')\n"
    assert any("logger_name" in p for p in th.problems(repo(tmp_path, bad)))
    assert th.problems(repo(tmp_path / "g", good)) == []


def test_a_force_flush_with_no_timeout_fails_and_one_with_a_timeout_passes(tmp_path):
    """force_flush() with no timeout fails, because an export that never finishes holds the process forever, while force_flush(timeout_millis=...) or a positional timeout passes (research 72219: ForceFlush honours its timeout)."""
    assert any("force_flush" in p for p in th.problems(repo(tmp_path, "provider.force_flush()\n")))
    assert th.problems(repo(tmp_path / "a", "provider.force_flush(timeout_millis=5000)\n")) == []
    assert th.problems(repo(tmp_path / "b", "provider.force_flush(5000)\n")) == []


def test_tests_and_conftest_are_not_held_to_the_rule(tmp_path):
    """Test files and conftest.py set up in-memory telemetry the same way and are not checked, so only code that ships is held to it (research 72219)."""
    r = repo(tmp_path, UNFILTERED, "tests/conftest.py")
    repo(r, "p.force_flush()\n", "tests/test_x.py")
    assert th.problems(r) == []


def test_a_force_flush_reached_through_getattr_with_no_timeout_fails(tmp_path):
    """A flush called as getattr(provider, "force_flush")() in a file that never passes timeout_millis fails, the exact shape of the 2026-10-31 runner hang; the same loop passing timeout_millis passes (research 72219)."""
    bad = 'for p in providers:\n    f = getattr(p, "force_flush", None)\n    if f:\n        f()\n'
    good = 'for p in providers:\n    f = getattr(p, "force_flush", None)\n    if f:\n        f(timeout_millis=1000)\n'
    assert any("getattr" in p for p in th.problems(repo(tmp_path, bad)))
    assert th.problems(repo(tmp_path / "g", good)) == []


def test_otel_contract_reports_the_telemetry_problems(tmp_path):
    """The otel-contract check, the one every repo's merge-gate runs, reports these problems, so the rule binds every adopter on its next re-pin (research 72219)."""
    import check_otel_contract as coc
    r = repo(tmp_path, UNFILTERED)
    (r / "otel-contract.toml").write_text("")
    problems, _ = coc.check(r)
    assert any(p.startswith("[telemetry]") for p in problems)
