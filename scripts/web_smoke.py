"""web_smoke: after a static site deploys, the live host serves the build, page for page, at the URLs people use.

Research Gate 86331 (2026-11-05): mocked and offline tests catch structural errors but not what only shows on the real
host and CDN, so a post-deploy check against the live endpoint is the gap to fill. Built from two failures that week on
Boldwright/boldwright-websites, each invisible to every PR test: a page answered /page with a 301 to /page/index.html
(the no-slash copies were never created, main runs 42048524736 and 42055518627), and a preview host kept serving the
old Framer site after the change meant to switch it (main run 42055375986).

For every built page (DIST/page/index.html, plus DIST/index.html) it asks the live host for /page and /page/ without
following redirects, and requires each answer to be 200, text/html, and byte-identical to the built file. Byte equality
is the point: a 200 from the wrong origin, a stale CDN copy or a placeholder page fails, which a status check alone
would pass.

    python scripts/web_smoke.py HOST DIST            # every page, both URL forms, a markdown report, exit 1 on any miss
    python scripts/web_smoke.py HOST DIST --slash-only   # sites that serve folders only at /page/
"""
from __future__ import annotations

import concurrent.futures
import pathlib
import sys
import urllib.error
import urllib.request

WORKERS = 8


def pages(dist: pathlib.Path) -> list[tuple[str, pathlib.Path]]:
    """(URL path, built file) for the home page and every folder page, in a stable order."""
    out = [("/", dist / "index.html")] if (dist / "index.html").is_file() else []
    for f in sorted(dist.rglob("index.html")):
        rel = f.relative_to(dist).as_posix()
        if rel != "index.html":
            out.append(("/" + rel[: -len("/index.html")], f))
    return out


def paths(dist: pathlib.Path, slash_only: bool = False) -> list[tuple[str, pathlib.Path]]:
    """Every URL to request: / , and for each folder page /page (unless slash_only) and /page/."""
    out = []
    for p, f in pages(dist):
        if p == "/":
            out.append((p, f))
            continue
        if not slash_only:
            out.append((p, f))
        out.append((p + "/", f))
    return out


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def _default_fetch(url: str) -> tuple[int, str, str, bytes]:
    """(status, content type, Location, body) for one GET, never following a redirect."""
    opener = urllib.request.build_opener(_NoRedirect)
    req = urllib.request.Request(url, headers={"User-Agent": "ci-kit web_smoke", "Accept-Encoding": "identity"})
    try:
        with opener.open(req, timeout=30) as r:
            return r.status, r.headers.get("Content-Type", ""), r.headers.get("Location", ""), r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Content-Type", ""), e.headers.get("Location", ""), e.read() or b""


def check_one(host: str, path: str, built: pathlib.Path, fetch=_default_fetch) -> str:
    """'' when https://HOST/PATH serves the built file, else the reason it does not."""
    try:
        status, ctype, location, body = fetch(f"https://{host}{path}")
    except Exception as exc:  # noqa: BLE001 - an unreachable host is a failed page, never a skip
        return f"{path}: {type(exc).__name__} {exc}"
    if status != 200:
        return f"{path}: {status}" + (f" to {location}" if location else "")
    if not ctype.startswith("text/html"):
        return f"{path}: served as {ctype or 'no content type'}, not text/html"
    if body != built.read_bytes():
        return f"{path}: 200 but not the built page (live {len(body)} B, build {built.stat().st_size} B)"
    return ""


def check(host: str, dist: pathlib.Path, slash_only: bool = False, fetch=_default_fetch) -> tuple[int, list[str]]:
    """(URLs checked, problems) across every page, WORKERS at a time."""
    todo = paths(dist, slash_only)
    if not todo:
        return 0, [f"no built pages under {dist}: nothing was checked"]
    with concurrent.futures.ThreadPoolExecutor(max_workers=WORKERS) as pool:
        found = list(pool.map(lambda t: check_one(host, t[0], t[1], fetch), todo))
    return len(todo), [p for p in found if p]


def main(argv: list[str]) -> int:
    args = [a for a in argv if not a.startswith("--")]
    if len(args) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    host, dist = args[0], pathlib.Path(args[1])
    n, problems = check(host, dist, "--slash-only" in argv)
    print(f"### Live host {host}: {n - len(problems)} of {n} URLs serve the build\n")
    for p in problems[:50]:
        print(f"- {p}")
    if len(problems) > 50:
        print(f"- and {len(problems) - 50} more")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
