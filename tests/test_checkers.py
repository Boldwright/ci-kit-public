"""ci-kit's own tests: each merge-gate checker passes good input and fails every kind of bad input.

  1. check_test_descriptions.py: Python docstrings, JS/TS it()/test() titles, and the comment
     directly above each Terraform run block in *.tftest.hcl.
  2. check_otel_contract.py: required signals, flags vs code, tests passed this run, Collector
     routing, and the no-runtime declaration.
  3. The shared workflow: every action SHA-pinned, every download hash-checked, scripts taken from
     the caller's pinned ci-kit ref.
"""
import json
import pathlib
import re
import sys
import textwrap

import pytest
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_otel_contract as occ  # noqa: E402
import check_test_descriptions as ctd  # noqa: E402
import junit_summary as js  # noqa: E402
import check_pr_summary as cps  # noqa: E402


# ── 1. test descriptions ────────────────────────────────────────────────────

def _file(tmp_path, name, body):
    f = tmp_path / name
    f.write_text(textwrap.dedent(body))
    return f


def test_a_python_test_without_a_docstring_fails(tmp_path):
    """A Python test function with no docstring is reported, and the check exits 1."""
    f = _file(tmp_path, "test_x.py", '''
        def test_described():
            """A described test says the rule it guards in a sentence."""
        def test_bare():
            assert True
    ''')
    n, bad = ctd.problems(f, tmp_path)
    assert n == 2 and len(bad) == 1 and "test_bare" in bad[0] and "no description" in bad[0]
    assert ctd.main(["--root", str(tmp_path)]) == 1


def test_a_placeholder_or_short_python_docstring_fails(tmp_path):
    """A docstring that is a placeholder (TODO) or shorter than five words does not count, in functions and test classes alike."""
    f = _file(tmp_path, "test_x.py", '''
        def test_a():
            """TODO"""
        def test_b():
            """Works."""
        class TestGroup:
            def test_c(self):
                """Too short here."""
    ''')
    names = sorted(re.search(r" (test_\w+):", p).group(1) for p in ctd.problems(f, tmp_path)[1])
    assert names == ["test_a", "test_b", "test_c"]


def test_js_test_titles_must_state_a_rule(tmp_path):
    """A JS/TS it() or test() whose title is under five words fails; a full-sentence title passes, including test.skip and template strings."""
    f = _file(tmp_path, "clip.test.ts", """
        describe('clip', () => {
          it('works', () => {})
          test("a stalled clip run is exported before the job exits", () => {})
          test.skip(`a paid run never starts without the review gate`, () => {})
          it('renders', async () => {})
        })
    """)
    n, bad = ctd.problems(f, tmp_path)
    assert n == 4
    assert [b.split(" ", 2)[1].rstrip(":") for b in bad] == ["works", "renders"]


def test_a_repo_with_no_tests_fails(tmp_path):
    """A repository where no test file is found fails, so a gate cannot pass by having nothing to check."""
    (tmp_path / "app.py").write_text("x = 1\n")
    assert ctd.main(["--root", str(tmp_path)]) == 1


def test_node_modules_and_vendored_tests_are_ignored(tmp_path):
    """Test files under node_modules, virtualenvs and build output are not this repo's tests and are skipped."""
    (tmp_path / "node_modules" / "lib").mkdir(parents=True)
    (tmp_path / "node_modules" / "lib" / "a.test.js").write_text("it('x', () => {})\n")
    _file(tmp_path, "test_ok.py", '''
        def test_ok():
            """A real test in this repo states its rule clearly."""
    ''')
    assert [p.name for p in ctd.find_files(tmp_path)] == ["test_ok.py"]
    assert ctd.main(["--root", str(tmp_path)]) == 0


def test_terraform_run_blocks_are_described_by_the_comment_above(tmp_path):
    """A Terraform run block counts as described only when a comment of five or more words sits directly above it."""
    f = _file(tmp_path, "platform.tftest.hcl", """
        mock_provider "google" {}

        # Port 80 always redirects every request to HTTPS.
        run "http_redirects_to_https" {
          command = apply
        }

        // The HTTPS proxy uses the certificate map for every host.
        run "https_uses_cert_map" {
          command = apply
        }

        run "no_comment" {
          command = plan
        }

        # TODO
        run "placeholder" {
          command = plan
        }
    """)
    n, bad = ctd.problems(f, tmp_path)
    assert n == 4
    assert [b.split(" ", 2)[1].rstrip(":") for b in bad] == ["no_comment", "placeholder"]


def test_a_terraform_comment_does_not_cross_a_blank_line_or_count_dividers(tmp_path):
    """A blank line ends a run block's description, so a section header describes only its first run, and divider dashes are not words."""
    f = _file(tmp_path, "x.tftest.hcl", """
        # Checks the whole file against the real tfvars, a header and not a description.

        run "after_blank_line" {
          command = apply
        }

        # --- Input validation rejects bad site config ---
        run "rejects_origin_with_scheme" {
          command = plan
        }

        run "rejects_bad_site_id" {
          command = plan
        }

        # ----- a b c -----
        run "dividers_are_not_words" {
          command = plan
        }
    """)
    n, bad = ctd.problems(f, tmp_path)
    assert n == 4
    assert [b.split(" ", 2)[1].rstrip(":") for b in bad] == ["after_blank_line", "rejects_bad_site_id", "dividers_are_not_words"]
    docs = {name: doc for _line, name, doc in ctd.hcl_tests(f)}
    assert docs["rejects_origin_with_scheme"] == "Input validation rejects bad site config"


def test_only_top_level_run_blocks_count_as_terraform_tests(tmp_path):
    """An indented line starting with run, such as text inside a heredoc, is not a Terraform test and is not counted."""
    f = _file(tmp_path, "x.tftest.hcl", """
        # A real top-level run block says its rule here.
        run "real" {
          variables {
            note = <<EOT
          run "inside_heredoc" {
        EOT
          }
        }
    """)
    assert [name for _l, name, _d in ctd.hcl_tests(f)] == ["real"]


def test_a_repo_whose_only_tests_are_terraform_tests_is_checked(tmp_path):
    """A repository whose tests are all .tftest.hcl files is found and checked, never reported as having no tests (boldwright-websites PR 7)."""
    (tmp_path / "infra" / "tests").mkdir(parents=True)
    (tmp_path / "infra" / "tests" / "mutate.py").write_text("x = 1\n")
    (tmp_path / ".terraform" / "modules").mkdir(parents=True)
    (tmp_path / ".terraform" / "modules" / "v.tftest.hcl").write_text('run "vendored" {}\n')
    _file(tmp_path, "infra/tests/a.tftest.hcl", """
        # Every site hostname gets exactly one certificate map entry.
        run "one_entry_per_host" {
          command = apply
        }
    """)
    assert [p.name for p in ctd.find_files(tmp_path)] == ["a.tftest.hcl"]
    assert ctd.main(["--root", str(tmp_path)]) == 0
    (tmp_path / "infra" / "tests" / "b.tftest.hcl").write_text('run "bare" {\n  command = plan\n}\n')
    assert ctd.main(["--root", str(tmp_path)]) == 1


def test_every_test_in_ci_kit_has_a_description():
    """ci-kit's own tests all carry descriptions, so the gate passes on itself."""
    assert ctd.main(["--root", str(ROOT)]) == 0


# ── 2. OTel contract ────────────────────────────────────────────────────────

COLLECTOR = """
receivers: {otlp: {protocols: {http: {}}}}
exporters: {googlecloud: {}, clickhouse: {}}
service:
  pipelines:
    traces: {receivers: [otlp], exporters: [googlecloud, clickhouse]}
    metrics: {receivers: [otlp], exporters: [googlecloud, clickhouse]}
    logs: {receivers: [otlp], exporters: [googlecloud, clickhouse]}
"""
TESTS = '''
def test_trace(): """A trace test proves spans are made."""
def test_metric(): """A metric test proves metrics are made."""
def test_log(): """A log test proves logs are exported."""
def test_export(): """An export test proves the exporter posts."""
def test_db(): """A db test proves database calls are traced."""
def test_resource(): """A resource test proves every signal carries the standard tags."""
def test_diag(): """A diagnosability test injects a fault and proves its telemetry names the host, tenant and line."""
'''


DIAG_COVERS = "".join(f'{d} = ["tests/test_t.py::test_diag"]\n' for d in occ.DIAGNOSABILITY)


def _contract(db=False, llm=False, drop=(), extra=""):
    sigs = {"traces": "test_trace", "metrics": "test_metric", "logs": "test_log", "export": "test_export", "db": "test_db",
            "resource": "test_resource", "diagnosability": "test_diag"}
    body = f'[repo]\nname = "x"\nhas_database = {str(db).lower()}\ncalls_llm = {str(llm).lower()}\nserves_pages = false\n'
    body += '[collector]\nconfig = "otel-collector.yaml"\nbackends = ["googlecloud", "clickhouse"]\n'
    for s, t in sigs.items():
        if s not in drop and (s != "db" or db):
            body += f'[signals.{s}]\ntests = ["tests/test_t.py::{t}"]\n'
            if s == "resource":
                body += f"attributes = {json.dumps(list(occ.REQUIRED_RESOURCE_ATTRIBUTES))}\n"
            if s == "diagnosability":
                body += f"[signals.diagnosability.covers]\n{DIAG_COVERS}"
    return body + extra


def _repo(tmp_path, contract, collector=COLLECTOR, code=""):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_t.py").write_text(TESTS)
    (tmp_path / "otel-contract.toml").write_text(contract)
    (tmp_path / "otel-collector.yaml").write_text(collector)
    (tmp_path / "app.py").write_text(code)
    return tmp_path


SIGNAL_TESTS = {"traces": "test_trace", "metrics": "test_metric", "logs": "test_log", "export": "test_export", "db": "test_db",
                "resource": "test_resource", "diagnosability": "test_diag"}


def _evidence(repo, skip=(), unproven=()):
    """Write this run's junit (every named test passed) and a signal proof (each caught by a break)."""
    cases = "".join(f'<testcase classname="tests.test_t" name="{t}"/>' for t in SIGNAL_TESTS.values() if t not in skip)
    (repo / "junit.xml").write_text(f"<testsuites><testsuite>{cases}</testsuite></testsuites>")
    proofs = {s: {f"tests/test_t.py::{t}": ([] if t in unproven else [f"{s} break 1 (app.py)"])} for s, t in SIGNAL_TESTS.items()}
    (repo / "proofs.json").write_text(json.dumps({"problems": [], "proofs": proofs}))
    return str(repo / "junit.xml"), str(repo / "proofs.json")


def test_a_complete_contract_passes(tmp_path):
    """A contract that declares every required signal with existing tests and a Collector routing all three signals to both backends has no problems."""
    repo = _repo(tmp_path, _contract())
    problems, report = occ.check(repo, *_evidence(repo))
    assert problems == [] and "✅ contract met" in report


@pytest.mark.parametrize("signal", ["traces", "metrics", "logs", "export"])
def test_a_missing_always_required_signal_fails(tmp_path, signal):
    """Traces, metrics, logs and export are required in every repo, so leaving any one out of the contract fails."""
    problems, _ = occ.check(_repo(tmp_path, _contract(drop=(signal,))))
    assert any(f"[signals.{signal}] is missing" in p for p in problems)


def test_a_repo_with_a_database_must_declare_db_monitoring(tmp_path):
    """has_database = true without a [signals.db] section fails."""
    problems, _ = occ.check(_repo(tmp_path, _contract(db=True, drop=("db",))))
    assert any("[signals.db] is missing" in p for p in problems)


def test_a_database_import_contradicts_has_database_false(tmp_path):
    """Importing psycopg while the contract says has_database = false fails, so DB monitoring cannot be skipped by a wrong flag."""
    problems, _ = occ.check(_repo(tmp_path, _contract(db=False), code="import psycopg\n"))
    assert any("has_database = false" in p and "psycopg" in p for p in problems)


def test_an_llm_import_contradicts_calls_llm_false(tmp_path):
    """Importing an LLM client (anthropic) while calls_llm = false fails, so GenAI spans cannot be skipped by a wrong flag."""
    problems, _ = occ.check(_repo(tmp_path, _contract(), code="from anthropic import Anthropic\n"))
    assert any("calls_llm = false" in p and "anthropic" in p for p in problems)


def test_a_page_file_needs_web_rum_or_a_reasoned_exemption(tmp_path):
    """A page file in a repo with serves_pages = false fails unless it has a [[page_exemptions]] entry, and the entry must give a reason."""
    repo = _repo(tmp_path, _contract())
    (repo / "board.html").write_text("<title>x</title>")
    assert any("serves_pages = false" in p for p in occ.check(repo)[0])
    (repo / "otel-contract.toml").write_text(_contract(extra='[[page_exemptions]]\npath = "board.html"\nreason = ""\n'))
    assert any("has no reason" in p for p in occ.check(repo)[0])
    (repo / "otel-contract.toml").write_text(_contract(extra='[[page_exemptions]]\npath = "board.html"\nreason = "hosted elsewhere"\n'))
    assert occ.check(repo, *_evidence(repo))[0] == []


def test_a_named_test_that_does_not_exist_fails(tmp_path):
    """A signal that names a test function not in the repo fails, so the contract cannot cite tests that were never written."""
    problems, _ = occ.check(_repo(tmp_path, _contract().replace("test_metric", "test_nowhere")))
    assert any("test_nowhere, which does not exist" in p for p in problems)


