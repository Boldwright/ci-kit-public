"""Quality gates (Thor 2026-11-19): objective defects hard-fail, scores ratchet against main, copy rules calibrate on
approved examples. Research Gates 192264 (website thresholds) and 192295 (copy, judges, video loudness).

Pages, posts and videos here are made up: a dog-grooming site and tone-and-colour test videos rendered by ffmpeg.
"""
from __future__ import annotations

import json
import pathlib
import shutil
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import copy_lint  # noqa: E402
import media_gate  # noqa: E402
import ratchet  # noqa: E402
import site_gate  # noqa: E402
import install_browser_libs as ibl  # noqa: E402

PAGE = """<!doctype html><html lang="en"><head><title>Example Grooming</title>
<meta name="description" content="Dog grooming in Madison"><link rel="stylesheet" href="/style.css"></head>
<body><h1>Dog grooming</h1><p>We groom dogs. <a href="/book">Book a groom</a> or <a href="tel:+16085550100">call</a>.</p>
<img src="/img/dog.webp" alt="A clean dog"><a href="https://example.org/">elsewhere</a><a href="#top">top</a></body></html>"""


def site(tmp_path: pathlib.Path, pages: dict[str, str]) -> pathlib.Path:
    dist = tmp_path / "dist"
    for rel, body in pages.items():
        f = dist / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(body, encoding="utf-8")
    return dist


GOOD_SITE = {"index.html": PAGE, "book.html": PAGE.replace("Dog grooming</h1>", "Book</h1>"),
             "style.css": "body{}", "img/dog.webp": "x"}


# ── ratchet ──────────────────────────────────────────────────────────────────

def m(value, better="higher", tol=0):
    return {"value": value, "better": better, "tolerance": tol}


def test_a_metric_worse_than_main_fails_the_ratchet():
    """A pull request that makes a scored metric worse than main fails, in the metric's own direction (higher-is-better scores and lower-is-better counts alike)."""
    regs, _ = ratchet.compare({"a": m(90), "b": m(2, "lower")}, {"a": m(89), "b": m(3, "lower")})
    assert [r["key"] for r in regs] == ["a", "b"]


def test_equal_or_better_than_main_passes_and_better_is_reported_as_raising_the_floor():
    """Equal or better than main passes; a better value is reported as raising the floor once merged."""
    regs, rows = ratchet.compare({"a": m(90), "b": m(2, "lower")}, {"a": m(90), "b": m(1, "lower")})
    assert regs == [] and any("raises the floor" in r["status"] for r in rows)


def test_a_drop_inside_the_tolerance_passes_and_one_past_it_fails():
    """Lab noise: a drop within the metric's tolerance passes; one point past it fails (Lighthouse performance carries 3)."""
    assert ratchet.compare({"p": m(90, tol=3)}, {"p": m(87, tol=3)})[0] == []
    assert len(ratchet.compare({"p": m(90, tol=3)}, {"p": m(86, tol=3)})[0]) == 1


def test_a_metric_main_does_not_have_yet_has_no_floor():
    """A new page or post has nothing on main to fall below, so it passes and becomes the floor once merged."""
    regs, rows = ratchet.compare({}, {"new": m(10)})
    assert regs == [] and rows[0]["status"].startswith("new")


def test_the_ratchet_command_exits_1_on_a_regression(tmp_path):
    """The command line exits 1 when any metric is worse than main, so the job fails."""
    (tmp_path / "b.json").write_text(json.dumps({"metrics": {"a": m(5, "lower")}}))
    (tmp_path / "h.json").write_text(json.dumps({"metrics": {"a": m(6, "lower")}}))
    assert ratchet.main(["ratchet", str(tmp_path / "b.json"), str(tmp_path / "h.json")]) == 1
    assert ratchet.main(["ratchet", str(tmp_path / "b.json"), str(tmp_path / "b.json")]) == 0


# ── copy_lint ────────────────────────────────────────────────────────────────

def test_each_default_rule_counts_its_tell():
    """Each rule in Thor's list counts its own tell, case-insensitive: em dash, delve, tapestry, elevate, unlock the power, game-changer, seamless, a testament to, today's fast-paced world, placeholder copy, connective tissue."""
    text = ("We Delve into a tapestry — elevate, unlock the power, a game-changer, seamless, a testament to it. "
            "In today's fast-paced world, Lorem ipsum, which is why.")
    assert set(copy_lint.hits(text, copy_lint.DEFAULT_RULES)) == set(copy_lint.DEFAULT_RULES)


