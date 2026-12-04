"""ux_floor: pages a repo ships are findable, and an open quality-floor issue is fixed by the next PR (Client A #21).

Ported 2026-10-31 from client-a/ci-kit-fork 5864225; every contract problem starts with [ux]. Research Gate 69775. Thor's rule (2026-10-29, process_quality_floor_90_beautiful_and_findability): anything with a
screen scores 90+ on the Beautiful Scale and, where public, on Findability; a score under 90 files a GitHub issue
labelled `quality-floor` that the next PR to the repo must fix.

Built here, deterministic only (an LLM or vision judge may flag but never decides, Client A #20). Research Gate 69775
found Google treats noindex as the one hard exclusion and the other on-page signals as hints, and no evidence for any
numeric threshold, so the two kinds are handled differently:
  * Blocking now: a noindex on a public page, or a page whose server HTML has no visible words (Google recommends the
    main text in server HTML; a crawler that runs no script sees nothing).
  * Scored against Thor's floor: <title>, meta description, <html lang>, one <h1>, a canonical link and JSON-LD that
    parses, with the two blocking checks, out of 100. A page under FLOOR does not fail this PR: it opens (or keeps open)
    an issue labelled quality-floor naming what it lacks, which the next PR must fix (pr-summary). The 90 is Thor's
    policy (2026-10-29), not a threshold from evidence.
    Pages under [pages].login_only (behind a sign-in), and internal pages listed in [[page_exemptions]] with a reason,
    are exempt from Findability, as the rule exempts screens that are not public.
  * The floor issue: while the repo has an open issue labelled `quality-floor`, a pull request must close or link one
    ("Fixes #n", "Closes #n", "Refs #n"), or pr-summary fails. Checked in pr-summary (the job needs issues: read).
Not built: the Beautiful Scale score. Its A2, B and usability parts are judged from screenshots, and the run found LLM
judges inconsistent run to run, so it needs a calibration set agreeing with Thor's verdicts before it can file issues.
"""
from __future__ import annotations

import html.parser
import json
import pathlib
import re

FLOOR = 90
CHECKS = ("title", "description", "lang", "one h1", "canonical", "visible words", "indexable", "json-ld parses")


