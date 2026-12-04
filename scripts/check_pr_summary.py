"""check_pr_summary: every pull request opens with "In three sentences". (ci-kit, 2026-10-28)

BoldWright rule process_pr_three_sentence_summary (Thor, 2026-10-28). The section answers, for a
reader who is not technical: what outcome we were not getting before, how this PR changes that,
what was tested, and why those tests keep giving confidence as we scale.

This check confirms the section is there, is short, is not the template prompt, and links a GitHub
Actions run that it then looks up through the GitHub API: the run must belong to this repository,
have run on this pull request's branch, and have passed. A link alone is a claim; the lookup is the
evidence. It cannot judge whether the sentences are good; that stays the reviewer's read.

  The PR description comes from the event GitHub hands the job (GITHUB_EVENT_PATH): no token, no
  API call. On a push (no pull request) there is no description to check and the check says so.

    python check_pr_summary.py [--body FILE]      # FILE: test a description directly
    python check_pr_summary.py --body FILE --repo OWNER/REPO   # also the quality-floor rule and the Not tested issues, via gh api

  With --body alone the quality-floor rule and the "Not tested" issues cannot be checked (they need the repo's issues),
  and the output says so on its own line. With --repo each "Not tested" link is looked up as CI does (ci-kit #145:
  #137 linked a pull request and an unlabelled issue, passed locally and failed in CI). With --repo it reads them through GH_TOKEN or the gh CLI and fails closed if it cannot
  (ci-kit-fork #72, client-a-platform #613: a body that passed locally failed in CI on this rule alone).

RESEARCH (2026-10-29, rule process_research_gate_before_code_change, Thor): the description names at least one
Research Gate run ("Research Gate 66559"), and every run it names has a record in docs/research/<run>-*.md whose
researched question is scholarly and neutral (asks for peer-reviewed studies first, for findings that contradict common
advice, and for weak or absent evidence to be said plainly) and whose verdict is not HOLD. The engine frames every run
that way since 2026-10-29; this check makes the code side match. It cannot judge whether the research was good.

REPORT (2026-10-29, rules process_pr_report_confidence_safety_impact_perf and process_otel_required_all_code,
Thor): below the summary, the description carries every section of the technical report, each with real content:
  Why the tests are enough | The change | Safety | Impacted services | Performance and accuracy | OpenTelemetry | Storage |
  Not tested | Why this can't happen again (Thor 2026-11-09, ci-kit-fork #60: the class of issue, and the guard
  that fails CI if it comes back: a test, a mutation, a check or gate, a type, schema or constraint; a sentence naming
  no guard fails)
Performance and accuracy holds a before/after/delta table, or says "not measured" and why. OpenTelemetry names the
signals the change emits (traces, metrics, logs, spans) or says "not measured" and why. A missing, empty or
placeholder section fails, so a PR cannot reach review without saying what it does to telemetry, storage and speed.

FIGURES (2026-10-29, ci-kit #6): each record must also state the run's figures correctly. Every figure on a line the
author wrote that cites [n] must be word for word in evidence item n (check_research_figures.py). Misses inside the
engine's verbatim draft and flags are printed as notices and do not fail.

RUN LINK (2026-10-31, ci-kit #22): in CI the check writes the run link itself. A pull request's run cannot be linked
before it exists, so every first push used to fail until someone edited the description, and the edit re-ran CI. Now,
when the section links no run, the check adds one line between `<!-- ci-kit:run -->` markers naming this run and the
head commit it tests, through the job token (the job needs `pull-requests: write`; an edit made with the job token
starts no new run, so nothing loops or cancels). On a later push the line is rewritten for the new head. That line is
not counted against the three sentences or the word cap. This run's own jobs are judged by merge-gate in the same run.
A run an author links by hand must have tested the pull request's current head commit: a link to an older commit's
run proves nothing about the code under review, and fails.

NOT TESTED (2026-10-31, Research Gate 70342): the report also has a "Not tested" section. Each list item in it names a
behaviour the PR did not test and links the open issue that owes the test (#N, or this repository's issue URL). The
issue is looked up: it must be an open issue (not a pull request) in this repository, labelled planned-test, with a
"Due: YYYY-MM-DD" line that has not passed. With no item, the section says "Nothing" and why. Recorded test debt is
the debt least likely to be repaid [70342 item 1], so the promise lives in an issue the weekly planned-tests check
(check_planned_tests.py) fails on once its date passes.
SCREENSHOTS (2026-11-02, ci-kit #66, Research Gate 76764, rule process_pr_visual_change_before_after_screenshot, Thor): a
pull request that changes what people see (pages, styles, images, screenshot baselines) has a Screenshot section with
before and after images at phone and desktop width, and every image is looked up so it is known to load
(check_screenshots.py). "No visual change: <reason>" opts out with a reason the reviewer reads.
PERFORMANCE TABLE (2026-10-31, Boldwright/ci-kit #10; ported from client-a/ci-kit-fork #10, Research Gate 69793): a
table typed into "Performance and accuracy" is not a measurement. Every table there links the run that measured it
(…/actions/runs/<id>), and in CI the link is looked up: the run must be this repository's, on this pull request's
branch, of its current head commit, with a `performance` job that passed. Client A accepts any link of that shape; here
the lookup closes that gap. A section with no table may instead point at "the performance job" of the run ci-kit
links above, whose Summary page carries the table the check itself wrote; merge-gate requires that job.
"""
from __future__ import annotations

import datetime
import json
import os
import pathlib
import re
import subprocess
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_research_figures  # noqa: E402
import check_screenshots  # noqa: E402
import check_unknowns  # noqa: E402
import ux_floor  # noqa: E402