def test_plain_specific_copy_has_no_tells():
    """Plain, specific copy trips no rule, so the counts start at zero for good writing."""
    assert copy_lint.hits("We groomed 41 dogs in Madison last week. Book Tuesday at 9.", copy_lint.DEFAULT_RULES) == {}


def test_script_and_style_are_not_copy(tmp_path):
    """Only visible text is copy: a banned word inside a script or style block is code and is not counted."""
    f = tmp_path / "p.html"
    f.write_text("<p>Clean dogs</p><script>var seamless=1</script><style>.delve{}</style>")
    assert copy_lint.hits(copy_lint.text_of(f), copy_lint.DEFAULT_RULES) == {}


def test_scan_writes_lower_is_better_counts_for_the_ratchet(tmp_path):
    """scan writes one lower-is-better count per file and rule plus a total for every rule, zero included, so a first tell in a new file still moves the total."""
    (tmp_path / "a.md").write_text("A seamless groom.")
    out = tmp_path / "out.json"
    copy_lint.scan(str(out), [str(tmp_path)], copy_lint.DEFAULT_RULES)
    met = json.loads(out.read_text())["metrics"]
    assert met["total|seamless"] == {"value": 1, "better": "lower", "tolerance": 0}
    assert met["total|delve"]["value"] == 0
    assert any(k.endswith("a.md|seamless") for k in met)


def test_calibration_switches_off_a_rule_that_fires_on_approved_copy(tmp_path):
    """A rule that fires on more approved pieces than the allowed false-positive rate is switched off, so a noisy rule can never block good copy; quiet rules stay on."""
    gold = tmp_path / "golden"
    gold.mkdir()
    for i in range(10):
        (gold / f"{i}.md").write_text("Seamless booking for 41 dogs." if i < 3 else "Book Tuesday at 9.")
    out = tmp_path / "rules.json"
    assert copy_lint.calibrate(str(gold), str(out), copy_lint.DEFAULT_RULES, 0.05) == 0
    rules = json.loads(out.read_text())
    assert "seamless" in rules["disabled"] and "delve" not in rules["disabled"]
    assert "seamless" not in copy_lint.load_rules(str(out))


def test_calibration_re_measures_a_rule_it_switched_off_before(tmp_path):
    """A rule switched off last time is measured again, so once approved copy stops using it, it comes back on."""
    gold = tmp_path / "golden"
    gold.mkdir()
    (gold / "a.md").write_text("Book Tuesday at 9.")
    rules = tmp_path / "rules.json"
    rules.write_text(json.dumps({"rules": copy_lint.DEFAULT_RULES, "disabled": {"seamless": "old"}}))
    assert copy_lint.main(["x", "calibrate", str(gold), str(rules), "--rules", str(rules)]) == 0
    assert "seamless" not in json.loads(rules.read_text())["disabled"]


def test_calibration_with_no_approved_examples_fails():
    """With no approved examples nothing has been measured, so calibration fails instead of trusting every rule."""
    assert copy_lint.calibrate("/nonexistent-golden", "/tmp/never.json", copy_lint.DEFAULT_RULES, 0.05) == 1


def case(tmp_path, name, before, after, expect="caught"):
    d = tmp_path / "cases"
    d.mkdir(exist_ok=True)
    (d / f"{name}.json").write_text(json.dumps({"before": before, "after": after, "expect": expect}))
    return d


def test_a_caught_feedback_case_must_stay_caught(tmp_path):
    """A rewrite Thor made (before -> after) marked caught must score more tells before than after; if a rule it relied on is switched off, the check fails."""
    d = case(tmp_path, "c1", "A seamless experience.", "Booked in 2 taps.")
    assert copy_lint.cases(str(d), copy_lint.DEFAULT_RULES) == 0
    rules = {k: v for k, v in copy_lint.DEFAULT_RULES.items() if k != "seamless"}
    assert copy_lint.cases(str(d), rules) == 1


def test_a_learning_case_is_reported_but_does_not_fail(tmp_path):
    """A new case no rule catches yet is reported as not caught but does not fail the build; propose suggests a rule for it."""
    d = case(tmp_path, "c2", "Your pup deserves pampering.", "We groomed 41 dogs.", expect="learning")
    assert copy_lint.cases(str(d), copy_lint.DEFAULT_RULES) == 0


