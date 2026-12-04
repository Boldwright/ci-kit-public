"""llm_gate: an LLM's cited output is checked before anyone sees it, and an LLM judge can only add flags (Client A #20).

Research Gate 69730. Ported 2026-10-31 from client-a/ci-kit-fork 5864225. Two halves.

1. A library repos call on every LLM output that cites sources, the same way the Research Gate checks its records:

       import llm_gate
       verdict = llm_gate.gate(text, sources, judge_flags=judge_notes)
       if not verdict.passed: ...            # block: do not send, do not save as final

   `sources` is the list of items the model was given, in order ([n] is item n, 1-based), each a dict with at least
   "claim" (the text a figure must be found in). The deterministic checks are the citation ledger the kit already
   uses for research records (citation_ledger.js): every [n] must point at a real item, and every figure on a
   sentence that cites items must appear in one of them. An LLM judge's notes go in judge_flags: they are reported
   and can never turn a deterministic failure into a pass, or a pass into a block on their own.

2. In otel-contract, for code that calls an LLM (detected):
   * [signals.llm_gate] in otel-contract.toml names tests that run the repo's real output path through llm_gate,
     proven like any signal (its breaks remove the gate call, and the named tests must fail)
   * GenAI spans and their events carry metadata only: no prompt, completion, message or instruction content
     attributes (CONTENT_ATTRIBUTES), checked from the capture, so model input and output never reach telemetry. A
     content attribute is reported as [leak] and cannot be exempted; a missing [signals.llm_gate] can, like any signal
"""
from __future__ import annotations

import dataclasses
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import check_research_figures as crf  # noqa: E402

# OpenTelemetry GenAI attributes that hold content rather than metadata (opt-in in the conventions); never emitted:
# a prompt holds client data.
CONTENT_ATTRIBUTES = ("gen_ai.prompt", "gen_ai.completion", "gen_ai.input.messages", "gen_ai.output.messages",
                      "gen_ai.system_instructions", "gen_ai.tool.call.arguments", "gen_ai.tool.call.result")
GENAI_KEYS = ("gen_ai.provider.name", "gen_ai.system", "gen_ai.operation.name")


@dataclasses.dataclass
class Verdict:
    passed: bool
    problems: list[str]
    flags: list[str]


def gate(text: str, sources: list[dict], judge_flags: list[str] | None = None) -> Verdict:
    """The verdict on one cited LLM output. Deterministic checks decide; the judge's flags are carried, never decide."""
    ledger = crf.build([text], [{"claim": str(s.get("claim", ""))} for s in sources])[0]
    problems = [f"cites [{n}], but only {len(sources)} sources were given" for n in ledger["out_of_range"]]
    problems += [f'{u["figure"]} is not in source [{"], [".join(map(str, u["cited"]))}]: "{u["sentence"][:140]}"'
                 for u in ledger["figures_unsupported"]]
    return Verdict(passed=not problems, problems=problems, flags=list(judge_flags or []))


def _is_genai(span: dict) -> bool:
    a = span.get("attributes") or {}
    return any(k in a for k in GENAI_KEYS)


def contract_problems(contract: dict, entries: dict, cap: dict | None) -> list[str]:
    """For code that calls an LLM: a [signals.llm_gate] signal, and GenAI spans with metadata only."""
    llm = [rel for rel, info in entries.items() if info.get("llm")]
    out = []
    if llm and not ((contract.get("signals") or {}).get("llm_gate") or {}).get("tests"):
        out.append(f"[signals.llm_gate] is missing: {', '.join(llm)} calls an LLM, so name the tests that run its real "
                   "output path through llm_gate (citations exist, figures match their sources), with breaks that "
                   "remove the gate call")
    for s in (cap or {}).get("spans", []):
        if not _is_genai(s):
            continue
        bad = sorted(k for k in (s.get("attributes") or {}) if k.startswith(CONTENT_ATTRIBUTES))
        if bad:
            out.append(f"[leak] GenAI span {s.get('name')} (from {s.get('scope')}) carries content attribute(s) "
                       f"{', '.join(bad)}: GenAI telemetry is metadata only (model, tokens, timing), never prompts or "
                       "completions")
    return out
