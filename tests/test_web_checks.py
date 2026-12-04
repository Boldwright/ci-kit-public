"""Web checks for static sites: the live host serves the build (web_smoke), and a plan never deletes what an update needs (plan_order).

Research Gate 86331 (2026-11-05). Both come from failures on Boldwright/boldwright-websites that every PR test passed.
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import plan_order as po  # noqa: E402
import web_smoke as ws  # noqa: E402

PLAN = json.loads((ROOT / "tests/fixtures/plan_order/websites-dba0554.json").read_text())


def site(tmp_path, files):
    for f, body in files.items():
        p = tmp_path / f
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body)
    return tmp_path


def serving(tmp_path, overrides=None):
    """A fake live host that serves the build exactly, with per-URL overrides (status, type, location, body)."""
    overrides = overrides or {}

    def fetch(url):
        path = url.split("://", 1)[1].split("/", 1)[1]
        path = "/" + path
        if path in overrides:
            return overrides[path]
        rel = "index.html" if path == "/" else path.strip("/") + "/index.html"
        f = tmp_path / rel
        return (200, "text/html; charset=utf-8", "", f.read_bytes()) if f.is_file() else (404, "text/html", "", b"")
    return fetch


def test_every_page_is_requested_at_both_url_forms(tmp_path):
    """The home page once, and every folder page at /page and /page/, so a redirect on either form is caught."""
    d = site(tmp_path, {"index.html": "h", "a/index.html": "a", "b/c/index.html": "c", "x.css": ""})
    assert [p for p, _ in ws.paths(d)] == ["/", "/a", "/a/", "/b/c", "/b/c/"]


def test_slash_only_skips_the_no_slash_form(tmp_path):
    """With --slash-only a site that serves folders only at /page/ is not asked for /page."""
    d = site(tmp_path, {"index.html": "h", "a/index.html": "a"})
    assert [p for p, _ in ws.paths(d, slash_only=True)] == ["/", "/a/"]


def test_a_host_serving_the_build_passes(tmp_path):
    """When every URL answers 200 text/html with the built bytes, there are no problems."""
    d = site(tmp_path, {"index.html": "home", "a/index.html": "<p>a</p>"})
    assert ws.check("h.test", d, fetch=serving(d)) == (3, [])


def test_a_301_to_index_html_fails(tmp_path):
    """/page answering 301 to /page/index.html (the boldwright-websites failure) is reported with its target."""
    d = site(tmp_path, {"index.html": "home", "a/index.html": "a"})
    n, found = ws.check("h.test", d, fetch=serving(d, {"/a": (301, "text/html", "https://h.test/a/index.html", b"")}))
    assert found == ["/a: 301 to https://h.test/a/index.html"]


def test_a_200_from_another_origin_fails(tmp_path):
    """A 200 whose body is not the built page (the old Framer site still served) fails, which a status check would pass."""
    d = site(tmp_path, {"index.html": "home"})
    n, found = ws.check("h.test", d, fetch=serving(d, {"/": (200, "text/html", "", b"<meta name=generator content=Framer>")}))
    assert len(found) == 1 and "not the built page" in found[0]


def test_a_page_served_as_a_download_fails(tmp_path):
    """A page served with a content type other than text/html is reported, since browsers would download it."""
    d = site(tmp_path, {"index.html": "home", "a/index.html": "a"})
    n, found = ws.check("h.test", d, fetch=serving(d, {"/a": (200, "application/octet-stream", "", b"a")}))
    assert found == ["/a: served as application/octet-stream, not text/html"]


def test_an_unreachable_host_fails_every_url(tmp_path):
    """A network error is a failed URL, never a skipped one."""
    d = site(tmp_path, {"index.html": "home"})

    def down(url):
        raise OSError("unreachable")
    assert ws.check("h.test", d, fetch=down)[1] == ["/: OSError unreachable"]


def test_an_empty_build_fails(tmp_path):
    """A build with no pages fails instead of passing with nothing checked."""
    assert ws.check("h.test", tmp_path, fetch=serving(tmp_path))[1] == [f"no built pages under {tmp_path}: nothing was checked"]


def test_the_failed_apply_is_caught():
    """The plan from boldwright-websites main run 42055375986 (URL map updated, origin backend deleted) is flagged on the backend service."""
    found = po.problems(PLAN, set())
    assert len(found) == 1
    assert found[0].startswith("google_compute_url_map.https is updated in place but depends on google_compute_backend_service.origin")


def test_create_before_destroy_clears_it():
    """With create_before_destroy on the deleted backend service, Terraform updates the URL map first, so there is no problem."""
    assert po.problems(PLAN, {"google_compute_backend_service.origin"}) == []


def test_deletes_among_deleted_resources_are_not_flagged():
    """A deleted resource depending on another deleted one (backend service on its NEG) is ordered correctly by default."""
    found = po.problems(PLAN, {"google_compute_backend_service.origin"})
    assert not any("network_endpoint" in f for f in found)


def test_create_before_destroy_is_read_from_the_tf_files(tmp_path):
    """cbd_blocks finds lifecycle { create_before_destroy = true } inside a resource block and nowhere else."""
    (tmp_path / "main.tf").write_text(
        'resource "google_compute_backend_service" "origin" {\n  name = "x"\n  lifecycle {\n    create_before_destroy = true\n  }\n}\n'
        'resource "google_compute_url_map" "https" {\n  name = "y"\n}\n')
    assert po.cbd_blocks(tmp_path) == {"google_compute_backend_service.origin"}


def test_a_plan_with_no_deletes_passes():
    """A plan that only updates has nothing to order."""
    plan = {"resource_changes": [{"address": "google_compute_url_map.https", "change": {"actions": ["update"]}}],
            "prior_state": PLAN["prior_state"]}
    assert po.problems(plan, set()) == []