def test_propose_only_suggests_phrases_absent_from_every_approved_example_and_rewrite(tmp_path, capsys):
    """propose lists phrases found in two or more rejected drafts that appear in no rewrite and no approved example, so every suggestion has 100% precision on what we hold."""
    case(tmp_path, "a", "Your pup deserves pampering today.", "Groomed 41 dogs.", "learning")
    d = case(tmp_path, "b", "Your pup deserves pampering now.", "Book Tuesday.", "learning")
    gold = tmp_path / "golden"
    gold.mkdir()
    (gold / "g.md").write_text("Your pup is due for a nail trim.")
    copy_lint.propose(str(d), str(gold), 2)
    out = capsys.readouterr().out
    assert "`deserves pampering`" in out and "`your pup`" not in out


def test_one_draft_rewritten_several_times_counts_as_one_rejection(tmp_path, capsys):
    """A rejected draft with three rewrites is one rejection: its phrases need a second, different rejected draft before propose suggests them."""
    d = tmp_path / "cases"
    d.mkdir()
    for i in range(3):
        (d / f"r{i}.json").write_text(json.dumps({"before_id": "same", "before": "Your pup deserves pampering.", "after": f"Groomed {i} dogs."}))
    (tmp_path / "golden").mkdir()
    copy_lint.propose(str(d), str(tmp_path / "golden"), 2)
    assert "deserves pampering" not in capsys.readouterr().out


# ── site_gate check (raw HTML) ───────────────────────────────────────────────

def test_a_complete_site_has_no_defects(tmp_path):
    """A site whose pages have a title, a description, visible words and only links that resolve passes."""
    assert site_gate.check(site(tmp_path, GOOD_SITE), prelaunch=False) == 0


@pytest.mark.parametrize("edit,problem", [
    (("<title>Example Grooming</title>", "<title></title>"), "no <title>"),
    (('<meta name="description" content="Dog grooming in Madison">', ""), "no meta description"),
    (("<title>", '<meta name="robots" content="noindex"><title>'), "noindex on a launched site"),
    ((PAGE[PAGE.index("<body>"):], '<body><div id="app"></div><script>render()</script></body></html>'), "no visible words"),
    (('href="/book"', 'href="/booking"'), "broken link /booking"),
    (('src="/img/dog.webp"', 'src="/img/cat.webp"'), "broken link /img/cat.webp"),
    (('href="/style.css"', 'href="/missing.css"'), "broken link /missing.css"),
])
def test_each_objective_defect_fails_the_gate_and_is_named(tmp_path, edit, problem):
    """Each objective defect Thor listed fails the site gate and is named: missing title, missing description, noindex on a launched site, no visible words, and a link, image or stylesheet that is a 404 on our own site."""
    page = tmp_path / "dist" / "index.html"
    dist = site(tmp_path, GOOD_SITE)
    page.write_text(PAGE.replace(*edit), encoding="utf-8")
    assert any(p.startswith(problem) for p in site_gate.check_page(dist, page, prelaunch=False))
    assert site_gate.check(dist, prelaunch=False) == 1


def test_a_pre_launch_site_keeps_its_noindex(tmp_path):
    """A site that has not launched is noindex on purpose, so with --prelaunch noindex is not a defect."""
    dist = site(tmp_path, {**GOOD_SITE, "index.html": PAGE.replace("<title>", '<meta name="robots" content="noindex"><title>')})
    assert site_gate.check(dist, prelaunch=True) == 0


def test_extensionless_and_folder_links_resolve_like_the_static_host(tmp_path):
    """/book resolves to book.html or book/index.html and relative links resolve from the page's folder, as the GCS and CDN setup serves them."""
    dist = site(tmp_path, {**GOOD_SITE, "guides/index.html": PAGE.replace('href="/book"', 'href="../book"')})
    assert site_gate.resolves(dist, dist / "index.html", "/guides")
    assert site_gate.resolves(dist, dist / "guides/index.html", "../book")
    assert not site_gate.resolves(dist, dist / "index.html", "/../../etc/passwd")


def test_external_phone_text_mail_and_anchor_links_are_not_checked(tmp_path):
    """Links that leave the site (https, tel, sms, mailto, #) are not looked up in the build."""
    dist = site(tmp_path, {**GOOD_SITE, "index.html": PAGE.replace("</body>", '<a href="sms:+16085550100">text</a><a href="mailto:a@b.c">m</a></body>')})
    assert site_gate.check(dist, prelaunch=False) == 0


