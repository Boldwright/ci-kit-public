#!/usr/bin/env python3
"""BW guards installer and runner (G0, 2026-11-24). Every Boldwright repo vendors this file as .claude/bw_guards.py.

The repo's .claude/settings.json calls it, so a session gets the guards when it opens the repo, before any skill runs:

  SessionStart        python3 "$CLAUDE_PROJECT_DIR/.claude/bw_guards.py" install
  PreToolUse / Post   python3 "$CLAUDE_PROJECT_DIR/.claude/bw_guards.py" run sql_guard

install  downloads each guard in GUARDS from the public GCS bucket into ~/.claude/hooks/bw/, and keeps it only when its
         sha256 matches the pin below. The bucket's write webhook has no auth, so the pin, which lives in git and
         changes only through a merged PR, is what makes the download trustworthy. Prints one status line. Never
         fails the session.
run      checks the installed guard against its pin and hands it the hook input. A guard that does not match its pin
         is refused (exit 2) and the call is blocked: someone changed the file. A guard that never installed (the
         bucket was unreachable) lets the call through with a notice, because SessionStart already said so and a
         dead network must not stop all work.

Updating a guard: merge the change in bw-memory, upload the file to the bucket under a new versioned name
(hooks/<guard>-<first 12 of its sha256>.py), change "path" and "sha256" here, then copy this file into each repo. A
versioned name means an older pin keeps installing its own file while repos move over. tests/test_bw_guards.py fails
when a pin here and the guard's "source" file in bw-memory disagree, or when "path" does not carry the pin.

Settings: BW_GUARDS_DIR (default ~/.claude/hooks/bw), BW_GUARDS_BASE (default the GCS base URL).
"""
from __future__ import annotations

import hashlib
import importlib.util
import os
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

GCS_BASE = "https://storage.googleapis.com/boldwright-media/boldwright/long%20term%20storage/AI%20Consulting"

GUARDS = {
    "sql_guard": {
        "source": "hooks/sql_guard.py",
        "path": "hooks/sql_guard-fc49032c7387.py",
        "sha256": "fc49032c7387591af1ef35607058376d5962f23782061881544ec2642ea62398",
        "needs": {"pglast": "pglast==8.8"},
    },
    # MK-0009 (#288): after a push from a shallow clone, the branch is tracked and its upstream set
    "push_tracking_guard": {
        "source": "hooks/push_tracking_guard.py",
        "path": "hooks/push_tracking_guard-e54b2aee08d5.py",
        "sha256": "e54b2aee08d5c2ffc4d221e8eac496a78f96aeab0fb9129c37a7abe6bd63bcb6",
    },
    # MK-0010 (n8n-platform#284): a PR is not opened while another open PR changes the same files
    "open_pr_guard": {
        "source": "hooks/open_pr_guard.py",
        "path": "hooks/open_pr_guard-8889c61188ef.py",
        "sha256": "8889c61188eff07f811af66e7244e23d1d02814f367abfbcf917cd8c0b8a5caa",
    },
    # MK-0011 (n8n-platform#285): no 'deployed in <tag>' claim before git merge-base --is-ancestor ran for it
    "deploy_claim_guard": {
        "source": "hooks/deploy_claim_guard.py",
        "path": "hooks/deploy_claim_guard-30407fdbf96b.py",
        "sha256": "30407fdbf96b81987c591182f7717cfb2fc0f99306284049466434e30a7f6129",
    },
}


def guards_dir() -> Path:
    return Path(os.environ.get("BW_GUARDS_DIR") or Path.home() / ".claude" / "hooks" / "bw")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def installed_ok(name: str) -> bool:
    f = guards_dir() / f"{name}.py"
    return f.is_file() and sha256(f.read_bytes()) == GUARDS[name]["sha256"]


def fetch(path: str) -> bytes:
    base = os.environ.get("BW_GUARDS_BASE") or GCS_BASE
    # base is GCS_BASE or a test override, and path comes from GUARDS above, never from hook input.
    with urllib.request.urlopen(f"{base}/{path}", timeout=20) as resp:  # nosemgrep: python.lang.security.audit.dynamic-urllib-use-detected.dynamic-urllib-use-detected
        return resp.read()


def install_one(name: str) -> str:
    spec = GUARDS[name]
    if installed_ok(name):
        status = "on"
    else:
        try:
            data = fetch(spec["path"])
        except Exception as exc:  # network down, bucket moved: report, never fail the session
            return f"{name} NOT installed (download failed: {type(exc).__name__})"
        if sha256(data) != spec["sha256"]:
            return f"{name} NOT installed (download does not match its pin {spec['sha256'][:12]})"
        d = guards_dir()
        d.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=d, delete=False) as tmp:
            tmp.write(data)
        os.replace(tmp.name, d / f"{name}.py")
        status = "on"
    for module, req in spec.get("needs", {}).items():
        if importlib.util.find_spec(module) is None:
            subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--break-system-packages", req],
                           capture_output=True, text=True)
            if importlib.util.find_spec(module) is None:
                return f"{name} installed but {module} is missing, so it will block every call it guards"
    return f"{name} {status} (pinned {spec['sha256'][:12]})"


def install() -> int:
    print("BW guards: " + "; ".join(install_one(n) for n in GUARDS))
    return 0


def run(name: str) -> int:
    if name not in GUARDS:
        print(f"BW guards: unknown guard {name}", file=sys.stderr)
        return 0
    f = guards_dir() / f"{name}.py"
    if not f.is_file():
        print(f"BW guards: {name} is not installed this session, so this call is unguarded", file=sys.stderr)
        return 0
    if sha256(f.read_bytes()) != GUARDS[name]["sha256"]:
        print(f"BW guards: {f} does not match its pin {GUARDS[name]['sha256'][:12]}; refusing the call. "
              "Restart the session to reinstall it.", file=sys.stderr)
        return 2
    return subprocess.run([sys.executable, str(f)], stdin=sys.stdin).returncode


def main(argv: list[str]) -> int:
    if argv[:1] == ["install"]:
        return install()
    if argv[:1] == ["run"] and len(argv) == 2:
        return run(argv[1])
    print("usage: bw_guards.py install | run <guard>", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
