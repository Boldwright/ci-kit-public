"""perf_compare: is the PR's code slower, or does it do more work, than the base? From traces. (ci-kit, 2026-10-31)

Ported from client-a/ci-kit-fork 5864225 (scripts/perf_compare.py, its PR 2 and #34), where it was built first;
Boldwright/ci-kit #10 brings it back so both kits share one check. Design: docs/research/2026-10-28-performance-accuracy-gate.md
(Research Gate runs 64170, 64171, 64172, 64181, copied from Client A with the code).
The same tests run four times in one job, in ABBA order (base, head, head, base), each under ci-kit's capture.
Same-runner differencing and mirrored order cancel most runner drift, which more independent jobs cannot
average away (actions/setup-java-benchmarks, run 64171).

Per span name, from the captures:
  * Counts (how many times an operation ran: database calls, HTTP calls, any span) are deterministic, so the
    gate is exact: the head may not run an operation more often than the base. An operation the head runs
    that the base never did is reported as new, not failed (new code is allowed to do new work).
  * Time: the median span duration. The margin comes from the base's own A/A noise, never picked by hand:
    the relative difference between the two base runs and the spread inside them, times NOISE_MULT. A span
    name is gated on time only when each run has at least MIN_SAMPLES of it; below that it is reported, not
    gated (one sample cannot tell a regression from noise; Peass found a default t-test caught 3.2%).
  * A slowdown beyond the margin is gated only when the median also moved by at least MIN_EFFECT_MS. Below that it
    is reported, not gated: for operations under a millisecond, noise can dominate a handful of samples, and a
    percentage-only rule overreacts to tiny baselines (Client A #823, Research Gate 124467: practitioner sources and
    production checks such as Chromium's combine a relative threshold with an absolute minimum effect). Counts stay
    an exact gate at every size, so a sub-millisecond operation that runs more often still fails.
  * A count that differs between the two base runs makes that operation nondeterministic: its count is
    reported, not gated, and the report says so.
  * Counts and medians come only from tests present in both base and head (each captured span carries the test that
    emitted it). A PR that adds tests for existing code is not "more work"; its new tests are listed under the table.
    A test whose own calls grow still is (Client A #34, Research Gate 69316).
  * Both runs of a side must have emitted spans, or neither (Boldwright/ci-kit #10, closed on the way in): one empty
    base run used to make every count "nondeterministic" and every median "too few samples", so a flaky base
    silently turned the gate off. A side whose runs disagree fails; a base with no telemetry in both runs is the
    first measurement and the head becomes the baseline.
  * An intentional slowdown or extra work needs an entry in perf-exemptions.toml: the span name, a reason of at
    least eight words, who approved it, and an expiry date at most 14 days out, tracked by an open GitHub issue
    (exemptions.py, Research Gate 67056). Exemptions print at the top of the report; an expired, over-long, untracked
    or closed-issue one fails, and a stale one (nothing regressed) fails.

  * A repo that emits no telemetry yet (2026-11-01, n8n-platform's re-pin): when neither base nor head emitted a
    span and otel-contract.toml carries a current `traces` exemption (at most 14 days out; otel-contract tracks it
    with an issue and fails it once expired), the check passes saying performance is not measured and until when.
    A head that drops spans the base emitted still fails, exemption or not.

    python perf_compare.py --base A1.json A2.json --head B1.json B2.json [--exemptions perf-exemptions.toml]
                           [--contract otel-contract.toml]
"""
from __future__ import annotations

import datetime
import json
import pathlib
import statistics
import sys
import tomllib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import exemptions  # noqa: E402

MIN_SAMPLES = 5
MIN_EFFECT_MS = 1.0   # Research Gate 124467: under 1 ms, noise can dominate a handful of samples
NOISE_MULT = 3.0


def load_spans(path: str) -> list[dict]:
    """The spans of one capture file, each with its name, duration and the test that emitted it."""
    data = json.loads(pathlib.Path(path).read_text())
    if data.get("capture") != "ci-kit-otel":
        raise ValueError(f"{path} was not written by ci-kit's capture plugin")
    for s in data.get("spans", []):
        if "duration_ms" not in s:
            raise ValueError(f"{path} has spans without durations: capture with ci-kit's plugin at this version")
    return data.get("spans", [])


def aggregate(spans: list[dict], tests: set[str] | None = None) -> dict[str, dict]:
    """{span name: {"count": n, "durations": [ms, ...]}}, counting only spans from the given tests (all when None).
    Spans emitted outside any test (session setup) always count."""
    out: dict[str, dict] = {}
    for s in spans:
        t = s.get("test", "")
        if tests is not None and t and t not in tests:
            continue
        e = out.setdefault(s["name"], {"count": 0, "durations": []})
        e["count"] += 1
        e["durations"].append(float(s["duration_ms"]))
    return out


def load(path: str) -> dict[str, dict]:
    """{span name: {"count": n, "durations": [ms, ...]}} from one capture file, every test included."""
    return aggregate(load_spans(path))