@pytest.mark.parametrize("state, xml", [
    ("failed", '<testcase classname="tests.test_t" name="test_metric"><failure/></testcase>'),
    ("skipped", '<testcase classname="tests.test_t" name="test_metric"><skipped/></testcase>'),
    ("did not run", ''),
])
def test_a_named_test_that_did_not_pass_in_this_run_fails(tmp_path, state, xml):
    """With --junit, a signal whose test failed, was skipped or did not run in this CI run is not proven and fails the gate."""
    repo = _repo(tmp_path, _contract())
    _junit, proofs = _evidence(repo)
    others = "".join(f'<testcase classname="tests.test_t" name="{n}"/>' for n in ("test_trace", "test_log", "test_export", "test_resource", "test_diag"))
    (repo / "junit.xml").write_text(f'<testsuites><testsuite>{others}{xml}</testsuite></testsuites>')
    problems, _ = occ.check(repo, str(repo / "junit.xml"), proofs)
    assert problems == [f"[signals.metrics] tests/test_t.py::test_metric {state} in this run: the signal is not proven"]


def test_a_parametrized_test_passes_only_if_every_case_passed(tmp_path):
    """A parametrized test counts as passed only when all its cases passed; one failed case marks the function failed."""
    f = tmp_path / "j.xml"
    f.write_text('<testsuites><testsuite>'
                 '<testcase classname="tests.test_t" name="test_a[1]"/>'
                 '<testcase classname="tests.test_t" name="test_a[2]"><failure/></testcase>'
                 '<testcase classname="tests.test_t" name="test_b[1]"/>'
                 '</testsuite></testsuites>')
    assert occ.junit_results(str(f)) == {"tests/test_t.py::test_a": "failed", "tests/test_t.py::test_b": "passed"}


@pytest.mark.parametrize("pipe", ["traces", "metrics", "logs"])
def test_a_pipeline_missing_a_backend_fails(tmp_path, pipe):
    """A Collector pipeline (traces, metrics or logs) that does not export to ClickHouse fails, so no signal reaches only one backend."""
    cfg = yaml.safe_load(COLLECTOR)
    cfg["service"]["pipelines"][pipe]["exporters"] = ["googlecloud"]
    repo = _repo(tmp_path, _contract(), collector=yaml.safe_dump(cfg))
    problems, _ = occ.check(repo, *_evidence(repo))
    assert problems == [f"otel-collector.yaml: the `{pipe}` pipeline does not export to clickhouse"]




def test_a_no_runtime_repo_needs_no_signals_but_must_say_why(tmp_path):
    """A repo declaring no_runtime_reason needs no traces, metrics or logs, but the reason must be a real sentence."""
    c = tmp_path / "otel-contract.toml"
    c.write_text('[repo]\nname = "x"\nno_runtime_reason = "only CI scripts run here, inside other jobs"\n')
    assert occ.check(tmp_path)[0] == []
    c.write_text('[repo]\nname = "x"\nno_runtime_reason = "n/a"\n')
    assert any("no_runtime_reason must say" in p for p in occ.check(tmp_path)[0])


def test_a_no_runtime_repo_still_cannot_hide_a_database(tmp_path):
    """Declaring no runtime does not excuse a database import behind has_database = false."""
    (tmp_path / "otel-contract.toml").write_text(
        '[repo]\nname = "x"\nhas_database = false\nno_runtime_reason = "only CI scripts run here, inside other jobs"\n')
    (tmp_path / "app.py").write_text("import psycopg\n")
    assert any("has_database = false" in p for p in occ.check(tmp_path)[0])


def test_named_tests_without_this_runs_results_fail(tmp_path):
    """A contract whose signals name tests fails when no test results are given, so named tests must be seen to run."""
    repo = _repo(tmp_path, _contract())
    _junit, proofs = _evidence(repo)
    assert any("no test results (--junit)" in p for p in occ.check(repo, None, proofs)[0])


def test_named_tests_without_a_signal_proof_fail(tmp_path):
    """A contract whose signals name tests fails when there is no signal proof, so a test cannot stand in for a signal on its word."""
    repo = _repo(tmp_path, _contract())
    junit, _proofs = _evidence(repo)
    assert any("there is no signal proof" in p for p in occ.check(repo, junit, None)[0])


def test_a_named_test_that_never_failed_under_a_break_fails(tmp_path):
    """A named test that passed but never failed when its signal was broken is reported as not proven, and the gate fails."""
    repo = _repo(tmp_path, _contract())
    problems, report = occ.check(repo, *_evidence(repo, unproven=("test_metric",)))
    assert problems == ["[signals.metrics] tests/test_t.py::test_metric is not proven to fail when metrics breaks: it is the signal's word, not evidence"]
    assert any("❌ not proven" in line for line in report)


def test_problems_found_by_the_proof_fail_the_contract(tmp_path):
    """Problems the signal proof itself found (an invalid break, a test failing unbroken) fail the contract check too."""
    repo = _repo(tmp_path, _contract())
    junit, proofs = _evidence(repo)
    data = json.loads(pathlib.Path(proofs).read_text())
    data["problems"] = ["traces break 1 (app.py): `old` must appear exactly once in app.py"]
    pathlib.Path(proofs).write_text(json.dumps(data))
    assert any(p.startswith("signal proof: traces break 1") for p in occ.check(repo, junit, proofs)[0])


@pytest.mark.parametrize("path, text, sign", [
    ("Dockerfile", "FROM python:3.13\n", "Dockerfile"),
    ("deploy/obi.service", "[Service]\n", "obi.service"),
    ("app.py", "import requests\n", "import requests"),
    ("web/package.json", '{"dependencies": {"express": "4.21.0"}}', "express"),
])
def test_a_repo_that_runs_something_cannot_claim_no_runtime(tmp_path, path, text, sign):
    """A Dockerfile, systemd unit, network client or web framework means the repo runs something, so declaring no runtime fails."""
    (tmp_path / "otel-contract.toml").write_text('[repo]\nname = "x"\nno_runtime_reason = "only CI scripts run here, inside other jobs"\n')
    f = tmp_path / path
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text)
    problems = occ.check(tmp_path)[0]
    assert any("no_runtime_reason is declared, but the repo runs something" in p and sign in p for p in problems)


def test_a_missing_contract_file_fails(tmp_path):
    """A repository without otel-contract.toml fails: every repo declares its telemetry, even to say it has none."""
    assert occ.check(tmp_path)[0][0].startswith("otel-contract.toml is missing")


def test_ci_kit_meets_its_own_contract():
    """ci-kit's own otel-contract.toml (no runtime, no database, no LLM, no pages) passes the checker."""
    assert occ.check(ROOT)[0] == []


# ── 3. the shared action ────────────────────────────────────────────────────

ACTION = ROOT / "action.yml"


def _yaml_files():
    return [ACTION, *sorted((ROOT / ".github" / "workflows").glob("*.y*ml"))]


def test_every_action_in_ci_kit_is_pinned_to_a_full_commit_sha():
    """Every `uses:` in ci-kit's action and workflows is pinned to a 40-character commit SHA, so a moved tag cannot change what every repo's gate runs."""
    bad = []
    for wf in _yaml_files():
        for i, line in enumerate(wf.read_text().splitlines(), 1):
            m = re.match(r"\s*-?\s*uses:\s*([^\s#]+)", line)
            if m and not m.group(1).startswith("./") and not re.search(r"@[0-9a-f]{40}$", m.group(1)):
                bad.append(f"{wf.name}:{i}: {m.group(1)}")
    assert bad == []


def test_every_downloaded_binary_is_checked_against_a_pinned_sha256():
    """Each curl download in the shared action is checked with sha256sum against a pinned 64-character hash before it runs."""
    text = ACTION.read_text()
    for var, archive in (("GITLEAKS_SHA256", "gitleaks.tgz"), ("OTELCOL_SHA256", "otelcol.tgz")):
        assert re.search(rf"^\s*{var}: [0-9a-f]{{64}}\s*$", text, re.M), var
        assert re.search(rf'echo "\$\{{{var}\}}  \$RUNNER_TEMP/{re.escape(archive)}" \| sha256sum -c -', text), archive
    assert text.count("curl -fsSL") == text.count("sha256sum -c -")


def test_the_action_reads_its_scripts_from_its_own_download_never_a_checkout():
    """The action runs its scripts from github.action_path (the files GitHub downloaded at the caller's pinned SHA) and never checks out ci-kit, so it works while ci-kit is private."""
    text = ACTION.read_text()
    act = yaml.safe_load(text)
    assert "Boldwright/ci-kit" not in "".join(str(s.get("with", {})) for s in act["runs"]["steps"])
    kit_steps = [s for s in act["runs"]["steps"] if "$KIT/" in s.get("run", "")]
    assert kit_steps and all(s["env"]["KIT"] == "${{ github.action_path }}" for s in kit_steps)


def test_inputs_reach_shell_only_through_env_never_inline():
    """No `run:` script in the action interpolates ${{ inputs.* }} or ${{ github.* }} directly, so an input cannot inject shell code."""
    act = yaml.safe_load(ACTION.read_text())
    bad = [s.get("name") for s in act["runs"]["steps"] if re.search(r"\$\{\{\s*(inputs|github)\.", s.get("run", ""))]
    assert bad == []


def test_a_semgrep_scan_that_errors_fails_the_gate():
    """The platform Semgrep scan runs with --no-suppress-errors, so a scan that cannot run fails the gate instead of passing it."""
    act = yaml.safe_load(ACTION.read_text())
    [step] = [s for s in act["runs"]["steps"] if s.get("name", "").startswith("Code + Supply Chain: Semgrep")]
    assert re.search(r'"\$sg" ci --no-suppress-errors\b', step["run"])


def test_semgrep_gets_the_pr_merge_base_instead_of_fetching():
    """On a pull request the action computes the merge base from the checked-out history and passes it as SEMGREP_BASELINE_COMMIT, so Semgrep never needs a credentialed git fetch."""
    act = yaml.safe_load(ACTION.read_text())
    [step] = [s for s in act["runs"]["steps"] if s.get("name", "").startswith("Code + Supply Chain: Semgrep")]
    run = step["run"]
    assert 'SEMGREP_BASELINE_COMMIT=$(git merge-base "origin/$GITHUB_BASE_REF" HEAD)' in run
    assert "export SEMGREP_BASELINE_COMMIT" in run
    assert run.index("export SEMGREP_BASELINE_COMMIT") < run.index('"$sg" ci')


def test_semgreps_git_credentials_live_only_in_its_own_process():
    """The token for Semgrep's pull-request fetch is passed only through GIT_CONFIG_* on the semgrep command, masked in logs, and never written to git config or disk."""
    act = yaml.safe_load(ACTION.read_text())
    [step] = [s for s in act["runs"]["steps"] if s.get("name", "").startswith("Code + Supply Chain: Semgrep")]
    run = step["run"]
    assert step["env"]["GH_FETCH_TOKEN"] == "${{ inputs.github-token }}"
    assert 'echo "::add-mask::$auth"' in run
    assert re.search(r'GIT_CONFIG_COUNT=1 \\\n\s*GIT_CONFIG_KEY_0="http\.https://github\.com/\.extraheader" \\\n\s*GIT_CONFIG_VALUE_0="AUTHORIZATION: basic \$auth" \\\n\s*"\$sg" ci', run)
    assert "git config" not in run and ".git/config" not in run.replace("never to disk or .git/config", "")


def test_an_unknown_check_name_fails_the_action():
    """The action's first step refuses any check name other than the ones it knows, so a typo cannot skip every check."""
    act = yaml.safe_load(ACTION.read_text())
    first = act["runs"]["steps"][0]
    assert "descriptions|otel-contract|security|pr-summary|planned-tests|signal-proofs|merge-gate|performance) ;;" in first["run"] and "exit 1" in first["run"]
    assert not first.get("if")


def test_every_step_but_setup_runs_for_exactly_one_check():
    """Each check step is guarded by exactly one check name, so one job never silently runs another check's steps or none."""
    act = yaml.safe_load(ACTION.read_text())
    # the names the first step accepts: every `a|b|c) ;;` line of its case statement
    known = {n for line in re.findall(r"^\s*([\w|-]+)\) ;;", act["runs"]["steps"][0]["run"], re.M) for n in line.split("|")}
    # and the scheduled reviews, accepted on their own line before it: `case "$CHECK" in a|b) exit 0 ;; esac`
    known |= {n for line in re.findall(r'case "\$CHECK" in ([\w|-]+)\) exit 0 ;;', act["runs"]["steps"][0]["run"]) for n in line.split("|")}
    assert {"descriptions", "merge-gate", "fix-proof", "skips"} <= known
    for st in act["runs"]["steps"][2:]:
        if st.get("if") == "failure()" and "repro_command.py" in st.get("run", ""):
            continue   # the one step for any failed check: it prints that check's local command (ci-kit#100)
        names = re.findall(r"inputs\.check == '([\w-]+)'", st.get("if", ""))
        assert len(names) == 1 and names[0] in known, st.get("name")


def test_the_run_summary_shows_each_tests_description(tmp_path):
    """junit_summary.py --tests prints every test with its pass or fail and its plain-English description from junit.xml."""
    f = tmp_path / "j.xml"
    f.write_text('<testsuites><testsuite><testcase classname="tests.test_t" name="test_a">'
                 '<properties><property name="description" value="Orders over the cap are refused."/></properties>'
                 '</testcase></testsuite></testsuites>')
    assert "- ✅ `test_a`: Orders over the cap are refused." in js.summarize(str(f), tests=True)


# ── 4. run page: before and after for Terraform tests ───────────────────────
# The fixture is the real terraform test JUnit from boldwright-websites PR 7 (run 40777932775).
# terraform test writes run names only, so before this change the run page listed names with no rule.