def test_an_empty_build_fails(tmp_path):
    """No HTML in the build means the site was not built, so the gate fails instead of passing nothing."""
    (tmp_path / "dist").mkdir()
    assert site_gate.check(tmp_path / "dist", prelaunch=False) == 1


# ── site_gate browse (Playwright + axe) ──────────────────────────────────────

AXE = ROOT / "scripts/site_gate_js/node_modules/axe-core/axe.min.js"


@pytest.fixture
def browser_ready():
    pytest.importorskip("playwright.sync_api", reason="browser gate tests need playwright (installed in ci-kit's pytest job)")
    if not AXE.is_file():
        pytest.skip("browser gate tests need axe-core: npm ci --prefix scripts/site_gate_js")


def test_a_serious_accessibility_violation_fails_in_the_browser(tmp_path, browser_ready):
    """An axe-core violation of impact serious or critical (here grey-on-white text below contrast) fails the browser gate at both widths."""
    bad = PAGE.replace("<p>We groom dogs.", '<p style="color:#ddd;background:#fff">We groom dogs.')
    dist = site(tmp_path, {**GOOD_SITE, "index.html": bad})
    assert site_gate.browse(dist, str(tmp_path / "o.json"), str(AXE), ["/"]) == 1


def test_a_tap_target_under_24px_fails_and_a_clean_page_passes(tmp_path, browser_ready):
    """A lone 12 by 12 px button fails axe's target-size rule (WCAG 2.2 SC 2.5.8, 24 px); the same page without it passes and writes console, overflow and minor-violation counts for the ratchet."""
    tiny = PAGE.replace("</body>", '<button style="width:12px;height:12px;padding:0;border:0" aria-label="next"></button>'
                        '<button style="width:12px;height:12px;padding:0;border:0" aria-label="prev"></button></body>')
    dist = site(tmp_path, {**GOOD_SITE, "index.html": tiny})
    assert site_gate.browse(dist, str(tmp_path / "o.json"), str(AXE), ["/"]) == 1
    dist2 = site(tmp_path / "ok", GOOD_SITE)
    assert site_gate.browse(dist2, str(tmp_path / "o2.json"), str(AXE), ["/"]) == 0
    met = json.loads((tmp_path / "o2.json").read_text())["metrics"]
    assert {"/@390|console_errors", "/@1440|overflow_px", "/@390|axe_moderate_minor"} <= set(met)


# ── media_gate (ffprobe and ffmpeg) ──────────────────────────────────────────

@pytest.fixture
def media(tmp_path):
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        pytest.skip("media gate tests need ffmpeg and ffprobe (installed in ci-kit's pytest job)")

    def make(name, size="1080x1920", audio="sine=f=440:d=3,volume=10dB", acodec="aac", video_filter=None):
        out = tmp_path / name
        argv = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi",
                "-i", f"testsrc2=s={size}:r=30:d=3" + (f",{video_filter}" if video_filter else "")]
        if audio:
            argv += ["-f", "lavfi", "-i", audio, "-shortest", "-c:a", acodec]
        argv += ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(out)]
        subprocess.run(argv, check=True)
        return str(out)
    return make


def test_a_reel_at_its_size_with_real_audio_under_the_ceiling_passes(media):
    """A 1080x1920 reel with a real audio track whose true peak is under -1 dBTP passes, and its loudness, fps, black, frozen and caption values are measured for the ratchet."""
    hard, measured = media_gate.check(media("ok.mp4"), "reels", -16, None)
    assert hard == []
    assert {"fps", "loudness_off_target_lu", "intro_outro_black_s", "frozen_s", "caption_missing"} <= set(measured)


def test_the_wrong_frame_for_the_channel_fails(media):
    """A 16:9 video sent to Reels, or a 9:16 one sent to YouTube, fails on resolution."""
    assert any("resolution" in h for h in media_gate.check(media("wide.mp4", size="1920x1080"), "reels", -16, None)[0])
    assert any("resolution" in h for h in media_gate.check(media("tall.mp4"), "youtube", -16, None)[0])