def shared_tests(base: list[list[dict]], head: list[list[dict]]) -> tuple[set[str] | None, list[str]]:
    """(tests present in every base and head capture, tests only the head has). A PR that adds tests is compared on
    the tests both sides ran (Client A #34); its new tests are listed, not counted as more work. None when the captures
    carry no test ids (older plugin): then the whole session is compared, as before."""
    per = [{s.get("test", "") for s in c} - {""} for c in [*base, *head]]
    if not all(per):
        return None, []
    both = set.intersection(*per)
    added = sorted(set.union(*per[len(base):]) - set.union(*per[:len(base)]))
    return both, added


def _rel(a: float, b: float) -> float:
    return abs(a - b) / max(abs(a), abs(b), 1e-9)


def _spread(xs: list[float]) -> float:
    """Relative median absolute deviation: spread that one slow outlier cannot inflate."""
    if len(xs) < 2:
        return 0.0
    med = statistics.median(xs)
    return statistics.median(abs(x - med) for x in xs) / max(abs(med), 1e-9)


def compare(base: list[dict], head: list[dict]) -> list[dict]:
    """One row per span name with counts, medians, the noise margin and a verdict."""
    rows = []
    for name in sorted(set().union(*base, *head)):
        bc = [b.get(name, {"count": 0})["count"] for b in base]
        hc = [h.get(name, {"count": 0})["count"] for h in head]
        bd = [b.get(name, {"durations": []})["durations"] for b in base]
        hd = [h.get(name, {"durations": []})["durations"] for h in head]
        row = {"name": name, "base_count": max(bc), "head_count": max(hc), "notes": []}
        if min(bc) == 0 and max(bc) == 0:
            row.update(verdict="new", notes=["new operation in the head"])
            rows.append(row)
            continue
        if max(hc) == 0:
            row.update(verdict="gone", notes=["the head no longer runs this"])
            rows.append(row)
            continue
        deterministic = len(set(bc)) == 1
        if not deterministic:
            row["notes"].append(f"count differs between base runs {bc}: not gated on count")
        verdict = "ok"
        if deterministic and max(hc) > bc[0]:
            verdict = "more work"
        flat_b = [x for d in bd for x in d]
        flat_h = [x for d in hd for x in d]
        row["base_ms"] = statistics.median(flat_b)
        row["head_ms"] = statistics.median(flat_h)
        row["change"] = (row["head_ms"] - row["base_ms"]) / max(row["base_ms"], 1e-9)
        aa = _rel(statistics.median(bd[0]), statistics.median(bd[1])) if all(bd[:2]) and len(bd) >= 2 else 0.0
        row["margin"] = NOISE_MULT * max([aa, *(_spread(d) for d in bd if d)])
        if min(len(d) for d in [*bd, *hd]) < MIN_SAMPLES:
            row["notes"].append(f"under {MIN_SAMPLES} samples per run: time reported, not gated")
        elif row["change"] > row["margin"] and verdict == "ok":
            moved = row["head_ms"] - row["base_ms"]
            if moved < MIN_EFFECT_MS:
                row["notes"].append(f"+{moved:.2f} ms is under the {MIN_EFFECT_MS:g} ms minimum effect: reported, not gated")
            else:
                verdict = "slower"
        row["verdict"] = verdict
        rows.append(row)
    return rows


def load_exemptions(path: pathlib.Path, today: datetime.date, tracker=None) -> tuple[dict[str, dict], list[str]]:
    """({span: entry}, problems). Each entry needs a reason, an approver, an expiry at most 14 days out and an open
    tracking issue (exemptions.py, Research Gate 67056); tracker(kind, key, entry) finds or opens it."""
    if not path.is_file():
        return {}, []
    problems, out = [], {}
    for e in tomllib.loads(path.read_text()).get("exemption", []):
        name = e.get("span", "")
        if len(str(e.get("reason", "")).split()) < 8:
            problems.append(f"exemption for {name!r} needs a reason of at least eight words")
        if not str(e.get("approved_by", "")).strip():
            problems.append(f"exemption for {name!r} names no approver")
        try:
            expires = datetime.date.fromisoformat(str(e.get("expires", "")))
        except ValueError:
            problems.append(f"exemption for {name!r} has no valid expires date")
            continue
        bad = exemptions.expiry_problem(f"exemption for {name!r}", expires, today)
        if bad:
            problems.append(bad)
        issue, tracked = exemptions.track("performance", name, {**e, "expires": expires}, tracker)
        problems += tracked
        out[name] = {**e, "issue": issue}
    return out, problems


def gate(rows: list[dict], exemptions: dict[str, dict]) -> list[str]:
    problems = []
    used = set()
    for r in rows:
        if r["verdict"] in ("more work", "slower"):
            if r["name"] in exemptions:
                used.add(r["name"])
                continue
            what = (f"runs {r['head_count']} times, base {r['base_count']}" if r["verdict"] == "more work" else
                    f"median {r['head_ms']:.2f} ms vs {r['base_ms']:.2f} ms (+{r['change']:.0%}, noise margin {r['margin']:.0%})")
            problems.append(f"`{r['name']}` {r['verdict']}: {what}")
    for name in sorted(set(exemptions) - used):
        problems.append(f"exemption for {name!r} is stale: nothing regressed; remove it")
    return problems


