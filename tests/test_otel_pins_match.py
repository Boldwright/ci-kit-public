"""action.yml installs OpenTelemetry for repos that lack it. Those pins must equal requirements-dev.txt, so a
security bump (CVE-2026-126360, 1.45.1 to 1.45.2) cannot land in one place and leave the old version in another."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PIN = re.compile(r"(opentelemetry-(?:api|sdk))==([0-9][0-9.]*)")


def pins(text):
    return set(PIN.findall(text))


def test_action_installs_the_same_otel_versions_as_requirements_dev():
    """Both OpenTelemetry installs in action.yml use exactly the versions requirements-dev.txt pins."""
    dev = pins((ROOT / "requirements-dev.txt").read_text())
    action = pins((ROOT / "action.yml").read_text())
    assert dev, "requirements-dev.txt pins no OpenTelemetry package"
    assert action == dev, f"action.yml pins {sorted(action)}, requirements-dev.txt pins {sorted(dev)}"


def test_the_pin_reader_sees_a_mismatch():
    """The pin reader tells 1.45.1 from 1.45.2, so the first test cannot pass by reading nothing."""
    assert pins("opentelemetry-api==1.45.1") != pins("opentelemetry-api==1.45.2")
