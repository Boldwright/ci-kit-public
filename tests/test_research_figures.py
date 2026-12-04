"""Research records must state their run's figures correctly (ci-kit #6, scripts/check_research_figures.py).

Each test guards one promise of the check: a figure on a line the author wrote must be word for word in the
evidence item that line cites, misses in the engine's verbatim output only note, a record with no evidence fails
from ENFORCE_FROM, and the check fails closed when it cannot run. All records here are synthetic.
"""
import hashlib
import json
import pathlib
import re
import sys
import textwrap

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_pr_summary as cps  # noqa: E402
import check_research_figures as crf  # noqa: E402

# The ledger block vendored from Boldwright/n8n-platform engines/research-gate/citation_ledger.js @ 3b47b5e.
# n8n-platform's tests/test_research_gate_ledger.py pins the same hash, so a change to the ledger on either side
# fails until both copies are updated together.
LEDGER_BLOCK_SHA256 = "c810b86c569e7d77eabcd5e2112bbf1b7db9671a704e233a851e4c7ca240f686"

ITEMS = [
    {"claim": "The best system reached precision 0.879 and recall 0.841.", "source": "Synthetic Task", "url": "", "confidence": "HIGH"},
    {"claim": "A study of 185 projects found 7.3% weekly churn.", "source": "Synthetic Study", "url": "", "confidence": "HIGH"},
]
HEADER = "# Research Gate run {run}\n\n- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **{run}**, {date} 19:09 UTC\n\n"


def record(tmp_path, run, author, *, date="2026-10-30", draft="", flags="", evidence=ITEMS, tables=None):
    folder = tmp_path / "docs" / "research"
    folder.mkdir(parents=True, exist_ok=True)
    text = HEADER.format(run=run, date=date) + "## What the evidence says\n\n" + textwrap.dedent(author)
    if flags:
        text += "\n## Panel and engine flags\n\n" + flags
    if tables:
        text += "\n## Evidence from web retrieval\n\n| # | Confidence | Source | Claim | URL |\n|---|---|---|---|---|\n" + tables
    if draft:
        text += "\n## Draft as the engine returned it (verbatim)\n\n# Brief\n\n## Finding\n\n" + draft
    path = folder / f"{run}-synthetic.md"
    path.write_text(text)
    if evidence is not None:
        (folder / f"{run}.evidence.json").write_text(json.dumps(evidence))
    return path


def test_author_figure_found_in_the_cited_item_passes(tmp_path):
    """A record whose author-written figures are all in the items their lines cite passes with nothing to note."""
    path = record(tmp_path, 70001, "- [1] Precision 0.879, recall 0.841.\n- [2] 185 projects, 7.3% weekly churn.\n")
    assert crf.check(str(path)) == ([], [])


def test_author_figure_missing_from_its_item_fails(tmp_path):
    """A computed figure (F1 0.86 from 0.879 and 0.841) is in no cited item and fails the record."""
    problems, _ = crf.check(str(record(tmp_path, 70002, "- [1] F1 was 0.86.\n")))
    assert len(problems) == 1 and "0.86 is not in evidence item [1]" in problems[0]


def test_figure_cited_to_the_wrong_item_fails(tmp_path):
    """A real figure cited to an item that does not hold it (185 is in item 2, cited to 1) fails."""
    problems, _ = crf.check(str(record(tmp_path, 70003, "- [1] 185 projects were studied.\n")))
    assert any("185 is not in evidence item [1]" in p for p in problems)


def test_citation_past_the_last_item_fails(tmp_path):
    """A [n] past the run's last evidence item fails, naming how many items the run had."""
    problems, _ = crf.check(str(record(tmp_path, 70004, "- [5] Something unsourced.\n")))
    assert problems == ["Research Gate 70004: the record cites [5], but the run has 2 evidence items"]


def test_misses_in_the_engine_draft_and_flags_only_note(tmp_path):
    """Misses inside the verbatim draft (even under its own headings) and the flags section are notices, never failures."""
    path = record(tmp_path, 70005, "- [1] Precision 0.879.\n",
                  flags="- [table_fidelity] The source list had 29 entries [2].\n",
                  draft="### Detail\n\nPrecision retained was 0.743 [1].\n")
    problems, notices = crf.check(str(path))
    assert problems == []
    assert len(notices) == 2 and all("engine draft" in n for n in notices)


def test_cut_off_table_row_only_notes_but_a_whole_row_fails(tmp_path):
    """Without an evidence file the record's tables are the evidence; a miss on a cut-off row notes, on a whole row fails."""
    tables = ("| [1] | HIGH | Synthetic Task | The best system reached precision 0.879 and recall | |\n"
              "| [2] | HIGH | Synthetic Study | A study of 185 projects found 7.3% weekly churn. | |\n")
    problems, notices = crf.check(str(record(tmp_path, 70006, "- [1] Recall 0.841.\n- [2] 190 projects.\n",
                                             evidence=None, tables=tables)))
    assert any("190 is not in evidence item [2]" in p for p in problems)
    assert any("0.841" in n and "cut off" in n for n in notices)