def report(rows: list[dict], exemptions: dict, problems: list[str]) -> str:
    lines = ["## Performance: base vs head, from traces (ABBA, same runner)", ""]
    if exemptions:
        lines += ["**Exemptions in this PR:**", *[f"- `{n}`: {e.get('reason')} (approved by {e.get('approved_by')}, expires {e.get('expires')}, issue {e.get('issue', 'none')})"
                                              for n, e in exemptions.items()], ""]
    lines += ["| Operation (span) | Runs base → head | Median ms base → head | Change | Noise margin | Result |",
              "|---|---|---|---|---|---|"]
    for r in rows:
        ms = f"{r['base_ms']:.2f} → {r['head_ms']:.2f}" if "base_ms" in r else "—"
        ch = f"{r['change']:+.0%}" if "change" in r else "—"
        mg = f"{r['margin']:.0%}" if "margin" in r else "—"
        mark = {"ok": "✅", "new": "🆕", "gone": "✅ gone", "more work": "❌ more work", "slower": "❌ slower"}[r["verdict"]]
        if r["name"] in exemptions and r["verdict"] in ("more work", "slower"):
            mark += " (exempted)"
        note = f" ({'; '.join(r['notes'])})" if r["notes"] else ""
        lines.append(f"| `{r['name']}` | {r['base_count']} → {r['head_count']} | {ms} | {ch} | {mg} | {mark}{note} |")
    lines += ["", "✅ no regression" if not problems else f"❌ {len(problems)} regression(s):", *[f"- {p}" for p in problems]]
    return "\n".join(lines) + "\n"


def traces_exempt_until(contract: pathlib.Path, today: datetime.date) -> datetime.date | None:
    """The expiry of a current `traces` exemption in otel-contract.toml, or None (missing, expired or over 14 days)."""
    if not contract.is_file():
        return None
    try:
        entries = tomllib.loads(contract.read_text()).get("exemptions", [])
    except tomllib.TOMLDecodeError:
        return None
    for e in entries:
        exp = e.get("expires")
        if e.get("signal") == "traces" and isinstance(exp, datetime.date) and not isinstance(exp, datetime.datetime) \
                and exemptions.expiry_problem("traces", exp, today) is None:
            return exp
    return None


def main(argv: list[str]) -> int:
    def files(flag):
        i = argv.index(flag) + 1
        out = []
        while i < len(argv) and not argv[i].startswith("--"):
            out.append(argv[i])
            i += 1
        return out
    try:
        base_spans = [load_spans(f) for f in files("--base")]
        head_spans = [load_spans(f) for f in files("--head")]
    except (ValueError, OSError) as exc:
        print(f"❌ performance check could not run: {exc}")
        return 1
    both, added = shared_tests(base_spans, head_spans)
    base = [aggregate(c, both) for c in base_spans]
    head = [aggregate(c, both) for c in head_spans]
    if both is not None and not any(head) and any(aggregate(c) for c in head_spans):
        head = [aggregate(c) for c in head_spans]   # no test in common (all renamed): compare whole sessions
        both, added = None, []
    if len(base) < 2 or len(head) < 2:
        print("❌ performance check needs two base and two head captures (ABBA)")
        return 1
    if not any(head):
        contract = pathlib.Path(argv[argv.index("--contract") + 1]) if "--contract" in argv else pathlib.Path("otel-contract.toml")
        until = None if any(base) else traces_exempt_until(contract, datetime.date.today())
        if until:
            print(f"⚠️ performance not measured: neither base nor head emits spans yet, and {contract.name} exempts traces "
                  f"until {until} (tracked by otel-contract's issue). The gate starts with the first span.")
            return 0
        print("❌ performance check found no spans in the head: its tests emitted no telemetry to compare")
        return 1
    for side, caps in (("base", base), ("head", head)):
        if any(caps) and not all(caps):
            print(f"❌ performance check: the {side} runs disagree, one emitted spans and another none: the tests did not run "
                  "the same way twice, so nothing can be compared (a flaky run would otherwise turn the gate off)")
            return 1
    if not any(base):
        rows = compare([{}, {}], head)
        print(report(rows, {}, []).replace("✅ no regression",
              "✅ first measurement: the base commit emits no telemetry, so this PR's numbers become the baseline"))
        return 0
    ex_path = pathlib.Path(argv[argv.index("--exemptions") + 1]) if "--exemptions" in argv else pathlib.Path("perf-exemptions.toml")
    exempt, problems = load_exemptions(ex_path, datetime.date.today(), exemptions.tracker_from_env())
    rows = compare(base, head)
    problems += gate(rows, exempt)
    text = report(rows, exempt, problems)
    if both is not None:
        text += (f"\nCompared on the {len(both)} tests both base and head ran"
                 + (f"; {len(added)} test(s) new in this PR are not counted as more work: "
                    + ", ".join(f"`{t}`" for t in added[:20]) + (" ..." if len(added) > 20 else "") if added else "") + ".\n")
    print(text)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
