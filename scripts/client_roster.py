"""client_roster: every repo runs a unit test on each test client of the client types it serves. (2026-10-30)

Ported 2026-10-31 from client-a/ci-kit-fork 5864225 (Client A #36, Research Gate 69441). Thor, 2026-10-30: "we will
have test patients, so I do think they should be categorized based on form type/relevant testing, and a unit test
should run on it." Client A categorizes by tax return type; Boldwright by client type (the kind of business a client is).

The roster is clients/test-clients.toml in this kit: ids and categories only (client type, states, kinds of testing).
A repo keeps a byte-equal copy at tests/test-clients.toml, so its tests can parametrize over it locally and in CI,
and declares in otel-contract.toml:

    [clients]
    client_types = ["grooming"]  # the client types this repo's code does per-client work for, or
    client_work = false          # this repo does no per-client work (diagnosability D6 is then not required)

Fails when (only for code that runs on its own, like the other telemetry requirements):
  * [clients] is missing, declares neither client_types nor client_work = false, or both, or names an unknown type
  * tests/test-clients.toml is missing or differs from the kit's roster: re-copy it when you re-pin the kit
  * a span the tests emitted carries a bw.tenant.id that is not a roster client: tests use the roster, never a
    made-up client, so every tenant in CI is a known test client
  * a roster client of a declared client type never appears as bw.tenant.id on a span a test emitted: a unit test
    runs on each one. No study gives a number of records per category, so "each listed client" is policy
  * client_work = false and a test emitted a tenant: the repo says it does no client work
Every problem starts with [clients], so a repo adopting the roster can exempt it for 14 days like a signal.
Pairs of client type and state are reported, not required: defects come from interactions of a few parameters
(item 1 of the run) but no evidence sets how many pairs a CI gate needs.
"""
from __future__ import annotations

import pathlib
import re
import tomllib

KIT_ROOT = pathlib.Path(__file__).resolve().parents[1]
ROSTER = KIT_ROOT / "clients" / "test-clients.toml"
REPO_COPY = "tests/test-clients.toml"
TENANT_KEY = "bw.tenant.id"
# An id, never a name or a value: the shape bw.tenant.id takes in the tag standard.
CLIENT_ID = re.compile(r"^[a-z0-9][a-z0-9-]{2,63}$")
SOURCES = ("synthetic",)   # Boldwright's roster is made up here; no test client is derived from a real client
TYPES_KEY = "client_types"


def load(path: pathlib.Path = ROSTER) -> dict:
    return tomllib.loads(path.read_text())


def roster_problems(r: dict) -> list[str]:
    """The roster itself is well formed: unique ids shaped like ids, known client types, testing kinds and sources."""
    out, seen = [], set()
    types, kinds = r.get(TYPES_KEY, []), r.get("testing", [])
    clients = r.get("client", [])
    if not clients:
        out.append("the roster lists no client")
    for cl in clients:
        cid = str(cl.get("id", ""))
        if not CLIENT_ID.match(cid) or re.fullmatch(r"\d{3}-?\d{2}-?\d{4}", cid):
            out.append(f"roster client {cid!r} is not an id (lowercase letters, digits and dashes)")
        if cid in seen:
            out.append(f"roster client {cid} is listed twice")
        seen.add(cid)
        if cl.get("client_type") not in types:
            out.append(f"roster client {cid}: client_type {cl.get('client_type')!r} is not one of {types}")
        bad = [k for k in cl.get("testing", []) if k not in kinds]
        if bad or not cl.get("testing"):
            out.append(f"roster client {cid}: testing must name kinds from {kinds}" + (f", not {bad}" if bad else ""))
        if not cl.get("states") or not all(re.fullmatch(r"[A-Z]{2}", s) for s in cl.get("states", [])):
            out.append(f"roster client {cid}: states must be two-letter codes")
        if cl.get("source") not in SOURCES:
            out.append(f"roster client {cid}: source must be one of {SOURCES}")
    return out


