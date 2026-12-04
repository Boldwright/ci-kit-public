"""Screenshots: a pull request that changes what people see shows before and after images that load (ci-kit #66).

Rule process_pr_visual_change_before_after_screenshot (Thor, 2026-11-02). Research Gate 76764: no study shows screenshots
speed review or measures path-based visual detection, viewport widths or opt-out abuse, so the rule is policy and the
detection is a heuristic a repository can tune. The fixtures come from Boldwright/boldwright-websites #12, whose
screenshot link had two stray backticks and did not load.
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_pr_summary as cps  # noqa: E402
import check_screenshots as cs  # noqa: E402

FX = ROOT / "tests" / "fixtures" / "screenshots"
REPO = "Boldwright/boldwright-websites"
HEAD = "28e43ae0a4117ae32090757654e83402ad61cafc"
REFS = [HEAD, "site-a-header-broker-logo-phone", "main"]
FILES = (FX / "websites-12-files.txt").read_text().split("\n")
BROKEN = (FX / "websites-12-broken.md").read_text()
FIXED = (FX / "websites-12-fixed.md").read_text()
IMG = f"https://github.com/{REPO}/blob/{HEAD}/sites/syn-site-a/docs/header-phone-before-after.png?raw=true"


def contents(found: set[str]):
    """A stub of the GitHub contents API: 200 with type file for the paths in `found`, an error for anything else."""
    calls = []

    def fetch(api_path: str) -> dict:
        calls.append(api_path)
        path = api_path.split("/contents/", 1)[1].split("?", 1)[0]
        if path in found:
            return {"type": "file", "path": path}
        raise OSError("404 Not Found")
    fetch.calls = calls
    return fetch


def shot(images: str, words: str = "Before and after, phone (390) and desktop (1440).") -> str:
    return f"## In three sentences\nOne. Two.\n\n## Screenshot\n{words}\n\n{images}\n\n## The change\nText.\n"


def test_a_pull_request_with_no_visual_file_needs_no_screenshot():
    """A pull request that touches only Python and YAML passes with no Screenshot section: the rule is for what people see."""
    assert cs.problems("## In three sentences\nOne.\n", ["scripts/x.py", ".github/workflows/ci.yml"]) == []


def test_page_style_image_and_baseline_files_count_as_visual_and_fixtures_docs_do_not():
    """Pages, styles, images and screenshot baselines are visual; test fixtures, docs and .github are not (research 76764 item 7: a heuristic, so it is listed)."""
    files = ["site/index.html", "src/App.tsx", "styles/main.css", "public/logo.svg", "header/baseline/home-390.png",
             "tests/fixtures/page.html", "docs/research/a.png", ".github/logo.png", "scripts/run.py"]
    assert cs.visual_files(files) == ["site/index.html", "src/App.tsx", "styles/main.css", "public/logo.svg",
                                      "header/baseline/home-390.png"]


def test_a_repository_can_add_and_remove_visual_paths_in_its_contract():
    """otel-contract.toml [screenshots] paths adds files the suffixes miss (a header written in .mjs) and ignore drops some, because no source measures path detection (research 76764 item 7)."""
    cfg = {"screenshots": {"paths": ["sites/*/header/*.mjs"], "ignore": ["emails/*"]}}
    assert cs.visual_files(["sites/syn-site-a/header/broker-header.mjs", "emails/a.html", "x.mjs"], cfg) == \
        ["sites/syn-site-a/header/broker-header.mjs"]


def test_a_visual_change_with_no_screenshot_section_fails_and_names_the_files():
    """A pull request that changes a stylesheet and has no Screenshot section fails, naming what changed, so the author knows why."""
    out = cs.problems("## In three sentences\nOne.\n", ["styles/main.css"])
    assert len(out) == 1 and "no Screenshot section" in out[0] and "`styles/main.css`" in out[0]


def test_the_websites_12_link_with_stray_backticks_fails():
    """The real #12 description, whose image link started with two backticks and did not load, fails as written (the case behind ci-kit #66)."""
    out = cs.problems(BROKEN, FILES, REPO, REFS, contents({"sites/syn-site-a/docs/header-phone-before-after.png"}))
    assert any("not a clean https URL" in p and "``https://github.com" in p for p in out)