HEADING = re.compile(r"^#{1,6}\s*In three sentences\s*:?\s*$", re.I | re.M)
NEXT_SECTION = re.compile(r"^(#{1,6}\s|---\s*$)", re.M)
COMMENT = re.compile(r"<!--.*?-->", re.S)
# The line the check itself writes: this run's link and the head commit it tested (ci-kit #22).
MANAGED = re.compile(r"<!-- ci-kit:run -->(.*?)<!-- /ci-kit:run -->", re.S)
RUN_LINK = re.compile(r"https://github\.com/[\w.-]+/[\w.-]+/actions/runs/\d+")
MD_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
URL = re.compile(r"https?://\S+")
# Dots that do not end a sentence: decimals (0.5), versions (v1.2.3), dotted names (ci-kit.yml,
# e.g., i.e., vs.). Each is replaced before sentences are split on . ! or ? followed by a space.
NOT_AN_END = [re.compile(p, re.I) for p in (r"\b(e\.g|i\.e|vs|etc|approx|no)\.", r"(?<=\d)\.(?=\d)", r"(?<=\w)\.(?=\w)")]
END = re.compile(r"[.!?]+(?:[\"')\]]*)(?=\s|$)")
MAX_SENTENCES = 3
MAX_WORDS = 110
RESEARCH_CITE = re.compile(r"\bResearch Gate(?: run| execution| exec)?\s+#?(\d{4,})", re.I)
RESEARCHED = re.compile(r"^## Question as researched[^\n]*\n(.*?)(?=^## |\Z)", re.M | re.S)
SCHOLARLY = ("peer-reviewed", "contradict")
REPORT_SECTIONS = ("Why the tests are enough", "The change", "Safety", "Impacted services",
                   "Performance and accuracy", "OpenTelemetry", "Storage", "Not tested",
                   "Why this can't happen again")
# The recurrence section must name a guard a machine runs, not a promise (Thor 2026-11-09, ci-kit-fork #60).
GUARD = re.compile(r"\b(tests?|mutations?|checks?|gates?|merge-gate|CI|types?|schemas?|constraints?|lint|alerts?|"
                   r"assert(?:s|ion)?|validat(?:es?|ion|or))\b", re.I)
NOT_TESTED = "Not tested"
PLANNED_LABEL = "planned-test"
LIST_ITEM = re.compile(r"^[ \t]*(?:[-*+]|\d+[.)])[ \t]+(.+)$", re.M)
# "#12" (not "&#12;" or "repo#12") or this form of URL: https://github.com/OWNER/REPO/issues/12
ISSUE_REF = re.compile(r"https://github\.com/([\w.-]+/[\w.-]+)/issues/(\d+)\b|(?<![\w&/])#(\d+)\b")
NOTHING_UNTESTED = re.compile(r"^\s*(?:nothing|none)\b\W+(\w+\W+){4,}", re.I)
DUE = re.compile(r"\bDue\W{0,4}(\d{4}-\d{2}-\d{2})\b", re.I)   # "**Due: 2026-11-06**", "Due 2026-11-06"
MIN_SECTION_WORDS = 8
ANY_HEADING = re.compile(r"^#{1,6}\s*(?:\d+\.\s*)?(.+?)\s*:?\s*$", re.M)   # "### 1. Safety" reads as "Safety"
NOT_MEASURED = re.compile(r"not measured\W+(\w+\W+){4,}", re.I)
PERF_TABLE = re.compile(r"^\|[^\n]*\bbefore\b[^\n]*\bafter\b[^\n]*\bdelta\b[^\n]*\|\s*$\n^\|[\s:|-]+\|\s*$\n^\|.*\|\s*$", re.I | re.M)
SIGNAL_WORDS = re.compile(r"\b(traces?|metrics?|logs?|spans?)\b", re.I)
PLACEHOLDERS = re.compile(r"\b(TODO|TBD|FIXME|lorem ipsum)\b|<[a-z][^>]*>", re.I)


def section(body: str, managed: bool = False) -> str | None:
    """The text under the "In three sentences" heading, up to the next heading or rule, or None. The run line the
    check writes itself is left out unless managed=True, so it never counts as one of the author's sentences."""
    m = HEADING.search(body or "")
    if not m:
        return None
    rest = body[m.end():]
    n = NEXT_SECTION.search(rest)
    raw = rest[: n.start()] if n else rest
    return COMMENT.sub("", raw if managed else MANAGED.sub("", raw)).strip()


def with_run_link(body: str, run_url: str, head_sha: str) -> str:
    """The description with this run linked in "In three sentences": the check's own line is added when the author
    linked no run, rewritten whenever it names another run (a new head, or a retry on the same head after the run it
    named was cancelled by a description edit or a lost runner), and the body is returned unchanged otherwise.
    An edit made with the job token starts no new run, so rewriting on every run cannot loop."""
    m = HEADING.search(body or "")
    if not m or not run_url or not head_sha:
        return body
    line = (f"<!-- ci-kit:run -->Tested in [this run]({run_url}) on commit `{head_sha[:7]}` "
            f"(written by ci-kit).<!-- /ci-kit:run -->")
    old = MANAGED.search(body, m.end())
    if old:
        return body if f"({run_url})" in old.group(1) and f"`{head_sha[:7]}`" in old.group(1) else \
            body[:old.start()] + line + body[old.end():]
    if RUN_LINK.search(section(body) or ""):
        return body   # the author linked a run by hand; run_problems checks it tested this head
    rest = body[m.end():]
    n = NEXT_SECTION.search(rest)
    end = m.end() + (n.start() if n else len(rest))
    head = body[:end].rstrip("\n")
    return head + "\n" + line + "\n\n" + body[end:].lstrip("\n")


def sentences(text: str) -> list[str]:
    """Split plain prose into sentences; links count by their text, and the dots inside URLs, decimals,
    dotted names and abbreviations never end one (NOT_AN_END)."""
    t = MD_LINK.sub(r"\1", text)
    for p in NOT_AN_END:
        t = p.sub(lambda m: m.group(0).replace(".", "․"), t)
    t = " ".join(t.split())
    parts = [p.strip() for p in END.split(t)]
    return [p.replace("․", ".") for p in parts if re.search(r"\w", p)]