TF_JUNIT = ROOT / "tests" / "fixtures" / "terraform-junit-websites-pr7.xml"
TF_SOURCES = ROOT / "tests" / "fixtures" / "terraform"


def _rule_lines(summary):
    return [l for l in summary.splitlines() if re.match(r"- (✅|❌|⏭️) `", l)]


def test_before_terraform_tests_showed_names_without_their_rule():
    """Without the test sources, the run page for the real websites JUnit lists all 11 Terraform tests by name with no rule beside any of them."""
    before = js.summarize(str(TF_JUNIT), tests=True)
    lines = _rule_lines(before)
    assert len(lines) == 11 and all(": " not in l.split("`", 2)[2] for l in lines)
    assert "0 of 11 tests show the rule they guard." in before


def test_after_every_terraform_test_shows_its_rule_next_to_its_result():
    """With --describe, each of the 11 Terraform tests on the run page carries the rule from the comment above its run block."""
    after = js.summarize(str(TF_JUNIT), tests=True, describe=str(TF_SOURCES))
    assert "11 of 11 tests show the rule they guard." in after
    assert "- ✅ `rejects_bad_site_id`: A site id with capitals or a dot fails input validation." in after
    assert "- ✅ `syn_site_proxies_framer_staging_only`: The real tfvars put only the test host on the platform" in after
    assert all(": " in l.split("`", 2)[2] for l in _rule_lines(after))


def test_each_terraform_test_file_gets_its_own_row():
    """The run page gives each .tftest.hcl file its own row with its own counts, instead of folding every Terraform file into one row called hcl."""
    out = js.summarize(str(TF_JUNIT))
    assert "| `tests/platform.tftest.hcl` | 10 | 0 | 0 |" in out
    assert "| `tests/tfvars.tftest.hcl` | 1 | 0 | 0 |" in out
    assert "| `hcl` |" not in out


def test_a_terraform_test_with_no_source_rule_is_flagged_not_blank(tmp_path):
    """When --describe finds no comment for a run, the run page says so with a warning instead of showing a silent blank."""
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "tfvars.tftest.hcl").write_text('run "syn_site_proxies_framer_staging_only" {}\n')
    out = js.summarize(str(TF_JUNIT), tests=True, describe=str(tmp_path))
    assert "- ✅ `syn_site_proxies_framer_staging_only`: " + js.NO_RULE in out
    assert "0 of 11 tests show the rule they guard." in out


def test_the_action_puts_every_tests_rule_and_result_on_the_run_page():
    """The otel-contract check writes junit_summary.py --tests --describe . for this run's JUnit to the run Summary, so every repo's run page shows each test's rule."""
    act = yaml.safe_load(ACTION.read_text())
    [step] = [s for s in act["runs"]["steps"] if s.get("name", "").startswith("Every test with its rule and result")]
    assert "inputs.check == 'otel-contract'" in step["if"] and "!cancelled()" in step["if"]
    assert re.search(r'junit_summary\.py" "\$f" --tests --describe \. \| tee -a "\$GITHUB_STEP_SUMMARY"', step["run"])


# ── 5. run page: rules for pytest and JS repos too ──────────────────────────
# Real JUnit slices from tonight's runs. n8n-platform (run 40804971954) wrote no rules into its
# JUnit and showed 0 of 163. content-platform (run 40804958961) writes them as a "doc" property,
# which ci-kit did not read, and showed 0 of 81.

N8N_JUNIT = ROOT / "tests" / "fixtures" / "pytest-junit-n8n-platform-pr22.xml"
CONTENT_JUNIT = ROOT / "tests" / "fixtures" / "junit-content-platform-pr8.xml"
PY_SOURCES = ROOT / "tests" / "fixtures" / "pytest_sources"


def test_before_a_pytest_repo_without_the_hook_showed_no_rules():
    """Without the sources, n8n-platform's real pytest results show 0 of 3 rules, as its run page did (0 of 163)."""
    assert "0 of 3 tests show the rule they guard." in js.summarize(str(N8N_JUNIT), tests=True)


def test_after_pytest_rules_come_from_each_tests_docstring():
    """With --describe, each pytest result shows its test's docstring, including every case of a parametrized test."""
    after = js.summarize(str(N8N_JUNIT), tests=True, describe=str(PY_SOURCES))
    assert "3 of 3 tests show the rule they guard." in after
    assert "- ✅ `test_clean_workflow_passes`: A workflow with only harmless headers passes the repo check." in after
    assert "- ⏭️ `test_mutation_is_caught[one region enough]`: Breaking any one decided Cloud SQL setting makes terraform test fail." in after


def test_a_doc_property_is_read_as_the_rule():
    """A repo whose conftest writes the docstring as a "doc" property (content-platform) gets its rule shown, with no sources needed."""
    out = js.summarize(str(CONTENT_JUNIT), tests=True)
    assert "- ✅ `test_cosine_matches_known_angles_and_rejects_bad_input`: Face similarity math is right on known angles" in out


def test_a_js_title_is_shown_as_its_rule():
    """A JS test's title is its description, so with --describe the run page counts it as showing its rule; a one-word name does not count."""
    out = js.summarize(str(CONTENT_JUNIT), tests=True, describe=str(PY_SOURCES))
    assert "2 of 2 tests show the rule they guard." in out
    assert "- ✅ `a record built from the plan passes with no errors`: a record built from the plan passes with no errors" in out
    one = js.source_rules(str(PY_SOURCES), [js.ET.fromstring('<testcase classname="test" name="works"/>')])
    assert one == {}


def test_a_test_inside_a_class_finds_its_module(tmp_path):
    """A pytest test in a class (classname tests.test_x.TestGroup) is looked up in tests/test_x.py."""
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_x.py").write_text('class TestGroup:\n    def test_a(self):\n        """Orders over the cap are refused before sending."""\n')
    tc = js.ET.fromstring('<testcase classname="tests.test_x.TestGroup" name="test_a"/>')
    assert js.source_rules(str(tmp_path), [tc]) == {("tests.test_x.TestGroup", "test_a"): "Orders over the cap are refused before sending."}


# ── 6. PR summary: "In three sentences" ─────────────────────────────────────
# Rule process_pr_three_sentence_summary: every PR opens with at most 3 plain sentences on the
# outcome we lacked, how the PR changes it, what was tested (with the run), and why it holds as we scale.

RUN = "https://github.com/Boldwright/n8n-platform/actions/runs/40806015899"
GOOD = f"""## In three sentences
Two projects had an explanation for every test, but the results page showed none of them (0 of 163).
This PR reads each explanation from the test's own code, so every test now shows what it protects.
Before/after tests and 5 deliberate breaks prove it, and the [live run]({RUN}) shows 163 of 163, so new tests appear explained automatically.

## In plain terms
More text that is not counted.
"""


def test_a_three_sentence_summary_with_a_run_link_passes():
    """A description that opens with three plain sentences and links the GitHub Actions run passes."""
    assert cps.problems(GOOD) == []


def test_a_description_without_the_section_fails():
    """A PR description with no "In three sentences" section fails merge-gate."""
    assert "no \"In three sentences\" section" in cps.problems("## Summary\nIt works now.\n")[0]


def test_a_fourth_sentence_fails():
    """Four sentences in the section fail, so the summary stays short enough to read at a glance."""
    body = GOOD.replace("automatically.", "automatically. A fourth sentence adds more detail here.")
    assert any("has 4 sentences" in p for p in cps.problems(body))


def test_a_summary_without_a_run_link_fails():
    """The section must link a GitHub Actions run, so the claim of what was tested points at recorded proof."""
    assert any("links no GitHub Actions run" in p for p in cps.problems(GOOD.replace(f"({RUN})", "(https://example.com)")))


def test_the_untouched_template_fails():
    """The PR template's section holds only a prompt comment, so opening a PR without writing it fails."""
    body = (ROOT / ".github" / "pull_request_template.md").read_text()
    assert cps.section(body) == ""
    assert "is empty" in cps.problems(body)[0]


def test_placeholder_text_fails():
    """TODO, TBD or an angle-bracket placeholder left in the section fails."""
    assert any("placeholder" in p for p in cps.problems(GOOD.replace("Two projects", "TODO: two projects")))


def test_three_long_sentences_over_the_word_cap_fail():
    """Three run-on sentences over the word cap fail, so three sentences cannot become three paragraphs."""
    long = " ".join(["word"] * 120)
    body = f"## In three sentences\n{long} [run]({RUN}).\n"
    assert any("words" in p for p in cps.problems(body))


def test_links_decimals_and_abbreviations_do_not_end_a_sentence():
    """URLs, decimals (0.8), dotted names (ci-kit.yml) and e.g. do not split a sentence, so a real three-sentence summary is not miscounted."""
    body = (f"## In three sentences\nCPU over 0.8 alerted nobody, e.g. at night, per ci-kit.yml rules.\n"
            f"Now alerts reach Thor at https://n8n.boldwright.com/healthz checks.\nTested in [run 1]({RUN}).\n")
    assert len(cps.sentences(cps.section(body))) == 3 and cps.problems(body) == []


def test_a_push_has_no_description_to_check(tmp_path, monkeypatch):
    """On a push or schedule the event has no pull request, so the check passes and says why; a pull request with an empty body fails."""
    ev = tmp_path / "event.json"
    ev.write_text('{"ref": "refs/heads/main"}')
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(ev))
    assert cps.main([]) == 0
    ev.write_text('{"pull_request": {"body": null}}')
    assert cps.main([]) == 1


SCHOLARLY_Q = ("What does peer-reviewed and empirical research show about X? Include findings that contradict common "
               "advice and say plainly where evidence is weak, contested or absent.")


def _record(tmp_path, run, question=SCHOLARLY_Q, verdict="FLAGGED"):
    # Dated before check_research_figures.ENFORCE_FROM: these records predate evidence files, as ci-kit's own do.
    d = tmp_path / "docs" / "research"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{run}-topic.md").write_text(f"# Research Gate run {run}\n\n- execution **{run}**, 2026-10-29 19:00 UTC\n"
                                       f"- Verdict **{verdict}**, panel approval 50\n\n"
                                       f"## Question as asked\n\nX?\n\n## Question as researched (neutral and scholarly framing)\n\n"
                                       f"{question}\n\n## Panel and engine flags\n\n- none\n")


def test_a_cited_scholarly_research_record_passes(tmp_path):
    """A description naming a Research Gate run whose saved record asks a scholarly, neutral question and is not HOLD passes."""
    _record(tmp_path, "66559")
    assert cps.research_problems("Design checked in Research Gate 66559.", str(tmp_path)) == []


def test_a_description_with_no_research_gate_run_fails(tmp_path):
    """Code changes need research first: a description that names no Research Gate run fails (rule process_research_gate_before_code_change)."""
    assert "names no Research Gate run" in cps.research_problems("No research here.", str(tmp_path))[0]


def test_a_research_gate_run_named_only_in_a_comment_does_not_count(tmp_path):
    """A run named inside an HTML comment (the template's hint text) is not a citation."""
    _record(tmp_path, "66559")
    assert "names no Research Gate run" in cps.research_problems("<!-- e.g. Research Gate 66559 -->", str(tmp_path))[0]


def test_a_cited_run_without_a_saved_record_fails(tmp_path):
    """Naming a run is a claim: the run must be saved in docs/research so the reviewer can read it."""
    assert "has no record in docs/research" in cps.research_problems("See Research Gate 12345.", str(tmp_path))[0]


def test_a_record_not_framed_scholarly_and_neutral_fails(tmp_path):
    """A record whose researched question does not ask for peer-reviewed studies, contradicting findings and weak or absent evidence fails (Thor, 2026-10-29)."""
    _record(tmp_path, "66560", question="Why is a central merge gate the best design?")
    assert "not framed scholarly and neutral" in cps.research_problems("Research Gate 66560.", str(tmp_path))[0]


def test_a_hold_research_record_fails(tmp_path):
    """A HOLD run is not evidence (an engine step failed), so citing it fails until the run is redone."""
    _record(tmp_path, "66561", verdict="HOLD")
    assert "is HOLD" in cps.research_problems("Research Gate 66561.", str(tmp_path))[0]


def test_every_cited_run_is_checked_not_just_the_first(tmp_path):
    """Each named run needs its own good record: one good record does not cover a second, missing one."""
    _record(tmp_path, "66559")
    probs = cps.research_problems("Research Gate 66559 and Research Gate 66998.", str(tmp_path))
    assert len(probs) == 1 and "66998" in probs[0]


def test_the_pull_request_check_includes_the_research_rule(tmp_path, monkeypatch):
    """In Actions, a pull request with a good summary but no Research Gate run fails the pr-summary check."""
    ev = tmp_path / "event.json"
    ev.write_text(json.dumps({"pull_request": {"body": "## In three sentences\nA. B. C.\n## Value claim\nExpected outcome: the check reads the run.\nBaseline: not measured: measured by y.\nProof it works: `tests/test_x.py::test_y`.\nValue check: 2026-12-01 on #1.\n", "head": {"ref": "b"}, "labels": [{"name": "type:enhancement"}]}}))
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(ev))
    monkeypatch.setenv("GITHUB_WORKSPACE", str(tmp_path))
    monkeypatch.setattr(cps, "problems", lambda body, verify=None: [])
    monkeypatch.setattr(cps, "report_problems", lambda body: [])  # this test isolates the research rule
    monkeypatch.setattr(cps, "floor_problems", lambda body, repo="", fetch=None: [])   # and the UX floor lookup
    assert cps.main([]) == 1
    _record(tmp_path, "66559")
    ev.write_text(json.dumps({"pull_request": {"body": "## In three sentences\nA. B. C. Research Gate 66559.\n## Value claim\nExpected outcome: the check reads the run.\nBaseline: not measured: measured by y.\nProof it works: `tests/test_x.py::test_y`.\nValue check: 2026-12-01 on #1.\n", "head": {"ref": "b"}, "labels": [{"name": "type:enhancement"}]}}))
    assert cps.main([]) == 0


