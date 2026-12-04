"""Boldwright/ci-kit #74: the free Semgrep packs can run in their own job, and a file Semgrep stopped scanning is named.

Research Gate 83081. The fixture timeout-skip-1.182.1.json is real output of the pinned semgrep 1.182.1 on a 3.7 MB file
with --timeout 1: three rules timed out on big.py and the fourth never ran on it.
"""
import json
import os
import pathlib
import re
import stat
import subprocess
import sys
import textwrap

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import semgrep_split as ss  # noqa: E402
import semgrep_timeouts as st  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "semgrep" / "timeout-skip-1.182.1.json"
ACTION = yaml.safe_load((ROOT / "action.yml").read_text())
PACKS_SH = ROOT / "scripts" / "semgrep_packs.sh"


def _step(prefix):
    [s] = [s for s in ACTION["runs"]["steps"] if s.get("name", "").startswith(prefix)]
    return s


def _run_timeouts(tmp_path, *args):
    summary = tmp_path / "summary.md"
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "semgrep_timeouts.py"), *args, "--summary", str(summary)],
                       capture_output=True, text=True)
    return r, summary.read_text() if summary.exists() else ""


# ── timeouts: which files Semgrep stopped scanning ──────────────────────────

def test_real_semgrep_output_names_the_file_it_stopped_scanning():
    """In real semgrep 1.182.1 output, a file where 3 rules timed out is reported skipped at the default threshold of 3."""
    by_path = st.timeouts(json.loads(FIXTURE.read_text()))
    assert by_path == {"big.py": ["r1", "r3", "r4"]}
    assert st.skipped(by_path, 3) == ["big.py"]


def test_a_file_with_fewer_timeouts_than_the_threshold_was_still_scanned():
    """Two rule timeouts under a threshold of 3 are listed, but the file is not called skipped, since Semgrep kept scanning it."""
    md, notes, code = st.report({"a.py": ["r1", "r2"]}, 3, "fail", "packs")
    assert st.skipped({"a.py": ["r1", "r2"]}, 3) == [] and code == 0 and notes == []
    assert any("`a.py`" in l and "| scanned |" in l for l in md)


def test_threshold_zero_never_counts_a_file_skipped():
    """With --timeout-threshold 0 Semgrep never skips a file, so no file is reported skipped however many rules timed out."""
    assert st.skipped({"a.py": ["r1", "r2", "r3", "r4"]}, 0) == []


def test_report_mode_warns_on_the_file_and_passes(tmp_path):
    """Under report (the default) a skipped file gets a warning annotation on that file and the run page, and the step passes."""
    r, summary = _run_timeouts(tmp_path, str(FIXTURE), "--threshold", "3", "--mode", "report", "--label", "free rule packs")
    assert r.returncode == 0
    assert "::warning file=big.py::Semgrep free rule packs: stopped scanning big.py after 3 rule timeouts" in r.stdout
    assert "| `big.py` | 3: r1, r3, r4 | **skipped** |" in summary


def test_fail_mode_fails_on_a_skipped_file(tmp_path):
    """Under fail a file Semgrep stopped scanning is an error annotation and the step exits 1, so a partly scanned file blocks."""
    r, summary = _run_timeouts(tmp_path, str(FIXTURE), "--threshold", "3", "--mode", "fail")
    assert r.returncode == 1 and "::error file=big.py::" in r.stdout and "only partly scanned" in summary


def test_a_clean_scan_says_every_file_was_scanned(tmp_path):
    """Results with no timeout errors say every file was scanned in full and pass, even under fail."""
    f = tmp_path / "r.json"
    f.write_text(json.dumps({"errors": [], "results": []}))
    r, summary = _run_timeouts(tmp_path, str(f), "--mode", "fail", "--label", "platform scan")
    assert r.returncode == 0 and "Semgrep platform scan: no rule timed out, every file was scanned in full" in summary


def test_a_missing_results_file_fails_under_fail_and_warns_under_report(tmp_path):
    """No results file (the scan crashed before writing it) fails under fail and warns under report, never reads as clean."""
    missing = str(tmp_path / "none.json")
    r, _ = _run_timeouts(tmp_path, missing, "--mode", "fail")
    assert r.returncode == 1 and "::error::" in r.stdout
    r, _ = _run_timeouts(tmp_path, missing, "--mode", "report")
    assert r.returncode == 0 and "::warning::" in r.stdout and "timeouts not checked" in r.stdout


def test_an_unknown_skip_mode_fails(tmp_path):
    """A semgrep-timeout-skips value other than report or fail exits 1 instead of quietly reporting."""
    r, _ = _run_timeouts(tmp_path, str(FIXTURE), "--mode", "warn")
    assert r.returncode == 1 and "must be one of report, fail" in r.stdout