def test_a_video_with_no_audio_track_or_only_silence_fails(media):
    """No audio stream fails, and so does an audio stream that is pure silence (BS.1770 measures nothing above -70 LUFS)."""
    assert "no audio track" in media_gate.check(media("mute.mp4", audio=None), "reels", -16, None)[0]
    silent = media("silent.mp4", audio="anullsrc=r=48000:cl=mono:d=3")
    assert any("no measurable programme" in h for h in media_gate.check(silent, "reels", -16, None)[0])


def test_a_true_peak_above_minus_1_dbtp_fails(media):
    """Audio driven into clipping (true peak above -1 dBTP, EBU R 128) fails."""
    loud = media("loud.mov", audio="sine=f=440:d=3,volume=24dB", acodec="pcm_s16le")
    assert any("true peak" in h for h in media_gate.check(loud, "reels", -16, None)[0])


def test_a_black_intro_is_measured_not_blocked(media):
    """A black first second is measured as intro_outro_black_s for the ratchet; on its own it does not fail the video."""
    v = media("black.mp4", video_filter="drawbox=c=black:t=fill:enable='lt(t,1)'")
    hard, measured = media_gate.check(v, "reels", -16, None)
    assert hard == [] and measured["intro_outro_black_s"] >= 0.9


def test_caption_drift_is_the_median_gap_from_captions_to_speech():
    """Caption drift is the median gap between each caption's start and the nearest start of speech."""
    assert media_gate.caption_drift([1.0, 3.0, 10.0], [0.9, 3.5, 10.0]) == 0.1
    assert media_gate.caption_drift([], [1.0]) is None


def test_srt_timestamps_are_read_in_seconds(tmp_path):
    """SRT cue starts are read as seconds, comma or dot milliseconds alike."""
    f = tmp_path / "v.srt"
    f.write_text("1\n00:00:01,250 --> 00:00:02,000\nhi\n\n2\n00:01:00.500 --> 00:01:01.000\nyo\n")
    assert media_gate.srt_starts(f) == [1.25, 60.5]


def local(files: dict):
    """A stand-in downloader: https URLs map to local files; any other URL is gone, as a 404 would be."""
    def fetch(url, dest):
        if url not in files:
            raise OSError("HTTP Error 404: Not Found")
        shutil.copyfile(files[url], dest)
    return fetch


def test_calibration_passes_when_approved_videos_pass_the_hard_rules(media, tmp_path):
    """Approved videos that pass every hard rule calibrate clean, and a video that can no longer be downloaded is listed, not counted as a failure."""
    ok = media("ok.mp4")
    man = tmp_path / "m.json"
    man.write_text(json.dumps([{"id": "a", "url": "https://x.example/a.mp4", "channel": "reels"},
                               {"id": "gone", "url": "https://x.example/gone.mp4", "channel": "reels"}]))
    assert media_gate.calibrate(str(man), -16, 0.05, fetch=local({"https://x.example/a.mp4": ok})) == 0


def test_a_hard_rule_that_fails_approved_videos_fails_calibration(media, tmp_path):
    """A hard rule that fails more than 5% of approved videos fails calibration: it would block good content, so a person decides."""
    loud = media("loud.mov", audio="sine=f=440:d=3,volume=24dB", acodec="pcm_s16le")
    man = tmp_path / "m.json"
    man.write_text(json.dumps([{"id": "l", "url": "https://x.example/l.mov", "channel": "reels"}]))
    assert media_gate.calibrate(str(man), -16, 0.05, fetch=local({"https://x.example/l.mov": loud})) == 1


def test_calibration_with_no_readable_video_fails(tmp_path):
    """If no approved video can be read, nothing was measured, so calibration fails instead of passing."""
    man = tmp_path / "m.json"
    man.write_text(json.dumps([{"id": "x", "url": "https://x.example/none.mp4"}]))
    assert media_gate.calibrate(str(man), -16, 0.05, fetch=local({})) == 1


def test_calibration_refuses_plain_http_and_file_urls(media, tmp_path):
    """Calibration only downloads https: a plain http URL or a file:// URL, even one naming a valid video, is refused and counts as unreadable."""
    ok = media("ok.mp4")
    man = tmp_path / "m.json"
    man.write_text(json.dumps([{"id": "x", "url": "http://example.org/a.mp4"}, {"id": "y", "url": pathlib.Path(ok).as_uri()}]))
    assert media_gate.calibrate(str(man), -16, 0.05) == 1