def test_merge_gate_reruns_when_the_description_is_edited():
    """ci-kit's own workflow runs on edited pull requests, and merge-gate needs pr-summary and the canaries, so neither can be dropped quietly."""
    wf = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text())
    on = wf.get("on") or wf.get(True)
    assert "edited" in on["pull_request"]["types"]
    assert "pr-summary" in wf["jobs"]["merge-gate"]["needs"] and "canaries" in wf["jobs"]["merge-gate"]["needs"]
    act = yaml.safe_load(ACTION.read_text())
    [step] = [s for s in act["runs"]["steps"] if "In three sentences" in s.get("name", "")]
    assert "check_pr_summary.py" in step["run"] and step["if"] == "inputs.check == 'pr-summary'"


# ── 7. signal proofs: a named test must FAIL when its signal is broken ───────
# A tiny repo: emit.py records a span the way an exporter would; one test watches it, one asserts
# nothing. prove_signals.py applies the contract's break to a scratch copy and runs both.
import prove_signals as ps  # noqa: E402

EMIT = '''SPANS = []


def work():
    SPANS.append("op")
    return 1
'''
REAL_AND_FAKE = '''import emit


def test_real():
    """The work call records one span, so a missing span fails this test."""
    emit.SPANS.clear()
    emit.work()
    assert emit.SPANS == ["op"]


def test_fake():
    """This test claims to prove traces but asserts nothing about them at all."""
    emit.work()
    assert True
'''
BREAK = '\n[[signals.traces.breaks]]\nfile = "emit.py"\nold = """    SPANS.append(\\"op\\")\\n"""\nnew = ""\n'
PYTEST = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"]


def _proof_repo(tmp_path, tests=("tests/test_s.py::test_real",), extra=BREAK, test_body=REAL_AND_FAKE):
    (tmp_path / "tests").mkdir(exist_ok=True)
    (tmp_path / "tests" / "test_s.py").write_text(test_body)
    (tmp_path / "emit.py").write_text(EMIT)
    (tmp_path / "conftest.py").write_text("import sys, pathlib\nsys.path.insert(0, str(pathlib.Path(__file__).parent))\n")
    names = ", ".join(f'"{t}"' for t in tests)
    (tmp_path / "otel-contract.toml").write_text(f'[repo]\nname = "x"\n[signals.traces]\ntests = [{names}]\n{extra}')
    return tmp_path


def test_a_test_that_watches_the_signal_is_proven(tmp_path):
    """A test that checks the emitted span fails when the span is removed, so it is recorded as proven."""
    problems, proofs, _ = ps.prove(_proof_repo(tmp_path), PYTEST)
    assert problems == [] and proofs["traces"]["tests/test_s.py::test_real"] == ["traces break 1 (emit.py)"]


def test_an_assert_true_test_named_as_proof_is_caught(tmp_path):
    """A test that asserts nothing still passes with the signal broken, so it is reported as not proving the signal."""
    repo = _proof_repo(tmp_path, tests=("tests/test_s.py::test_real", "tests/test_s.py::test_fake"))
    problems, proofs, report = ps.prove(repo, PYTEST)
    assert proofs["traces"]["tests/test_s.py::test_fake"] == []
    assert problems == ["[signals.traces] tests/test_s.py::test_fake still passes with every break of traces applied: it does not prove the signal"]
    assert any("test_fake` | ❌ never failed" in line for line in report)


def test_a_break_in_a_test_file_is_refused(tmp_path):
    """A break must change the code that emits the signal; one aimed at a test file is refused, so a test cannot be made to fail on purpose."""
    extra = '\n[[signals.traces.breaks]]\nfile = "tests/test_s.py"\nold = "assert True"\nnew = "assert False"\n'
    problems, _, _ = ps.prove(_proof_repo(tmp_path, tests=("tests/test_s.py::test_fake",), extra=extra), PYTEST)
    assert any("never a test file" in p for p in problems)


def test_a_signal_without_breaks_fails(tmp_path):
    """A signal that names tests but no break cannot show its tests watch it, so it fails."""
    problems, _, _ = ps.prove(_proof_repo(tmp_path, extra=""), PYTEST)
    assert any("has no [[signals.traces.breaks]]" in p for p in problems)


def test_a_break_whose_text_moved_fails(tmp_path):
    """A break whose `old` text is no longer in the file fails, so a stale break cannot pass silently."""
    problems, _, _ = ps.prove(_proof_repo(tmp_path, extra=BREAK.replace("SPANS.append", "SPANS.extend")), PYTEST)
    assert any("must appear exactly once" in p for p in problems)


def test_a_break_that_stops_the_tests_from_running_proves_nothing(tmp_path):
    """A break that makes the module fail to import fails every test for the wrong reason, so it is rejected, not counted as proof."""
    extra = '\n[[signals.traces.breaks]]\nfile = "emit.py"\nold = "SPANS = []"\nnew = "SPANS = ["\n'
    problems, proofs, _ = ps.prove(_proof_repo(tmp_path, extra=extra), PYTEST)
    assert any("could not even be collected" in p for p in problems)
    assert proofs["traces"]["tests/test_s.py::test_real"] == []


def test_a_named_test_that_fails_unbroken_proves_nothing(tmp_path):
    """A named test that already fails without any break would also fail with one, so it is reported instead of counted."""
    body = REAL_AND_FAKE.replace('assert emit.SPANS == ["op"]', 'assert emit.SPANS == ["other"]')
    problems, _, _ = ps.prove(_proof_repo(tmp_path, test_body=body), PYTEST)
    assert any("does not pass unbroken" in p for p in problems)


def test_a_non_pytest_runner_is_refused_not_passed(tmp_path):
    """A test command that is not pytest cannot be proven yet, so the proof fails closed instead of passing."""
    problems, _, _ = ps.prove(_proof_repo(tmp_path), ["npx", "vitest", "run"])
    assert any("must run pytest" in p for p in problems)


# ── 8. merge-gate: a fixed set of checks, not the repo's own list ────────────
import check_merge_gate as cmg  # noqa: E402

ALL_PASS = {n: {"result": "success"} for n in ("tests", *cmg.REQUIRED)}


def test_merge_gate_passes_when_every_required_check_and_the_repos_tests_passed():
    """merge-gate is green when every shared check and at least one of the repo's own jobs all passed."""
    assert cmg.problems(ALL_PASS) == []


@pytest.mark.parametrize("dropped", ["descriptions", "otel-contract", "security", "pr-summary"])
def test_merge_gate_fails_when_a_shared_check_is_left_out(dropped):
    """A repo that leaves a shared check out of merge-gate's needs fails, so no repo can quietly skip one."""
    results = {k: v for k, v in ALL_PASS.items() if k != dropped}
    assert any(f"`{dropped}` is not in this merge-gate's needs" in p for p in cmg.problems(results))


@pytest.mark.parametrize("state", ["failure", "skipped", "cancelled"])
def test_merge_gate_fails_when_any_job_did_not_pass(state):
    """A failed, skipped or cancelled job fails merge-gate."""
    assert cmg.problems({**ALL_PASS, "tests": {"result": state}}) == [f"`tests` did not pass ({state})"]


GATE_WF = textwrap.dedent("""\
    jobs:
      tests:
        runs-on: ubuntu-latest
      merge-gate:
        needs: [tests, security]
        {cond}
        runs-on: ubuntu-latest
        steps:
          - run: echo
""")


@pytest.mark.parametrize("cond", ["if: always()", "if: ${{ always() }}", "if: ${{ !cancelled() }}"])
def test_merge_gate_job_that_runs_after_a_failure_passes(cond):
    """A merge-gate job with if: always() or !cancelled() runs even when a test job failed, so it is accepted."""
    assert cmg.gate_job_problem(GATE_WF.format(cond=cond), "merge-gate") == []


@pytest.mark.parametrize("cond", ["", "if: success()", "if: github.event_name == 'pull_request'"])
def test_merge_gate_job_without_always_fails(cond):
    """A merge-gate job without if: always() fails: GitHub would skip it after a failed test, and a skipped required check counts as passed (Research Gate 66400, 66425)."""
    problems = cmg.gate_job_problem(GATE_WF.format(cond=cond), "merge-gate")
    assert problems and "needs `if: always()`" in problems[0]


def test_merge_gate_reads_only_its_own_jobs_if():
    """Another job's if: always(), or a step's if: always() inside merge-gate, does not count; only the merge-gate job's own if: is read."""
    wf = GATE_WF.format(cond="").replace("  tests:\n", "  tests:\n    if: always()\n")
    assert "if: always()" in wf and cmg.gate_job_problem(wf, "merge-gate")
    step_only = GATE_WF.format(cond="").replace("      - run: echo\n", "      - name: summary\n        if: always()\n        run: echo\n")
    assert "if: always()" in step_only and cmg.gate_job_problem(step_only, "merge-gate")


def test_merge_gate_reports_a_job_it_cannot_find():
    """If the job id is not in the workflow, merge-gate says so instead of passing unchecked."""
    assert "could not find job" in cmg.gate_job_problem(GATE_WF.format(cond="if: always()"), "gate")[0]


def test_merge_gate_checks_its_own_jobs_if_when_run_in_actions(tmp_path, monkeypatch, capsys):
    """Inside GitHub Actions, merge-gate finds its own workflow file and job and fails when the job lacks if: always()."""
    (tmp_path / ".github/workflows").mkdir(parents=True)
    (tmp_path / ".github/workflows/merge-gate.yml").write_text(GATE_WF.format(cond=""))
    monkeypatch.setenv("GITHUB_WORKSPACE", str(tmp_path))
    monkeypatch.setenv("GITHUB_WORKFLOW_REF", "Boldwright/x/.github/workflows/merge-gate.yml@refs/pull/1/merge")
    monkeypatch.setenv("GITHUB_JOB", "merge-gate")
    monkeypatch.setenv("RESULTS", json.dumps(ALL_PASS))
    assert cmg.main() == 1 and "needs `if: always()`" in capsys.readouterr().out


def test_ci_kits_own_merge_gate_runs_after_a_failure():
    """ci-kit's own merge-gate job passes its own rule: it has if: always()."""
    assert cmg.gate_job_problem((ROOT / ".github/workflows/ci.yml").read_text(), "merge-gate") == []


def test_merge_gate_fails_without_any_of_the_repos_own_tests():
    """The shared checks alone are not enough: merge-gate fails unless the repo's own test job is in needs too."""
    results = {k: v for k, v in ALL_PASS.items() if k != "tests"}
    assert any("no job of this repo's own" in p for p in cmg.problems(results))


# ── 9. pr-summary: the linked run is looked up, not believed ─────────────────

def _fetcher(runs):
    def fetch(path):
        return runs[path.rsplit("/", 1)[1]]
    return fetch


def test_a_linked_run_of_this_repo_and_branch_that_passed_is_accepted():
    """A summary linking a passing run of this repository on this pull request's branch is verified."""
    fetch = _fetcher({"40806015899": {"head_branch": "feat", "conclusion": "success"}})
    assert cps.run_problems([RUN], "Boldwright/n8n-platform", "feat", fetch) == []


@pytest.mark.parametrize("url, run, why", [
    ("https://github.com/Other/repo/actions/runs/1", {}, "belongs to Other/repo"),
    (RUN, {"head_branch": "main", "conclusion": "success"}, "ran on main"),
    (RUN, {"head_branch": "feat", "conclusion": "failure"}, "did not pass (failure)"),
])
def test_a_linked_run_that_is_not_this_prs_passing_run_fails(url, run, why):
    """A link to another repository's run, a run on another branch, or a failed run does not prove this pull request was tested."""
    fetch = _fetcher({url.rsplit("/", 1)[1]: run})
    out = cps.run_problems([url], "Boldwright/n8n-platform", "feat", fetch)
    assert len(out) == 1 and why in out[0]


def _jobs_fetcher(conclusion, jobs):
    def fetch(path):
        if path.endswith("/jobs?per_page=100"):
            return {"jobs": [{"name": n, "conclusion": c} for n, c in jobs.items()]}
        return {"head_branch": "feat", "status": "completed", "conclusion": conclusion}
    return fetch


def test_a_run_that_failed_only_on_the_summary_itself_proves_the_change_was_tested():
    """A run whose only failed jobs are pr-summary and merge-gate counts as tested, so the first description can link the PR's own run."""
    fetch = _jobs_fetcher("failure", {"pytest": "success", "security": "success", "pr-summary": "failure", "merge-gate": "failure"})
    assert cps.run_problems([RUN], "Boldwright/n8n-platform", "feat", fetch) == []


@pytest.mark.parametrize("jobs", [
    {"pytest": "failure", "pr-summary": "failure", "merge-gate": "failure"},
    {"pytest": "success", "security": "skipped", "pr-summary": "failure", "merge-gate": "failure"},
    {"pytest": "success", "security": "cancelled", "merge-gate": "failure"},
    {"pr-summary": "failure", "merge-gate": "failure"},
])
def test_a_run_where_any_real_check_did_not_pass_is_still_refused(jobs):
    """A failed, skipped or cancelled test or security job, or a run with no job but the summary, never counts as tested."""
    out = cps.run_problems([RUN], "Boldwright/n8n-platform", "feat", _jobs_fetcher("failure", jobs))
    assert len(out) == 1 and "did not pass" in out[0]