def test_other_semgrep_errors_are_not_counted_as_timeouts():
    """Errors that are not timeouts (a bad rule file, say) are not listed as rule timeouts."""
    assert st.timeouts({"errors": [{"type": "SemgrepError", "message": "bad yaml", "path": "rules.yml"},
                                   {"type": "PartialParsing", "rule_id": "r8", "path": "y.py"},
                                   {"type": ["Timeout"], "rule_id": "r9", "path": "x.py"}]}) == {"x.py": ["r9"]}


# ── split: the packs job exists and gates the merge ─────────────────────────

def _wf(gate_needs, packs_check="semgrep-packs", packs_uses="Boldwright/ci-kit@" + "a" * 40):
    return yaml.safe_load(textwrap.dedent(f"""
        jobs:
          tests: {{steps: [{{run: pytest}}]}}
          security:
            steps:
              - uses: {packs_uses}
                with: {{check: security, semgrep-packs-job: "true"}}
          semgrep-packs:
            steps:
              - uses: {packs_uses}
                with: {{check: {packs_check}}}
          merge-gate:
            needs: {json.dumps(gate_needs)}
            if: always()
            steps: [{{run: "true"}}]
    """))


def test_a_split_wired_into_the_merge_gate_passes():
    """A workflow with a semgrep-packs job that the merge gate needs next to security has no problems."""
    assert ss.problems(_wf(["tests", "security", "semgrep-packs"]), "security") == []


def test_a_merge_gate_that_does_not_need_the_packs_job_fails():
    """A merge gate that needs security but not the packs job is named, so a failed packs scan cannot slip past it."""
    [p] = ss.problems(_wf(["tests", "security"]), "security")
    assert "`merge-gate` needs `security` but not the semgrep-packs job (semgrep-packs)" in p


def test_no_packs_job_fails():
    """semgrep-packs-job true with no job running check: semgrep-packs fails, since the free packs would not run at all."""
    [p] = ss.problems(_wf(["tests", "security", "semgrep-packs"], packs_check="descriptions"), "security")
    assert "no job in this workflow runs `check: semgrep-packs`" in p


def test_a_packs_step_from_another_action_does_not_count():
    """Only a ci-kit step counts as the packs job: some other action given check: semgrep-packs does not run ci-kit's scan."""
    wf = _wf(["tests", "security", "semgrep-packs"], packs_uses="evil/fake@" + "b" * 40)
    wf["jobs"]["security"]["steps"][0]["uses"] = "Boldwright/ci-kit@" + "a" * 40
    assert "no job in this workflow runs `check: semgrep-packs`" in ss.problems(wf, "security")[0]


def test_an_unknown_security_job_id_fails(tmp_path):
    """When GitHub's job id is not in the workflow file the check fails instead of passing unchecked."""
    f = tmp_path / "wf.yml"
    f.write_text(yaml.safe_dump(_wf(["security", "semgrep-packs"])))
    assert ss.main([str(f), "sec"]) == 1 and ss.main([str(f), "security"]) == 0
    assert ss.main([str(tmp_path / "nope.yml"), "security"]) == 1


def test_ci_kit_itself_runs_the_split_and_its_merge_gate_needs_the_packs_job():
    """ci-kit's own CI runs security with semgrep-packs-job true and a semgrep-packs job its merge-gate needs, so the split path runs on every PR."""
    wf = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text())
    assert ss.problems(wf, "security") == []
    [step] = [s for s in wf["jobs"]["security"]["steps"] if s.get("uses") == "./"]
    assert str(step["with"]["semgrep-packs-job"]) == "true"


# ── action wiring ───────────────────────────────────────────────────────────

def test_the_platform_scan_writes_results_and_names_skipped_files():
    """The platform scan passes the timeout inputs and --json-output, and semgrep_timeouts.py reads that file before the step's result is decided."""
    run = _step("Code + Supply Chain: Semgrep")["run"]
    assert '--timeout "$SEMGREP_TIMEOUT" --timeout-threshold "$SEMGREP_TIMEOUT_THRESHOLD"' in run
    assert '--json-output="$RUNNER_TEMP/semgrep-ci.json" || rc=$?' in run
    assert run.index('--json-output="$RUNNER_TEMP/semgrep-ci.json"') < run.index('scripts/semgrep_timeouts.py" "$RUNNER_TEMP/semgrep-ci.json"')
    assert '[ "$rc" -eq 0 ] || exit "$rc"' in run


def test_the_security_job_checks_the_split_only_when_asked():
    """The wiring check runs only with semgrep-packs-job true, and then the packs are not run a second time in the security job."""
    run = _step("Code + Supply Chain: Semgrep")["run"]
    assert re.search(r'if \[ "\$SEMGREP_PACKS_JOB" = true \]; then\n\s+"\$RUNNER_TEMP/scan/bin/python" "\$KIT/scripts/semgrep_split.py"', run)
    assert re.search(r'if \[ "\$SEMGREP_PACKS_JOB" = true \]; then\n\s+echo "Semgrep: free rule packs run in this repo\'s semgrep-packs job.*\n\s*else\n\s+bash "\$KIT/scripts/semgrep_packs.sh"', run)