def test_missing_browser_libraries_are_read_from_ldd(monkeypatch):
    """The library installer reads exactly the libraries ldd reports as not found, from every Chromium binary."""
    class R:
        stdout = "\tlibc.so.6 => /lib/x86_64-linux-gnu/libc.so.6 (0x1)\n\tlibnspr4.so => not found\n\tlibnss3.so => not found\n"
    monkeypatch.setattr(ibl.subprocess, "run", lambda *a, **k: R())
    assert ibl.missing(["/a/chrome-headless-shell"], "/x") == {"libnspr4.so", "libnss3.so"}


def test_each_missing_library_maps_to_its_ubuntu_package_from_playwrights_own_table():
    """Playwright's own table names the Ubuntu 24.04 package for each library Chromium loads, so libnspr4.so is fetched from libnspr4 and libnss3.so from libnss3."""
    pytest.importorskip("playwright")
    table = ibl.lib2package("ubuntu24.04-x64")
    assert table["libnspr4.so"] == "libnspr4" and table["libnss3.so"] == "libnss3" and len(table) > 50


def test_a_library_playwright_does_not_list_is_named_by_debian_policy():
    """A library another library pulls in (not in Playwright's table) is looked up by Debian's naming rule, with and without Ubuntu 24.04's t64 suffix: libthai.so.0 -> libthai0, libpixman-1.so.0 -> libpixman-1-0."""
    assert ibl.debian_names("libthai.so.0") == ["libthai0", "libthai0t64"]
    assert ibl.debian_names("libpixman-1.so.0") == ["libpixman-1-0", "libpixman-1-0t64"]
    assert ibl.debian_names("libavahi-client.so.3")[0] == "libavahi-client3"
    assert ibl.debian_names("not-a-library") == []


def test_the_browser_check_is_offline_so_live_calls_cannot_move_console_errors(tmp_path, browser_ready):
    """Requests that leave the built site are refused, and the errors they cause are not counted: a page that calls an outside API and loads an outside script has 0 console errors, so a live service cannot make an unchanged page look worse than main (consumer-repo #46)."""
    page = PAGE.replace("</body>", '<script src="https://cdn.example.org/x.js"></script>'
                        '<script>fetch("https://api.example.org/rows").catch(function(){})</script></body>')
    dist = site(tmp_path, {**GOOD_SITE, "index.html": page})
    assert site_gate.browse(dist, str(tmp_path / "o.json"), str(AXE), ["/"]) == 0
    met = json.loads((tmp_path / "o.json").read_text())["metrics"]
    assert met["/@390|console_errors"]["value"] == 0 and met["/@1440|console_errors"]["value"] == 0


def test_the_sites_own_script_errors_still_count(tmp_path, browser_ready):
    """An error thrown by the site's own code is still counted, so going offline hides nothing the site itself does."""
    dist = site(tmp_path, {**GOOD_SITE, "index.html": PAGE.replace("</body>", "<script>undefinedFunction()</script></body>")})
    site_gate.browse(dist, str(tmp_path / "o.json"), str(AXE), ["/"])
    assert json.loads((tmp_path / "o.json").read_text())["metrics"]["/@390|console_errors"]["value"] >= 1


def test_only_the_served_site_counts_as_local():
    """Only the port this run serves (and data:, blob:, about: URLs) is local; another port or any outside host is not."""
    assert site_gate.is_local("http://127.0.0.1:5000/x.css", 5000) and site_gate.is_local("data:image/png;base64,x", 5000)
    assert not site_gate.is_local("http://127.0.0.1:5001/x", 5000) and not site_gate.is_local("https://api.example.org/", 5000)


def test_a_page_that_navigates_away_on_load_is_listed_not_crashed(tmp_path, browser_ready, capsys):
    """A page whose script sends the visitor elsewhere right after it loads is listed as not checked, and the run goes on to the other pages instead of crashing (a client site, boldwright-websites #351)."""
    hop = PAGE.replace("</body>", '<script>setTimeout(function(){location.replace("/book")}, 0)</script></body>')
    dist = site(tmp_path, {**GOOD_SITE, "index.html": hop})
    assert site_gate.browse(dist, str(tmp_path / "o.json"), str(AXE), ["/", "/book"]) == 0
    met = json.loads((tmp_path / "o.json").read_text())["metrics"]
    assert "/book@390|console_errors" in met


