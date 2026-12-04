"""client_name_check: no real client name in any tracked file, checked against a list this repo never holds.

Why (TrustWright T1, 2026-12-03): the public-readiness audit of this repo found real client names in tests, fixtures,
research notes and the README, put there over weeks by people and agents who each meant well. A reminder did not stop
it, so a check does (RG-5: every recurring failure becomes a deterministic check). ci-kit is going public, so the list
of names cannot live here in plain text. CI gets it as two secrets:

    CLIENT_NAME_SALT     a random string, never committed
    CLIENT_NAME_HASHES   one HMAC-SHA256(salt, phrase) hex digest per line (or comma separated)

A phrase is a name lowercased with every run of characters other than a-z and 0-9 turned into one space, so
"Acme Widgets", "acme-widgets" and "ACME_WIDGETS" are one entry. The check walks every tracked text file, takes every
run of 1 to MAX_WORDS words on each line, hashes it the same way and reports a match by file, line and list entry
number. It never prints the matched words, so a CI log on a public repo does not repeat the name it found.

    python scripts/client_name_check.py                       # CI: reads the two secrets from the environment
    python scripts/client_name_check.py --hash "Acme Widgets"  # prints the digest to add to CLIENT_NAME_HASHES

No list fails closed (exit 2), except on a pull request from a fork, where GitHub withholds secrets: that run says so
and passes, and the push to main after the merge runs the check with the list.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import re
import subprocess  # nosec B404 -- runs git ls-files with a fixed argv
import sys

MAX_WORDS = 4
WORD = re.compile(r"[a-z0-9]+")


def phrase(text: str) -> str:
    """The normal form of a name or a run of words: lowercase words joined by one space."""
    return " ".join(WORD.findall(text.lower()))


def digest(salt: str, text: str) -> str:
    return hmac.new(salt.encode(), phrase(text).encode(), hashlib.sha256).hexdigest()


def parse_hashes(raw: str) -> list[str]:
    return [h.strip().lower() for h in re.split(r"[\s,]+", raw or "") if h.strip()]


def line_hits(line: str, salt: str, wanted: dict[str, int]) -> list[int]:
    """List entry numbers (1-based) whose phrase occurs as a run of whole words in this line."""
    words = WORD.findall(line.lower())
    found = []
    for n in range(1, MAX_WORDS + 1):
        for i in range(len(words) - n + 1):
            h = hmac.new(salt.encode(), " ".join(words[i:i + n]).encode(), hashlib.sha256).hexdigest()
            if h in wanted and wanted[h] not in found:
                found.append(wanted[h])
    return found


def scan(files: dict[str, str], salt: str, hashes: list[str]) -> list[str]:
    """Problems as 'path:line: matches client-name list entry #k', never the matched words."""
    wanted = {h: k for k, h in enumerate(hashes, 1)}
    out = []
    for path, text in sorted(files.items()):
        for lineno, line in enumerate(text.splitlines(), 1):
            for k in line_hits(line, salt, wanted):
                out.append(f"{path}:{lineno}: matches client-name list entry #{k}")
        for k in line_hits(path, salt, wanted):   # a file or folder named after a client is a hit too
            out.append(f"{path}: the path matches client-name list entry #{k}")
    return out


def tracked_files(root: str = ".") -> dict[str, str]:
    names = subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True, check=True).stdout.split(b"\0")
    files = {}
    for raw in names:
        if not raw:
            continue
        path = raw.decode()
        try:
            with open(os.path.join(root, path), encoding="utf-8") as f:
                files[path] = f.read()
        except (UnicodeDecodeError, IsADirectoryError, FileNotFoundError):
            continue   # binary files (images, fonts) carry no searchable text
    return files


def main(argv: list[str], env: dict[str, str]) -> int:
    salt = env.get("CLIENT_NAME_SALT", "")
    if argv[:1] == ["--hash"]:
        if not salt or len(argv) < 2:
            print("usage: CLIENT_NAME_SALT=... client_name_check.py --hash 'Client Name'", file=sys.stderr)
            return 2
        print(digest(salt, " ".join(argv[1:])))
        return 0
    hashes = parse_hashes(env.get("CLIENT_NAME_HASHES", ""))
    if not salt or not hashes:
        if env.get("GITHUB_EVENT_NAME") == "pull_request" and env.get("CLIENT_NAME_FORK") == "true":
            print("client-names: a pull request from a fork gets no secrets, so the list is not available here. "
                  "The push to main after the merge runs this check with it.")
            return 0
        print("client-names: CLIENT_NAME_SALT and CLIENT_NAME_HASHES must both be set (repository secrets). "
              "Without the list nothing is checked, so this fails closed.", file=sys.stderr)
        return 2
    problems = scan(tracked_files(), salt, hashes)
    for p in problems:
        print(p)
    if problems:
        print(f"client-names: {len(problems)} match(es). Replace each with a synthetic syn-* client "
              "(clients/test-clients.toml) or neutral wording.", file=sys.stderr)
        return 1
    print(f"client-names: {len(hashes)} list entries, no match in any tracked file.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], dict(os.environ)))
