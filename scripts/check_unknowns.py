"""check_unknowns: a pull request lists every fact its author could not verify, and too many assumptions get a person.

ci-kit agent harness, PR 1 (Thor 2026-11-16). Runs inside pr-summary (check_pr_summary.main), no extra job.

The agent logs each unverified fact with agent/unknown.py into .agent/unknowns.d/<branch>.jsonl (a fragment per branch).
This check reads the fragment for the pull request's head branch and fails when:
  * an entry breaks the ledger's rules (agent/unknown.py entry_problems: kind, claim, needed, a real --tried check,
    an --assumption for ASSUMED, a well-formed --issue)
  * the description has no "## Assumptions and unknowns" section while the repo has adopted the ledger (.agent/ exists
    or the branch has a fragment). With nothing unverified the section says "None" and why.
  * an open entry's id is not named in that section, or the section names a U-xxxxxxxx id the ledger does not hold
  * an open BLOCKING entry links no issue that owes the answer
It also flags the pull request for a person: more than ASSUMED_CAP open ASSUMED entries adds the label
`needs-human-review` (the job token needs `pull-requests: write`, which pr-summary already asks for). If the label
cannot be added, the check fails and says so. Merge tooling reads that label; an auto-merge must refuse it.
A repo that has not adopted the ledger (no .agent/ and no fragment) is not checked: nothing changes for it.
Research Gates 159447 and 159622.
"""
from __future__ import annotations

import importlib.util
import pathlib
import re

KIT = pathlib.Path(__file__).resolve().parents[1]
HEADING = "Assumptions and unknowns"
REVIEW_LABEL = "needs-human-review"
UID = re.compile(r"\bU-[0-9a-f]{8}\b")
NONE_WHY = re.compile(r"^\s*(?:[-*]\s*)?none\b\W*\S+(?:\s+\S+){2,}", re.I | re.M)   # "None: every fact was read in ..."


def _ledger():
    spec = importlib.util.spec_from_file_location("agent_unknown", KIT / "agent" / "unknown.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)   # type: ignore[union-attr]
    return mod


def section_text(body: str) -> str | None:
    """The text under a '## Assumptions and unknowns' heading (any level 2 to 4), or None when there is none."""
    m = re.search(rf"^#{{2,4}}\s*{re.escape(HEADING)}\s*$(.*?)(?=^#{{1,4}}\s|\Z)", body or "", re.M | re.S | re.I)
    return m.group(1) if m else None


def check(body: str, root: pathlib.Path, branch: str, labels=(), add_label=None, notices: list | None = None) -> list[str]:
    """Problems that fail the check. `add_label(name)` adds a label to the PR (raises on failure); notices collect
    what a reviewer should see that does not fail."""
    led = _ledger()
    notices = notices if notices is not None else []
    path = led.ledger_path(root, branch) if branch else None
    entries = led.load(path) if path else []
    adopted = (root / ".agent").is_dir() or bool(entries)
    if not adopted:
        return []
    out = [f"[unknowns] {p}" for e in entries for p in led.entry_problems(e, root)]
    text = section_text(body)
    open_ = [e for e in entries if led.is_open(e)]
    if text is None:
        out.append(f'[unknowns] no "## {HEADING}" section: list each open entry of '
                   f'{path.relative_to(root) if path else ".agent/unknowns.d/<branch>.jsonl"} by id, kind and what '
                   f'would settle it, or write "None" and why')
        return out
    named = set(UID.findall(text))
    known = {str(e.get("id")) for e in entries}
    for e in open_:
        if e.get("id") not in named:
            out.append(f'[unknowns] {e.get("id")} ({e.get("kind")}) is open in the ledger and not named in '
                       f'"{HEADING}": {e.get("claim", "")[:80]}')
        if e.get("kind") == "blocking" and not e.get("issue"):
            out.append(f"[unknowns] {e.get('id')} is BLOCKING and links no issue: add one with --issue #N "
                       f"(log it again with the issue) so the answer is owed")
    for uid in sorted(named - known):
        out.append(f'[unknowns] "{HEADING}" names {uid}, which is not in the ledger for this branch')
    if not open_ and not named and not NONE_WHY.search(text):
        out.append(f'[unknowns] "{HEADING}" is empty: write "None" and why (for example "None: every fact used was '
                   f'read in the code")')
    assumed = [e for e in open_ if e.get("kind") == "assumed"]
    if len(assumed) > led.ASSUMED_CAP:
        have = {str(x).lower() for x in labels or ()}
        msg = (f"{len(assumed)} open ASSUMED entries (more than {led.ASSUMED_CAP}): this pull request needs a person's "
               f"review before it merges")
        if REVIEW_LABEL in have:
            notices.append(msg + f" (labelled {REVIEW_LABEL})")
        elif add_label is None:
            out.append(f"[unknowns] {msg}: add the label {REVIEW_LABEL}")
        else:
            try:
                add_label(REVIEW_LABEL)
                notices.append(msg + f": added the label {REVIEW_LABEL}")
            except Exception as exc:  # noqa: BLE001 -- unable to label: fail so the merge cannot slip through
                out.append(f"[unknowns] {msg}, and the label {REVIEW_LABEL} could not be added "
                           f"({type(exc).__name__}): add it by hand or give the job pull-requests: write")
    return out