def test_meta_refresh_redirect_stubs_are_not_browsed(tmp_path):
    """A page that is only a meta refresh to another page is skipped by the browser check, as the page check already skips it."""
    stub = tmp_path / "old.html"
    stub.write_text('<html><head><meta http-equiv="refresh" content="0; url=/new"></head></html>')
    page = tmp_path / "new.html"
    page.write_text(PAGE)
    assert site_gate.is_redirect_stub(stub) and not site_gate.is_redirect_stub(page)


def test_a_failed_lighthouse_run_is_reported_and_skipped(tmp_path, capsys):
    """A Lighthouse run that exits with an error is reported by page and preset and skipped; the other measurements are still written."""
    dist = site(tmp_path, GOOD_SITE)
    fake = tmp_path / "lh.sh"
    fake.write_text('#!/usr/bin/env bash\nfor a in "$@"; do case "$a" in --output-path=*) out="${a#--output-path=}";; esac; done\n'
                    'case "$*" in *desktop*) echo "Runtime error: NO_FCP" >&2; exit 1;; esac\n'
                    'echo \'{"categories": {"performance": {"score": 0.9}, "accessibility": {"score": 1}, "best-practices": {"score": 1}, "seo": {"score": 1}}}\' > "$out"\n')
    fake.chmod(0o755)
    assert site_gate.lighthouse(dist, str(tmp_path / "lh.json"), ["/"], 1, str(fake)) == 0
    met = json.loads((tmp_path / "lh.json").read_text())["metrics"]
    assert met["/@mobile|lh_performance"]["value"] == 90 and not any("desktop" in k for k in met)
    assert "could not measure / desktop: Runtime error: NO_FCP" in capsys.readouterr().out


LH_OK = ('echo \'{"categories": {"performance": {"score": 0.9}, "accessibility": {"score": 1}, '
         '"best-practices": {"score": 1}, "seo": {"score": 1}}}\' > "$out"\n')


def fake_lighthouse(tmp_path, body: str) -> pathlib.Path:
    fake = tmp_path / "lh.sh"
    fake.write_text('#!/usr/bin/env bash\nfor a in "$@"; do case "$a" in --output-path=*) out="${a#--output-path=}";; esac; done\n'
                    + body + LH_OK)
    fake.chmod(0o755)
    return fake


def test_every_lighthouse_run_is_timed_in_the_log_and_the_summary_names_the_slowest(tmp_path, capsys):
    """Each run prints its page, preset, run number and seconds to stderr, so a long step is never silent; the
    summary gives the run count, the total and the slowest run, and the output keeps every run's time."""
    dist = site(tmp_path, GOOD_SITE)
    fake = fake_lighthouse(tmp_path, 'case "$*" in *desktop*) sleep 0.3;; esac\n')
    assert site_gate.lighthouse(dist, str(tmp_path / "lh.json"), ["/"], 2, str(fake)) == 0
    cap = capsys.readouterr()
    lines = [l for l in cap.err.splitlines() if l.startswith("lighthouse ")]
    assert [l.split(":")[0] for l in lines] == ["lighthouse 1/4 / mobile run 1", "lighthouse 2/4 / mobile run 2",
                                                "lighthouse 3/4 / desktop run 1", "lighthouse 4/4 / desktop run 2"]
    assert "4 Lighthouse runs in" in cap.out and "(`/` desktop run" in cap.out and "limit 60 s a run" in cap.out
    runs = json.loads((tmp_path / "lh.json").read_text())["runs"]
    assert len(runs) == 4 and all(r["seconds"] >= 0.3 for r in runs if r["preset"] == "desktop")


def test_lighthouse_runs_with_opentelemetry_switched_off_and_no_otel_settings(tmp_path, monkeypatch):
    """A run never inherits an OTEL exporter setting that could make it wait on a collector, and the SDK is off."""
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://127.0.0.1:9")
    monkeypatch.setenv("OTEL_TRACES_EXPORTER", "otlp")
    seen = tmp_path / "env.txt"
    dist = site(tmp_path, GOOD_SITE)
    fake = fake_lighthouse(tmp_path, f'env | grep "^OTEL_" > "{seen}"\n')
    assert site_gate.lighthouse(dist, str(tmp_path / "lh.json"), ["/"], 1, str(fake)) == 0
    assert seen.read_text().split() == ["OTEL_SDK_DISABLED=true"]


