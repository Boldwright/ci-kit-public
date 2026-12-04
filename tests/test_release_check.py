"""Releases: what runs is versioned, recorded and can be rolled back (Client A #19, Research Gate 69646).

Ported 2026-10-31 from client-a/ci-kit-fork 5864225, with Client A's Azure deploys replaced by Google Cloud ones.

The run found no study isolating the effect of tags, changelogs, rollback drills or untagged-build blocking; DORA links
version control of production artifacts with performance. These rules serve traceability: a deploy can be named,
compared and rolled back, and change failure rate can be computed from deploy and rollback records.
"""
from __future__ import annotations

import datetime
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import release_check as rc  # noqa: E402

TODAY = datetime.date(2026, 10, 30)
ENTRIES = {"tools/job.py": {"files": ["tools/job.py", "tools/lib.py"]}}
DEPLOY_ON_TAG = """
name: deploy
on:
  push:
    tags: ["v*.*.*"]
jobs:
  ship:
    runs-on: ubuntu-latest
    steps:
      - run: gcloud run deploy app --region us-central1 --image us-docker.pkg.dev/p/r/app:${{ github.ref_name }}
"""
RELEASE = {"release": {"rollback": "gcloud run services update-traffic app --to-revisions <previous>=100",
                       "rollback_drill": "ops/manual/2026-10-15-rollback-drill.md"}}


def repo(tmp_path, changelog="# Changelog\n\n## Unreleased\n- x\n", workflow=None, drill="2026-10-15"):
    tmp_path.mkdir(parents=True, exist_ok=True)
    if changelog is not None:
        (tmp_path / "CHANGELOG.md").write_text(changelog)
    if workflow:
        (tmp_path / ".github" / "workflows").mkdir(parents=True)
        (tmp_path / ".github" / "workflows" / "deploy.yml").write_text(workflow)
    if drill:
        (tmp_path / "ops" / "manual").mkdir(parents=True)
        (tmp_path / "ops" / "manual" / f"{drill}-rollback-drill.md").write_text("rolled back v1.2.3 to v1.2.2 in 4 minutes\n")
    return tmp_path


def test_code_that_runs_on_its_own_needs_a_changelog_with_a_section(tmp_path):
    """Code that runs on its own keeps CHANGELOG.md with an Unreleased or version section (research 69646: traceability, not a measured outcome)."""
    assert rc.problems(repo(tmp_path), {}, ENTRIES, None, TODAY) == []
    assert any(p.startswith("[release] CHANGELOG.md is missing") for p in rc.problems(repo(tmp_path / "a", changelog=None), {}, ENTRIES, None, TODAY))
    assert any("no \"## Unreleased\"" in p for p in rc.problems(repo(tmp_path / "b", changelog="# notes\n"), {}, ENTRIES, None, TODAY))
    assert rc.problems(repo(tmp_path / "c", changelog="## v1.4.0\n- y\n"), {}, ENTRIES, None, TODAY) == []


def test_a_pr_changing_runtime_code_must_change_the_changelog(tmp_path):
    """On a pull request, a change to an entrypoint or a file it imports also changes CHANGELOG.md; a change to tests or docs alone does not need one (research 69646)."""
    r = repo(tmp_path)
    assert any("but not CHANGELOG.md" in p for p in rc.problems(r, {}, ENTRIES, ["tools/lib.py"], TODAY))
    assert rc.problems(r, {}, ENTRIES, ["tools/lib.py", "CHANGELOG.md"], TODAY) == []
    assert rc.problems(r, {}, ENTRIES, ["tests/test_job.py", "README.md"], TODAY) == []