def test_a_cancelled_run_is_refused_even_if_its_jobs_passed():
    """A cancelled run is never accepted, even when the jobs that finished all passed."""
    fetch = _jobs_fetcher("cancelled", {"pytest": "success", "pr-summary": "failure"})
    assert "did not pass (cancelled)" in cps.run_problems([RUN], "Boldwright/n8n-platform", "feat", fetch)[0]


def test_a_run_that_cannot_be_looked_up_fails():
    """When the run cannot be looked up (no token, network error), the summary is not verified and fails."""
    def fetch(_path):
        raise RuntimeError("no GH_TOKEN")
    assert "could not be looked up" in cps.run_problems([RUN], "Boldwright/n8n-platform", "feat", fetch)[0]


def test_problems_runs_the_lookup_on_every_linked_run():
    """problems() hands the summary's run links to the lookup, so an unverified link fails the summary."""
    assert cps.problems(GOOD, verify=lambda urls: [f"checked {len(urls)}"]) == ["checked 1"]


# ── 9b. pr-summary links its own run (ci-kit #22) ────────────────────────────
# A pull request's run cannot be linked before it exists, so the check writes the link itself, and a hand-made
# link must point at a run of the current head commit.

HEAD = "a38beab3b1474fcfbf1b2bb5a4725ef9d06065cb"
THIS_RUN = "https://github.com/Boldwright/n8n-platform/actions/runs/41265926909"
NO_LINK = GOOD.replace(f"the [live run]({RUN}) shows", "the live run shows")


def test_a_linked_run_of_an_older_commit_fails():
    """A hand-made link to a run that tested an older commit does not prove the code now under review, and fails."""
    fetch = _fetcher({"40806015899": {"head_branch": "feat", "head_sha": "4b9aee3" + "0" * 33, "conclusion": "success"}})
    out = cps.run_problems([RUN], "Boldwright/n8n-platform", "feat", fetch, head_sha=HEAD)
    assert len(out) == 1 and "tested commit 4b9aee3, not this pull request's head a38beab" in out[0]


def test_a_linked_run_of_the_head_commit_passes():
    """A hand-made link to a passing run of the pull request's current head commit is accepted."""
    fetch = _fetcher({"40806015899": {"head_branch": "feat", "head_sha": HEAD, "conclusion": "success"}})
    assert cps.run_problems([RUN], "Boldwright/n8n-platform", "feat", fetch, head_sha=HEAD) == []


def test_the_run_doing_the_check_is_accepted_without_a_lookup():
    """A link to the run doing the check is accepted while it is still running; merge-gate judges its jobs in that run."""
    def fetch(_path):
        raise AssertionError("the current run must not be looked up")
    assert cps.run_problems([THIS_RUN], "Boldwright/n8n-platform", "feat", fetch, head_sha=HEAD, current_run="41265926909") == []


def test_a_summary_with_no_link_gets_this_runs_link_written_in():
    """With no run linked, the check adds one line naming this run and the head commit, and the summary then passes."""
    new = cps.with_run_link(NO_LINK, THIS_RUN, HEAD)
    assert THIS_RUN in cps.section(new, managed=True) and "`a38beab`" in new
    assert cps.problems(new) == [] and cps.problems(NO_LINK) != []


def test_the_written_line_does_not_count_against_three_sentences():
    """The line ci-kit writes is not one of the author's sentences or words, so a full three-sentence summary still passes."""
    new = cps.with_run_link(NO_LINK, THIS_RUN, HEAD)
    assert len(cps.sentences(cps.section(new))) == 3


def test_the_written_line_is_rewritten_for_a_new_head_and_kept_for_the_same_run():
    """After a new push the line names the new run and commit; the same run on the same commit leaves the description alone."""
    first = cps.with_run_link(NO_LINK, THIS_RUN, HEAD)
    assert cps.with_run_link(first, THIS_RUN, HEAD) == first
    second = cps.with_run_link(first, THIS_RUN.replace("909", "999"), "f" * 40)
    assert "`fffffff`" in second and "`a38beab`" not in second and second.count("ci-kit:run -->") == 2


def test_a_new_run_on_the_same_head_relinks_itself_when_the_linked_run_was_cancelled():
    """A description edit or a lost runner starts a new run on the same commit and cancels the linked one; the new run links itself, so the summary never stays pinned to a cancelled run (ci-kit #129)."""
    cancelled = THIS_RUN.replace("909", "999")
    pinned = cps.with_run_link(NO_LINK, cancelled, HEAD)
    relinked = cps.with_run_link(pinned, THIS_RUN, HEAD)
    assert f"({THIS_RUN})" in relinked and f"({cancelled})" not in relinked
    assert "`a38beab`" in relinked and relinked.count("ci-kit:run -->") == 2
    assert cps.run_problems([THIS_RUN], "Boldwright/n8n-platform", "feat",
                            lambda _p: {}, head_sha=HEAD, current_run="41265926909") == []


def test_a_hand_made_link_is_left_for_the_lookup_to_judge():
    """When the author linked a run, ci-kit writes nothing; the lookup then checks that run tested the head commit."""
    assert cps.with_run_link(GOOD, THIS_RUN, HEAD) == GOOD


def test_the_link_is_written_through_the_api_and_a_refused_write_is_only_a_notice():
    """In CI the new description is sent to the pull request; without permission to write it, the check says how to give it and checks the description as it was."""
    calls, notes = [], []
    out = cps.link_this_run(NO_LINK, "Boldwright/n8n-platform", 74, HEAD, "41265926909", notes,
                            patch=lambda path, data: calls.append((path, data)))
    assert calls and calls[0][0] == "repos/Boldwright/n8n-platform/pulls/74" and calls[0][1]["body"] == out != NO_LINK
    notes = []

    def refused(_path, _data):
        raise PermissionError("403")
    assert cps.link_this_run(NO_LINK, "Boldwright/n8n-platform", 74, HEAD, "41265926909", notes, patch=refused) == NO_LINK
    assert "pull-requests: write" in notes[0]


def test_a_pull_request_run_writes_its_own_link(tmp_path, monkeypatch):
    """Run as the action runs it, on a pull request whose summary links no run, the check sends the description with this run linked."""
    ev = tmp_path / "event.json"
    ev.write_text(json.dumps({"pull_request": {"number": 74, "body": NO_LINK, "head": {"ref": "feat", "sha": HEAD}}}))
    for k, v in {"GITHUB_EVENT_PATH": str(ev), "GITHUB_REPOSITORY": "Boldwright/n8n-platform", "GITHUB_RUN_ID": "41265926909"}.items():
        monkeypatch.setenv(k, v)
    sent = []
    monkeypatch.setattr(cps, "github_patch", lambda path, data: sent.append((path, data["body"])))
    monkeypatch.setattr(cps, "github_fetch", lambda path: {})
    cps.main([])
    assert sent and sent[0][0] == "repos/Boldwright/n8n-platform/pulls/74" and "actions/runs/41265926909" in sent[0][1]


def test_ci_kit_gives_its_pr_summary_job_permission_to_write_the_link():
    """ci-kit's own pr-summary job may edit the pull request, so its run link is written rather than left for an author."""
    jobs = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text())["jobs"]
    assert jobs["pr-summary"]["permissions"].get("pull-requests") == "write"


# ── 10. security wiring: what the audit found, closed in the action ──────────

def _step(prefix):
    act = yaml.safe_load(ACTION.read_text())
    [st] = [s for s in act["runs"]["steps"] if s.get("name", "").startswith(prefix)]
    return st


def test_gitleaks_uses_ci_kits_rules_and_ignores_inline_allows():
    """gitleaks runs with ci-kit's config and ignores inline gitleaks:allow, so a repo cannot redefine what counts as a leak."""
    run = _step("Secrets: gitleaks")["run"]
    assert '--config "$KIT/gitleaks.toml"' in run and "--ignore-gitleaks-allow" in run
    assert '--gitleaks-ignore-path "$ignore"' in run and 'ignore="$KIT/gitleaks.ignore-none"' in run
    assert (ROOT / "gitleaks.ignore-none").read_text() == ""


def _ignore_check(tmp_path, text):
    run = _step("Secrets: gitleaks")["run"]
    code = run.split("python - <<'PY'\n", 1)[1].split("\nPY\n", 1)[0]
    import subprocess
    (tmp_path / ".gitleaksignore").write_text(text)
    return subprocess.run([sys.executable, "-c", code], cwd=tmp_path, capture_output=True, text=True)


def _in_days(n):
    import datetime
    return (datetime.date.today() + datetime.timedelta(days=n)).isoformat()


def test_a_gitleaks_ignore_entry_needs_a_reason(tmp_path):
    """The .gitleaksignore check accepts an entry with a reason of five or more words and an expiry on the line above, and rejects one with none or a token two-word comment."""
    ok = f"# fake JWT in a test that proves secrets are redacted, expires {_in_days(90)}\nabc:tests/t.py:jwt:1\n"
    assert _ignore_check(tmp_path, ok).returncode == 0
    assert _ignore_check(tmp_path, "abc:tests/t.py:jwt:1\n").returncode == 1
    assert _ignore_check(tmp_path, f"# ok fine expires {_in_days(90)}\nabc:tests/t.py:jwt:1\n").returncode == 1


def test_a_gitleaks_ignore_entry_needs_an_expiry(tmp_path):
    """An ignore entry with a good reason but no 'expires YYYY-MM-DD' fails, so no exception is permanent (FSE 2025 suppressions study, Research Gate 66428)."""
    r = _ignore_check(tmp_path, "# fake JWT in a test that proves secrets are redacted\nabc:tests/t.py:jwt:1\n")
    assert r.returncode == 1 and "no 'expires YYYY-MM-DD'" in r.stdout


def test_an_expired_gitleaks_ignore_entry_fails(tmp_path):
    """An ignore entry past its expiry date fails until someone re-reads it and renews or removes it."""
    r = _ignore_check(tmp_path, f"# fake JWT in a test that proves secrets are redacted, expires {_in_days(-1)}\nabc:tests/t.py:jwt:1\n")
    assert r.returncode == 1 and "expired" in r.stdout


def test_a_gitleaks_ignore_expiry_more_than_a_year_out_fails(tmp_path):
    """An expiry more than a year out fails, so an exception cannot be made effectively permanent with a far date."""
    r = _ignore_check(tmp_path, f"# fake JWT in a test that proves secrets are redacted, expires {_in_days(400)}\nabc:tests/t.py:jwt:1\n")
    assert r.returncode == 1 and "more than a year out" in r.stdout


def test_the_named_semgrep_packs_always_run_and_block():
    """The free Semgrep packs run after the platform scan on every repo with --error, so blocking does not depend on web settings."""
    run = _step("Code + Supply Chain: Semgrep")["run"]
    packs = (ROOT / "scripts" / "semgrep_packs.sh").read_text()
    assert '"$sg" scan "${cfg[@]}" "${ex[@]}" --metrics=off --error \\' in packs
    assert run.rstrip().endswith('else\n  bash "$KIT/scripts/semgrep_packs.sh"\nfi')
    assert run.index('"$sg" ci --no-suppress-errors') < run.index('bash "$KIT/scripts/semgrep_packs.sh"')


def test_a_pull_request_without_the_semgrep_token_fails():
    """A pull request run without SEMGREP_APP_TOKEN fails instead of quietly losing the supply-chain scan."""
    run = _step("Code + Supply Chain: Semgrep")["run"]
    assert 'elif [ -n "${GITHUB_BASE_REF:-}" ]; then' in run and "SEMGREP_APP_TOKEN is not set on this pull request" in run


def test_bandit_finds_python_files_without_a_pipe_that_can_die():
    """Bandit's 'any Python files?' test does not pipe into grep -q, which skipped the scan on long file lists."""
    run = _step("Code: Bandit")["run"]
    assert "if [ -n \"$(git ls-files '*.py')\" ]; then" in run and "grep -q" not in run.split("#")[0]


def test_dependencies_declared_in_pyproject_are_audited_and_unaudited_lockfiles_fail():
    """pyproject.toml dependencies are audited, and uv, poetry, Pipfile, yarn or pnpm lockfiles fail instead of passing unread."""
    run = _step("Dependencies: every requirements file")["run"]
    assert '"$RUNNER_TEMP/scan/bin/pip-audit" --progress-spinner off "$d"' in run
    assert "*uv.lock" in run and "*yarn.lock" in run and "exit 1" in run
    assert "cmp -s \"$f\" \"$KIT/requirements-semgrep.txt\"" in run


def test_composite_actions_are_checked_for_sha_pins():
    """The CI step also checks composite action.yml files for actions pinned to a full commit SHA, which zizmor does not read."""
    run = _step("CI itself: zizmor")["run"]
    assert '"*action.yml", "*action.yaml"' in run and "@[0-9a-f]{40}$" in run


def test_signal_proofs_keep_the_repos_python():
    """setup-python is skipped for signal-proofs and capture, so both run with the repo's own Python and installed packages."""
    act = yaml.safe_load(ACTION.read_text())
    setup = [s for s in act["runs"]["steps"] if s.get("uses", "").startswith("actions/setup-python")][0]
    assert setup["if"] == "inputs.check != 'signal-proofs' && inputs.check != 'capture'"


