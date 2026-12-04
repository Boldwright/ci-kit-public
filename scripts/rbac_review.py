"""rbac_review: what Google Cloud IAM actually holds matches the grants the repo declares in contracts/rbac.toml.

Port of ci-kit-fork's rbac_review.py (Client A #18) to Google Cloud. Research Gate 68188 (static Terraform IAM checks see
declared grants only, never inherited or effective permissions or drift after deploy, which only a runtime review sees;
grants go to groups, not individuals, by Thor's requirement) and 69535 (a review of live assignments against declared
ones; Microsoft's guidance is monthly or quarterly, Client A runs weekly by choice, and no study sets the cadence). The
static Terraform IAM rules (no basic roles, no wide service account roles, no individual grants) stay in
check_otel_contract.py (iam_problems).

contracts/rbac.toml:

    scope = "projects/my-project"                      # what the review searches (a project, folder or organisation)
    [[grant]]
    member = "serviceAccount:deployer@my-project.iam.gserviceaccount.com"   # a group, service account or principal set
    role = "roles/run.admin"
    resource = "//cloudresourcemanager.googleapis.com/projects/my-project"  # optional: the scope's own resource
    reason = "deploys the api service from the main branch through Workload Identity Federation"

In CI ([rbac], from check_otel_contract.py through gcp_contract.py), when the repo's Terraform has google_* resources:
contracts/rbac.toml exists and parses, names a scope, and every grant names a group, service account or Workload
Identity principal (never user:), a predefined or custom role that is not a basic role, and a reason of 8+ words.

Scheduled (`check: rbac-review`, weekly), from a job signed in with a read-only identity:

    gcloud asset search-all-iam-policies --scope=SCOPE --format=json > live.json
    python rbac_review.py --live live.json --declared contracts/rbac.toml [--summary FILE]

Fails when a live grant is not declared (drift or a hand grant), when a declared grant is not live, when any live grant
goes to an individual user, and when the collection failed or came back empty. Google's own service agents
(service-NUMBER@..., ...@gcp-sa-*.iam.gserviceaccount.com, NUMBER@cloudservices.gserviceaccount.com), which Google
grants itself when an API is enabled, are counted on the report and not compared. `gcloud projects get-iam-policy
P --format=json` output (one policy, no resource names) is read too, as the scope's own resource.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
import tomllib

ALLOWED_MEMBERS = ("group:", "serviceAccount:", "principal://", "principalSet://")
BASIC_ROLES = ("roles/owner", "roles/editor", "roles/viewer")
ROLE = re.compile(r"(roles/[\w.]+|(?:projects|organizations)/[\w.-]+/roles/[\w.]+)")
SCOPE = re.compile(r"(projects|folders|organizations)/[\w.:-]+")
SERVICE_AGENT = re.compile(r"serviceAccount:(service-\d+@[\w.-]+\.iam\.gserviceaccount\.com|[\w.-]+@gcp-sa-[\w-]+\.iam\.gserviceaccount\.com"
                           r"|\d+@cloudservices\.gserviceaccount\.com)$")
MIN_REASON_WORDS = 8


class CollectionFailed(RuntimeError):
    """The IAM collection failed or came back empty, so the review would report on nothing."""


def scope_resource(scope: str) -> str:
    kind, _, ident = scope.partition("/")
    return f"//cloudresourcemanager.googleapis.com/{kind}/{ident}"


def declaration_problems(declared: dict) -> list[str]:
    out = []
    scope = str(declared.get("scope") or "")
    if not SCOPE.fullmatch(scope):
        out.append("contracts/rbac.toml: scope must be projects/ID, folders/NUMBER or organizations/NUMBER")
    seen = set()
    for g in declared.get("grant") or []:
        who, role = str(g.get("member") or ""), str(g.get("role") or "")
        where = f"contracts/rbac.toml grant {who or '(no member)'} / {role or '(no role)'}"
        if who.startswith("user:"):
            out.append(f"{where}: grants to an individual user: grant to a group or a service account instead")
        elif not who.startswith(ALLOWED_MEMBERS):
            out.append(f"{where}: member must be a group:, serviceAccount:, principal:// or principalSet://")
        if not ROLE.fullmatch(role):
            out.append(f"{where}: role must be roles/NAME or a custom role's full name")
        elif role in BASIC_ROLES:
            out.append(f"{where}: {role} is a basic role: declare a predefined or custom role scoped to the job")
        if len(str(g.get("reason") or "").split()) < MIN_REASON_WORDS:
            out.append(f"{where}: the reason must say in {MIN_REASON_WORDS}+ words why this member needs this role here")
        k = _key(str(g.get("resource") or scope_resource(scope)), role, who)
        if k in seen:
            out.append(f"{where}: declared twice")
        seen.add(k)
    return out


def problems(root: pathlib.Path, contract: dict, resources) -> tuple[list[str], list[str]]:
    """[rbac] in otel-contract: a repo with google_* Terraform declares its intended grants."""
    if not resources:
        return [], []
    f = root / "contracts" / "rbac.toml"
    if not f.is_file():
        return ["[rbac] contracts/rbac.toml is missing: declare each intended grant (member, role, resource, reason), so "
                "the weekly rbac-review can tell a hand grant from an intended one"], []
    try:
        declared = tomllib.loads(f.read_text())
    except tomllib.TOMLDecodeError as exc:
        return [f"[rbac] contracts/rbac.toml does not parse: {exc}"], []
    found = [f"[rbac] {p}" for p in declaration_problems(declared)]
    n = len(declared.get("grant") or [])
    return found, ["### RBAC declaration (Google Cloud, Research Gate 68188, 69535)", "",
                   f"contracts/rbac.toml declares {n} grant(s) on {declared.get('scope')}: "
                   + ("✅ every one to a group or service account, with a role and a reason" if not found else f"❌ {len(found)} problem(s)"), ""]


def _key(resource: str, role: str, member: str) -> tuple[str, str, str]:
    return (resource.rstrip("/"), role, member.lower())


def flatten(live, scope: str) -> list[tuple[str, str, str]]:
    """(resource, role, member) of every binding in search-all-iam-policies or get-iam-policy output."""
    if isinstance(live, dict) and "bindings" in live:
        live = [{"resource": scope_resource(scope), "policy": live}]
    if not isinstance(live, list):
        raise CollectionFailed("the IAM collection is neither a list of policies nor one policy")
    out = []
    for p in live:
        res = str(p.get("resource") or "")
        for b in (p.get("policy") or {}).get("bindings") or []:
            out += [(res, str(b.get("role") or ""), str(m)) for m in b.get("members") or []]
    return out


def review(live, declared: dict) -> tuple[list[str], list[str]]:
    scope = str(declared.get("scope") or "")
    grants = flatten(live, scope)
    if not grants:
        raise CollectionFailed(f"the IAM collection for {scope} holds no bindings: every project has at least one, so the "
                               "search failed or the identity lacks roles/cloudasset.viewer on the scope")
    decl = {_key(str(g.get("resource") or scope_resource(scope)), str(g.get("role") or ""), str(g.get("member") or "")): g
            for g in declared.get("grant") or []}
    out, rows, agents, seen = [], [], 0, set()
    for res, role, member in grants:
        k = _key(res, role, member)
        seen.add(k)
        if SERVICE_AGENT.match(member):
            agents += 1
            continue
        flags = []
        if member.startswith("user:"):
            flags.append("individual user")
            out.append(f"{member} holds {role} on {res}: grants go to groups or service accounts, never one person")
        if role in BASIC_ROLES:
            flags.append("basic role")
        if k not in decl:
            out.append(f"{member} holds {role} on {res}, which contracts/rbac.toml does not declare (drift or a hand "
                       "grant): remove it, or declare it with a reason")
        rows.append(f"| {member} | {role} | `{res}` | {'declared' if k in decl else '❌ not declared'} | {', '.join(flags) or 'none'} |")
    for k, g in decl.items():
        if k not in seen:
            out.append(f"declared {g.get('member')} / {g.get('role')} on {k[0]} is not in Google Cloud: remove the "
                       "declaration, or restore the grant")
    report = ["## Google Cloud RBAC review", "", f"Scope {scope}: {len(grants)} binding member(s), {agents} of them Google "
              "service agents (granted by Google, not compared).", "",
              "| Member | Role | Resource | Declared | Flags |", "|---|---|---|---|---|", *rows, "",
              "✅ Google Cloud IAM matches contracts/rbac.toml" if not out else f"❌ {len(out)} problem(s):",
              *[f"- {p}" for p in out]]
    return out, report


def load_live(path: pathlib.Path):
    if not path.is_file():
        raise CollectionFailed(f"{path.name} is missing: `gcloud asset search-all-iam-policies` did not run")
    try:
        return json.loads(path.read_text().strip())
    except ValueError:
        raise CollectionFailed(f"{path.name} is empty or not JSON: `gcloud asset search-all-iam-policies` failed, so this "
                               "review would report on nothing") from None


def main(argv: list[str]) -> int:
    decl_path = pathlib.Path(argv[argv.index("--declared") + 1])
    try:
        if not decl_path.is_file():
            raise CollectionFailed(f"{decl_path} is missing: declare each intended grant so IAM can be checked against it")
        declared = tomllib.loads(decl_path.read_text())
        bad = declaration_problems(declared)
        problems_, report = review(load_live(pathlib.Path(argv[argv.index("--live") + 1])), declared)
        problems_ = bad + problems_
        if bad:
            report += ["", f"❌ {len(bad)} problem(s) in {decl_path.name}:", *[f"- {p}" for p in bad]]
    except CollectionFailed as exc:
        problems_, report = [str(exc)], ["## Google Cloud RBAC review", "", f"❌ {exc}"]
    text = "\n".join(report) + "\n"
    print(text)
    if "--summary" in argv:
        with open(argv[argv.index("--summary") + 1], "a") as fh:
            fh.write(text)
    return 1 if problems_ else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
