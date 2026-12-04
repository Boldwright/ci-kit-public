#!/usr/bin/env python3
"""site_gate: one set of website checks for every Boldwright site, a live client site and its preview copy alike.

Thor's split (2026-11-19, after Research Gate 192264, APPROVED HIGH):

Hard fails, objective defects (`check`, raw built HTML, exit 1):
  * a page with no <title>, or no meta description (Google: every page should have both; no length is prescribed,
    so length is not checked);
  * noindex on a launched site (a pre-launch site passes --prelaunch and keeps its noindex);
  * zero visible words in the server HTML (a crawler that runs no script sees an empty page);
  * a site-relative link, image, script or stylesheet that resolves to no file in the build (a 404 on our own site).

Hard fails in a browser (`browse`, Playwright at 390x844 and 1440x900, exit 1):
  * any axe-core violation of impact critical or serious, WCAG 2.0 to 2.2 A and AA rules. That includes axe's
    target-size rule (WCAG 2.2 SC 2.5.8, 24 by 24 CSS px with its spacing and inline exceptions): 24 px is the
    standard; 44 px is Apple's and Google's platform guidance (192264 item 6), so it is not enforced.

Measured and held to the no-regression ratchet (scripts/ratchet.py), never blocking on their own:
  * axe moderate and minor counts, console errors, horizontal overflow px (from `browse`, offline: requests that leave
    the built site are refused and the errors they cause are not counted, so a live API or CDN cannot move a count);
  * Lighthouse performance, accessibility, best-practices and SEO, mobile and desktop, median of 3 runs
    (`lighthouse`). No study ties a Lighthouse score to ranking or conversion (192264), so there is no absolute
    floor; performance carries a 3-point tolerance for lab noise, the others 1.

    python scripts/site_gate.py check DIST [--prelaunch]
    python scripts/site_gate.py browse DIST OUT.json --axe AXE_JS [--pages / /contact]
    python scripts/site_gate.py lighthouse DIST OUT.json --pages / /contact [--runs 3] [--run-timeout 60]

Lighthouse runs are timed and bounded (consumer-repo #98, 2026-11-23: the step sat silent for 18.5 minutes; it was
96 ordinary runs of about 11.6 s, base and head builds, 8 pages, 3 runs, mobile and desktop). Each run prints its
time to stderr, so the job log shows progress even when stdout goes to /dev/null. Each run gets OTEL_SDK_DISABLED
and no other OTEL_* variable, so no telemetry exporter can wait on a collector that is not there (an OTLP export can
block up to 10 s, Research Gate 230344). A run over --run-timeout seconds is killed with its whole process group
(the Chrome it launched included) and named, and the command exits 1: a stall is a broken tool, not a score.
"""
from __future__ import annotations

import functools
import html.parser
import http.server
import json
import os
import pathlib
import re
import shutil
import signal
import statistics
import subprocess  # nosec B404 -- runs the lighthouse CLI with fixed argv
import sys
import tempfile
import threading
import time
import urllib.parse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ux_floor  # noqa: E402  the same page parser as the Findability floor

VIEWPORTS = [(390, 844), (1440, 900)]
SKIP_SCHEMES = ("http:", "https:", "mailto:", "tel:", "sms:", "data:", "javascript:", "#", "//")


