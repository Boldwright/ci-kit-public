"""telemetry_hygiene: telemetry can never feed on itself or stop the process it measures (Client A, 2026-10-31).

Ported 2026-10-31 from client-a/ci-kit-fork 5864225. Boldwright exports through the Collector and Google Cloud,
not Azure Monitor, so the exporter loggers a root handler must filter are google (google.auth, google.api_core and the
Cloud exporters), urllib3 (the OTLP HTTP exporter) and opentelemetry. The configure_azure_monitor() rule is kept: it
is true wherever that distro is used, and costs nothing where it is not.

What happened: client-a-platform's CI runner attached an OpenTelemetry LoggingHandler to the root logger at INFO. The
Azure Monitor exporter, its HTTP client and its sign-in log every upload at INFO, so each upload made new records to
upload, and an unbounded force_flush() before os.execv never returned. 18 runners registered with GitHub, never took
a job, and filled the log workspace's daily cap (about 86,000 rows each). Microsoft's exporter documentation warns
against the root logger for exactly this reason and names a named logger or filtering the SDK loggers as the remedy,
and the OpenTelemetry specification asks ForceFlush to honour a timeout (Research Gate 72219; rule
process_otel_log_handler_filter_export_path).

Static, read from the repo's Python (tests excluded). Fails when:
  * an OpenTelemetry LoggingHandler is attached to the root logger and the same file does not filter the exporter's
    own loggers (an addFilter that names google, urllib3 and opentelemetry)
  * configure_azure_monitor() is called without logger_name=, which attaches it to the root logger
  * a .force_flush() call passes no timeout (a positional value or timeout_millis=)
A flush reached through getattr(provider, "force_flush") fails unless the file passes timeout_millis.
Not seen: a handler built in one file and attached in another. The runtime proof
is the repo's own test that an exporter which logs on every upload sends one record, not a stream.
"""
from __future__ import annotations

import ast
import pathlib
import re

SDK_LOGGERS = ("google", "urllib3", "opentelemetry")
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "tests", "test", "__pycache__", ".perf-base"}
ROOT_ATTACH = re.compile(r"getLogger\(\s*(?:None|\"\"|'')?\s*\)\s*\.addHandler\(|basicConfig\([^)]*handlers\s*=")
RULE = "rule process_otel_log_handler_filter_export_path, Research Gate 72219"


def _py_files(root: pathlib.Path) -> list[pathlib.Path]:
    out = []
    for p in sorted(root.rglob("*.py")):
        rel = p.relative_to(root).parts
        if SKIP_DIRS.intersection(rel[:-1]) or p.name.startswith("test_") or p.name == "conftest.py":
            continue
        out.append(p)
    return out


def _filters_sdk_loggers(text: str) -> bool:
    return "addFilter(" in text and all(f'"{n}"' in text or f"'{n}'" in text for n in SDK_LOGGERS)


def problems(root: pathlib.Path) -> list[str]:
    out: list[str] = []
    for f in _py_files(root):
        text = f.read_text(errors="ignore")
        rel = f.relative_to(root)
        if "LoggingHandler" in text and ROOT_ATTACH.search(text) and not _filters_sdk_loggers(text):
            out.append(f"[telemetry] {rel}: an OpenTelemetry LoggingHandler goes on the root logger with no filter for "
                       f"the exporter's own loggers ({', '.join(SDK_LOGGERS)}): each upload logs, so the logs feed "
                       f"themselves and a flush never empties. Attach it to a named logger, or addFilter records below "
                       f"WARNING from those loggers ({RULE})")
        try:
            tree = ast.parse(text)
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            fn = node.func
            name = fn.attr if isinstance(fn, ast.Attribute) else fn.id if isinstance(fn, ast.Name) else ""
            kw = {k.arg for k in node.keywords}
            if name == "configure_azure_monitor" and "logger_name" not in kw:
                out.append(f"[telemetry] {rel}:{node.lineno}: configure_azure_monitor() without logger_name= attaches "
                           f"to the root logger, which also carries the exporter's own logs: pass logger_name=<your "
                           f"package> ({RULE})")
            if (name == "getattr" and len(node.args) >= 2 and isinstance(node.args[1], ast.Constant)
                    and node.args[1].value == "force_flush" and "timeout_millis" not in text):
                out.append(f"[telemetry] {rel}:{node.lineno}: force_flush is called through getattr and this file never "
                           f"passes timeout_millis, so the flush can wait forever and hold the process (the exact shape "
                           f"of the 2026-10-31 runner hang): pass timeout_millis=... ({RULE})")
            if name == "force_flush" and not node.args and "timeout_millis" not in kw:
                out.append(f"[telemetry] {rel}:{node.lineno}: force_flush() with no timeout can wait forever and hold "
                           f"the process (on 2026-10-31 it kept 18 CI runners from ever starting): pass "
                           f"timeout_millis=... ({RULE})")
    return out