def test_a_changelog_fragment_counts_as_the_changelog_line(tmp_path):
    """A PR may write its line as changelog.d/<pr>.md instead of editing CHANGELOG.md, so open PRs never conflict on
    one shared file (client-a-platform: 70 CI runs for 17 PRs on 2026-11-09). The README, a nested file or a non-.md file
    in changelog.d is not a fragment."""
    r = repo(tmp_path)
    assert rc.problems(r, {}, ENTRIES, ["tools/lib.py", "changelog.d/512.md"], TODAY) == []
    for not_fragment in ("changelog.d/README.md", "changelog.d/old/512.md", "changelog.d/512.txt", "docs/changelog.d/512.md",
                         "changelog.d/.md"):
        assert any("but not CHANGELOG.md" in p for p in rc.problems(r, {}, ENTRIES, ["tools/lib.py", not_fragment], TODAY)), not_fragment
    assert rc.is_fragment("changelog.d/vm-guard.md") and not rc.is_fragment("changelog.d/readme.md")


def test_a_repo_where_nothing_runs_needs_no_changelog(tmp_path):
    """A repo with no code that runs on its own and no deploy (a library, docs) is not asked for a changelog (research 69646)."""
    assert rc.problems(repo(tmp_path, changelog=None, drill=None), {}, {}, ["x.py"], TODAY) == []


def test_a_tag_triggered_deploy_with_a_versioned_image_and_a_recent_drill_passes(tmp_path):
    """A deploy that runs on a v*.*.* tag, pushes a version tag, names its rollback and has a drill within 90 days passes (research 69646)."""
    assert rc.problems(repo(tmp_path, workflow=DEPLOY_ON_TAG), RELEASE, {}, None, TODAY) == []


@pytest.mark.parametrize("on", ["push:\n    branches: [main]", "workflow_dispatch:", 'push:\n    tags: ["latest"]'])
def test_a_deploy_from_a_branch_or_untagged_trigger_is_refused(tmp_path, on):
    """A deploy triggered by a branch push, a bare workflow_dispatch, or a tag pattern that is not a version is refused: every deploy is a tagged, recorded build (research 69646)."""
    wf = DEPLOY_ON_TAG.replace('push:\n    tags: ["v*.*.*"]', on)
    assert any("deploys without a release tag" in p for p in rc.problems(repo(tmp_path, workflow=wf), RELEASE, {}, None, TODAY))


def test_a_deploy_guarded_by_a_tag_condition_passes(tmp_path):
    """A deploy job on another trigger passes when it is guarded by startsWith(github.ref, 'refs/tags/') (research 69646)."""
    wf = DEPLOY_ON_TAG.replace('push:\n    tags: ["v*.*.*"]', "workflow_dispatch:").replace(
        "    runs-on: ubuntu-latest", "    if: startsWith(github.ref, 'refs/tags/')\n    runs-on: ubuntu-latest")
    assert rc.problems(repo(tmp_path, workflow=wf), RELEASE, {}, None, TODAY) == []


@pytest.mark.parametrize("push", ["docker push us-docker.pkg.dev/p/r/app:latest", "docker push us-docker.pkg.dev/p/r/app",
                                  "gcloud run deploy app --image us-docker.pkg.dev/p/r/app:latest",
                                  "gcloud builds submit --tag us-docker.pkg.dev/p/r/app:main ."])
def test_an_image_pushed_without_a_version_tag_is_refused(tmp_path, push):
    """docker push of only :latest or of no tag, and a Cloud Run deploy or Cloud Build naming only :latest or a branch, are refused: a deploy must name the version it ran (research 69646)."""
    wf = DEPLOY_ON_TAG.replace("gcloud run deploy app --region us-central1 --image us-docker.pkg.dev/p/r/app:${{ github.ref_name }}", push)
    assert any("without a version tag" in p for p in rc.problems(repo(tmp_path, workflow=wf), RELEASE, {}, None, TODAY))


