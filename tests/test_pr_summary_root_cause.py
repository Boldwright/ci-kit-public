"""pr-summary holds every fix PR to a 5-whys root cause section (Thor 2026-11-13, Research Gate 126484).

Structure and evidence only: at least five numbered whys, each citing something a reviewer can open or a measured
number, a root cause line, a category from a fixed list, and the fix level, with a symptom fix linking the issue
for its root cause. Whether the causes are right stays the reviewer's read. Each docstring is the rule its test holds."""
import pytest
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_pr_summary as ps  # noqa: E402

GOOD = """Fixes #912

## Root cause (5 whys)

Reproduced by: run https://github.com/o/r/actions/runs/43456877356 cut off at its limit.

1. Main did not deploy: merge-gate run https://github.com/o/r/actions/runs/43456877356 failed.
2. mutation-check was cut off at its 20 min limit.
3a. Breaks are dealt round-robin, so baselines run 534 times where 167 would do.
3b. test_mutation_scope_root.py takes 15 s and carries 7 entries.
4. Main reruns all 1221 entries before every deploy (plan in tools/mutation_check.py).
5. Nothing measures per-entry time, so growth went unseen (#913).

Root cause: the deploy waits on a check whose cost grows with every PR and is never measured.
Category: capacity or performance
Fix level: root cause
"""


def test_a_fix_pr_with_five_evidenced_whys_a_category_and_a_fix_level_passes():
    """Five or more numbered whys that each cite evidence, a root cause line, a listed category and a fix level: no
    problems."""
    assert ps.root_cause_problems(GOOD) == []


def test_a_pr_that_fixes_no_issue_is_not_held_to_the_section():
    """Only a PR whose description says Fixes #n needs the section."""
    assert ps.root_cause_problems("Refs #912\n\nNo root cause section here.") == []


def test_a_fix_pr_without_the_section_fails():
    """A fix PR with no Root cause (5 whys) heading is told to add one."""
    out = ps.root_cause_problems("Fixes #912\n\n## The change\n\nRaised a timeout.")
    assert len(out) == 1 and 'no "Root cause (5 whys)" section' in out[0]


def test_four_whys_are_not_enough():
    """Stopping at four whys fails: the rule is at least five."""
    four = GOOD.replace("5. Nothing measures per-entry time, so growth went unseen (#913).\n", "")
    four = four.replace("3b. test_mutation_scope_root.py takes 15 s and carries 7 entries.\n", "")
    assert any("4 numbered whys" in p for p in ps.root_cause_problems(four))


def test_a_why_with_no_evidence_is_named():
    """A why that cites no link, issue, run, commit, file or measured number fails, and the message names it."""
    bare = GOOD.replace("2. mutation-check was cut off at its 20 min limit.", "2. The check was slow.")
    out = ps.root_cause_problems(bare)
    assert any("why 2 cite(s) no evidence" in p for p in out)


@pytest.mark.parametrize("category", ["tooling or CI", "Tooling or CI", "tooling or ci", "Code defect"])
def test_every_listed_category_is_accepted_whatever_its_letter_case(category):
    """Each category on the list passes as written, including "tooling or CI", whose capitals once made it impossible to match (ci-kit #126)."""
    assert ps.root_cause_problems(GOOD.replace("Category: capacity or performance", f"Category: {category}")) == []


def test_the_category_must_come_from_the_fixed_list():
    """A category outside the list fails: free-text causes agree far less often between reviewers."""
    out = ps.root_cause_problems(GOOD.replace("Category: capacity or performance", "Category: bad luck"))
    assert any('no "Category:" line' in p for p in out)


def test_a_symptom_fix_must_link_the_issue_for_its_root_cause():
    """Fix level symptom with no issue number fails; with one it passes."""
    sym = GOOD.replace("Fix level: root cause", "Fix level: symptom")
    assert any("a symptom fix links the issue" in p for p in ps.root_cause_problems(sym))
    assert ps.root_cause_problems(GOOD.replace("Fix level: root cause", "Fix level: symptom, root cause in #914")) == []


def test_the_root_cause_line_is_required():
    """The whys must end at a named root cause."""
    out = ps.root_cause_problems(GOOD.replace("Root cause: the deploy waits", "Summary: the deploy waits"))
    assert any('no "Root cause:" line' in p for p in out)


def test_pr_summary_runs_the_root_cause_check_on_every_description():
    """The check is wired into pr-summary's main, after the report sections."""
    src = (ROOT / "scripts" / "check_pr_summary.py").read_text()
    assert "    bad += root_cause_problems(body, labels)" in src and "    bad += value_claim_problems(body, labels)" in src