# Jobs whose failure a linked run may carry and still prove the change was tested: the summary check
# itself and the gate that reads it. Since repos run CI on pull requests and pushes to main only
# (Actions minutes, Research Gate 69870), a PR's only run fails pr-summary until its description links
# that very run; requiring a fully green run would make the first passing description impossible.
SUMMARY_ONLY = {"pr-summary", "merge-gate"}
# Jobs that run only on the weekly schedule and are skipped on every pull request by design; skipped is
# their normal state in a PR's run. Any other conclusion (failure, cancelled) still refuses the run.
SCHEDULE_ONLY = {"planned-tests"}


def tested_except_summary(fetch, repo: str, run_id: str) -> bool:
    """True when the run completed and every job but pr-summary and merge-gate succeeded (a weekly-only job may be skipped)."""
    try:
        jobs = (fetch(f"repos/{repo}/actions/runs/{run_id}/jobs?per_page=100") or {}).get("jobs") or []
    except Exception:  # noqa: BLE001 -- jobs that cannot be read are not proof
        return False
    others = [j for j in jobs if j.get("name") not in SUMMARY_ONLY
              and not (j.get("name") in SCHEDULE_ONLY and j.get("conclusion") == "skipped")]
    return bool(others) and all(j.get("conclusion") == "success" for j in others)


def run_problems(urls: list[str], repo: str, branch: str, fetch, head_sha: str = "", current_run: str = "") -> list[str]:
    """None of the linked runs proves anything unless at least one is this repo's, on this branch, tested the pull
    request's current head commit (head_sha, when known), and passed (every job succeeded, or every job but pr-summary
    and merge-gate did: SUMMARY_ONLY). A link to current_run (the run doing this check) is accepted as it stands:
    merge-gate judges its jobs in this same run.
    fetch(api_path) -> dict is the GitHub API call (injected so tests need no network)."""
    seen = []
    for url in urls:
        m = re.match(r"https://github\.com/([\w.-]+/[\w.-]+)/actions/runs/(\d+)", url)
        if not m:
            continue
        if m.group(1).lower() != repo.lower():
            seen.append(f"{url} belongs to {m.group(1)}, not {repo}")
            continue
        if current_run and m.group(2) == str(current_run):
            return []
        try:
            run = fetch(f"repos/{repo}/actions/runs/{m.group(2)}")
        except Exception as exc:  # noqa: BLE001 -- any failure to look it up means it is not verified
            seen.append(f"{url} could not be looked up ({type(exc).__name__})")
            continue
        if run.get("head_branch") != branch:
            seen.append(f"{url} ran on {run.get('head_branch')}, not this pull request's branch {branch}")
        elif head_sha and run.get("head_sha") != head_sha:
            seen.append(f"{url} tested commit {str(run.get('head_sha'))[:7]}, not this pull request's head {head_sha[:7]}: "
                        "remove the link and ci-kit links this run, or link a run of the head commit")
        elif run.get("conclusion") == "success":
            return []
        elif run.get("status") == "completed" and run.get("conclusion") == "failure" and \
                tested_except_summary(fetch, repo, m.group(2)):
            return []
        else:
            seen.append(f"{url} did not pass ({run.get('conclusion') or run.get('status')})")
    return ['"In three sentences" links no passing run of this repository on this branch: ' + "; ".join(seen)]


def problems(body: str, verify=None) -> list[str]:
    s = section(body)
    if s is None:
        return ['no "In three sentences" section: start the description with it (see the PR template)']
    if not s:
        return ['"In three sentences" is empty: say what we were not getting before, how this PR changes it, '
                "what was tested, and why that keeps giving confidence as we scale"]
    out = []
    n = len(sentences(s))
    if n > MAX_SENTENCES:
        out.append(f'"In three sentences" has {n} sentences: say it in {MAX_SENTENCES} or fewer')
    words = len(URL.sub("", MD_LINK.sub(r"\1", s)).split())
    if words > MAX_WORDS:
        out.append(f'"In three sentences" has {words} words: keep it to {MAX_WORDS} so it reads in one breath')
    links = RUN_LINK.findall(section(body, managed=True) or "")
    if not links:
        out.append('"In three sentences" links no GitHub Actions run: in CI ci-kit links the run itself when the job '
                   "has `pull-requests: write`; otherwise link the run that proves what was tested")
    elif verify is not None:
        out += verify(links)
    if PLACEHOLDERS.search(s):
        out.append('"In three sentences" still has placeholder text (TODO, TBD or <...>)')
    return out


def research_problems(body: str, root: str = ".", notices: list[str] | None = None) -> list[str]:
    """Every Research Gate run the description names has a saved, scholarly and neutral, non-HOLD record whose
    figures are in the evidence items its lines cite. Non-blocking findings go to `notices` when it is given."""
    runs = list(dict.fromkeys(RESEARCH_CITE.findall(COMMENT.sub("", body or ""))))
    if not runs:
        return ["names no Research Gate run: run the gate on the approach (it frames the question neutral and "
                "scholarly), save the record to docs/research/<run>-<topic>.md, and name the run here"]
    out = []
    folder = os.path.join(root, "docs", "research")
    for run in runs:
        files = sorted(f for f in (os.listdir(folder) if os.path.isdir(folder) else [])
                       if f == f"{run}.md" or f.startswith(f"{run}-") and f.endswith(".md"))
        if not files:
            out.append(f"Research Gate {run} has no record in docs/research/: save the run there so the reviewer can read it")
            continue
        text = open(os.path.join(folder, files[0]), encoding="utf-8").read()
        m = RESEARCHED.search(text)
        asked = (m.group(1) if m else "").lower()
        if not (all(w in asked for w in SCHOLARLY) and ("weak" in asked or "absent" in asked)):
            out.append(f"Research Gate {run} was not framed scholarly and neutral: its researched question does not ask "
                       "for peer-reviewed studies first, for findings that contradict common advice, and for weak or "
                       "absent evidence to be named")
        if re.search(r"Verdict \*\*HOLD\*\*", text):
            out.append(f"Research Gate {run} is HOLD: that run is not evidence, re-run it")
        try:
            figure_problems, figure_notices = check_research_figures.check(os.path.join(folder, files[0]))
        except RuntimeError as exc:  # no Node, or the ledger crashed: fail closed
            figure_problems, figure_notices = [f"Research Gate {run}: figures not checked, {exc}"], []
        out += figure_problems
        if notices is not None:
            notices += figure_notices
    return out


