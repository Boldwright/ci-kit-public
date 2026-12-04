"""check_research_figures: a research record's figures must be in the evidence item each line cites. (ci-kit #6)

pr-summary already requires every Research Gate run a PR names to have a record in docs/research/. This checks
that the record states the run's figures correctly: on every line the PR author wrote that carries "[n]", each
figure must appear word for word in evidence item n. The engine's own drafts got this wrong (run 66796 wrote
"F1 ~0.88", a number in no item; record 66591 here calls a 0.257% precision loss "precision 0.743"), and records
are written from drafts.

Where the evidence comes from, in order:
  1. docs/research/<run>.evidence.json: the run's evidence_items in order, saved next to the record
     (Research Gate skill, Step 6). Full claim text, so every miss is real.
  2. The record's own evidence tables ("| [n] | HIGH | source | claim | url |"). ci-kit's records cut claims at
     about 300 characters, so a miss on a cut-off row is a notice, not a failure.
  3. Neither: a notice for records dated before ENFORCE_FROM, a failure from then on.

What fails and what only notes:
  - Fails: a figure on an author-written line that is in no item the line cites, and a cited [n] past the last item.
  - Notes: the same misses inside "## Draft as the engine returned it" and "## Panel and engine flags", which are the
    engine's verbatim output (the engine checks its own drafts since Boldwright/n8n-platform PR #32).

The ledger itself is scripts/citation_ledger.js, vendored from Boldwright/n8n-platform and run with Node, so the
engine and this check agree on what a figure and a citation are.

    python check_research_figures.py RECORD.md [RECORD.md ...]   # check records directly
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys

LEDGER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "citation_ledger.js")
ENFORCE_FROM = "2026-10-30"
ROW = re.compile(r"^\|\s*\[(\d+)\]\s*\|\s*([A-Z]+)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*(\S*)\s*\|\s*$")
HEADING = re.compile(r"^#{1,6} ")
ENGINE_SECTION = re.compile(r"^#{1,6} (Draft as the engine returned it|Panel and engine flags)\b", re.I)
DRAFT_SECTION = re.compile(r"^#{1,6} Draft as the engine returned it\b", re.I)
DATE = re.compile(r"\b(20\d\d-\d\d-\d\d)\b")
RUN_FILE = re.compile(r"^(\d{4,})(?:-.*)?\.md$")
WHOLE = re.compile(r"[.!?)\"'”]\s*$")


def split_record(text: str) -> tuple[str, str]:
    """(author-written text, engine text). Evidence table rows belong to neither: they are the evidence."""
    author, engine, in_engine, in_draft = [], [], False, False
    for line in text.splitlines():
        if DRAFT_SECTION.match(line):
            in_draft = True  # the verbatim draft is the record's last section and has its own headings
        if HEADING.match(line) and not in_draft:
            in_engine = bool(ENGINE_SECTION.match(line))
        in_engine = in_engine or in_draft
        if ROW.match(line):
            continue
        (engine if in_engine else author).append(line)
    return "\n".join(author), "\n".join(engine)


def evidence(record_path: str, text: str) -> tuple[list[dict], str, set[int]]:
    """(items in evidence order, where they came from: "file", "tables" or "", item numbers whose text is cut off)."""
    m = RUN_FILE.match(os.path.basename(record_path))
    sidecar = os.path.join(os.path.dirname(record_path), f"{m.group(1)}.evidence.json") if m else ""
    if sidecar and os.path.isfile(sidecar):
        items = json.load(open(sidecar, encoding="utf-8"))
        if not isinstance(items, list) or not all(isinstance(i, dict) and "claim" in i for i in items):
            raise ValueError(f"{os.path.basename(sidecar)} is not a list of evidence items with a claim each")
        return items, "file", set()
    rows = {}
    for line in text.splitlines():
        r = ROW.match(line)
        if r:
            rows[int(r.group(1))] = {"claim": r.group(4), "source": r.group(3), "confidence": r.group(2), "url": r.group(5)}
    if not rows:
        return [], "", set()
    items = [rows.get(n, {"claim": ""}) for n in range(1, max(rows) + 1)]
    cut = {n for n, i in enumerate(items, start=1) if not WHOLE.search(i["claim"])}
    return items, "tables", cut


def record_date(text: str) -> str:
    """The first ISO date in the record's header (the run's own date line), or "" if there is none."""
    head = "\n".join(text.splitlines()[:15])
    m = DATE.search(head)
    return m.group(1) if m else ""


def build(texts: list[str], items: list[dict]) -> list[dict]:
    """Run the ledger over each text. Fails loudly if Node is missing: a check that cannot run must not pass."""
    if not shutil.which("node"):
        raise RuntimeError("node is not installed, so research figures could not be checked")
    js = ("const L=require(process.argv[1]);const a=JSON.parse(require('fs').readFileSync(0,'utf8'));"
          "process.stdout.write(JSON.stringify(a.texts.map(function(t){return L.build(t,a.items);})));")
    out = subprocess.run(["node", "-e", js, LEDGER], input=json.dumps({"texts": texts, "items": items}),
                         capture_output=True, text=True, timeout=60)
    if out.returncode:
        raise RuntimeError("citation ledger failed: " + out.stderr.strip()[-300:])
    return json.loads(out.stdout)


def check(record_path: str) -> tuple[list[str], list[str]]:
    """(problems that fail the PR, notices that do not) for one research record."""
    text = open(record_path, encoding="utf-8").read()
    name = os.path.basename(record_path)
    m = RUN_FILE.match(name)
    label = f"Research Gate {m.group(1)}" if m else name
    try:
        items, source, cut = evidence(record_path, text)
    except ValueError as exc:
        return [f"{label}: {exc}"], []
    if not items:
        date = record_date(text)
        msg = (f"{label} has no evidence to check its figures against: save the run's evidence_items as "
               f"docs/research/{m.group(1) if m else '<run>'}.evidence.json (Research Gate skill, Step 6)")
        return ([msg], []) if (not date or date >= ENFORCE_FROM) else ([], [msg + f" (record dated {date}, required from {ENFORCE_FROM})"])
    author, engine = split_record(text)
    mine, theirs = build([author, engine], items)
    problems, notices = [], []
    for n in mine["out_of_range"]:
        problems.append(f"{label}: the record cites [{n}], but the run has {len(items)} evidence items")
    for u in mine["figures_unsupported"]:
        line = f'{label}: {u["figure"]} is not in evidence item [{"], [".join(map(str, u["cited"]))}]: "{u["sentence"][:140]}"'
        if source == "tables" and all(n in cut for n in u["cited"]):
            notices.append(line + " (that item is cut off in the record's table; save the evidence file to check it)")
        else:
            problems.append(line + ". Copy the figure exactly as the item states it, or cite the item that has it")
    for u in theirs["figures_unsupported"]:
        notices.append(f'{label}, engine draft: {u["figure"]} is not in item [{"], [".join(map(str, u["cited"]))}]: "{u["sentence"][:120]}"')
    for n in theirs["out_of_range"]:
        notices.append(f"{label}, engine draft: cites [{n}] past the {len(items)} evidence items")
    return problems, notices


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__.strip().splitlines()[-1].strip())
        return 2
    bad = []
    for path in argv:
        problems, notices = check(path)
        bad += problems
        for p in problems:
            print("❌ " + p)
        for n in notices:
            print("ℹ️ " + n)
    if not bad:
        print("research figures: ✅ every author-written figure is in the evidence item it cites")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