def test_the_websites_12_description_with_the_link_fixed_passes_after_the_lookup():
    """The same description with the link fixed passes, and the image was looked up with the contents API at the head commit."""
    fetch = contents({"sites/syn-site-a/docs/header-phone-before-after.png"})
    assert cs.problems(FIXED, FILES, REPO, REFS, fetch) == []
    assert fetch.calls == [f"repos/{REPO}/contents/sites/syn-site-a/docs/header-phone-before-after.png?ref={HEAD}"]


def test_an_image_missing_at_the_ref_fails():
    """An image that is not in the repository at the linked ref fails: the reviewer would see a broken image."""
    out = cs.problems(FIXED, FILES, REPO, REFS, contents(set()))
    assert any("could not be found" in p for p in out)


def test_an_image_on_an_old_commit_fails_as_stale_proof():
    """An image linked at a commit that is not the head, the head branch or the base branch fails: it may show other code (as pr-summary does for runs, ci-kit #22)."""
    old = IMG.replace(HEAD, "4b9aee3aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa")
    out = cs.problems(shot(f"![before and after]({old})"), FILES, REPO, REFS, contents(set()))
    assert any("not this pull request's head commit" in p for p in out)


def test_a_branch_name_with_slashes_is_read_as_one_ref():
    """A branch like feat/header resolves as one ref, so the path after it is looked up correctly."""
    fetch = contents({"docs/b.png"})
    url = f"https://github.com/{REPO}/blob/feat/header/docs/b.png?raw=true"
    assert cs.problems(shot(f"![before and after]({url})"), ["a.css"], REPO, ["feat/header"], fetch) == []
    assert fetch.calls[0].endswith("contents/docs/b.png?ref=feat%2Fheader")


def test_an_image_on_another_host_or_repository_fails():
    """An image hosted outside this repository and GitHub uploads fails: a private repository's screenshots stay in GitHub."""
    out = cs.problems(shot("![before](https://imgur.com/a.png)\n![after](https://github.com/Other/repo/blob/main/a.png?raw=true)"),
                      ["a.css"], REPO, REFS, contents(set()))
    assert any("not in this repository or a GitHub upload" in p for p in out)
    assert any("is in Other/repo" in p for p in out)


def test_a_github_upload_passes_on_its_address_with_a_notice():
    """A drag-and-drop upload (github.com/user-attachments) passes with a notice: CI's token cannot fetch it and no source measures how often they load (research 76764 item 9)."""
    notes: list[str] = []
    up = "https://github.com/user-attachments/assets/0f1e2d3c-4b5a-6978-8a9b-0c1d2e3f4a5b"
    assert cs.problems(shot(f"![before]({up})\n![after]({up})"), ["a.css"], REPO, REFS, contents(set()), notices=notes) == []
    assert any("GitHub upload" in n for n in notes)


def test_before_and_after_are_both_required():
    """A single after-only image fails, and so do two images that never say which is before and which is after: the reviewer needs to see what changed."""
    out = cs.problems(shot(f"![after]({IMG})", "After, phone 390 and desktop 1440."), ["a.css"], REPO, REFS,
                      contents({"sites/syn-site-a/docs/header-phone-before-after.png"}))
    assert any("show before and after" in p for p in out)
    two = cs.problems(shot(f"![one]({IMG})\n![two]({IMG})", "Phone 390 and desktop 1440."), ["a.css"], REPO, REFS,
                      contents({"sites/syn-site-a/docs/header-phone-before-after.png"}))
    assert any("show before and after" in p for p in two), "two images that never say which is before and which is after"


def test_phone_and_desktop_are_both_named_unless_one_only_is_explained():
    """A section that names only a phone width fails, and passes once it says "phone only" and why (no source sets widths, research 76764 item 8, so the pair is policy)."""
    found = contents({"sites/syn-site-a/docs/header-phone-before-after.png"})
    img = f"![Before and after]({IMG})"
    assert any("cover phone (390) and desktop (1440)" in p
               for p in cs.problems(shot(img, "Before and after at 390."), ["a.css"], REPO, REFS, found))
    assert cs.problems(shot(img, "Before and after. Phone only: the desktop header does not change."), ["a.css"], REPO, REFS, found) == []


