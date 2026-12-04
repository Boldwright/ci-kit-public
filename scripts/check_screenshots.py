"""check_screenshots: a pull request that changes what people see shows it, with images that load. (ci-kit #66)

BoldWright rule process_pr_visual_change_before_after_screenshot (Thor, 2026-11-02): screenshots are required for
anything people can see. On boldwright-websites #12 the screenshot was added only when Thor asked, and its link then
had two stray backticks before the URL, so the image did not load and nothing caught it. pr-summary already looks up
the run a description links instead of trusting the link; this does the same for screenshots.

What it checks, run from pr-summary (check_pr_summary.main):
  1. Is this a visual change? A changed file is visual when its suffix is a page, style or image one (VISUAL_SUFFIXES),
     or it matches a glob the repo adds in otel-contract.toml [screenshots].paths. Files under test fixtures, docs and
     .github are not (IGNORED), plus any glob in [screenshots].ignore. The pull request's files come from the GitHub API
     (pulls/{n}/files), or from --changed FILE offline.
  2. If it is, the description has a "Screenshot" section (heading "Screenshot", "Screenshots", "Screenshots: ...").
  3. The section shows before and after: it says both words, and has at least two images, or one image whose alt text
     names both (a side-by-side image).
  4. It covers phone and desktop: it names a phone width (390, phone, mobile) and a desktop one (1440, desktop), or says
     which one only and why ("desktop only: ...").
  5. Every image loads. Each ![alt](url) and <img src> is parsed: a malformed target fails as written (the #12 backticks).
     A file in this repository (github.com/OWNER/REPO/blob/REF/PATH?raw=true, /raw/REF/PATH, raw.githubusercontent.com)
     is looked up with the contents API at REF, which must be the head commit, the head branch or the base branch, and
     must be an image file. An upload to GitHub (github.com/user-attachments/..., user-images.githubusercontent.com) is
     accepted by its address: those need a signed-in browser, so CI cannot fetch them (a notice says so). Any other host
     fails: a private repository's screenshots stay in GitHub.
  6. Opt out with a reason: "No visual change: <reason of 5+ words>". The reason is printed for the reviewer.
Every problem starts with [screenshot]. A pull request with no visual file passes untouched.

    python check_screenshots.py --body FILE --changed FILE   # offline: images are parsed, not looked up
"""
from __future__ import annotations

import fnmatch
import os
import re
import sys
import urllib.parse

VISUAL_SUFFIXES = (".html", ".htm", ".astro", ".jsx", ".tsx", ".vue", ".svelte", ".mdx", ".liquid", ".hbs", ".njk",
                   ".ejs", ".css", ".scss", ".sass", ".less", ".svg", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".avif")
IGNORED = ("tests/fixtures/*", "*/tests/fixtures/*", "test/fixtures/*", "*/__fixtures__/*", "docs/*", ".github/*")
IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".avif", ".svg")

HEADING = re.compile(r"^#{1,6}\s*Screenshots?\b[^\n]*$", re.I | re.M)
ANY_HEADING = re.compile(r"^#{1,6}\s", re.M)
COMMENT = re.compile(r"<!--.*?-->", re.S)
MD_IMAGE = re.compile(r"!\[([^\]]*)\]\(([^)]*)\)")
HTML_IMAGE = re.compile(r"<img\b[^>]*>", re.I)
ATTR = re.compile(r"""\b(src|alt)\s*=\s*(?:"([^"]*)"|'([^']*)')""", re.I)
OPT_OUT = re.compile(r"\bno visual change\s*[:.-]\s*((?:\S+\s+){4,}\S+)", re.I)
CLEAN_URL = re.compile(r"^https://[^\s`'\"<>]+$")
PHONE = re.compile(r"\b(390|375|360|414|430)\s*(?:px)?\b|\b(phone|mobile)\b", re.I)
DESKTOP = re.compile(r"\b(1440|1280|1366|1920)\s*(?:px)?\b|\bdesktop\b", re.I)
ONLY = re.compile(r"\b(phone|mobile|desktop)\s+only\b|\bonly\s+(?:on\s+)?(phone|mobile|desktop)\b", re.I)
GITHUB_FILE = re.compile(r"^https://github\.com/([\w.-]+/[\w.-]+)/(?:blob|raw)/(.+)$")
RAW_FILE = re.compile(r"^https://raw\.githubusercontent\.com/([\w.-]+/[\w.-]+)/(.+)$")
UPLOADS = re.compile(r"^https://(?:github\.com/user-attachments/(?:assets|files)/|user-images\.githubusercontent\.com/|"
                     r"private-user-images\.githubusercontent\.com/)\S+$")


