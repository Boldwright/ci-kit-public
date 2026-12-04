"""n8n expressions (ci-kit #16): every `=` value in a workflow export parses the way n8n parses it.

Boldwright/n8n-platform PR #58 shipped a Generate node whose `={{ ... }}` held `}}` before its real end; n8n stopped
the expression there and production failed with `invalid syntax` (deploy c0915cfd). These tests hold the check to
n8n's own parser (@n8n/tournament 1.7.1, as production n8n 2.31.5 runs it), on that exact body and on the cases
around it.
"""
import json
import pathlib
import sys

import pytest
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_merge_gate as cmg  # noqa: E402
import check_n8n_expressions as cne  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "n8n"


def repo(tmp_path, *nodes, name="wf"):
    """A repo holding one workflow export, workflows/<name>.json, with these nodes."""
    (tmp_path / "workflows").mkdir(exist_ok=True)
    (tmp_path / "workflows" / f"{name}.json").write_text(json.dumps({"name": name, "nodes": list(nodes), "connections": {}}))
    return tmp_path


def setnode(*values, name="Set"):
    return {"name": name, "type": "n8n-nodes-base.set", "parameters": {"assignments": {"assignments": [
        {"name": f"v{i}", "value": v} for i, v in enumerate(values)]}}}


def verdict(value):
    """n8n's verdict on one parameter value: None when it parses."""
    return cne.n8n_verdicts([value])[0]


# ── the PR #58 break, as exported ────────────────────────────────────────────

def test_the_exact_generate_body_that_broke_production_fails():
    """The Generate jsonBody deployed as c0915cfd (n8n-platform PR #58) fails, naming the workflow, node, parameter and the offset where n8n stopped."""
    bad, files, n = cne.problems(FIX / "fail", "workflows/c0915cfd-*.json")
    assert (files, n) == (1, 1)
    [p] = bad
    assert 'workflow "BW Daily Reel (faceless, Alexandra voice)", node "Generate", parameters.jsonBody, offset 127' in p
    assert "invalid syntax" in p and "ends the expression opened at offset 1 at the `}}` at offset 127" in p


def test_the_generate_body_that_ran_before_pr_58_passes():
    """The Generate jsonBody of c6a04468, which ran in production before PR #58, passes."""
    assert cne.problems(FIX / "pass", "workflows/c6a04468-*.json") == ([], 1, 1)


def test_the_broken_body_fails_at_the_first_close_inside_its_schema_object():
    """n8n ends the c0915cfd expression at the first `}}` in its schema object literal, and the check reports exactly that spot."""
    wf = json.loads(next((FIX / "fail" / "workflows").glob("c0915cfd-*.json")).read_text())
    body = wf["nodes"][0]["parameters"]["jsonBody"]
    v = verdict(body)
    assert v["close"] == body.index("}}") and v["cut"] is True


# ── the cases around it ──────────────────────────────────────────────────────

def test_a_plain_json_field_expression_passes():
    """A plain `={{ $json.x }}` passes."""
    assert verdict("={{ $json.x }}") is None


def test_text_with_several_expressions_and_a_text_only_value_pass():
    """Text around several {{ }} segments and a value that is all text after the `=` both pass, as n8n renders them."""
    assert verdict("=Hello {{ $json.name }}, you have {{ $json.count }} items") is None
    assert verdict("=just text, no braces") is None


def test_a_code_nodes_javascript_is_not_read_as_an_expression(tmp_path):
    """A Code node's jsCode holding `={{ {a:{b:1}} }}` and `"}}"` passes: it does not start with `=`, so n8n never evaluates it as an expression."""
    js = "const body = '={{ {a:{b:1}} }}';\nconst s = \"}}\";\nreturn [{ json: { body, s } }];"
    code = {"name": "Code", "type": "n8n-nodes-base.code", "parameters": {"jsCode": js}}
    assert cne.problems(repo(tmp_path, code), "workflows/*.json") == ([], 1, 0)
    assert verdict("={{ {a:{b:1}} }}") is not None   # the same text as an expression would fail


def test_a_close_inside_a_string_literal_before_the_end_fails():
    """`}}` inside a string literal before the expression's end fails, pointing at the string n8n cut off and saying the expression ended early."""
    value = '={{ "use }} to close" + $json.x }}'
    v = verdict(value)
    assert v["n8n"] == "invalid syntax" and v["at"] == value.index('"') and v["close"] == value.index("}}") and v["cut"]


