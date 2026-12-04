"""action.yml `check: tree-carry`: main's push run asks tree_carry.py whether the merge tree is the tested PR head's,
with the repo's own gate workflow, code job and needs, and hands carried and results to the workflow (cross-org CI
plan T1-2; premier-platform consumes the kit as an action only). Each docstring is the rule its test holds."""
from __future__ import annotations

import pathlib

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
ACTION = yaml.safe_load((ROOT / "action.yml").read_text())


def step():
    return next(s for s in ACTION["runs"]["steps"] if s.get("id") == "tree-carry")


def test_tree_carry_is_a_known_check_and_runs_only_for_that_check():
    """The known-check step accepts tree-carry, and the carry step runs for it alone."""
    known = ACTION["runs"]["steps"][0]["run"]
    assert "tree-carry) ;;" in known
    assert step()["if"] == "inputs.check == 'tree-carry'"


def test_the_carry_passes_the_repos_gate_code_job_and_needs_to_the_script():
    """The repo names its gate workflow, the job every code run runs, and the gate's needs; the step passes all three,
    so a repo shaped unlike client-a-platform (premier-platform: code job tests) carries correctly."""
    s = step()
    assert s["env"]["GATE"] == "${{ inputs.gate }}" and s["env"]["CODE_JOB"] == "${{ inputs.code-job }}"
    assert s["env"]["NEEDS"] == "${{ inputs.needs }}"
    assert '--gate "$GATE"' in s["run"] and '--code-job "$CODE_JOB"' in s["run"] and '--needs "$NEEDS"' in s["run"]
    assert 'tee -a "$GITHUB_OUTPUT"' in s["run"]
    assert ACTION["inputs"]["code-job"]["default"] == "scope" and ACTION["inputs"]["gate"]["default"] == "merge-gate"


def test_carried_and_results_reach_the_calling_workflow():
    """The action's outputs read the carry step, so the workflow can skip heavy jobs and feed merge-gate the PR run's
    results."""
    assert ACTION["outputs"]["carried"]["value"] == "${{ steps.tree-carry.outputs.carried }}"
    assert ACTION["outputs"]["results"]["value"] == "${{ steps.tree-carry.outputs.results }}"