def report_sections(body: str) -> dict[str, str]:
    """{required heading: the text under it up to the next heading} for every required heading present.
    A heading matches when it starts with the required name ("Safety", "Safety and rollback")."""
    text = COMMENT.sub("", body or "")
    heads = list(ANY_HEADING.finditer(text))
    out: dict[str, str] = {}
    for i, h in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        for name in REPORT_SECTIONS:
            if name not in out and h.group(1).lower().replace("\u2019", "'").startswith(name.lower()):
                out[name] = text[h.end():end].strip()
    return out


# ROOT CAUSE (Thor 2026-11-13: "hold development accountable to doing a 5 why so that we get as close as possible to a
# true root cause and fix that"; Research Gate 126484). A fix PR ("Fixes #n") carries a "Root cause (5 whys)" section:
# at least five numbered whys, each citing evidence a reviewer can open (a link, an issue, a run, a commit, a file or
# a measured number); a root cause category from a fixed list; and the fix level. The one measured study found
# reviewers agreed on 54% of free-text causes but 68% to 87% once causes were classified against a fixed list, so the
# category is required. A linear chain can force a complex failure into one arbitrary cause (BMJ Quality & Safety),
# so branches (3a, 3b) are allowed and count. Whether the causes are right stays the reviewer's read: no study shows
# any method reliably reaches a true root cause.
ROOT_CAUSE_HEADING = "Root cause (5 whys)"
FIX_REF = re.compile(r"(?i)(?<![\w-])fix(?:e[sd])?:?\s+(?:[\w.-]+/[\w.-]+)?#(\d+)\b")
WHY_LINE = re.compile(r"^\s*(?:[-*]\s*)?(\d+[a-z]?)[.)]\s+(.+)$", re.M)
WHY_EVIDENCE = re.compile(
    r"https?://\S+|(?<![\w&])#\d+\b|\bruns?\s+\d{6,}\b|\b[0-9a-f]{7,40}\b|"
    r"`[^`]*[/.][^`]*`|\b[\w./-]+\.(?:py|ya?ml|toml|json|md|bicep|sh|js|ts|sql)(?::\d+)?\b|"
    r"\b\d+(?:[.,]\d+)?\s*(?:%|ms|s|sec|seconds?|min(?:utes?)?|h|hours?|days?|MB|GB|KB|rows?|runs?|entries|files?|tests?|"
    r"times|x|calls?|requests?|errors?)\b", re.I)
ROOT_CAUSE_CATEGORIES = ("code defect", "test gap", "missing guard", "process", "tooling or CI", "configuration",
                         "dependency or vendor", "requirements", "data", "capacity or performance", "knowledge or docs")
CATEGORY_LINE = re.compile(r"^\s*(?:[-*]\s*)?\**category:?\**:?\s*(.+)$", re.I | re.M)
FIX_LEVEL_LINE = re.compile(r"^\s*(?:[-*]\s*)?\**fix level:?\**:?\s*(.+)$", re.I | re.M)
ROOT_LINE = re.compile(r"^\s*(?:[-*]\s*)?\**root cause:?\**:?\s*(\S.{7,})$", re.I | re.M)
MIN_WHYS = 5
REPRO_LINE = re.compile(r"^\s*(?:[-*]\s*)?\**reproduced by:?\**:?\s*(.+)$", re.I | re.M)
# VALUE CLAIM (Thor 2026-11-13, Research Gate 126555): a pull request proves an enhancement works; its value shows only
# after release (DORA measures delivery, not value; live experiments run after merge). So an enhancement states its
# expected outcome and baseline up front, names the tests that prove it works, and links the follow-up issue that
# measures the value on a date. CI checks the structure and the evidence, never the value itself.
VALUE_HEADING = "Value claim"
VALUE_LINES = {"Expected outcome": re.compile(r"^\s*(?:[-*]\s*)?\**expected outcome:?\**:?\s*(\S.{7,})$", re.I | re.M),
               "Baseline": re.compile(r"^\s*(?:[-*]\s*)?\**baseline:?\**:?\s*(\S.+)$", re.I | re.M),
               "Proof it works": re.compile(r"^\s*(?:[-*]\s*)?\**proof it works:?\**:?\s*(\S.+)$", re.I | re.M),
               "Value check": re.compile(r"^\s*(?:[-*]\s*)?\**value check:?\**:?\s*(\S.+)$", re.I | re.M)}
TEST_NAME = re.compile(r"\btest_\w+")
ISO_DATE = re.compile(r"\b20\d\d-\d\d-\d\d\b")


def _section_text(body: str, name: str) -> str | None:
    text = COMMENT.sub("", body or "")
    heads = list(ANY_HEADING.finditer(text))
    for i, h in enumerate(heads):
        if h.group(1).lower().startswith(name.lower()):
            end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
            return text[h.end():end].strip()
    return None


def pr_kind(body: str, labels=()) -> str | None:
    """'fix', 'enhancement' or None. A type label decides (type:fix, type:enhancement); with neither, a description
    that says Fixes #n is a fix. Labels are the record GitHub keeps, so agents and CI read the same thing. Pure."""
    names = {str(n).lower() for n in labels or ()}
    if "type:fix" in names:
        return "fix"
    if "type:enhancement" in names:
        return "enhancement"
    return "fix" if FIX_REF.search(COMMENT.sub("", body or "")) else None