def tenants_by_test(cap: dict) -> dict[str, set[str]]:
    """bw.tenant.id -> the tests whose spans carried it (an empty test id means emitted outside any test)."""
    out: dict[str, set[str]] = {}
    for s in cap.get("spans", []):
        tid = (s.get("attributes") or {}).get(TENANT_KEY)
        if tid and tid != "<redacted>":
            out.setdefault(str(tid), set()).add(s.get("test") or "")
    return out


def check(root: pathlib.Path, c: dict, cap: dict | None, roster_path: pathlib.Path = ROSTER) -> tuple[list[str], list[str], bool]:
    """(problems, report lines, client_work). Called only when code here runs on its own. Every problem starts with
    [clients]."""
    problems, report, client_work = _check(root, c, cap, roster_path)
    return [p if p.startswith("[clients]") else f"[clients] {p}" for p in problems], report, client_work


def _check(root: pathlib.Path, c: dict, cap: dict | None, roster_path: pathlib.Path) -> tuple[list[str], list[str], bool]:
    problems: list[str] = []
    spec = c.get("clients")
    roster = load(roster_path)
    problems += [f"kit roster: {p}" for p in roster_problems(roster)]
    if spec is None:
        return problems + ["[clients] is missing from otel-contract.toml: declare the client types this repo does client "
                           "work for (client_types = [...]), or client_work = false"], [], True
    types = spec.get(TYPES_KEY) or []
    client_work = spec.get("client_work", True)
    if client_work is False and types:
        problems.append("[clients] says client_work = false and also lists client_types: pick one")
    if client_work is not False and not types:
        problems.append("[clients] lists no client_types: name the types this repo does client work for, or set "
                        "client_work = false")
    unknown = [t for t in types if t not in roster.get(TYPES_KEY, [])]
    if unknown:
        problems.append(f"[clients] client_types {unknown} are not roster types {roster.get(TYPES_KEY)}")

    copy = root / REPO_COPY
    if not copy.is_file():
        problems.append(f"{REPO_COPY} is missing: copy the kit's clients/test-clients.toml there, so tests run on its clients")
    elif copy.read_bytes() != roster_path.read_bytes():
        problems.append(f"{REPO_COPY} differs from the kit's clients/test-clients.toml: re-copy it with this kit pin, and "
                        "add a test for any new client")

    report = ["### Test clients (Research Gate 69441)", ""]
    if cap is None:
        return problems, report + ["No capture, so no client is proven to have been tested.", ""], client_work is not False
    seen = tenants_by_test(cap)
    ids = {cl["id"]: cl for cl in roster.get("client", [])}
    stray = sorted(t for t in seen if t not in ids)
    if stray:
        problems.append(f"tests emitted bw.tenant.id {', '.join(stray)}, which no roster client has: tests run on the "
                        "roster's test clients, never a made-up client")
    if client_work is False:
        tagged = sorted(t for t in seen if t in ids)
        if tagged:
            problems.append(f"[clients] says client_work = false, but tests emitted client work for {', '.join(tagged)}: "
                            "declare its client types instead")
        return problems, report + ["This repo declares no per-client work, and its tests emitted none.", ""], False
    report += ["| Client type | Clients | Tested | Not tested |", "|---|---|---|---|"]
    pairs_all, pairs_hit = set(), set()
    for rt in types:
        mine = [cid for cid, cl in ids.items() if cl.get("client_type") == rt]
        tested = [cid for cid in mine if any(seen.get(cid, set()))]
        missing = [cid for cid in mine if cid not in tested]
        for cid in mine:
            for st in ids[cid].get("states", []):
                pairs_all.add((rt, st))
                if cid in tested:
                    pairs_hit.add((rt, st))
        if missing:
            problems.append(f"no test ran client work for {', '.join(missing)} (client type {rt}): add a unit test that "
                            f"runs on each roster client of the types this repo serves, with bw.tenant.id set to its id")
        report.append(f"| {rt} | {len(mine)} | {'✅' if not missing else '❌'} {len(tested)} | "
                      f"{', '.join(missing) or 'none'} |")
    report += ["", f"Client type and state pairs exercised: {len(pairs_hit)} of {len(pairs_all)} (reported, not required).", ""]
    return problems, report, True