def test_record_without_evidence_fails_from_the_enforcement_date(tmp_path):
    """A record dated on or after ENFORCE_FROM with no evidence file and no tables fails."""
    problems, _ = crf.check(str(record(tmp_path, 70007, "- [1] Precision 0.879.\n", evidence=None)))
    assert problems and "has no evidence to check its figures against" in problems[0]


def test_record_without_evidence_before_the_date_only_notes(tmp_path):
    """A record dated before ENFORCE_FROM with no evidence gets a notice, so records saved earlier keep passing."""
    problems, notices = crf.check(str(record(tmp_path, 70008, "- [1] Precision 0.879.\n", date="2026-10-29", evidence=None)))
    assert problems == [] and "required from" in notices[0]


def test_malformed_evidence_file_fails(tmp_path):
    """An evidence file that is not a list of items with a claim fails rather than being ignored."""
    path = record(tmp_path, 70009, "- [1] Precision 0.879.\n", evidence={"claim": "not a list"})
    problems, _ = crf.check(str(path))
    assert problems and "not a list of evidence items" in problems[0]


def test_check_fails_closed_without_node(tmp_path, monkeypatch):
    """If Node is missing the figures were not checked, and pr-summary reports that as a failure, never a pass."""
    record(tmp_path, 70010, "- [1] Precision 0.879.\n")
    monkeypatch.setattr(crf.shutil, "which", lambda name: None)
    out = cps.research_problems("Research Gate 70010", str(tmp_path))
    assert any("figures not checked" in p for p in out)


def scholarly(path):
    """Give a synthetic record the scholarly and neutral question pr-summary already requires."""
    path.write_text(path.read_text() + "\n## Question as researched\n\nWhat do peer-reviewed studies show? "
                    "Include findings that contradict common advice. Say where evidence is weak or absent.\n")


def test_pr_summary_fails_on_a_record_figure_and_lists_notices(tmp_path):
    """pr-summary fails a PR whose named run's record misstates a figure, and collects engine-draft notices separately."""
    path = record(tmp_path, 70011, "- [1] F1 was 0.86.\n", draft="Precision retained was 0.743 [1].\n")
    scholarly(path)
    notices = []
    out = cps.research_problems("Research Gate 70011", str(tmp_path), notices)
    assert any("0.86 is not in evidence item [1]" in p for p in out)
    assert any("0.743" in n for n in notices)


# The technical report every PR description carries since ci-kit PR 8 (check_pr_summary.report_problems).
REPORT = """
## Why the tests are enough
The record above has one figure the draft gets wrong, and the check is run on it end to end.

## The change
Nothing changes here; this body only stands in for a real pull request description.

## Safety
Blast radius is this test alone; nothing deploys and nothing is written outside tmp_path.

## Impacted services
None: a test fixture, read by check_pr_summary.main in this process only.

## Performance and accuracy
Not measured: a fixture body, there is no code path to time.

## OpenTelemetry
Not measured: the check prints to stdout and emits no signal.

## Storage
None: the body and record live in the test's tmp_path and are deleted after it.

## Not tested
Nothing: the fixture runs the whole check end to end inside this one test.

## Why this can't happen again
The class is a figure the evidence does not hold; the figures test and its mutation fail CI if it comes back.
"""


def test_pr_summary_notices_do_not_fail_the_pr(tmp_path, monkeypatch, capsys):
    """A PR whose only findings are notices passes, and the notices are printed under their own heading."""
    path = record(tmp_path, 70012, "- [1] Precision 0.879.\n", draft="Precision retained was 0.743 [1].\n")
    scholarly(path)
    body = tmp_path / "body.md"
    body.write_text("## In three sentences\n\nWe lacked X. This adds Y. Tested in "
                    "https://github.com/Boldwright/ci-kit/actions/runs/1 and it holds.\n\n---\n\nResearch Gate 70012\n"
                    + REPORT)
    monkeypatch.setenv("GITHUB_WORKSPACE", str(tmp_path))
    assert cps.main(["--body", str(body)]) == 0
    out = capsys.readouterr().out
    assert "Research notices (not blocking)" in out and "0.743" in out


def test_vendored_ledger_matches_the_pinned_n8n_platform_block():
    """The vendored ledger is byte for byte the n8n-platform block pinned here, so the engine and CI read figures alike."""
    block = re.search(r"/\* CITATION LEDGER BEGIN.*?/\* CITATION LEDGER END \*/", (ROOT / "scripts" / "citation_ledger.js").read_text(), re.S).group(0)
    assert hashlib.sha256(block.encode()).hexdigest() == LEDGER_BLOCK_SHA256