def root_cause_problems(body: str, labels=()) -> list[str]:
    """A fix PR's root cause section: how the failure was reproduced, then the 5 whys, checked for structure and
    evidence only. Research Gate 126494: isolating the failing change against a known-good baseline (a failing test,
    a bisected commit, a diff against a good run) is the most checkable step, so it comes first. A PR that is not a
    fix is not held to it. Pure."""
    if pr_kind(body, labels) != "fix":
        return []
    txt = _section_text(body, "Root cause")
    if txt is None:
        return [f'no "{ROOT_CAUSE_HEADING}" section: a fix PR asks why at least {MIN_WHYS} times, one numbered line '
                "per why, each citing evidence, then gives the root cause, its category and the fix level"]
    out = []
    whys = WHY_LINE.findall(txt)
    if len(whys) < MIN_WHYS:
        out.append(f'"{ROOT_CAUSE_HEADING}" has {len(whys)} numbered whys: ask why at least {MIN_WHYS} times '
                   "(branches such as 3a and 3b count)")
    bare = [n for n, line in whys if not WHY_EVIDENCE.search(line)]
    if bare:
        out.append(f'"{ROOT_CAUSE_HEADING}": why {", ".join(bare)} cite(s) no evidence: link a run, issue, commit or '
                   "file, or give the measured number")
    rep = REPRO_LINE.search(txt)
    if not rep or not WHY_EVIDENCE.search(rep.group(1)):
        out.append(f'"{ROOT_CAUSE_HEADING}" has no "Reproduced by:" line citing the failing test, bisected commit or '
                   "known-good comparison that pins the failure down")
    if not ROOT_LINE.search(txt):
        out.append(f'"{ROOT_CAUSE_HEADING}" has no "Root cause:" line naming the cause the whys end at')
    cat = CATEGORY_LINE.search(txt)
    if not cat or not any(c.lower() in cat.group(1).lower() for c in ROOT_CAUSE_CATEGORIES):
        out.append(f'"{ROOT_CAUSE_HEADING}" has no "Category:" line naming one of: {", ".join(ROOT_CAUSE_CATEGORIES)}')
    lvl = FIX_LEVEL_LINE.search(txt)
    if not lvl or not re.search(r"\b(root cause|symptom)\b", lvl.group(1), re.I):
        out.append(f'"{ROOT_CAUSE_HEADING}" has no "Fix level:" line saying root cause or symptom')
    elif re.search(r"\bsymptom\b", lvl.group(1), re.I) and not re.search(r"(?<![\w&])#\d+\b", lvl.group(1)):
        out.append(f'"{ROOT_CAUSE_HEADING}": a symptom fix links the issue that fixes the root cause on its "Fix level:" '
                   "line")
    return out


def value_claim_problems(body: str, labels=()) -> list[str]:
    """An enhancement's value claim: expected outcome, a baseline with its source (or "not measured" and how it will
    be), the tests that prove it works by name, and a dated follow-up issue that measures the value. Pure."""
    if pr_kind(body, labels) != "enhancement":
        return []
    txt = _section_text(body, VALUE_HEADING)
    if txt is None:
        return [f'no "{VALUE_HEADING}" section: an enhancement states its expected outcome, baseline, the tests that '
                "prove it works, and the dated issue that checks its value after release"]
    out = []
    got = {k: rx.search(txt) for k, rx in VALUE_LINES.items()}
    for k, m in got.items():
        if not m:
            out.append(f'"{VALUE_HEADING}" has no "{k}:" line')
    if got["Baseline"] and not (WHY_EVIDENCE.search(got["Baseline"].group(1))
                                or re.search(r"not measured\W+\w+", got["Baseline"].group(1), re.I)):
        out.append(f'"{VALUE_HEADING}": the baseline cites no source (a run, query, report or measured number); '
                   'if there is none yet, say "not measured" and how it will be')
    if got["Proof it works"] and not TEST_NAME.search(got["Proof it works"].group(1)):
        out.append(f'"{VALUE_HEADING}": "Proof it works:" names no test (test_...)')
    if got["Value check"] and not (ISO_DATE.search(got["Value check"].group(1))
                                   and re.search(r"(?<![\w&])#\d+\b", got["Value check"].group(1))):
        out.append(f'"{VALUE_HEADING}": "Value check:" gives the date (YYYY-MM-DD) and the follow-up issue (#n) that '
                   "measures the value")
    return out


def report_problems(body: str) -> list[str]:
    """Every report section is present and says something; performance has numbers or says why not;
    OpenTelemetry names the signals or says why not."""
    found, out = report_sections(body), []
    for name in REPORT_SECTIONS:
        if name not in found:
            out.append(f'no "{name}" section: the report has {", ".join(REPORT_SECTIONS)}')
            continue
        txt = found[name]
        if len(re.sub(r"[|:#*`-]", " ", txt).split()) < MIN_SECTION_WORDS:
            out.append(f'"{name}" says nothing ({MIN_SECTION_WORDS}+ words): fill it in or say plainly why it does not apply')
        elif PLACEHOLDERS.search(txt):
            out.append(f'"{name}" still has placeholder text (TODO, TBD or <...>)')
        elif name == "Why this can't happen again" and not GUARD.search(txt):
            out.append(f'"{name}" names no guard: say which test, mutation, check, gate, type or constraint fails '
                       f'if this class of issue comes back')
    perf = found.get("Performance and accuracy")
    if perf and not PERF_TABLE.search(perf) and not NOT_MEASURED.search(perf) and not PERF_JOB_REF.search(perf):
        out.append('"Performance and accuracy" has no before/after/delta table, does not point at the performance job, '
                   'and does not say "not measured" and why')
    otel = found.get("OpenTelemetry")
    if otel and not SIGNAL_WORDS.search(otel) and not NOT_MEASURED.search(otel):
        out.append('"OpenTelemetry" names no signal (traces, metrics, logs, spans) and does not say "not measured" and why')
    return out