def test_a_deploying_repo_needs_a_rollback_method_and_a_recent_dated_drill(tmp_path):
    """A repo that deploys names how it rolls back and a dated drill record no older than 90 days; a missing, undated or stale record fails (research 69646: no study sets a cadence, 90 days is policy)."""
    r = repo(tmp_path, workflow=DEPLOY_ON_TAG)
    assert any("rollback is missing" in p for p in rc.problems(r, {"release": {"rollback_drill": RELEASE["release"]["rollback_drill"]}}, {}, None, TODAY))
    assert any("rollback_drill is missing" in p for p in rc.problems(r, {"release": {"rollback": "x"}}, {}, None, TODAY))
    assert any("does not exist" in p for p in rc.problems(r, {"release": {"rollback": "x", "rollback_drill": "ops/none.md"}}, {}, None, TODAY))
    (r / "ops" / "manual" / "drill.md").write_text("x")
    assert any("must start with the drill's date" in p for p in rc.problems(r, {"release": {"rollback": "x", "rollback_drill": "ops/manual/drill.md"}}, {}, None, TODAY))
    late = datetime.date(2027, 1, 14)
    assert any("days old" in p for p in rc.problems(r, RELEASE, {}, None, late))
    assert rc.problems(r, RELEASE, {}, None, datetime.date(2027, 1, 13)) == []


def test_a_repo_that_does_not_deploy_needs_no_drill(tmp_path):
    """Only a repo with a deploying workflow is asked for a rollback method and a drill (research 69646)."""
    assert rc.problems(repo(tmp_path, drill=None), {}, ENTRIES, None, TODAY) == []


def test_the_contract_runs_the_release_check(tmp_path):
    """otel-contract runs the release rules: a deploying workflow with no release tag fails the contract (research 69646)."""
    import check_otel_contract as occ
    r = repo(tmp_path, workflow=DEPLOY_ON_TAG.replace('push:\n    tags: ["v*.*.*"]', "workflow_dispatch:"))
    (r / "otel-contract.toml").write_text('[repo]\nname = "x"\nhas_database = false\ncalls_llm = false\nserves_pages = false\n')
    problems, _ = occ.check(r)
    assert any("deploys without a release tag" in p for p in problems)


@pytest.mark.parametrize("tag", ['"web/v*.*.*"', '"web-v[0-9]+.[0-9]+.[0-9]+"', '"v*.*.*"'])
def test_a_per_service_semver_tag_triggers_a_deploy(tmp_path, tag):
    """A deploy triggered by a per-service semantic version tag (web/v1.2.3, web-v1.2.3) or a plain v1.2.3 passes, so each service in a repo is released and rolled back on its own (research 69646)."""
    wf = DEPLOY_ON_TAG.replace('tags: ["v*.*.*"]', f"tags: [{tag}]")
    assert rc.problems(repo(tmp_path, workflow=wf), RELEASE, {}, None, TODAY) == []


def test_a_cloud_run_job_deploy_is_held_to_the_release_rules(tmp_path):
    """A workflow that deploys a Cloud Run job from a branch push is refused like any deploy, and a deploying repo without a rollback method or drill fails (research 69646)."""
    wf = DEPLOY_ON_TAG.replace('push:\n    tags: ["v*.*.*"]', "push:\n    branches: [main]").replace(
        "gcloud run deploy app --region us-central1", "gcloud run jobs deploy nightly --region us-central1")
    problems = rc.problems(repo(tmp_path, workflow=wf, drill=None), {}, {}, None, TODAY)
    assert any("deploys without a release tag" in p for p in problems)
    assert any("rollback is missing" in p for p in problems) and any("rollback_drill is missing" in p for p in problems)


def test_every_release_problem_starts_with_release_so_it_can_be_exempted(tmp_path):
    """Every release problem starts with [release], the prefix an [[exemptions]] entry for release lifts while a repo adopts tagged deploys (research 69646)."""
    wf = DEPLOY_ON_TAG.replace('push:\n    tags: ["v*.*.*"]', "workflow_dispatch:").replace(":${{ github.ref_name }}", ":latest")
    problems = rc.problems(repo(tmp_path / "a", changelog=None, workflow=wf, drill=None), {}, ENTRIES, ["tools/lib.py"], TODAY)
    problems += rc.problems(repo(tmp_path / "b"), {}, ENTRIES, ["tools/lib.py"], TODAY)
    assert len(problems) >= 5 and all(p.startswith("[release]") for p in problems)


