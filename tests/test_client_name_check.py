"""client_name_check: a real client name in a tracked file fails CI, and the list never appears in the repo or the log.

Every name here is invented (Canary Clientname, Acme Widgets): the real list lives only in repository secrets.
"""
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import client_name_check as cn  # noqa: E402

SALT = "test-salt-not-a-secret"
LIST = [cn.digest(SALT, "Canary Clientname"), cn.digest(SALT, "Acme Widgets"), cn.digest(SALT, "zq9")]


def test_a_two_word_name_is_found_in_any_spelling():
    """Prose, a slug and a constant spelling of one name all match its single list entry."""
    files = {"a.md": "Fixed the header for Canary Clientname today.",
             "b.py": 'TENANT = "canary-clientname"',
             "c.tf": "name = CANARY_CLIENTNAME"}
    assert cn.scan(files, SALT, LIST) == ["a.md:1: matches client-name list entry #1",
                                          "b.py:1: matches client-name list entry #1",
                                          "c.tf:1: matches client-name list entry #1"]


def test_a_one_word_entry_matches_only_a_whole_word():
    """A one-word entry matches the word, not a longer word that contains it."""
    assert cn.scan({"a.md": "zq9 shipped"}, SALT, LIST) == ["a.md:1: matches client-name list entry #3"]
    assert cn.scan({"a.md": "zq90 and xzq9 are other words"}, SALT, LIST) == []


def test_the_line_number_and_entry_number_are_reported_but_never_the_name():
    """The report gives file, line and entry number, and the matched words never reach the log."""
    out = cn.scan({"docs/n.md": "line one\nsee Acme Widgets #4\n"}, SALT, LIST)
    assert out == ["docs/n.md:2: matches client-name list entry #2"]
    assert "acme" not in " ".join(out).lower()


def test_a_path_named_after_a_client_is_a_hit():
    """A folder or file named after a client fails like text does."""
    assert cn.scan({"sites/acme-widgets/README.md": "nothing here"}, SALT, LIST) == [
        "sites/acme-widgets/README.md: the path matches client-name list entry #2"]


def test_a_different_salt_finds_nothing():
    """Digests are salted: the same name under another salt is not in the list."""
    assert cn.scan({"a.md": "Canary Clientname"}, "other-salt", LIST) == []


def test_no_list_fails_closed_on_main_and_on_a_same_repo_pull_request(capsys):
    """Missing secrets fail the run (exit 2) everywhere except a fork pull request."""
    assert cn.main([], {}) == 2
    assert cn.main([], {"CLIENT_NAME_SALT": SALT}) == 2
    assert cn.main([], {"GITHUB_EVENT_NAME": "pull_request", "CLIENT_NAME_FORK": "false"}) == 2
    assert "fails closed" in capsys.readouterr().err


def test_a_fork_pull_request_without_secrets_passes_and_says_why(capsys):
    """A fork pull request gets no secrets, so it passes with a note saying main runs the list."""
    assert cn.main([], {"GITHUB_EVENT_NAME": "pull_request", "CLIENT_NAME_FORK": "true"}) == 0
    assert "fork" in capsys.readouterr().out


def test_hash_mode_prints_the_digest_a_maintainer_adds_to_the_secret(capsys):
    """--hash prints the same digest the scan compares against."""
    assert cn.main(["--hash", "Acme", "Widgets"], {"CLIENT_NAME_SALT": SALT}) == 0
    assert capsys.readouterr().out.strip() == LIST[1]


def test_the_whole_repo_is_clean_against_the_invented_list(monkeypatch, tmp_path):
    """End to end on a real git checkout: a planted name fails, the clean tree passes."""
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / "ok.md").write_text("nothing to see\n")
    (tmp_path / "bad.md").write_text("thanks to Canary Clientname\n")
    subprocess.run(["git", "-C", str(tmp_path), "add", "."], check=True)
    monkeypatch.chdir(tmp_path)
    env = {"CLIENT_NAME_SALT": SALT, "CLIENT_NAME_HASHES": ",".join(LIST)}
    assert cn.main([], env) == 1
    (tmp_path / "bad.md").write_text("thanks to syn-grooming-001\n")
    assert cn.main([], env) == 0


def test_ci_runs_the_check_with_the_secrets_and_merge_gate_needs_it():
    """ci.yml runs the check with both secrets, and merge-gate needs the job."""
    import yaml
    wf = yaml.safe_load((ROOT / ".github/workflows/ci.yml").read_text())
    job = wf["jobs"]["client-names"]
    run = "\n".join(str(s.get("run", "")) for s in job["steps"])
    env = {k: v for s in job["steps"] for k, v in (s.get("env") or {}).items()}
    assert "scripts/client_name_check.py" in run
    assert env["CLIENT_NAME_HASHES"] == "${{ secrets.CLIENT_NAME_HASHES }}"
    assert env["CLIENT_NAME_SALT"] == "${{ secrets.CLIENT_NAME_SALT }}"
    assert "client-names" in wf["jobs"]["merge-gate"]["needs"]