def test_no_visual_change_with_a_reason_passes_and_the_reason_is_shown():
    """"No visual change: <reason>" passes and the reason goes to the notices for the reviewer, since no source measures opt-out abuse (research 76764 item 10)."""
    notes: list[str] = []
    body = shot("", "No visual change: the CSS file only renames a variable, output is identical.")
    assert cs.problems(body, ["a.css"], notices=notes) == []
    assert any("renames a variable" in n for n in notes)


def test_no_visual_change_without_a_reason_fails():
    """A bare "No visual change" fails: a reason of five words or more is what the reviewer judges."""
    assert any("needs a reason" in p for p in cs.problems(shot("", "No visual change."), ["a.css"]))


def test_a_section_left_as_the_template_comment_has_no_image():
    """A Screenshot section holding only the template's HTML comment counts as empty and fails for a visual change."""
    body = "## Screenshot\n<!-- Before and after at 390 and 1440: ![before and after](https://example.com/x.png) -->\n\n## The change\nText.\n"
    assert any("has no image" in p for p in cs.problems(body, ["a.css"]))


def test_html_img_tags_are_checked_like_markdown_images():
    """<img src> tags are parsed and looked up like markdown images, so switching syntax does not skip the check."""
    body = shot(f'<img alt="before" src="{IMG}"> <img alt="after" src="{IMG.replace("before-after", "missing")}">')
    out = cs.problems(body, ["a.css"], REPO, REFS, contents({"sites/syn-site-a/docs/header-phone-before-after.png"}))
    assert len(out) == 1 and "header-phone-missing.png" in out[0]


def test_a_link_to_a_non_image_file_fails():
    """A screenshot link to a file that is not an image (a .md page) fails, since it would not render as a picture."""
    url = f"https://github.com/{REPO}/blob/{HEAD}/README.md"
    out = cs.problems(shot(f"![before and after]({url})"), ["a.css"], REPO, REFS, contents({"README.md"}))
    assert any("not an image file" in p for p in out)


def test_pr_summary_lists_the_files_and_runs_the_screenshot_rule(monkeypatch, tmp_path, capsys):
    """pr-summary reads the pull request's files from the API and fails a visual change whose screenshot does not load, with the files call and the lookup both made."""
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"pull_request": {"number": 12, "body": BROKEN,
                                                  "head": {"ref": REFS[1], "sha": HEAD}, "base": {"ref": "main"}}}))
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event))
    calls = []

    def fetch(api_path):
        calls.append(api_path)
        if "/pulls/12/files" in api_path:
            return [{"filename": f} for f in FILES if f]
        return {"type": "file"}
    out = cps.screenshot_problems(BROKEN, REPO, 12, [HEAD, REFS[1], cps.base_ref()], fetch)
    assert any("not a clean https URL" in p for p in out)
    assert calls[0].startswith(f"repos/{REPO}/pulls/12/files")
    assert cps.base_ref() == "main"
    src = (ROOT / "scripts" / "check_pr_summary.py").read_text()
    assert "bad += screenshot_problems(" in src


def test_pr_summary_fails_closed_when_the_files_cannot_be_listed():
    """When the job cannot list the pull request's files, the screenshot rule fails and names the permission to give, instead of passing unseen."""
    def fetch(api_path):
        raise PermissionError("403")
    out = cps.screenshot_problems(FIXED, REPO, 12, REFS, fetch)
    assert out and "pull-requests: read" in out[0]


def test_pr_summary_offline_reads_the_changed_files_flag(tmp_path, capsys):
    """Offline, pr-summary --body FILE --changed FILE applies the screenshot rule to the listed files, so authors can check a description before pushing."""
    (tmp_path / "body.md").write_text(BROKEN)
    (tmp_path / "files.txt").write_text("styles/main.css\n")
    assert cps.main(["--body", str(tmp_path / "body.md"), "--changed", str(tmp_path / "files.txt")]) == 1
    assert "[screenshot] image link" in capsys.readouterr().out


def test_the_pr_template_asks_for_a_screenshot_section():
    """The shared PR template carries a Screenshot section that prompts for before and after at 390 and 1440 or a reason, so authors see the rule before CI does."""
    t = (ROOT / ".github" / "pull_request_template.md").read_text()
    sec = t.split("## Screenshot", 1)[1].split("\n## ", 1)[0]
    assert "before" in sec.lower() and "after" in sec.lower() and "390" in sec and "1440" in sec and "No visual change" in sec