def test_otel_contract_reads_the_signal_proof():
    """otel-contract downloads the signal proof by pattern and passes it to the checker, which fails if it is missing."""
    act = yaml.safe_load(ACTION.read_text())
    dl = [s for s in act["runs"]["steps"] if s.get("name") == "Signal proof from this run's test job"][0]
    assert dl["with"]["pattern"] == "signal-proofs"
    assert '--proofs "$RUNNER_TEMP/proofs/signal-proofs.json"' in _step("Contract met;")["run"]


# ── 9. OTel exemptions: dated, reasoned, each tracked by a GitHub issue ─────
# Thor 2026-10-29: a signal not built yet may be exempted for at most 14 days, printed first on the
# run page, and every exemption opens an issue to fix it in a later PR.

TODAY = occ.datetime.date(2026, 10, 29)
REASON = "traces are built in plan 38885bef subtask 6, not merged yet"


def _exempt(signal="traces", expires="2026-11-12", reason=REASON):
    return f'[[exemptions]]\nsignal = "{signal}"\nreason = "{reason}"\nexpires = {expires}\n'


class _Tracker:
    """Stands in for GitHub: records each call and answers with the issue state it was given."""
    def __init__(self, state="open", created=False, fail=False):
        self.calls, self.state, self.created, self.fail = [], state, created, fail

    def __call__(self, signal, e):
        self.calls.append((signal, e["expires"]))
        if self.fail:
            raise PermissionError("Resource not accessible by integration")
        return {"number": 31, "state": self.state, "url": "https://github.com/o/r/issues/31", "created": self.created}


def test_an_exempted_unbuilt_signal_passes_and_is_reported_first_with_its_issue(tmp_path):
    """A signal with no tests passes while a valid exemption covers it, and the run page lists the exemption and its issue before anything else."""
    repo = _repo(tmp_path, _contract(drop=("traces",)) + '[signals.traces]\ntests = []\n' + _exempt())
    tracker = _Tracker(created=True)
    problems, report = occ.check(repo, *_evidence(repo, skip=("test_trace",)), tracker=tracker, today=TODAY)
    assert problems == []
    assert report[0].startswith("## ⚠️ Exempted signals")
    row = next(l for l in report if l.startswith("| traces |"))
    assert "#31" in row and "opened by this run" in row and REASON in row
    assert tracker.calls == [("traces", occ.datetime.date(2026, 11, 12))]


def test_the_same_signal_without_an_exemption_still_fails(tmp_path):
    """Without the exemption entry, the unbuilt signal fails the contract as before."""
    repo = _repo(tmp_path, _contract(drop=("traces",)) + '[signals.traces]\ntests = []\n')
    problems, _ = occ.check(repo, *_evidence(repo, skip=("test_trace",)), tracker=_Tracker(), today=TODAY)
    assert any(p.startswith("[signals.traces] names no test") for p in problems)


def test_an_exemption_covers_only_its_own_signal(tmp_path):
    """Exempting traces does not hide a problem in metrics."""
    repo = _repo(tmp_path, _contract(drop=("traces", "metrics")) + '[signals.traces]\ntests = []\n[signals.metrics]\ntests = []\n' + _exempt())
    problems, _ = occ.check(repo, *_evidence(repo, skip=("test_trace", "test_metric")), tracker=_Tracker(), today=TODAY)
    assert any(p.startswith("[signals.metrics]") for p in problems)
    assert not any(p.startswith("[signals.traces]") for p in problems)


def test_an_exempted_collector_covers_the_missing_collector_config(tmp_path):
    """A collector exemption covers a missing Collector config and nothing else."""
    body = _contract().replace('config = "otel-collector.yaml"', 'config = "observability/missing.yaml"') + _exempt("collector")
    repo = _repo(tmp_path, body)
    assert occ.check(repo, *_evidence(repo), tracker=_Tracker(), today=TODAY)[0] == []
    (tmp_path / "b").mkdir()
    repo2 = _repo(tmp_path / "b", body.replace(_exempt("collector"), ""))
    assert any(p.startswith("[collector]") for p in occ.check(repo2, *_evidence(repo2), tracker=_Tracker(), today=TODAY)[0])


@pytest.mark.parametrize("expires,why", [("2026-10-28", "expired 2026-10-28"), ("2026-11-13", "more than 14 days out")])
def test_an_expired_or_far_off_exemption_fails(tmp_path, expires, why):
    """An exemption past its date, or dated more than 14 days out, fails instead of hiding the signal."""
    repo = _repo(tmp_path, _contract(drop=("traces",)) + '[signals.traces]\ntests = []\n' + _exempt(expires=expires))
    problems, _ = occ.check(repo, *_evidence(repo, skip=("test_trace",)), tracker=_Tracker(), today=TODAY)
    assert any(why in p for p in problems)
    assert any(p.startswith("[signals.traces] names no test") for p in problems)


@pytest.mark.parametrize("entry,why", [
    (_exempt(reason="later"), "8+ words"),
    (_exempt(signal="vibes"), "signal must be one of"),
    ('[[exemptions]]\nsignal = "traces"\nreason = "' + REASON + '"\nexpires = "soon"\n', "TOML date"),
])
def test_an_exemption_without_a_reason_known_signal_or_date_fails(tmp_path, entry, why):
    """An exemption needs a known signal, a reason of 8+ words and a real expiry date."""
    repo = _repo(tmp_path, _contract(drop=("traces",)) + '[signals.traces]\ntests = []\n' + entry)
    problems, _ = occ.check(repo, *_evidence(repo, skip=("test_trace",)), tracker=_Tracker(), today=TODAY)
    assert any(why in p for p in problems)


def test_an_exemption_whose_issue_was_closed_fails(tmp_path):
    """Closing the tracking issue while the exemption is still in the file fails: the fix is claimed but not proven."""
    repo = _repo(tmp_path, _contract(drop=("traces",)) + '[signals.traces]\ntests = []\n' + _exempt())
    problems, _ = occ.check(repo, *_evidence(repo, skip=("test_trace",)), tracker=_Tracker(state="closed"), today=TODAY)
    assert any("issue #31 is closed" in p for p in problems)


@pytest.mark.parametrize("tracker", [None, _Tracker(fail=True)])
def test_an_exemption_that_cannot_get_an_issue_fails(tmp_path, tracker):
    """With no token, or a token without issues: write, the exemption is untracked and fails."""
    repo = _repo(tmp_path, _contract(drop=("traces",)) + '[signals.traces]\ntests = []\n' + _exempt())
    problems, _ = occ.check(repo, *_evidence(repo, skip=("test_trace",)), tracker=tracker, today=TODAY)
    why = "no issue tracker" if tracker is None else "could not be found or opened"
    assert any(why in p and p.startswith("[[exemptions]] traces") for p in problems)


def test_the_action_gives_otel_contract_a_token_for_exemption_issues():
    """The otel-contract step passes the job token so exemptions can find or open their issue."""
    step = ACTION.read_text().split("Contract met; every named test passed")[1].split("- name:")[0]
    assert "GH_TOKEN: ${{ inputs.github-token }}" in step


# ── 10. PR report: every section, with telemetry, storage and speed ─────────
# Rules process_pr_report_confidence_safety_impact_perf and process_otel_required_all_code.

REPORT = """
## Why the tests are enough
Each guard has a described test, and the mutation run breaks every guard once and sees it fail.

## The change
The reference list is built from the evidence in draft order instead of the search engine's list.

## Safety
Blast radius is one engine output field; nothing deploys on merge and rollback is the previous version.

## Impacted services
service.name research-gate (namespace n8n) from otel-contract.toml; live traces cannot answer yet.

## Performance and accuracy
| Measure | Before | After | Delta |
|---|---|---|---|
| Format Final Response p50 | 3.1 ms | 3.2 ms | +0.1 ms |

## OpenTelemetry
A span per run with counts for citations, cited sources and evidence items, plus a log line per mismatch.

## Storage
Each run stores about 1.2 KB more in the execution payload, with no new table and no new index.

## Not tested
- The live engine's first run after deploy, which only happens once it is published (#71).

## Why this can't happen again
The class is a missing report section; the root test and two mutations fail CI if the check stops catching it.
"""


def test_a_complete_report_passes():
    """A description with all seven report sections, a before/after/delta table and named signals passes."""
    assert cps.report_problems(GOOD + REPORT) == []


@pytest.mark.parametrize("name", cps.REPORT_SECTIONS)
def test_each_missing_report_section_fails(name):
    """Leaving out any one report section, including OpenTelemetry and Storage, fails."""
    body = re.sub(rf"## {re.escape(name)}\n.*?(?=\n## |\Z)", "", GOOD + REPORT, flags=re.S)
    assert f'no "{name}" section' in " ".join(cps.report_problems(body))


def test_an_empty_or_placeholder_section_fails():
    """A section with a few words or TODO text fails."""
    assert any('"Storage" says nothing' in p for p in cps.report_problems((GOOD + REPORT).replace(
        "Each run stores about 1.2 KB more in the execution payload, with no new table and no new index.", "None.")))
    assert any("placeholder" in p for p in cps.report_problems((GOOD + REPORT).replace(
        "Each run stores about", "TODO: each run stores about")))


def test_performance_needs_a_before_after_table_or_says_not_measured_and_why():
    """Performance and accuracy has a before/after/delta table, or says not measured with a reason."""
    no_table = re.sub(r"\| Measure.*?\+0\.1 ms \|", "It should be about as fast as it was before this change.", GOOD + REPORT, flags=re.S)
    assert any("before/after/delta table" in p for p in cps.report_problems(no_table))
    said = no_table.replace("It should be about as fast as it was before this change.",
                            "Not measured: the engine has no benchmark harness yet, issue 40 builds one.")
    assert cps.report_problems(said) == []


def test_opentelemetry_must_name_a_signal_or_say_not_measured_and_why():
    """The OpenTelemetry section names traces, metrics, logs or spans, or says not measured with a reason."""
    body = (GOOD + REPORT).replace("A span per run with counts for citations, cited sources and evidence items, plus a log line per mismatch.",
                                   "We will think about observability for this engine at some later point in time.")
    assert any('"OpenTelemetry" names no signal' in p for p in cps.report_problems(body))


def test_pr_summary_runs_the_report_check():
    """pr-summary fails a description that has the summary and research but no report sections."""
    src = (ROOT / "scripts" / "check_pr_summary.py").read_text()
    assert "problems(body, verify) + report_problems(body) + research_problems(" in src


# ── 11. Tags: telemetry tag standard v1 (claude/telemetry-tag-standard-2026-10-28.md) ──

def test_a_contract_without_the_resource_signal_fails(tmp_path):
    """Every repo that runs something proves its tags: a contract without [signals.resource] fails."""
    repo = _repo(tmp_path, _contract(drop=("resource",)))
    problems, _ = occ.check(repo, *_evidence(repo, skip=("test_resource",)))
    assert any("required signal [signals.resource] is missing" in p for p in problems)


@pytest.mark.parametrize("tag", occ.REQUIRED_RESOURCE_ATTRIBUTES)
def test_each_standard_tag_must_be_declared_on_the_resource_signal(tmp_path, tag):
    """Leaving any section 1 tag (service.version, bw.owner and the rest) out of [signals.resource] attributes fails."""
    body = _contract().replace(f'"{tag}", ', "").replace(f', "{tag}"', "")
    assert f'"{tag}"' not in body
    repo = _repo(tmp_path, body)
    problems, _ = occ.check(repo, *_evidence(repo))
    assert any(p.startswith("[signals.resource] attributes is missing") and tag in p for p in problems)


def test_a_high_cardinality_metric_label_fails(tmp_path):
    """A commit SHA or run id listed as a metric attribute fails: those go on spans and logs only."""
    body = _contract().replace('[signals.metrics]\ntests = ["tests/test_t.py::test_metric"]\n',
                               '[signals.metrics]\ntests = ["tests/test_t.py::test_metric"]\nattributes = ["service.name", "vcs.ref.head.revision"]\n')
    assert "vcs.ref.head.revision" in body.split("[signals.metrics]")[1].split("[signals.")[0]
    repo = _repo(tmp_path, body)
    problems, _ = occ.check(repo, *_evidence(repo))
    assert any("high-cardinality" in p and "vcs.ref.head.revision" in p for p in problems)


GOOD_TF = '''
resource "google_cloud_run_v2_service" "web" {
  name = "web"
  labels = {
    service    = "syn-site"
    env        = "prod"
    namespace  = "customer-websites"
    owner      = "thor"
    managed-by = "terraform"
    tenant     = "syn-trades-001"
    cost-center = "customer-websites"
  }
  template { containers { image = "x" } }
}
resource "google_project_iam_member" "ci" { role = "roles/viewer" }
'''


def test_terraform_resources_with_every_standard_label_pass(tmp_path):
    """A labelable Google Cloud resource carrying service, env, namespace, owner, managed-by, tenant and cost-center passes; a resource that takes no labels is not checked."""
    (tmp_path / "main.tf").write_text(GOOD_TF)
    assert occ.label_problems(tmp_path) == []


@pytest.mark.parametrize("label", occ.REQUIRED_LABELS)
def test_a_terraform_resource_missing_a_standard_label_fails(tmp_path, label):
    """Dropping any one section 4 label from a Cloud Run service fails, so Google's own metrics still join our telemetry."""
    tf = re.sub(rf"^\s*{re.escape(label)}\s*=.*\n", "", GOOD_TF, count=1, flags=re.M)
    assert tf != GOOD_TF
    (tmp_path / "main.tf").write_text(tf)
    assert any(f"missing label(s) {label}" in p or (label in p and "missing" in p) for p in occ.label_problems(tmp_path))