class _Refs(html.parser.HTMLParser):
    """Every URL the page asks its own site for."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.refs: list[str] = []
        self.refresh = False

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        if tag == "meta" and a.get("http-equiv", "").lower() == "refresh":
            self.refresh = True
        for attr in {"a": ("href",), "link": ("href",), "img": ("src",), "script": ("src",),
                     "source": ("src",), "video": ("src", "poster"), "iframe": ("src",)}.get(tag, ()):
            if a.get(attr):
                if tag == "link" and "canonical" in a.get("rel", "").lower():
                    continue  # canonical names the real domain, checked by the Findability floor
                self.refs.append(a[attr])


def pages_in(dist: pathlib.Path) -> list[pathlib.Path]:
    return sorted(p for p in dist.rglob("*.html") if p.is_file())


def route_of(dist: pathlib.Path, page: pathlib.Path) -> str:
    rel = page.relative_to(dist).as_posix()
    if rel == "index.html":
        return "/"
    if rel.endswith("/index.html"):
        return "/" + rel[: -len("/index.html")]
    return "/" + rel[: -len(".html")]


def resolves(dist: pathlib.Path, page: pathlib.Path, ref: str) -> bool:
    """True when a site-relative URL names a file in the build, the way a static host serves it."""
    path = urllib.parse.unquote(urllib.parse.urlsplit(ref).path)
    if not path:
        return True  # "?q=1" alone stays on the page
    base = dist if path.startswith("/") else page.parent
    target = (base / path.lstrip("/")).resolve()
    try:
        target.relative_to(dist.resolve())
    except ValueError:
        return False  # climbs out of the site
    return any(c.is_file() for c in (target, target.with_name(target.name + ".html"), target / "index.html"))


def check_page(dist: pathlib.Path, page: pathlib.Path, prelaunch: bool) -> list[str]:
    raw = page.read_text(encoding="utf-8", errors="replace")
    refs = _Refs()
    refs.feed(raw)
    if refs.refresh:
        return []  # a redirect stub, not a page
    _, missing = ux_floor.score(raw)
    if page.name == "404.html":
        missing = [x for x in missing if x not in ("description", "indexable")]  # never indexed, never a result
    out = []
    for name, why in (("title", "no <title>"), ("description", "no meta description"),
                      ("visible words", "no visible words in the server HTML")):
        if name in missing:
            out.append(why)
    if "indexable" in missing and not prelaunch:
        out.append("noindex on a launched site")
    for ref in refs.refs:
        if ref.strip().lower().startswith(SKIP_SCHEMES):
            continue
        if not resolves(dist, page, ref.strip()):
            out.append(f"broken link {ref}")
    return out


def check(dist: pathlib.Path, prelaunch: bool) -> int:
    pages = pages_in(dist)
    if not pages:
        print(f"site-gate: no HTML pages under {dist}: build first")
        return 1
    bad = {}
    for p in pages:
        problems = check_page(dist, p, prelaunch)
        if problems:
            bad[route_of(dist, p)] = problems
    print(f"### Site gate: objective defects ({len(pages)} pages{', pre-launch' if prelaunch else ''})\n")
    for route, problems in bad.items():
        shown = problems[:8] + ([f"... and {len(problems) - 8} more"] if len(problems) > 8 else [])
        print(f"- `{route}`: " + "; ".join(shown))
    print(f"\n{len(bad)} of {len(pages)} pages have a defect." if bad else "No defects.")
    return 1 if bad else 0


class _Handler(http.server.SimpleHTTPRequestHandler):
    """Serves /page from page.html or page/index.html, like the GCS and CDN setup the sites deploy to."""

    def translate_path(self, path):
        p = pathlib.Path(super().translate_path(path))
        if not p.exists() and p.with_name(p.name + ".html").is_file():
            return str(p.with_name(p.name + ".html"))
        return str(p)

    def log_message(self, *a):
        pass


def serve(dist: pathlib.Path) -> tuple[http.server.ThreadingHTTPServer, int]:
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Handler, directory=str(dist)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


def is_local(url: str, port: int) -> bool:
    """True for the built site this run serves (and data: or blob: URLs the page makes itself)."""
    if url.startswith(("data:", "blob:", "about:")):
        return True
    u = urllib.parse.urlsplit(url)
    return u.hostname in ("127.0.0.1", "localhost") and u.port == port


def blocked_noise(text: str) -> bool:
    """A console error that only reports a request this run refused on purpose (it left the site)."""
    return "ERR_BLOCKED_BY_CLIENT" in text or ("Failed to load resource" in text and "blocked" in text.lower())


def is_redirect_stub(page: pathlib.Path) -> bool:
    """A page whose HTML is only a meta refresh to another page: the page check skips it, and so does the browser."""
    refs = _Refs()
    refs.feed(page.read_text(encoding="utf-8", errors="replace"))
    return refs.refresh


def run_axe(page, axe_src: str, tries: int = 3):
    """axe's violations for the page, or None when the page navigates away every time axe is injected."""
    from playwright.sync_api import Error as PlaywrightError

    for _ in range(tries):
        try:
            page.add_script_tag(content=axe_src)
            return page.evaluate(AXE_RUN)
        except PlaywrightError as exc:
            if "context was destroyed" not in str(exc) and "navigat" not in str(exc):
                raise
            page.wait_for_load_state("load")
    return None