# ── performance table (Boldwright/ci-kit #10; client-a/ci-kit-fork #10, Research Gate 69793) ──────────────
# A table typed by hand is not a measurement: every table in "Performance and accuracy" links the run that measured it.
TABLE = re.compile(r"^[ \t]*\|.*\|[ \t]*$\n^[ \t]*\|[ \t:|-]*-[ \t:|-]*\|[ \t]*$", re.M)
PERF_JOB_REF = re.compile(r"\bperformance job\b", re.I)
PERF_JOB = "performance"


def perf_table_problems(body: str, repo: str = "", branch: str = "", head_sha: str = "", fetch=None) -> list[str]:
    """A table in "Performance and accuracy" links a run (…/actions/runs/<id>); with fetch (in CI) one linked run must be
    this repository's, on this branch, of the head commit, with a `performance` job that passed. No table: nothing to
    check here (report_problems asks for numbers, the performance job, or "not measured" and why)."""
    perf = report_sections(body).get("Performance and accuracy")
    if not perf or not TABLE.search(perf):
        return []
    measured = RUN_LINK.findall(perf)
    if not measured:
        return ['"Performance and accuracy" has a table but links no run that measured it: a table typed by hand is not a '
                "measurement. Link the run whose performance job produced it (…/actions/runs/<id>), or drop the table and "
                "point at the performance job of the run linked above"]
    if fetch is None:
        return []
    seen = []
    for url in measured:
        m = re.match(r"https://github\.com/([\w.-]+/[\w.-]+)/actions/runs/(\d+)", url)
        if m.group(1).casefold() != repo.casefold():
            seen.append(f"{url} belongs to {m.group(1)}, not {repo}")
            continue
        try:
            run = fetch(f"repos/{repo}/actions/runs/{m.group(2)}") or {}
            jobs = (fetch(f"repos/{repo}/actions/runs/{m.group(2)}/jobs?per_page=100") or {}).get("jobs") or []
        except Exception as exc:  # noqa: BLE001 -- a run that cannot be read measured nothing anyone can see
            seen.append(f"{url} could not be looked up ({type(exc).__name__})")
            continue
        if run.get("head_branch") != branch:
            seen.append(f"{url} ran on {run.get('head_branch')}, not this pull request's branch {branch}")
        elif run.get("head_sha") != head_sha:
            seen.append(f"{url} measured commit {str(run.get('head_sha'))[:7]}, not this pull request's head {head_sha[:7]}")
        elif not any(j.get("name") == PERF_JOB and j.get("conclusion") == "success" for j in jobs):
            seen.append(f"{url} has no `{PERF_JOB}` job that passed")
        else:
            return []
    return ['"Performance and accuracy" has a table but no linked run measured it: ' + "; ".join(seen)]


def due_date(text: str) -> datetime.date | None:
    """The first "Due: YYYY-MM-DD" in an issue body, or None when there is none or it is not a real date."""
    m = DUE.search(text or "")
    try:
        return datetime.date.fromisoformat(m.group(1)) if m else None
    except ValueError:
        return None


def issue_problem(fetch, repo: str, number: str, today: datetime.date) -> str | None:
    """Why issue #number does not hold a planned test, or None when it does: open, an issue, labelled, dated, not past."""
    try:
        issue = fetch(f"repos/{repo}/issues/{number}") or {}
    except Exception as exc:  # noqa: BLE001 -- an issue that cannot be read is not a promise anyone can see
        return f"#{number} could not be looked up ({type(exc).__name__})"
    if "pull_request" in issue:
        return f"#{number} is a pull request, not an issue"
    if issue.get("state") != "open":
        return f"#{number} is {issue.get('state') or 'not open'}"
    if PLANNED_LABEL not in {(lab or {}).get("name") for lab in issue.get("labels") or []}:
        return f"#{number} has no {PLANNED_LABEL} label"
    due = due_date(issue.get("body") or "")
    if due is None:
        return f"#{number} has no Due: YYYY-MM-DD line"
    if due < today:
        return f"#{number} is overdue (due {due.isoformat()})"
    return None


def untested_problems(body: str, repo: str = "", fetch=None, today: datetime.date | None = None) -> list[str]:
    """Every "Not tested" item links an open, dated planned-test issue of this repository; with no item the section
    says "Nothing" and why. fetch(api_path) -> dict is the GitHub API (None: links are required but not looked up).
    A missing section is reported by report_problems."""
    found = report_sections(body).get(NOT_TESTED)
    if found is None:
        return []
    items = LIST_ITEM.findall(found)
    if not items:
        if NOTHING_UNTESTED.search(found):
            return []
        return ['"Not tested" lists no item and does not say "Nothing" and why: list each behaviour this PR did not '
                f"test, each with the {PLANNED_LABEL} issue that owes the test"]
    today = today or datetime.datetime.now(datetime.timezone.utc).date()
    out = []
    for i, item in enumerate(items, 1):
        refs = ISSUE_REF.findall(item)
        if not refs:
            out.append(f'"Not tested" item {i} links no {PLANNED_LABEL} issue: open one (label {PLANNED_LABEL}, a '
                       f'"Due: YYYY-MM-DD" line) and link it as #N: "{item.strip()[:70]}"')
            continue
        if fetch is None:
            continue
        why = []
        for other, url_num, hash_num in refs:
            if other and other.lower() != repo.lower():
                why.append(f"#{url_num} is in {other}, not {repo}: file the planned test in this repository")
                continue
            p = issue_problem(fetch, repo, url_num or hash_num, today)
            if p is None:
                break
            why.append(p)
        else:
            out.append(f'"Not tested" item {i} links no open, dated {PLANNED_LABEL} issue: ' + "; ".join(why))
    return out


