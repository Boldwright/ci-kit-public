"""scripts/mutation_check.py's command line (#65: `--help` was ignored and started the full mutation run, which had to
be stopped by hand). Each docstring is the rule its test holds."""
import pathlib
import subprocess
import sys

TOOL = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "mutation_check.py"


def _run(*args):
    return subprocess.run([sys.executable, str(TOOL), *args], capture_output=True, text=True, timeout=30)


def test_help_prints_usage_and_runs_no_mutation():
    """--help exits 0 with a usage line within seconds and never starts a mutation."""
    r = _run("--help")
    assert r.returncode == 0 and r.stdout.startswith("usage: mutation_check.py") and "Mutation check" not in r.stdout


def test_an_unknown_argument_is_refused_not_ignored():
    """An argument the tool does not know exits 2 with argparse's error instead of starting the run."""
    r = _run("--dry-run")
    assert r.returncode == 2 and "unrecognized arguments: --dry-run" in r.stderr and "Mutation check" not in r.stdout


def test_list_still_prints_the_entry_names():
    """--list keeps working: every entry name, one per line, in the order MUTATIONS holds them (main broke when #67 put new entries first)."""
    r = _run("--list")
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
    import mutation_check
    names = [m[0] for m in mutation_check.MUTATIONS]
    assert r.returncode == 0 and r.stdout.splitlines() == names and len(names) > 100


def test_base_still_limits_the_run_to_changed_entries():
    """--base is passed through to the run: against HEAD nothing changed, so no entry runs and it finishes at once instead of starting the full mutation run (Boldwright's runner selects entries by changed file)."""
    r = _run("--base", "HEAD")
    assert r.returncode == 0 and "0 of 0 breaks caught" in r.stdout, r.stdout[-400:]