def test_nested_object_literals_are_judged_the_way_n8n_judges_them():
    """`{{ {a:{b:1}} }}` fails because n8n ends it at the first `}}`; with a space, `{{ {a:{b:1} } }}` passes, and so does `{{ {a:1} }}`, which n8n wraps in parentheses."""
    assert verdict("={{ {a:{b:1}} }}")["cut"] is True
    assert verdict("={{ {a:{b:1} } }}") is None
    assert verdict("={{ {a:1} }}") is None


def test_a_statement_inside_braces_fails():
    """A statement such as `const x = 1` inside {{ }} fails, as n8n only accepts an expression there."""
    assert verdict("={{ const x = 1 }}")["n8n"] == "invalid syntax"


def test_a_constructor_access_fails_as_n8n_refuses_it():
    """An expression containing `.constructor` fails, because n8n refuses it before parsing."""
    v = verdict("={{ $json.constructor }}")
    assert v and "constructor" in v["n8n"]


def test_an_unclosed_expression_passes_as_n8n_accepts_it():
    """`={{ $json.x` with no closing braces passes, because n8n accepts an unclosed final segment."""
    assert verdict("={{ $json.x") is None


def test_a_nested_parameter_is_reported_by_its_full_path_and_line(tmp_path):
    """A failing value deep in a node's parameters is reported with its full parameter path and its line and column."""
    root = repo(tmp_path, setnode("={{ $json.a }}", '={{ $json.a +\n "x}}" }}', name="Build"), name="multi")
    [p], files, n = cne.problems(root, "workflows/*.json")
    assert (files, n) == (1, 2)
    assert 'node "Build", parameters.assignments.assignments[1].value, offset 15 (line 2, col 2)' in p


def test_every_expression_in_every_export_is_checked(tmp_path):
    """Every export in workflows/ is read and every node's `=` values are checked, so one bad value in the second file still fails."""
    repo(tmp_path, setnode("={{ $json.a }}"), name="a")
    repo(tmp_path, setnode("={{ $json.b }}", "={{ {a:{b:1}} }}"), name="b")
    bad, files, n = cne.problems(tmp_path, "workflows/*.json")
    assert (files, n) == (2, 3) and len(bad) == 1 and bad[0].startswith("workflows/b.json:")


# ── the check as a whole ─────────────────────────────────────────────────────

def test_a_repo_without_workflow_exports_passes_with_a_note(tmp_path, capsys):
    """A repo with no workflows/*.json passes and says there was nothing to check, so every repo can run it."""
    assert cne.main(["--root", str(tmp_path)]) == 0
    assert "no n8n workflow exports match" in capsys.readouterr().out


def test_the_check_fails_on_the_fail_fixtures_and_passes_on_the_pass_fixtures(capsys):
    """Run as a command, the check exits 1 on tests/fixtures/n8n/fail and 0 on tests/fixtures/n8n/pass, as the CI job runs it."""
    assert cne.main(["--root", str(FIX / "fail")]) == 1
    assert "2 expression(s) n8n cannot parse" in capsys.readouterr().out
    assert cne.main(["--root", str(FIX / "pass")]) == 0


def test_the_action_input_chooses_which_exports_are_read(tmp_path, monkeypatch):
    """The glob in N8N_WORKFLOWS (the action's n8n-workflows input) replaces workflows/*.json, so a repo keeping exports elsewhere is still checked."""
    (tmp_path / "n8n").mkdir()
    (tmp_path / "n8n" / "w.json").write_text(json.dumps({"name": "w", "nodes": [setnode("={{ {a:{b:1}} }}")]}))
    monkeypatch.setenv("N8N_WORKFLOWS", "n8n/*.json")
    assert cne.main(["--root", str(tmp_path)]) == 1


def test_an_unreadable_export_fails(tmp_path):
    """A workflow file that is not JSON fails instead of being skipped."""
    (tmp_path / "workflows").mkdir()
    (tmp_path / "workflows" / "x.json").write_text("{ not json")
    [p], files, _ = cne.problems(tmp_path, "workflows/*.json")
    assert files == 1 and "not a readable workflow export" in p