def pr_event() -> tuple[bool, str, str, str, int]:
    """(is this a pull request event, its description, its head branch, its head commit, its number)."""
    path = os.environ.get("GITHUB_EVENT_PATH")
    if not path or not os.path.isfile(path):
        return False, "", "", "", 0
    event = json.load(open(path, encoding="utf-8"))
    pr = event.get("pull_request")
    head = (pr or {}).get("head") or {}
    return ((pr is not None), ((pr or {}).get("body") or ""), (head.get("ref") or ""), (head.get("sha") or ""),
            int((pr or {}).get("number") or 0))


TYPE_LABELS = ("type:fix", "type:enhancement")


def type_label_problems(labels, in_pr: bool) -> list[str]:
    """Every pull request carries exactly one type label, so the checks that apply are decided by what GitHub records,
    not by wording (Thor 2026-11-13: one type for fixes, another for enhancements, and blocking; ci-kit-fork #81).
    Outside a pull request event (a local --body check before the PR exists) there are no labels to read yet, so
    nothing is required. Pure."""
    if not in_pr:
        return []
    have = [n for n in (str(x).lower() for x in labels or ()) if n in TYPE_LABELS]
    if len(have) == 1:
        return []
    if not have:
        return ["no type label: add type:fix (the Root cause section applies) or type:enhancement (the Value claim applies)"]
    return ["both type labels: keep one, type:fix or type:enhancement"]


def in_pr_event() -> bool:
    """True when GitHub handed this job a pull request event."""
    path = os.environ.get("GITHUB_EVENT_PATH")
    if not path or not os.path.isfile(path):
        return False
    with open(path, encoding="utf-8") as fh:
        return bool((json.load(fh) or {}).get("pull_request"))


def pr_labels() -> list[str]:
    """The pull request's label names from the event GitHub hands the job, or [] outside one."""
    path = os.environ.get("GITHUB_EVENT_PATH")
    if not path or not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8") as fh:
        pr = (json.load(fh) or {}).get("pull_request") or {}
    return [l.get("name", "") for l in pr.get("labels") or []]