AXE_RUN = """async () => { const r = await axe.run(document, {runOnly: {type: 'tag',
  values: ['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22a','wcag22aa']}, resultTypes: ['violations']});
  return r.violations.map(v => ({id: v.id, impact: v.impact, nodes: v.nodes.length,
    first: (v.nodes[0] && v.nodes[0].target || []).join(' ')})); }"""
OVERFLOW = "() => Math.max(0, document.documentElement.scrollWidth - document.documentElement.clientWidth)"


def browse(dist: pathlib.Path, out: str, axe_js: str, routes: list[str] | None) -> int:
    from playwright.sync_api import sync_playwright  # imported here: the static check needs no browser

    routes = routes or [route_of(dist, p) for p in pages_in(dist) if not is_redirect_stub(p)]
    moved: list[str] = []
    axe_src = pathlib.Path(axe_js).read_text(encoding="utf-8")
    srv, port = serve(dist)
    metrics, hard = {}, {}
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            for w, h in VIEWPORTS:
                ctx = browser.new_context(viewport={"width": w, "height": h})
                # Offline: only the built site is served. Requests that leave it (Supabase with CI's stand-in key,
                # CDNs, analytics) are refused, so the counts measure the site's own code, not the network: on
                # consumer-repo #46 a live call made console errors read 0 on main and 4 on an unchanged page.
                ctx.route("**/*", lambda r: r.continue_() if is_local(r.request.url, port) else r.abort("blockedbyclient"))
                for route in routes:
                    page, errors = ctx.new_page(), []
                    page.on("console", lambda m, e=errors: e.append(m.text) if m.type == "error" and not blocked_noise(m.text) else None)
                    page.on("pageerror", lambda exc, e=errors: e.append(str(exc)))
                    page.goto(f"http://127.0.0.1:{port}{route}", wait_until="load")
                    violations = run_axe(page, axe_src)
                    if violations is None:   # the page kept navigating (a script redirect): nothing stable to check
                        moved.append(f"{route} @{w}")
                        page.close()
                        continue
                    for v in violations:
                        if v["impact"] in ("critical", "serious"):
                            hard.setdefault(f"{route} @{w}", []).append(f"{v['id']} ({v['impact']}, {v['nodes']} el, {v['first']})")
                    key = f"{route}@{w}"
                    minor = sum(v["nodes"] for v in violations if v["impact"] not in ("critical", "serious"))
                    metrics[f"{key}|axe_moderate_minor"] = {"value": minor, "better": "lower", "tolerance": 0}
                    metrics[f"{key}|console_errors"] = {"value": len(errors), "better": "lower", "tolerance": 0}
                    metrics[f"{key}|overflow_px"] = {"value": page.evaluate(OVERFLOW), "better": "lower", "tolerance": 0}
                    page.close()
                ctx.close()
            browser.close()
    finally:
        srv.shutdown()
    pathlib.Path(out).write_text(json.dumps({"tool": "site-gate-browse", "metrics": metrics}, indent=1), encoding="utf-8")
    print(f"### Site gate in a browser ({len(routes)} pages at 390 and 1440): axe critical and serious\n")
    for where, vs in hard.items():
        print(f"- `{where}`: " + "; ".join(vs))
    if moved:
        print("\nNot checked, the page navigated away after it loaded (a script redirect): " + ", ".join(f"`{m}`" for m in moved))
    print(f"\n{len(hard)} page views fail." if hard else "No critical or serious accessibility violations.")
    return 1 if hard else 0


LH_CATEGORIES = {"performance": 3, "accessibility": 1, "best-practices": 1, "seo": 1}


LH_RUN_TIMEOUT = 60


def no_telemetry_env(base: dict[str, str] | None = None) -> dict[str, str]:
    """The environment for a Lighthouse run: every OTEL_* setting removed, and the OpenTelemetry SDK switched off."""
    env = {k: v for k, v in (os.environ if base is None else base).items() if not k.startswith("OTEL_")}
    env["OTEL_SDK_DISABLED"] = "true"
    return env


def run_bounded(argv: list[str], timeout: float, env: dict[str, str]) -> tuple[int | None, str, float]:
    """(exit code or None when it ran out of time, its last output line, seconds taken). On timeout the whole
    process group is killed, so the Chrome the run launched does not outlive it."""
    t0 = time.monotonic()
    proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,  # nosec B603
                            env=env, start_new_session=True)
    try:
        so, se = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.communicate()
        return None, "", time.monotonic() - t0
    last = ((se or so).strip().splitlines() or ["no output"])[-1][:160]
    return proc.returncode, last, time.monotonic() - t0