def test_the_packs_job_installs_pinned_semgrep_and_runs_the_same_script():
    """check: semgrep-packs installs Semgrep from ci-kit's pins and runs the same packs script as the security job."""
    s = _step("Code: the free Semgrep rule packs in their own job")
    assert s["if"] == "inputs.check == 'semgrep-packs'"
    assert '"$RUNNER_TEMP/semgrep/bin/pip" install -q -r "$KIT/requirements-semgrep.txt"' in s["run"]
    assert s["run"].rstrip().endswith('bash "$KIT/scripts/semgrep_packs.sh"')


def test_the_packs_job_gets_the_org_token_and_a_pr_without_it_fails():
    """The packs job hands the org token to Semgrep as the security job did, and a pull request without it fails, so the split never narrows the rules (OBI ran 298 instead of 1,578)."""
    s = _step("Code: the free Semgrep rule packs in their own job")
    assert s["env"]["SEMGREP_APP_TOKEN"] == "${{ inputs.semgrep-app-token }}"
    assert 'if [ -z "${SEMGREP_APP_TOKEN:-}" ] && [ -n "${GITHUB_BASE_REF:-}" ]; then' in s["run"] and "exit 1" in s["run"]
    wf = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text())
    [step] = [st for st in wf["jobs"]["semgrep-packs"]["steps"] if st.get("uses") == "./"]
    assert step["with"]["semgrep-app-token"] == "${{ secrets.SEMGREP_APP_TOKEN }}"


def test_the_packs_scan_is_diff_aware_on_a_pull_request():
    """The packs script computes the merge base on a pull request and exports it, as the scan did before the split."""
    sh = PACKS_SH.read_text()
    assert 'SEMGREP_BASELINE_COMMIT=$(git merge-base "origin/$GITHUB_BASE_REF" HEAD)' in sh
    assert sh.index("export SEMGREP_BASELINE_COMMIT") < sh.index('"$sg" scan')


def test_unknown_split_or_skip_values_fail_the_install_step():
    """A semgrep-packs-job other than true or false, or a skip mode other than report or fail, stops the security job at install."""
    run = _step("Install the scanners")["run"]
    assert 'true\\|report|true\\|fail|false\\|report|false\\|fail) ;;' in run and "exit 1 ;;" in run


# ── the packs script end to end, with a stand-in semgrep ────────────────────

def _fake_semgrep(tmp_path, exit_code, results):
    """A semgrep stand-in that writes `results` to --json-output and exits `exit_code`."""
    b = tmp_path / "semgrep" / "bin"
    b.mkdir(parents=True)
    (tmp_path / "results.json").write_text(results)
    f = b / "semgrep"
    f.write_text(textwrap.dedent(f"""\
        #!/usr/bin/env bash
        echo "$@" > {tmp_path}/argv
        for a in "$@"; do case "$a" in --json-output=*) cp {tmp_path}/results.json "${{a#--json-output=}}" ;; esac; done
        exit {exit_code}
        """))
    f.chmod(f.stat().st_mode | stat.S_IEXEC)


def _packs(tmp_path, mode="report"):
    env = {**os.environ, "KIT": str(ROOT), "RUNNER_TEMP": str(tmp_path), "GITHUB_STEP_SUMMARY": str(tmp_path / "s.md"),
           "SEMGREP_CONFIGS": "p/python p/security-audit", "SEMGREP_EXCLUDE": "tests", "SEMGREP_TIMEOUT": "5",
           "SEMGREP_TIMEOUT_THRESHOLD": "3", "SEMGREP_TIMEOUT_SKIPS": mode, "GITHUB_BASE_REF": "", "PATH": os.environ["PATH"]}
    env["PATH"] = os.path.dirname(sys.executable) + os.pathsep + env["PATH"]
    return subprocess.run(["bash", str(PACKS_SH)], env=env, capture_output=True, text=True, cwd=tmp_path)


def test_packs_script_fails_when_semgrep_finds_something(tmp_path):
    """A blocking finding (semgrep exit 1) fails the packs script, and the configs, excludes and --error reach semgrep."""
    _fake_semgrep(tmp_path, 1, json.dumps({"errors": [], "results": [{}]}))
    r = _packs(tmp_path)
    assert r.returncode == 1
    argv = (tmp_path / "argv").read_text()
    assert "scan --config p/python --config p/security-audit --exclude tests --metrics=off --error --timeout 5 --timeout-threshold 3" in argv


def test_packs_script_fails_on_a_skipped_file_only_under_fail(tmp_path):
    """A clean semgrep exit with a file skipped after timeouts fails the script under fail and passes with a warning under report."""
    _fake_semgrep(tmp_path, 0, FIXTURE.read_text())
    assert _packs(tmp_path, "fail").returncode == 1
    r = _packs(tmp_path, "report")
    assert r.returncode == 0 and "::warning file=big.py::" in r.stdout