def test_the_pr_template_carries_the_root_cause_section():
    """A fix PR filled in from the template already has the section and its three lines."""
    tpl = (ROOT / ".github" / "pull_request_template.md").read_text()
    assert "## Root cause (5 whys)" in tpl and "Reproduced by:" in tpl and "Category:" in tpl and "Fix level:" in tpl
    assert "## Value claim" in tpl and "Value check:" in tpl


def test_a_fix_must_say_how_the_failure_was_reproduced():
    """Without a "Reproduced by:" line citing a failing test, bisected commit or known-good comparison, a fix fails:
    isolating the failure against a baseline is the step a machine can check (Research Gate 126494)."""
    out = ps.root_cause_problems(GOOD.replace("Reproduced by: run https://github.com/o/r/actions/runs/43456877356 cut off at its limit.\n", ""))
    assert any('no "Reproduced by:" line' in p for p in out)


def test_a_type_label_decides_which_section_applies():
    """type:fix holds a PR to the root cause even without Fixes #n; type:enhancement holds it to the value claim."""
    assert ps.pr_kind("Refs #1", ["type:fix"]) == "fix"
    assert ps.pr_kind("Fixes #1", ["type:enhancement"]) == "enhancement"
    assert ps.pr_kind("Refs #1", []) is None and ps.pr_kind("Fixes #1", []) == "fix"
    assert ps.root_cause_problems("Refs #1\n", ["type:fix"])


VALUE = """Refs #700

## Value claim

Expected outcome: 1040 boxes with no writer drop from 405 to 398.
Baseline: 405 boxes with no writer, coverage baseline run https://github.com/o/r/actions/runs/1234567.
Proof it works: test_a_box_writer_types_box_7 and test_the_baseline_goes_down.
Value check: 2026-11-20 in #915, boxes left read from the coverage report.
"""


def test_an_enhancement_with_a_complete_value_claim_passes():
    """Expected outcome, a sourced baseline, named tests and a dated follow-up issue: no problems."""
    assert ps.value_claim_problems(VALUE, ["type:enhancement"]) == []


def test_an_enhancement_without_the_section_fails():
    """A PR labelled type:enhancement with no Value claim section is told what to add."""
    out = ps.value_claim_problems("Refs #700\n\n## The change\n\nA writer.", ["type:enhancement"])
    assert len(out) == 1 and 'no "Value claim" section' in out[0]


def test_the_value_claim_needs_named_tests_a_sourced_baseline_and_a_dated_issue():
    """Each of the three evidence lines fails on its own when it carries no evidence."""
    v = VALUE.replace("test_a_box_writer_types_box_7 and test_the_baseline_goes_down", "the writer tests")
    assert any("names no test" in p for p in ps.value_claim_problems(v, ["type:enhancement"]))
    v = VALUE.replace("405 boxes with no writer, coverage baseline run https://github.com/o/r/actions/runs/1234567.", "about where it is now.")
    assert any("the baseline cites no source" in p for p in ps.value_claim_problems(v, ["type:enhancement"]))
    v = VALUE.replace("2026-11-20 in #915", "next week")
    assert any('"Value check:" gives the date' in p for p in ps.value_claim_problems(v, ["type:enhancement"]))


def test_a_baseline_not_measured_yet_passes_when_it_says_how_it_will_be():
    """No baseline yet is allowed when the line says "not measured" and how it will be."""
    v = VALUE.replace("405 boxes with no writer, coverage baseline run https://github.com/o/r/actions/runs/1234567.", "not measured yet, the first nightly report sets it.")
    assert ps.value_claim_problems(v, ["type:enhancement"]) == []


def test_every_pr_needs_exactly_one_type_label():
    """In a pull request, no type label or both fail; exactly one passes; a local check before the PR exists asks none."""
    assert ps.type_label_problems([], True)[0].startswith("no type label")
    assert ps.type_label_problems(["type:fix", "type:enhancement"], True)
    assert ps.type_label_problems(["Type:Fix", "claude-fixing"], True) == []
    assert ps.type_label_problems([], False) == []


def test_pr_summary_requires_the_type_label_in_every_pull_request():
    """main() adds the type label check before the section checks."""
    import inspect
    src = inspect.getsource(ps.main)
    assert 'bad += type_label_problems(labels, "--body" not in argv and in_pr_event())' in src