def lighthouse(dist: pathlib.Path, out: str, routes: list[str], runs: int, binary: str,
               run_timeout: float = LH_RUN_TIMEOUT) -> int:
    srv, port = serve(dist)
    metrics, failed, stalled, timings = {}, [], [], []
    env = no_telemetry_env()
    total = 2 * len(routes) * runs
    t_all = time.monotonic()
    try:
        for preset in ("mobile", "desktop"):
            for route in routes:
                scores = {c: [] for c in LH_CATEGORIES}
                for i in range(runs):
                    with tempfile.TemporaryDirectory() as tmp:
                        report = pathlib.Path(tmp) / "lh.json"
                        argv = [binary, f"http://127.0.0.1:{port}{route}", "--quiet", "--output=json",
                                f"--output-path={report}", "--chrome-flags=--headless=new --no-sandbox --disable-dev-shm-usage",
                                "--only-categories=" + ",".join(LH_CATEGORIES)]
                        if preset == "desktop":
                            argv.append("--preset=desktop")
                        code, last, secs = run_bounded(argv, run_timeout, env)
                        where = f"{route} {preset} run {i + 1}"
                        timings.append({"page": route, "preset": preset, "run": i + 1, "seconds": round(secs, 1),
                                        "timed_out": code is None})
                        print(f"lighthouse {len(timings)}/{total} {where}: {secs:.1f} s"
                              + (f" (stopped at the {run_timeout:g} s limit)" if code is None else ""),
                              file=sys.stderr, flush=True)
                        if code is None:
                            stalled.append(f"{where} took over {run_timeout:g} s and was stopped")
                            continue
                        if code or not report.exists():
                            failed.append(f"{route} {preset}: {last}")
                            continue
                        cats = json.loads(report.read_text(encoding="utf-8"))["categories"]
                    for c in LH_CATEGORIES:
                        if cats.get(c, {}).get("score") is not None:
                            scores[c].append(round(cats[c]["score"] * 100))
                for c, tol in LH_CATEGORIES.items():
                    if scores[c]:
                        metrics[f"{route}@{preset}|lh_{c}"] = {"value": statistics.median(scores[c]),
                                                               "better": "higher", "tolerance": tol}
    finally:
        srv.shutdown()
    pathlib.Path(out).write_text(json.dumps({"tool": "site-gate-lighthouse", "metrics": metrics, "runs": timings},
                                            indent=1), encoding="utf-8")
    print(f"### Lighthouse ({len(routes)} pages, median of {runs}): ratcheted against main, no absolute floor\n")
    for k, v in sorted(metrics.items()):
        print(f"- `{k}`: {v['value']}")
    for f in failed:
        print(f"- Lighthouse could not measure {f}")
    if timings:
        slow = max(timings, key=lambda t: t["seconds"])
        print(f"\n{len(timings)} Lighthouse runs in {time.monotonic() - t_all:.0f} s; slowest "
              f"{slow['seconds']} s (`{slow['page']}` {slow['preset']} run {slow['run']}); limit {run_timeout:g} s a run.")
    for st in stalled:
        print(f"- Lighthouse stalled: {st}")
    return 1 if stalled else 0


def main(argv: list[str]) -> int:
    import argparse

    ap = argparse.ArgumentParser(description="site gate", add_help=False)
    ap.add_argument("cmd", choices=["check", "browse", "lighthouse"])
    ap.add_argument("dist")
    ap.add_argument("out", nargs="?")
    ap.add_argument("--prelaunch", action="store_true")
    ap.add_argument("--axe")
    ap.add_argument("--pages", nargs="+")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--bin")
    ap.add_argument("--run-timeout", type=float, default=LH_RUN_TIMEOUT)
    try:
        a = ap.parse_args(argv[1:])
    except SystemExit:
        print(__doc__)
        return 2
    dist = pathlib.Path(a.dist)
    if a.cmd == "check":
        return check(dist, a.prelaunch)
    if a.cmd == "browse" and a.out and a.axe:
        return browse(dist, a.out, a.axe, a.pages)
    if a.cmd == "lighthouse" and a.out and a.pages:
        return lighthouse(dist, a.out, a.pages, a.runs, a.bin or shutil.which("lighthouse") or "lighthouse", a.run_timeout)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