def test_without_node_the_check_fails_closed(tmp_path, monkeypatch, capsys):
    """Without Node.js the check fails, because an expression nobody could check is not a passing one."""
    repo(tmp_path, setnode("={{ $json.a }}"))
    monkeypatch.setattr(cne.shutil, "which", lambda _: None)
    assert cne.main(["--root", str(tmp_path)]) == 1
    assert "node is not installed" in capsys.readouterr().out


def test_two_thousand_expressions_are_checked_in_seconds(tmp_path):
    """2,000 expressions (n8n-platform has about 1,800 in 289 exports) are checked in one parser call well inside 20 seconds."""
    import time
    for i in range(20):
        repo(tmp_path, *[setnode(*[f"={{{{ $json.a{j} + {k} }}}}" for k in range(10)], name=f"n{j}") for j in range(10)], name=f"w{i}")
    t = time.monotonic()
    bad, files, n = cne.problems(tmp_path, "workflows/*.json")
    assert (bad, files, n) == ([], 20, 2000) and time.monotonic() - t < 20


# ── pins and wiring ──────────────────────────────────────────────────────────

def test_the_parser_is_n8ns_own_pinned_to_the_version_production_runs():
    """The parser is @n8n/tournament 1.7.1 with esprima-next 5.8.4, recast 0.22.0 and ast-types 0.16.1 (n8n-workflow 2.31.3's exact pins), each an exact version locked in package-lock.json."""
    d = cne.PARSER_DIR
    want = {"@n8n/tournament": "1.7.1", "esprima-next": "5.8.4", "recast": "0.22.0", "ast-types": "0.16.1"}
    assert json.loads((d / "package.json").read_text())["dependencies"] == want
    lock = json.loads((d / "package-lock.json").read_text())["packages"]
    assert {k: lock[f"node_modules/{k}"]["version"] for k in want} == want


def test_the_action_runs_the_check_and_merge_gate_requires_it():
    """`check: n8n-expressions` is a known check in action.yml that runs check_n8n_expressions.py, and merge-gate requires it in every repo."""
    act = yaml.safe_load((ROOT / "action.yml").read_text())
    steps = act["runs"]["steps"]
    assert 'case "$CHECK" in n8n-expressions) exit 0 ;; esac' in steps[0]["run"]
    [step] = [s for s in steps if s.get("if") == "inputs.check == 'n8n-expressions'"]
    assert "check_n8n_expressions.py" in step["run"] and step["env"]["N8N_WORKFLOWS"] == "${{ inputs.n8n-workflows }}"
    assert "npm ci --ignore-scripts" in step["run"]
    assert "n8n-expressions" in cmg.REQUIRED
    results = {n: {"result": "success"} for n in ("tests", *cmg.REQUIRED) if n != "n8n-expressions"}
    assert any("`n8n-expressions` is not in this merge-gate's needs" in p for p in cmg.problems(results))


def test_ci_kit_runs_the_check_on_both_fixture_sets_and_gates_on_it():
    """ci-kit's own CI runs the action on the pass fixtures (must pass) and the fail fixtures (must fail), and its merge-gate needs that job."""
    ci = yaml.safe_load((ROOT / ".github/workflows/ci.yml").read_text())
    job = ci["jobs"]["n8n-expressions"]
    uses = [s for s in job["steps"] if s.get("uses") == "./"]
    assert [s["with"]["n8n-workflows"] for s in uses] == ["tests/fixtures/n8n/pass/workflows/*.json",
                                                         "tests/fixtures/n8n/fail/workflows/*.json"]
    assert uses[1].get("continue-on-error") is True
    assert any("steps.broken.outcome" in str(s.get("env", {})) for s in job["steps"])
    assert "n8n-expressions" in ci["jobs"]["merge-gate"]["needs"]


@pytest.mark.parametrize("job", ["pytest", "mutation-check"])
def test_ci_jobs_that_run_these_tests_install_the_pinned_parser(job):
    """The CI jobs that run these tests install the parser from its lockfile with npm ci and no install scripts."""
    ci = yaml.safe_load((ROOT / ".github/workflows/ci.yml").read_text())
    runs = " ".join(s.get("run", "") for s in ci["jobs"][job]["steps"])
    assert "npm ci --ignore-scripts" in runs and "scripts/n8n_expressions" in runs