def visual_files(changed: list[str], config: dict | None = None) -> list[str]:
    """The changed files that change what people see: page, style and image suffixes, plus the repo's own globs,
    minus fixtures, docs, .github and the repo's ignore globs."""
    cfg = (config or {}).get("screenshots") or {}
    extra, ignore = list(cfg.get("paths") or []), list(IGNORED) + list(cfg.get("ignore") or [])
    out = []
    for f in changed:
        f = f.strip()
        if not f or any(fnmatch.fnmatch(f, g) for g in ignore):
            continue
        if f.lower().endswith(VISUAL_SUFFIXES) or any(fnmatch.fnmatch(f, g) for g in extra):
            out.append(f)
    return out


def section(body: str) -> str | None:
    """The text under the Screenshot heading, up to the next heading, with HTML comments removed; None when absent."""
    m = HEADING.search(body or "")
    if not m:
        return None
    rest = body[m.end():]
    n = ANY_HEADING.search(rest)
    return COMMENT.sub("", rest[: n.start()] if n else rest).strip()


def images(text: str) -> list[tuple[str, str]]:
    """(alt, target) for every markdown and HTML image, the target exactly as written."""
    out = [(alt, target) for alt, target in MD_IMAGE.findall(text)]
    for tag in HTML_IMAGE.findall(text):
        attrs = {k.lower(): (a if a is not None and a != "" else b) for k, a, b in ATTR.findall(tag)}
        out.append((attrs.get("alt", ""), attrs.get("src", "")))
    return out


def split_ref(rest: str, refs: list[str]) -> tuple[str, str] | None:
    """(ref, path) for 'REF/PATH' where REF is one of refs (a branch name may contain slashes); None when no ref fits."""
    path = rest.split("?", 1)[0].split("#", 1)[0]
    for ref in sorted({r for r in refs if r}, key=len, reverse=True):
        if path.startswith(ref + "/"):
            return ref, urllib.parse.unquote(path[len(ref) + 1:])
    return None


def image_problem(target: str, repo: str, refs: list[str], fetch, notices: list[str]) -> str | None:
    """Why this image would not load for the reviewer, or None. fetch(api_path) -> dict is the GitHub API (None: offline,
    the address is parsed but not looked up)."""
    shown = target if len(target) <= 120 else "..." + target[-117:]   # the end names the file
    if not CLEAN_URL.match(target or ""):
        start = target if len(target) <= 120 else target[:117] + "..."   # the start is where a stray character sits
        return f"[screenshot] image link `{start}` is not a clean https URL (stray backticks, quotes, spaces or empty), so it will not load"
    if UPLOADS.match(target):
        notices.append(f"[screenshot] {shown} is a GitHub upload: it loads for signed-in reviewers and CI cannot fetch it")
        return None
    m = GITHUB_FILE.match(target) or RAW_FILE.match(target)
    if not m:
        return (f"[screenshot] {shown} is not in this repository or a GitHub upload: commit the image to the branch and link "
                "blob/<branch>/<path>?raw=true, or drag it into the description")
    if m.group(1).lower() != (repo or m.group(1)).lower():
        return f"[screenshot] {shown} is in {m.group(1)}, not {repo}: reviewers of this repository may not see it"
    found = split_ref(m.group(2), refs)
    if not found:
        return (f"[screenshot] {shown} points at a ref that is not this pull request's head commit, head branch or base "
                "branch: a screenshot of other code proves nothing about this change")
    ref, path = found
    if not path.lower().endswith(IMAGE_SUFFIXES):
        return f"[screenshot] {shown} is not an image file ({', '.join(IMAGE_SUFFIXES)})"
    if fetch is None:
        return None
    try:
        info = fetch(f"repos/{repo}/contents/{urllib.parse.quote(path)}?ref={urllib.parse.quote(ref, safe='')}") or {}
    except Exception as exc:  # noqa: BLE001 -- a file that cannot be read is not shown to anyone
        return f"[screenshot] {shown} could not be found at {ref[:12]} ({type(exc).__name__}): the image will not load"
    if info.get("type") != "file":
        return f"[screenshot] {shown} is not a file at {ref[:12]}"
    return None