def github_fetch(api_path: str) -> dict:
    token = os.environ.get("GH_TOKEN", "")
    if not token:
        raise RuntimeError("no GH_TOKEN")
    api = os.environ.get("GITHUB_API_URL", "https://api.github.com")
    req = urllib.request.Request(f"{api}/{api_path}", headers={  # nosemgrep: dynamic-urllib-use-detected -- fixed GitHub API host
        "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=30) as r:  # nosec B310 -- https GitHub API only  # nosemgrep: dynamic-urllib-use-detected
        return json.load(r)


def github_patch(api_path: str, data: dict) -> dict:
    token = os.environ.get("GH_TOKEN", "")
    if not token:
        raise RuntimeError("no GH_TOKEN")
    api = os.environ.get("GITHUB_API_URL", "https://api.github.com")
    req = urllib.request.Request(f"{api}/{api_path}", data=json.dumps(data).encode(), method="PATCH", headers={  # nosemgrep: dynamic-urllib-use-detected -- fixed GitHub API host
        "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:  # nosec B310 -- https GitHub API only  # nosemgrep: dynamic-urllib-use-detected
        return json.load(r)


def github_post(api_path: str, data) -> dict:
    token = os.environ.get("GH_TOKEN", "")
    if not token:
        raise RuntimeError("no GH_TOKEN")
    api = os.environ.get("GITHUB_API_URL", "https://api.github.com")
    req = urllib.request.Request(f"{api}/{api_path}", data=json.dumps(data).encode(), method="POST", headers={  # nosemgrep: dynamic-urllib-use-detected -- fixed GitHub API host
        "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:  # nosec B310 -- https GitHub API only  # nosemgrep: dynamic-urllib-use-detected
        return json.load(r)


def link_this_run(body: str, repo: str, number: int, head_sha: str, run_id: str, notices: list[str], patch=None) -> str:
    """Writes this run's link into the description when it needs one (with_run_link) and returns the body checked.
    A failed write (no `pull-requests: write`, a fork's read-only token) is a notice, and the body is checked as it was."""
    server = os.environ.get("GITHUB_SERVER_URL", "https://github.com")
    new = with_run_link(body, f"{server}/{repo}/actions/runs/{run_id}" if run_id else "", head_sha)
    if new == body or not (repo and number):
        return body
    try:
        (patch or github_patch)(f"repos/{repo}/pulls/{number}", {"body": new})
    except Exception as exc:  # noqa: BLE001 -- unable to write: check the description as the author left it
        notices.append(f"could not link this run in the description ({type(exc).__name__}): give the pr-summary job "
                       "`pull-requests: write`, or link the run by hand")
        return body
    notices.append(f"linked this run in \"In three sentences\" for commit {head_sha[:7]}")
    return new


def gh_cli_fetch(api_path: str) -> dict:
    """The same REST read through the gh CLI, for a session with gh signed in and no GH_TOKEN."""
    r = subprocess.run(["gh", "api", api_path], capture_output=True, text=True, timeout=60)  # nosec B603 B607
    if r.returncode:
        raise RuntimeError((r.stderr.strip().splitlines() or ["gh api failed"])[-1][:160])
    return json.loads(r.stdout)


def local_fetch(api_path: str) -> dict:
    """GH_TOKEN when set (as in CI), otherwise the gh CLI."""
    return github_fetch(api_path) if os.environ.get("GH_TOKEN") else gh_cli_fetch(api_path)


FLOOR_NOT_CHECKED = ("not checked offline: the open quality-floor rule (a PR must fix or link one), and whether each "
                     "\"Not tested\" link is an open planned-test issue with a Due line. "
                     "Run with --repo OWNER/REPO to check both before opening the PR")


def floor_problems(body: str, repo: str = "", fetch=None) -> list[str]:
    """UX FLOOR (2026-10-31, ported from client-a/ci-kit-fork, Research Gate 69775): while the repo has an open issue
    labelled quality-floor (a page under 90 on Findability, filed by otel-contract), the pull request fixes or links one.
    Fails closed: issues that cannot be read are a problem naming the permission. Offline (--body) nothing is looked up."""
    if not (repo and fetch):
        return []
    try:
        rows = fetch(f"repos/{repo}/issues?labels=quality-floor&state=open&per_page=100") or []
    except Exception as exc:  # noqa: BLE001 -- cannot see the issues: fail closed with the fix
        return [f"open quality-floor issues could not be read ({type(exc).__name__}): give the pr-summary job issues: read"]
    return ux_floor.floor_issue_problems(body, sorted(i["number"] for i in rows if "pull_request" not in i))


def base_ref() -> str:
    """The pull request's base branch from the event GitHub hands the job ("" outside a pull request)."""
    path = os.environ.get("GITHUB_EVENT_PATH")
    if not path or not os.path.isfile(path):
        return ""
    return (((json.load(open(path, encoding="utf-8")).get("pull_request") or {}).get("base") or {}).get("ref") or "")


def screenshot_problems(body: str, repo: str = "", number: int = 0, refs: list[str] | None = None, fetch=None,
                        changed: list[str] | None = None, notices: list[str] | None = None, root: str = ".") -> list[str]:
    """SCREENSHOTS (ci-kit #66): a visual change shows before and after images that load (check_screenshots.problems).
    The changed files come from the GitHub API in CI, or from `changed` offline. Files that cannot be listed fail
    closed with the permission to give. Offline with no file list there is nothing to judge."""
    if changed is None:
        if not (repo and number and fetch):
            return []
        try:
            changed = check_screenshots.changed_files(fetch, repo, number)
        except Exception as exc:  # noqa: BLE001 -- cannot see the files: fail closed with the fix
            return [f"[screenshot] this pull request's files could not be listed ({type(exc).__name__}): give the "
                    "pr-summary job pull-requests: read"]
    return check_screenshots.problems(body, changed, repo, refs or [], fetch, check_screenshots.load_config(root), notices)


def main(argv: list[str]) -> int:
    verify, fetch, repo = None, None, ""
    number = 0
    branch = head_sha = ""   # a pull request's head, read from the event in CI (the performance table lookup)
    notices: list[str] = []
    run_notes: list[str] = []
    number, changed = 0, None
    if "--changed" in argv:   # offline: the pull request's changed files, one per line (the screenshot rule)
        changed = open(argv[argv.index("--changed") + 1], encoding="utf-8").read().split("\n")
    floor_repo, floor_fetch, floor_note = "", None, ""
    if "--body" in argv:   # offline: links are required, but neither runs nor issues are looked up
        body, is_pr = open(argv[argv.index("--body") + 1], encoding="utf-8").read(), True
        if "--repo" in argv:   # the one lookup a local check can make: the repo's issues (floor: Client A #72; Not tested: #145)
            floor_repo, floor_fetch = argv[argv.index("--repo") + 1], local_fetch
        else:
            floor_note = FLOOR_NOT_CHECKED
    else:
        is_pr, body, branch, head_sha, number = pr_event()
        repo, fetch = os.environ.get("GITHUB_REPOSITORY", ""), github_fetch
        run_id = os.environ.get("GITHUB_RUN_ID", "")
        if is_pr:
            body = link_this_run(body, repo, number, head_sha, run_id, run_notes)
        verify = lambda urls: run_problems(urls, repo, branch, github_fetch, head_sha, run_id)  # noqa: E731
    if not is_pr:
        print("not a pull request (push or schedule): there is no description to check")
        return 0
    for note in run_notes:
        print(f"ℹ️ {note}\n")
    bad = problems(body, verify) + report_problems(body) + research_problems(body, os.environ.get("GITHUB_WORKSPACE", "."), notices)
    bad += untested_problems(body, repo or floor_repo, fetch or floor_fetch)   # --body --repo looks up each link (ci-kit #145)
    bad += perf_table_problems(body, repo, branch, head_sha, fetch)   # Boldwright/ci-kit #10
    shot_notes: list[str] = []
    bad += screenshot_problems(body, repo, number, [head_sha, branch, base_ref()], fetch, changed, shot_notes,
                               os.environ.get("GITHUB_WORKSPACE", "."))   # ci-kit #66, Research Gate 76764
    bad += floor_problems(body, floor_repo or repo, floor_fetch or fetch)   # UX floor (Client A #21, Research Gate 69775)
    labels = [] if "--body" in argv else pr_labels()   # a --body check has no PR yet, so never this job's event labels
    bad += type_label_problems(labels, "--body" not in argv and in_pr_event())   # one type label per PR; a --body check has no labels yet
    bad += root_cause_problems(body, labels)   # fix PRs: the 5 whys (Thor 2026-11-13, Research Gate 126484)
    bad += value_claim_problems(body, labels)   # enhancements: the value claim (Research Gate 126555)
    # the unknowns ledger (agent harness PR 1, Thor 2026-11-16): every unverified fact is listed, too many get a person
    ledger_branch = argv[argv.index("--branch") + 1] if "--branch" in argv else (branch or os.environ.get("GITHUB_HEAD_REF", ""))
    add_label = None
    if repo and number:
        add_label = lambda name: github_post(f"repos/{repo}/issues/{number}/labels", {"labels": [name]})  # noqa: E731
    bad += check_unknowns.check(body, pathlib.Path(os.environ.get("GITHUB_WORKSPACE", ".")), ledger_branch, labels,
                                add_label, notices)
    if bad:
        print("## PR summary: ❌ not ready\n")
        print("\n".join(f"- {b}" for b in bad))
    else:
        print("## PR summary: ✅\n")
        print("> " + " ".join(section(body).split()))
    if floor_note:
        print(f"\n**{floor_note}**")
    if notices:
        print("\n### Research notices (not blocking)\n")
        print("\n".join(f"- {n}" for n in notices))
    if shot_notes:
        print("\n### Screenshot notices (not blocking)\n")
        print("\n".join(f"- {n}" for n in shot_notes))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