def test_a_lighthouse_run_over_the_limit_is_stopped_with_its_chrome_named_and_fails_the_step(tmp_path, capsys):
    """A run that outlasts the per-run limit is killed with everything it started (its Chrome), named by page,
    preset and run, and the command exits 1; the runs that finished are still measured and written."""
    dist = site(tmp_path, GOOD_SITE)
    pids = tmp_path / "chrome.pid"
    fake = fake_lighthouse(tmp_path, f'case "$*" in *desktop*) sleep 60 & echo $! >> "{pids}"; wait;; esac\n')
    t0 = __import__("time").monotonic()
    assert site_gate.lighthouse(dist, str(tmp_path / "lh.json"), ["/"], 1, str(fake), run_timeout=1) == 1
    assert __import__("time").monotonic() - t0 < 10
    out = capsys.readouterr().out
    assert "Lighthouse stalled: / desktop run 1 took over 1 s and was stopped" in out
    met = json.loads((tmp_path / "lh.json").read_text())
    assert met["metrics"]["/@mobile|lh_performance"]["value"] == 90
    assert [r["timed_out"] for r in met["runs"]] == [False, True]
    import os as _os
    for pid in map(int, pids.read_text().split()):
        try:
            _os.kill(pid, 0)
            alive = pathlib.Path(f"/proc/{pid}/stat").read_text().split()[2] != "Z"
        except ProcessLookupError:
            alive = False
        assert not alive, f"the run's child {pid} outlived the timeout"


def test_the_per_run_limit_defaults_to_60_seconds_and_can_be_set_on_the_command_line(tmp_path, monkeypatch):
    """The workflow gets the 60 s limit without passing anything, and --run-timeout changes it."""
    got = {}
    monkeypatch.setattr(site_gate, "lighthouse", lambda *a: got.setdefault("args", a) and 0)
    site_gate.main(["site_gate", "lighthouse", str(tmp_path), "o.json", "--pages", "/"])
    assert got.pop("args")[-1] == 60
    site_gate.main(["site_gate", "lighthouse", str(tmp_path), "o.json", "--pages", "/", "--run-timeout", "90"])
    assert got["args"][-1] == 90


def test_a_missing_base_measurement_means_no_floor_and_a_missing_head_fails(tmp_path):
    """If the base commit could not be measured, every metric is new with no floor (it passes); if the pull request's own measurements are missing, nothing was compared and it fails."""
    head = tmp_path / "h.json"
    head.write_text(json.dumps({"metrics": {"a": m(5, "lower")}}))
    assert ratchet.main(["ratchet", str(tmp_path / "missing.json"), str(head)]) == 0
    assert ratchet.main(["ratchet", str(head), str(tmp_path / "missing.json")]) == 1


class _Navigating:
    """A stand-in page whose axe injection meets a navigation the first `fail` times."""
    def __init__(self, fail):
        self.fail, self.loads = fail, 0

    def add_script_tag(self, content):
        from playwright.sync_api import Error
        if self.fail:
            self.fail -= 1
            raise Error("Page.add_script_tag: Execution context was destroyed, most likely because of a navigation")

    def evaluate(self, js):
        return [{"id": "x", "impact": "minor", "nodes": 1, "first": "p"}]

    def wait_for_load_state(self, state):
        self.loads += 1


def test_axe_is_retried_after_a_navigation_and_a_page_that_never_settles_returns_none():
    """When a page navigates while axe is being injected, the check waits for the next load and tries again; a page that navigates every time gives no result instead of crashing the run."""
    pytest.importorskip("playwright.sync_api")
    once = _Navigating(1)
    assert site_gate.run_axe(once, "axe") == [{"id": "x", "impact": "minor", "nodes": 1, "first": "p"}] and once.loads == 1
    assert site_gate.run_axe(_Navigating(9), "axe") is None


def test_browse_skips_meta_refresh_stubs_by_default(tmp_path, browser_ready):
    """With no page list, the browser checks every built page except meta-refresh redirect stubs."""
    stub = '<html><head><meta http-equiv="refresh" content="0; url=/book"></head></html>'
    dist = site(tmp_path, {**GOOD_SITE, "old.html": stub})
    site_gate.browse(dist, str(tmp_path / "o.json"), str(AXE), None)
    met = json.loads((tmp_path / "o.json").read_text())["metrics"]
    assert "/book@390|console_errors" in met and not any(k.startswith("/old@") for k in met)
