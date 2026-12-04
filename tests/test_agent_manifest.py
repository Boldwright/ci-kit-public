"""agent/ parity: both CI kits carry byte-identical agent hooks, pinned by agent/MANIFEST.sha256.

Research Gate 161966: only 16.18% of hard forks with an active upstream ever re-sync, and a hash detects a change but
not behaviour, so the manifest is paired with the same behaviour tests in both kits (tests/test_agent_unknowns.py).
"""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_agent_files_match_their_manifest_so_both_kits_carry_identical_hooks():
    """agent/MANIFEST.sha256 pins every file in agent/: an edit without a manifest update fails here, and the Client A kit
    carries the same manifest and the same test, so a copy that drifts from Boldwright/ci-kit fails in its own CI."""
    import hashlib
    folder = ROOT / "agent"
    pinned = dict(reversed(line.split(None, 1)) for line in (folder / "MANIFEST.sha256").read_text().splitlines()
                  if line.strip())
    on_disk = {p.name for p in folder.iterdir() if p.is_file() and p.name != "MANIFEST.sha256"
               and not p.name.endswith(".pyc")}
    assert set(pinned) == on_disk, "agent/ files and MANIFEST.sha256 list different files"
    for name, digest in pinned.items():
        assert hashlib.sha256((folder / name).read_bytes()).hexdigest() == digest, f"{name} changed: update the manifest"