def test_a_repo_adopting_tagged_deploys_can_exempt_release_for_14_days(tmp_path):
    """otel-contract lifts [release] problems for a repo with a tracked, dated release exemption, and only those (research 69646)."""
    import check_otel_contract as occ
    r = repo(tmp_path, changelog=None, drill=None, workflow=DEPLOY_ON_TAG.replace('push:\n    tags: ["v*.*.*"]', "workflow_dispatch:"))
    (r / "otel-contract.toml").write_text('[repo]\nname = "x"\nno_runtime_reason = "only CI scripts run here, inside other jobs"\n'
                                          '[[exemptions]]\nsignal = "release"\nreason = "tagged deploys and a rollback drill land in the next pull request"\n'
                                          'expires = 2026-11-10\n')
    tracker = lambda s, e: {"number": 3, "state": "open", "url": "https://github.com/o/r/issues/3", "created": False}  # noqa: E731
    problems, _ = occ.check(r, tracker=tracker, today=datetime.date(2026, 10, 31))
    assert not any(p.startswith("[release]") for p in problems)


# ── systemd services are deployed to a host (Boldwright, 2026-11-04) ─────────────────────────────────────────────

HOSTED = {"collector.py": {"files": ["collector.py"], "why": "systemd/obi-collector.service: systemd service"}}
HOST_DEPLOY_ON_TAG = """
name: deploy
on:
  push:
    tags: ["v*.*.*"]
jobs:
  ship:
    runs-on: ubuntu-latest
    steps:
      - run: python ops/deploy.py collector.py
"""


def _deploy_script(r):
    (r / "ops").mkdir(exist_ok=True)
    (r / "ops" / "deploy.py").write_text('CMD = "systemctl restart obi-collector"\n')
    return r


def test_a_systemd_service_with_no_tag_triggered_deploy_is_refused(tmp_path):
    """A systemd service deployed by hand or by a script outside GitHub Actions fails: ci-kit cannot see it ran from a tag."""
    got = rc.problems(repo(tmp_path), RELEASE, HOSTED, None, TODAY)
    assert any("systemd/obi-collector.service: systemd services are deployed to a host, but no tag-triggered workflow" in p
               for p in got)


def test_a_tag_triggered_workflow_running_a_systemctl_script_deploys_the_host(tmp_path):
    """A tag-triggered workflow whose step runs a repo script that calls systemctl counts as the host deploy."""
    r = _deploy_script(repo(tmp_path, workflow=HOST_DEPLOY_ON_TAG))
    assert rc.problems(r, RELEASE, HOSTED, None, TODAY) == []


def test_a_branch_triggered_host_deploy_is_refused(tmp_path):
    """The same deploy on a branch push is refused: every host deploy is a tagged build."""
    r = _deploy_script(repo(tmp_path, workflow=HOST_DEPLOY_ON_TAG.replace('tags: ["v*.*.*"]', "branches: [main]")))
    assert any("no tag-triggered workflow deploys them" in p for p in rc.problems(r, RELEASE, HOSTED, None, TODAY))


def test_a_hosted_service_needs_a_rollback_and_a_recent_drill(tmp_path):
    """A repo with systemd services owes [release].rollback and a dated drill, like one that deploys from a workflow."""
    r = _deploy_script(repo(tmp_path, workflow=HOST_DEPLOY_ON_TAG, drill=None))
    got = rc.problems(r, {}, HOSTED, None, TODAY)
    assert any("rollback is missing" in p for p in got) and any("rollback_drill is missing" in p for p in got)