BRACE_IN_STRING_TF = '''resource "google_storage_bucket" "b" {
  name = "x"
  description = "opens {{{ three times, never closes"
  website {
    not_found_page = "404 }.html"   # a } in a comment too
  }
  labels = {
    service     = "a"
    env         = "prod"
    namespace   = "n"
    owner       = "thor"
    managed-by  = "terraform"
    tenant      = "shared"
    cost-center = "platform"
  }
}
'''


def test_a_closing_brace_inside_a_string_or_comment_does_not_end_the_resource(tmp_path):
    """A } inside a quoted value or a comment is not the end of the resource, so labels written after it are still read (ci-kit #46)."""
    (tmp_path / "main.tf").write_text(BRACE_IN_STRING_TF)
    assert occ.label_problems(tmp_path) == []


def test_a_brace_in_a_string_cannot_hide_an_iam_grant(tmp_path):
    """A } inside a string before the role does not cut the grant out of the IAM check, which would fail open (ci-kit #46)."""
    tf = ('resource "google_project_iam_member" "x" {\n  project = "p"\n  condition { title = "until }" expression = "true" }\n'
          '  role    = "roles/owner"\n  member  = "group:ops@boldwright.com"\n}\n')
    assert any("grants the basic role roles/owner" in p for p in _iam_hcl(tmp_path, tf))


def _iam_hcl(tmp_path, tf):
    (tmp_path / "iam.tf").write_text(tf)
    return occ.iam_problems(tmp_path, None)


def test_a_labelable_resource_with_no_labels_at_all_fails(tmp_path):
    """A storage bucket with no labels block fails, not just one with an incomplete block."""
    (tmp_path / "b.tf").write_text('resource "google_storage_bucket" "b" {\n  name = "b"\n}\n')
    assert any("google_storage_bucket.b is missing" in p for p in occ.label_problems(tmp_path))


def test_labels_from_a_local_are_checked_where_they_are_defined(tmp_path):
    """labels = local.labels is not flagged at the resource, since the label set lives in the local."""
    (tmp_path / "b.tf").write_text('resource "google_storage_bucket" "b" {\n  labels = local.labels\n}\n')
    assert occ.label_problems(tmp_path) == []


def test_label_problems_fail_the_contract_and_can_be_exempted(tmp_path):
    """Missing labels fail the contract, and a labels exemption with an issue covers them until it expires."""
    repo = _repo(tmp_path, _contract())
    (repo / "main.tf").write_text('resource "google_storage_bucket" "b" {\n  name = "b"\n}\n')
    assert any(p.startswith("[labels]") for p in occ.check(repo, *_evidence(repo))[0])
    (repo / "otel-contract.toml").write_text(_contract() + _exempt("labels"))
    assert occ.check(repo, *_evidence(repo), tracker=_Tracker(), today=TODAY)[0] == []


# Written out from the tag standard itself, never read from the checker, so a tag dropped from the
# checker's list cannot also drop out of these tests.
STANDARD_SECTION_1 = ["service.name", "service.version", "deployment.environment.name", "service.namespace",
                      "vcs.repository.url.full", "vcs.ref.head.revision", "bw.component.kind", "bw.owner"]
STANDARD_SECTION_4 = ["service", "env", "namespace", "owner", "managed-by", "tenant", "cost-center"]


@pytest.mark.parametrize("tag", STANDARD_SECTION_1)
def test_the_checker_requires_every_section_1_tag_of_the_standard(tmp_path, tag):
    """Each section 1 tag of the written standard, service.version included, is required by the checker."""
    attrs = [a for a in STANDARD_SECTION_1 if a != tag]
    body = re.sub(r"attributes = \[.*?\]\n", f"attributes = {json.dumps(attrs)}\n", _contract())
    repo = _repo(tmp_path, body)
    problems, _ = occ.check(repo, *_evidence(repo))
    assert any(p.startswith("[signals.resource] attributes is missing") and tag in p for p in problems)


@pytest.mark.parametrize("label", STANDARD_SECTION_4)
def test_the_checker_requires_every_section_4_label_of_the_standard(tmp_path, label):
    """Each section 4 label of the written standard, owner included, is required on Google Cloud resources."""
    tf = re.sub(rf"^\s*{re.escape(label)}\s*=.*\n", "", GOOD_TF, count=1, flags=re.M)
    assert tf != GOOD_TF
    (tmp_path / "main.tf").write_text(tf)
    assert any(label in p.split("missing label(s)", 1)[-1] for p in occ.label_problems(tmp_path))


STD_LABELS = '{\n    service = "s"\n    env = "prod"\n    namespace = "n8n"\n    owner = "thor"\n    managed-by = "terraform"\n    tenant = "shared"\n    cost-center = "platform"\n  }'


def test_cloud_sql_labels_are_read_from_settings_user_labels(tmp_path):
    """A Cloud SQL instance carries its labels in settings.user_labels, and they count there."""
    (tmp_path / "s.tf").write_text(f'resource "google_sql_database_instance" "p" {{\n  settings {{\n    tier = "x"\n    user_labels = {STD_LABELS}\n  }}\n}}\n')
    assert occ.label_problems(tmp_path) == []


def test_labels_inside_a_nested_block_are_not_resource_labels(tmp_path):
    """An uptime check's monitored_resource labels name the target, not the check, so the check still needs user_labels."""
    (tmp_path / "u.tf").write_text(f'resource "google_monitoring_uptime_check_config" "e" {{\n  monitored_resource {{\n    type = "uptime_url"\n    labels = {STD_LABELS}\n  }}\n}}\n')
    assert any("google_monitoring_uptime_check_config.e is missing" in p for p in occ.label_problems(tmp_path))
    (tmp_path / "u.tf").write_text(f'resource "google_monitoring_uptime_check_config" "e" {{\n  user_labels = {STD_LABELS}\n  monitored_resource {{\n    labels = {{ host = "h" }}\n  }}\n}}\n')
    assert occ.label_problems(tmp_path) == []


def test_a_notification_channels_config_labels_do_not_count_as_resource_labels(tmp_path):
    """A notification channel's labels block is channel config (an email address); only user_labels count."""
    (tmp_path / "c.tf").write_text(f'resource "google_monitoring_notification_channel" "t" {{\n  type = "email"\n  labels = {STD_LABELS}\n}}\n')
    assert any("google_monitoring_notification_channel.t is missing" in p for p in occ.label_problems(tmp_path))


def test_the_pr_template_has_every_report_section_the_check_requires():
    """The PR template carries every required report section, so a description filled in from it passes the section check."""
    tpl = (ROOT / ".github" / "pull_request_template.md").read_text()
    found = cps.report_sections(tpl)
    assert set(found) == set(cps.REPORT_SECTIONS)
    filled = re.sub(r"<!--.*?-->", "Filled in with eight or more plain words about traces and a test, not measured because no benchmark exists yet.\n"
                    "| Measure | Before | After | Delta |\n|---|---|---|---|\n| run | 1 s | 1 s | 0 s |", tpl, flags=re.S)
    assert cps.report_problems(filled) == []


def test_numbered_report_headings_are_read_by_name():
    """A heading like "### 3. Safety (blast radius...)" counts as the Safety section."""
    assert "Safety" in cps.report_sections("### 3. Safety (blast radius)\nwords here\n")


PROVIDER_STD = 'provider "google" {\n  project = "p"\n  default_labels = {\n    service = "s"\n    env = "prod"\n    namespace = "n8n"\n    owner = "thor"\n    managed-by = "terraform"\n    tenant = "shared"\n    cost-center = "platform"\n  }\n}\n'


def test_provider_default_labels_cover_resources_with_top_level_labels(tmp_path):
    """The google provider's default_labels count for a bucket or secret in the same module, which Google labels automatically."""
    (tmp_path / "versions.tf").write_text(PROVIDER_STD)
    (tmp_path / "b.tf").write_text('resource "google_storage_bucket" "b" {\n  name = "b"\n}\nresource "google_secret_manager_secret" "s" {\n  labels = { purpose = "x" }\n}\n')
    assert occ.label_problems(tmp_path) == []


def test_provider_default_labels_do_not_cover_sql_or_monitoring_user_labels(tmp_path):
    """Cloud SQL and monitoring resources keep labels outside top-level labels, so they still need their own (fail closed)."""
    (tmp_path / "versions.tf").write_text(PROVIDER_STD)
    (tmp_path / "s.tf").write_text('resource "google_sql_database_instance" "p" {\n  settings {\n    tier = "x"\n  }\n}\n')
    assert any("google_sql_database_instance.p is missing" in p for p in occ.label_problems(tmp_path))


def test_provider_default_labels_reach_only_their_own_module(tmp_path):
    """default_labels in one Terraform directory do not label resources in another."""
    (tmp_path / "a").mkdir(); (tmp_path / "b").mkdir()
    (tmp_path / "a" / "versions.tf").write_text(PROVIDER_STD)
    (tmp_path / "b" / "x.tf").write_text('resource "google_storage_bucket" "b" {\n  name = "b"\n}\n')
    assert any("google_storage_bucket.b is missing" in p for p in occ.label_problems(tmp_path))


class _FakeGitHub:
    """An in-memory issues API for github_tracker. `race` makes another run open the same issue
    between our list and our create, the way two concurrent CI runs did on 2026-10-29."""
    def __init__(self, issues=(), race=False):
        self.issues, self.race, self.calls = [dict(i) for i in issues], race, []

    def urlopen(self, req, timeout):
        method, url = req.get_method(), req.full_url
        self.calls.append((method, url))
        body = json.loads(req.data) if req.data else None
        if method == "GET":
            data = self.issues
        elif method == "POST":
            if self.race:
                self.race = False
                self.issues.append({"number": 50, "state": "open", "html_url": "u50", "body": body["body"]})
            n = max([i["number"] for i in self.issues] + [99]) + 1
            self.issues.append({"number": n, "state": "open", "html_url": f"u{n}", "body": body["body"]})
            data = self.issues[-1]
        else:  # PATCH
            n = int(url.rsplit("/", 1)[1])
            issue = next(i for i in self.issues if i["number"] == n)
            issue.update(body)
            data = issue

        class Resp:
            def __enter__(s): return s
            def __exit__(s, *a): return False
            def read(s): return json.dumps(data).encode()
        return Resp()


def _tracker_with(monkeypatch, gh):
    monkeypatch.setattr(occ.urllib.request, "urlopen", gh.urlopen)
    monkeypatch.setattr(occ.json, "load", lambda r: json.loads(r.read()))
    return occ.github_tracker("o/r", "tok")


EX = {"signal": "traces", "reason": REASON, "expires": occ.datetime.date(2026, 11, 12)}


def test_the_tracker_uses_the_lowest_open_issue_even_when_closed_duplicates_exist(monkeypatch):
    """With a closed duplicate and two open copies, the lowest-numbered open issue owns the exemption and nothing new is opened."""
    m = occ.exemption_marker("traces")
    gh = _FakeGitHub([{"number": 49, "state": "closed", "html_url": "u49", "body": m},
                      {"number": 37, "state": "open", "html_url": "u37", "body": m},
                      {"number": 33, "state": "open", "html_url": "u33", "body": m}])
    t = _tracker_with(monkeypatch, gh)("traces", EX)
    assert (t["number"], t["state"], t["created"]) == (33, "open", False)
    assert not [c for c in gh.calls if c[0] != "GET"]


def test_the_tracker_reports_closed_when_every_matching_issue_is_closed(monkeypatch):
    """When every issue for the exemption is closed, the tracker returns a closed one so the check fails."""
    m = occ.exemption_marker("traces")
    gh = _FakeGitHub([{"number": 33, "state": "closed", "html_url": "u33", "body": m}])
    assert _tracker_with(monkeypatch, gh)("traces", EX)["state"] == "closed"


def test_two_concurrent_runs_end_with_one_open_issue(monkeypatch):
    """If another run opens the same issue at the same moment, ours is closed as its duplicate and loses the marker, leaving one open issue."""
    m = occ.exemption_marker("traces")
    gh = _FakeGitHub(race=True)
    t = _tracker_with(monkeypatch, gh)("traces", EX)
    assert t["number"] == 50 and t["created"] is False
    still_open = [i for i in gh.issues if i["state"] == "open" and m in i["body"]]
    assert [i["number"] for i in still_open] == [50]
    closed = next(i for i in gh.issues if i["number"] != 50)
    assert closed["state"] == "closed" and m not in closed["body"] and "Duplicate of #50" in closed["body"]


def test_the_tracker_opens_one_issue_with_the_marker_when_none_exists(monkeypatch):
    """With no issue yet, one is opened carrying the marker and the later-PR instruction, and a second call reuses it."""
    gh = _FakeGitHub()
    tracker = _tracker_with(monkeypatch, gh)
    first, second = tracker("traces", EX), tracker("traces", EX)
    assert first["created"] is True and second["number"] == first["number"] and second["created"] is False
    assert [c[0] for c in gh.calls].count("POST") == 1
    assert occ.exemption_marker("traces") in gh.issues[0]["body"] and "later PR" in gh.issues[0]["body"]


def test_secret_canaries_plant_the_same_token_shaped_key_every_run(tmp_path):
    """Secret canaries plant a fixed ghp_ key per canary, never a fresh random one, so gitleaks cannot miss them by chance (ci-kit #9)."""
    import subprocess
    planted = []
    for _ in range(2):
        for name in ("secret", "secret-inline-allow"):
            subprocess.run(["bash", str(ROOT / "scripts" / "plant_canary.sh"), name], cwd=tmp_path, check=True)
            planted.append((name, (tmp_path / "canary_config.py").read_text()))
    assert planted[:2] == planted[2:], "the planted key changed between runs"
    keys = [re.search(r'"(ghp_[0-9A-Za-z]{36})"', text).group(1) for _, text in planted[:2]]
    assert keys[0] != keys[1]
    assert planted[1][1].rstrip().endswith("# gitleaks:allow")