class _Page(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = ""
        self.in_title = self.in_script = self.in_style = False
        self.meta, self.links, self.h1, self.lang, self.words, self.jsonld = {}, [], 0, "", 0, []
        self._jsonld = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.lang = a.get("lang", "") or ""
        elif tag == "title":
            self.in_title = True
        elif tag == "meta" and a.get("name"):
            self.meta[a["name"].lower()] = a.get("content", "") or ""
        elif tag == "link":
            self.links.append(a)
        elif tag == "h1":
            self.h1 += 1
        elif tag == "script":
            self.in_script = True
            if (a.get("type") or "").lower() == "application/ld+json":
                self._jsonld = []
        elif tag == "style":
            self.in_style = True

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        elif tag == "script":
            self.in_script = False
            if self._jsonld is not None:
                self.jsonld.append("".join(self._jsonld))
                self._jsonld = None
        elif tag == "style":
            self.in_style = False

    def handle_data(self, data):
        if self.in_title:
            self.title += data
        elif self.in_script:
            if self._jsonld is not None:
                self._jsonld.append(data)
        elif not self.in_style:
            self.words += len(re.findall(r"\w+", data))


def score(text: str) -> tuple[int, list[str]]:
    """(Findability score out of 100, the checks it misses) for one page's raw HTML."""
    p = _Page()
    p.feed(text)
    missing = []
    if not p.title.strip():
        missing.append("title")
    if not p.meta.get("description", "").strip():
        missing.append("description")
    if not p.lang.strip():
        missing.append("lang")
    if p.h1 != 1:
        missing.append("one h1")
    if not any("canonical" in (lk.get("rel") or "").lower() and lk.get("href") for lk in p.links):
        missing.append("canonical")
    if p.words < 1:
        missing.append("visible words")
    if "noindex" in p.meta.get("robots", "").lower():
        missing.append("indexable")
    for block in p.jsonld:
        try:
            json.loads(block)
        except ValueError:
            missing.append("json-ld parses")
            break
    return round(100 * (len(CHECKS) - len(missing)) / len(CHECKS)), missing


BLOCKING = ("indexable", "visible words")


def problems(root: pathlib.Path, contract: dict, pages_detected: bool, under: list | None = None) -> tuple[list[str], list[str]]:
    """(blocking problems, report). Pages under the floor are appended to `under` as (page, score, missing)."""
    spec = contract.get("pages") or {}
    if not pages_detected and not spec:
        return [], []
    base = root / spec.get("dir", ".")
    # behind a sign-in, or an internal page already exempted from web RUM with a reason: not public
    exempt = [str(x) for x in spec.get("login_only", [])] + [str(e.get("path")) for e in contract.get("page_exemptions", [])
                                                             if str(e.get("reason", "")).strip()]
    files = sorted(p for p in base.rglob("*.html") if not {".git", "node_modules", "tests"} & set(p.relative_to(root).parts))
    out, rows = [], []
    for f in files:
        rel = str(f.relative_to(root))
        if any(rel.startswith(e) for e in exempt):
            rows.append(f"| `{rel}` | not public: exempt | |")
            continue
        s, missing = score(f.read_text(errors="ignore"))
        hard = [m for m in missing if m in BLOCKING]
        if hard:
            out.append(f"[ux] {rel}: {' and '.join(hard)} failed: "
                       + ("a public page must not carry noindex" if "indexable" in hard else "")
                       + ("; " if len(hard) == 2 else "")
                       + ("the server HTML has no visible words, so a crawler that runs no script sees an empty page"
                          if "visible words" in hard else ""))
        if s < FLOOR and under is not None:
            under.append((rel, s, missing))
        rows.append(f"| `{rel}` | {s} | {', '.join(missing) or 'none'} |")
    if pages_detected and not files:
        out.append(f"[ux] the repo has page files but no built HTML under {spec.get('dir', '.')}: name the build output "
                   "in [pages].dir so Findability is checked on what crawlers receive")
    report = ["### Findability (Research Gate 69775)", "", "| Page | Score | Missing |", "|---|---|---|", *rows, ""] if rows else []
    return out, report


FLOOR_LINK = re.compile(r"(?i)\b(?:fix(?:e[sd])?|close[sd]?|resolve[sd]?|refs?)\s+#(\d+)\b")


def floor_issue_problems(body: str, open_floor_issues: list[int]) -> list[str]:
    """While a quality-floor issue is open, a PR must close or link one of them."""
    if not open_floor_issues:
        return []
    linked = {int(n) for n in FLOOR_LINK.findall(body or "")}
    if linked & set(open_floor_issues):
        return []
    return [f"quality-floor issue(s) {', '.join('#' + str(n) for n in open_floor_issues)} are open: this PR must fix one "
            "(\"Fixes #n\") or link it (\"Refs #n\"), so a score under 90 is fixed by the next change"]


FLOOR_MARK = "<!-- ci-kit:quality-floor:{page} -->"


def file_floor_issues(under: list, repo: str, api) -> list[str]:
    """Open a quality-floor issue for each page under the floor that has none open. Returns problems (API failures)."""
    out = []
    if not under:
        return out
    try:
        open_ = api("GET", f"repos/{repo}/issues?labels=quality-floor&state=open&per_page=100")
    except Exception as exc:  # noqa: BLE001 -- cannot file: fail closed, the score must not vanish
        return [f"[ux] {len(under)} page(s) under the floor of {FLOOR}, but the quality-floor issue could not be filed "
                f"({type(exc).__name__}): give the otel-contract job issues: write"]
    for page, s, missing in under:
        mark = FLOOR_MARK.format(page=page)
        if any(mark in (i.get("body") or "") for i in open_):
            continue
        body = (f"{mark}\n\n`{page}` scores {s}/100 on Findability, under the quality floor of {FLOOR}.\n\n"
                f"Missing: {', '.join(missing)}.\n\nThe next pull request to this repo fixes it (\"Fixes #n\") or links it "
                "(\"Refs #n\"): pr-summary fails until one does.")
        try:
            api("POST", f"repos/{repo}/issues", {"title": f"Quality floor: {page} Findability {s}/100", "body": body,
                                                  "labels": ["quality-floor"]})
        except Exception as exc:  # noqa: BLE001
            out.append(f"[ux] {page} is under the floor but its quality-floor issue could not be opened "
                       f"({type(exc).__name__}): give the otel-contract job issues: write")
    return out