def problems(body: str, changed: list[str], repo: str = "", refs: list[str] | None = None, fetch=None,
             config: dict | None = None, notices: list[str] | None = None) -> list[str]:
    """Every [screenshot] problem with this description for these changed files ([] when nothing visual changed)."""
    notices = notices if notices is not None else []
    visual = visual_files(changed, config)
    if not visual:
        return []
    named = ", ".join(f"`{f}`" for f in visual[:5]) + (f" and {len(visual) - 5} more" if len(visual) > 5 else "")
    s = section(body)
    if s is None:
        return [f"[screenshot] this pull request changes what people see ({named}) and has no Screenshot section: add "
                "before and after images at phone (390) and desktop (1440) width, or \"No visual change: <reason>\""]
    opt = OPT_OUT.search(s)
    if opt:
        notices.append(f"[screenshot] no screenshot, the author says: {' '.join(opt.group(1).split())}")
        return []
    if re.search(r"\bno visual change\b", s, re.I):
        return ['[screenshot] "No visual change" needs a reason of five words or more, for the reviewer to judge']
    imgs = images(s)
    if not imgs:
        return [f"[screenshot] the Screenshot section has no image, and this pull request changes {named}"]
    out = []
    # The words the reader sees: alt text in place of each image, links by their text, no URLs (a file named
    # before-after.png does not say which image is which).
    words = HTML_IMAGE.sub(" ", MD_IMAGE.sub(lambda m: f" {m.group(1)} ", s))
    words = re.sub(r"https?://\S+", " ", re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", words)).lower()
    words += " " + " ".join(a.lower() for a, _ in images(s))
    paired = any("before" in a.lower() and "after" in a.lower() for a, _ in imgs)
    if not ("before" in words and "after" in words) or (len(imgs) < 2 and not paired):
        out.append("[screenshot] show before and after: two images, or one side-by-side image whose alt text says before and after")
    if not ONLY.search(s) and not (PHONE.search(s) and DESKTOP.search(s)):
        out.append("[screenshot] cover phone (390) and desktop (1440) width, or say which one only and why "
                   '("desktop only: the phone layout does not change")')
    for _, target in imgs:
        p = image_problem(target, repo, refs or [], fetch, notices)
        if p:
            out.append(p)
    return out


def changed_files(fetch, repo: str, number: int) -> list[str]:
    """The pull request's changed file names from the GitHub API (pulls/{n}/files, up to 3,000 files)."""
    out: list[str] = []
    for page in range(1, 31):
        rows = fetch(f"repos/{repo}/pulls/{number}/files?per_page=100&page={page}") or []
        out += [r.get("filename", "") for r in rows]
        if len(rows) < 100:
            break
    return out


def load_config(root: str = ".") -> dict:
    """The repo's otel-contract.toml, for its optional [screenshots] paths and ignore globs ({} when absent)."""
    path = os.path.join(root, "otel-contract.toml")
    if not os.path.isfile(path):
        return {}
    import tomllib
    with open(path, "rb") as fh:
        return tomllib.load(fh)


def main(argv: list[str]) -> int:
    body = open(argv[argv.index("--body") + 1], encoding="utf-8").read() if "--body" in argv else ""
    changed = open(argv[argv.index("--changed") + 1], encoding="utf-8").read().split("\n") if "--changed" in argv else []
    notices: list[str] = []
    bad = problems(body, changed, config=load_config(), notices=notices)
    print("\n".join(f"- {b}" for b in bad) or "screenshots: ok")
    print("\n".join(f"- {n}" for n in notices))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