# ── Diagnosability (2026-10-30, design doc claude/ci-kit-diagnosability-design-2026-10-30.md) ────────────────────────
# Written out from the design doc, never read from the checker, so a requirement dropped from the checker is caught.
DESIGN_REQUIREMENTS = ["D1", "D2", "D3", "D4", "D5", "D6", "D7"]
DESIGN_METRIC_BANS = ["bw.tenant.id", "bw.client", "trace_id", "span_id", "trace.id", "span.id"]


def test_a_runtime_repo_without_a_diagnosability_signal_fails(tmp_path):
    """Every repo that runs something must prove a failure can be traced to its host, tenant and file:line, so leaving the signal out fails."""
    body = _contract(drop=("diagnosability",))
    assert "[signals.diagnosability]" not in body
    problems, _ = occ.check(_repo(tmp_path, body))
    assert "required signal [signals.diagnosability] is missing from otel-contract.toml" in problems


def test_the_checker_knows_every_requirement_of_the_design():
    """The checker's requirement list matches D1 to D7 of the design doc exactly, so none is silently dropped or invented."""
    assert list(occ.DIAGNOSABILITY) == DESIGN_REQUIREMENTS


@pytest.mark.parametrize("req", DESIGN_REQUIREMENTS)
def test_a_requirement_with_no_test_fails(tmp_path, req):
    """Each diagnosability requirement needs at least one named test; leaving any one of D1 to D7 untested fails the contract."""
    body = _contract().replace(f'{req} = ["tests/test_t.py::test_diag"]\n', "")
    assert f"{req} = " not in body
    repo = _repo(tmp_path, body)
    problems, _ = occ.check(repo, *_evidence(repo))
    assert any(p.startswith(f"[signals.diagnosability] {req} names no test") for p in problems)


def test_a_covering_test_must_be_one_the_signal_runs_and_proves(tmp_path):
    """A requirement covered by a test that is not in the signal's tests list fails, since that test is never seen to pass or to fail under a break."""
    body = _contract().replace('D3 = ["tests/test_t.py::test_diag"]', 'D3 = ["tests/test_t.py::test_log"]')
    assert 'D3 = ["tests/test_t.py::test_log"]' in body
    repo = _repo(tmp_path, body)
    problems, _ = occ.check(repo, *_evidence(repo))
    assert any("covers.D3 names tests/test_t.py::test_log, which is not in the signal's tests" in p for p in problems)


def test_an_unknown_requirement_in_covers_fails(tmp_path):
    """A covers entry that is not one of D1 to D7 fails, so a typo cannot leave a real requirement uncovered unnoticed."""
    body = _contract().replace("[signals.diagnosability.covers]\n", '[signals.diagnosability.covers]\nD9 = ["tests/test_t.py::test_diag"]\n')
    assert "D9 = " in body
    repo = _repo(tmp_path, body)
    problems, _ = occ.check(repo, *_evidence(repo))
    assert any("covers.D9 is not a requirement" in p for p in problems)


@pytest.mark.parametrize("key", DESIGN_METRIC_BANS)
def test_a_tenant_or_trace_key_on_metrics_fails(tmp_path, key):
    """D7: a tenant id or a trace or span id listed as a metric attribute fails, since at about 1,000 tenants it overruns the SDK series limit."""
    body = _contract().replace('[signals.metrics]\ntests = ["tests/test_t.py::test_metric"]\n',
                               f'[signals.metrics]\ntests = ["tests/test_t.py::test_metric"]\nattributes = ["service.name", "{key}"]\n')
    assert key in body.split("[signals.metrics]")[1].split("[signals.")[0]
    repo = _repo(tmp_path, body)
    problems, _ = occ.check(repo, *_evidence(repo))
    assert any("high-cardinality" in p and key in p for p in problems)


def test_a_no_runtime_repo_needs_no_diagnosability_signal(tmp_path):
    """A repo that runs nothing (ci-kit itself) owes no diagnosability proof, the same as it owes no traces."""
    (tmp_path / "otel-contract.toml").write_text('[repo]\nname = "x"\nno_runtime_reason = "only CI scripts run here, inside other jobs"\n')
    assert not any("diagnosability" in p for p in occ.check(tmp_path)[0])


def test_diagnosability_problems_can_be_exempted_while_the_signal_is_built(tmp_path):
    """A missing diagnosability signal fails, and a tracked diagnosability exemption covers it until it expires."""
    repo = _repo(tmp_path, _contract(drop=("diagnosability",)))
    assert any("diagnosability" in p for p in occ.check(repo, *_evidence(repo))[0])
    (repo / "otel-contract.toml").write_text(_contract(drop=("diagnosability",)) + _exempt("diagnosability"))
    assert occ.check(repo, *_evidence(repo), tracker=_Tracker(), today=TODAY)[0] == []


# ── Cost labels and Google Cloud label format (2026-10-30, Research Gate 68147) ─────────────────────────────────────
def _labelled(extra_line):
    tf = GOOD_TF.replace('    managed-by = "terraform"\n', f'    managed-by = "terraform"\n{extra_line}\n', 1)
    assert extra_line in tf
    return tf


@pytest.mark.parametrize("line, why", [
    ('    Team = "web"', "uppercase key"),
    ('    2fa = "on"', "key starting with a digit"),
    ('    "cost.center" = "web"', "dot in a key"),
    ('    team = "Web Team"', "uppercase and a space in a value"),
    ('    team = "' + "a" * 64 + '"', "value over 63 characters"),
])
def test_a_label_google_would_refuse_fails(tmp_path, line, why):
    """A literal label key or value Google Cloud does not accept (uppercase, spaces, dots, a leading digit, over 63 characters) fails before it reaches billing."""
    (tmp_path / "main.tf").write_text(_labelled(line))
    assert any("not a valid Google Cloud label" in p for p in occ.label_problems(tmp_path)), why


def test_an_empty_tenant_label_fails(tmp_path):
    """A tenant label with an empty value fails, since cost on that resource would belong to no client and not to the shared platform either."""
    (tmp_path / "main.tf").write_text(GOOD_TF.replace('tenant     = "syn-trades-001"', 'tenant     = ""'))
    assert any("label `tenant` is empty" in p for p in occ.label_problems(tmp_path))


def test_an_interpolated_label_value_is_not_format_checked(tmp_path):
    """A label value built from a variable (${var.env}) is checked where the variable is set, not flagged at the resource."""
    (tmp_path / "main.tf").write_text(GOOD_TF.replace('env        = "prod"', 'env        = "${var.env}"'))
    assert occ.label_problems(tmp_path) == []


def test_fields_outside_the_label_map_are_not_format_checked(tmp_path):
    """Only the label map is format-checked: a display name with capitals and spaces elsewhere in the resource is fine."""
    (tmp_path / "main.tf").write_text(GOOD_TF.replace('name = "web"', 'name = "Syn Site Web"'))
    assert 'name = "Syn Site Web"' in (tmp_path / "main.tf").read_text()
    assert occ.label_problems(tmp_path) == []


# ── RBAC: Terraform IAM (2026-10-30, plan 38885bef subtask 2 item R, Research Gate 68188) ─────────────────────────────
def _iam(tmp_path, tf, contract=None):
    (tmp_path / "iam.tf").write_text(tf)
    return occ.iam_problems(tmp_path, contract)


@pytest.mark.parametrize("role", ["roles/owner", "roles/editor", "roles/viewer"])
def test_a_basic_role_grant_fails(tmp_path, role):
    """Owner, Editor and Viewer are the basic roles Google calls highly permissive, so granting any of them in Terraform fails."""
    tf = f'resource "google_project_iam_member" "x" {{\n  project = "p"\n  role    = "{role}"\n  member  = "group:ops@boldwright.com"\n}}\n'
    assert any(f"grants the basic role {role}" in p for p in _iam(tmp_path, tf))


def test_a_scoped_predefined_role_to_a_group_passes(tmp_path):
    """A predefined, job-scoped role granted to a group is the shape the check wants, so it passes."""
    tf = 'resource "google_project_iam_member" "x" {\n  role   = "roles/logging.logWriter"\n  member = "group:ops@boldwright.com"\n}\n'
    assert _iam(tmp_path, tf) == []


@pytest.mark.parametrize("kind", ["google_project_iam_member", "google_folder_iam_binding", "google_organization_iam_member"])
@pytest.mark.parametrize("role", ["roles/iam.serviceAccountUser", "roles/iam.serviceAccountTokenCreator"])
def test_service_account_user_or_token_creator_above_the_service_account_fails(tmp_path, kind, role):
    """Service account user or token creator granted on a project, folder or organisation reaches every service account under it, so it fails."""
    tf = f'resource "{kind}" "x" {{\n  role   = "{role}"\n  member = "serviceAccount:ci@p.iam.gserviceaccount.com"\n}}\n'
    assert any(role in p and "on the one service account" in p for p in _iam(tmp_path, tf))


def test_service_account_user_on_one_service_account_passes(tmp_path):
    """The same role granted on a single service account is the narrow scope Google lists as lowest, so it passes."""
    tf = ('resource "google_service_account_iam_member" "x" {\n  service_account_id = google_service_account.run.name\n'
          '  role   = "roles/iam.serviceAccountUser"\n  member = "group:deployers@boldwright.com"\n}\n')
    assert _iam(tmp_path, tf) == []


def test_a_grant_to_an_individual_user_fails(tmp_path):
    """A role granted straight to one person fails, so access moves with group membership instead of being hand-edited per person."""
    tf = 'resource "google_storage_bucket_iam_member" "x" {\n  role   = "roles/storage.objectViewer"\n  member = "user:someone@example.com"\n}\n'
    assert any("individual user:someone@example.com" in p for p in _iam(tmp_path, tf))


def test_an_individual_grant_listed_with_a_reason_passes_and_a_bare_one_fails(tmp_path):
    """An individual grant listed in iam_individual_grants with an 8+ word reason passes; a listing without a real reason fails."""
    tf = 'resource "google_organization_iam_member" "x" {\n  role   = "roles/resourcemanager.organizationAdmin"\n  member = "user:thor@boldwright.com"\n}\n'
    ok = {"iam_individual_grants": [{"member": "user:thor@boldwright.com",
                                     "reason": "the organisation admin is a person by design and has no group above it"}]}
    assert _iam(tmp_path, tf, ok) == []
    bare = {"iam_individual_grants": [{"member": "user:thor@boldwright.com", "reason": "admin"}]}
    problems = _iam(tmp_path, tf, bare)
    assert any("reason must say in 8+ words" in p for p in problems) and any("individual user:thor" in p for p in problems)


def test_an_iam_policy_document_is_checked_too(tmp_path):
    """Bindings inside a google_iam_policy data block are grants too, so a basic role or a person there fails as well."""
    tf = ('data "google_iam_policy" "p" {\n  binding {\n    role    = "roles/editor"\n'
          '    members = ["group:a@boldwright.com", "user:b@example.com"]\n  }\n}\n')
    problems = _iam(tmp_path, tf)
    assert any("basic role roles/editor" in p for p in problems) and any("individual user:b@example.com" in p for p in problems)


def test_a_member_from_a_reference_is_not_judged(tmp_path):
    """A member taken from a resource reference (google_service_account.x.member) is not a literal person, so it is not flagged."""
    tf = 'resource "google_project_iam_member" "x" {\n  role   = "roles/logging.logWriter"\n  member = google_service_account.run.member\n}\n'
    assert _iam(tmp_path, tf) == []


def test_iam_problems_fail_the_contract_and_can_be_exempted(tmp_path):
    """IAM problems fail the contract, and a tracked iam exemption covers them until it expires."""
    repo = _repo(tmp_path, _contract())
    (repo / "iam.tf").write_text('resource "google_project_iam_member" "x" {\n  role   = "roles/owner"\n  member = "group:a@boldwright.com"\n}\n')
    assert any(p.startswith("[iam]") for p in occ.check(repo, *_evidence(repo))[0])
    (repo / "otel-contract.toml").write_text(_contract() + _exempt("iam"))
    assert occ.check(repo, *_evidence(repo), tracker=_Tracker(), today=TODAY)[0] == []


def test_the_recurrence_section_must_name_a_guard():
    """Thor 2026-11-09 (ci-kit-fork #60): a PR says why its class of issue cannot come back, naming the test, mutation, check, gate, type or constraint that fails if it does. A promise with no guard fails; a missing section fails."""
    assert not [p for p in cps.report_problems(REPORT) if "happen again" in p]
    vague = REPORT.replace("The class is a missing report section; the root test and two mutations fail CI if the "
                           "check stops catching it.", "We will be careful from now on and watch the numbers closely.")
    assert any("names no guard" in p for p in cps.report_problems(vague))
    gone = REPORT.split("## Why this can't happen again")[0]
    assert any("Why this can't happen again" in p for p in cps.report_problems(gone))


def test_a_curly_apostrophe_heading_counts():
    """'Why this can\u2019t happen again', as typed on a phone or Mac, is the same heading as the straight-apostrophe one."""
    curly = REPORT.replace("## Why this can't happen again", "## Why this can\u2019t happen again")
    assert not [p for p in cps.report_problems(curly) if "happen again" in p]
