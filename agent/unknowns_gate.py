#!/usr/bin/env python3
"""Claude Code Stop hook: a session cannot end with an unverified fact it never logged, or a ledger entry it hid.

ci-kit agent harness, PR 1 (Thor 2026-11-16: "whenever Opus gets put in a position it doesn't know the answer to, it
guesses rather than stop"). Wire it in the repo's .claude/settings.json beside any other Stop hook:

    {"hooks": {"Stop": [{"hooks": [{"type": "command", "timeout": 20,
        "command": "python3 \\"$CLAUDE_PROJECT_DIR\\"/agent/unknowns_gate.py"}]}]}}

Reads the hook input on stdin ({"transcript_path", "stop_hook_active", ...}) and the session transcript (JSONL). It
blocks the stop, once, with a reason the agent acts on, when:
  1. an entry was logged with `agent/unknown.py add` and the final message does not name its id (a hidden unknown)
  2. an ASSUMED entry was logged with no search or read before it since the previous entry: no Read, Grep or Glob
     tool call and no Bash command that searches or reads (rg, grep, cat, sed -n, git grep/log/show, find, ls).
     Assumption laundering: ASSUMED is for a fact a cheap check could not settle, never a way to skip the check.
  3. the session changed files (Edit, Write, MultiEdit, NotebookEdit) and its own messages hedge a fact ("I'll assume",
     "presumably", "my guess") with no ledger entry logged at all: log it, verify it, or say why it is not a guess.
When the hook already blocked (stop_hook_active) it lets the session end, so it can never loop. It fails open: an
unreadable transcript never traps a session. Standard library only, Python 3.9+.
Research Gates 159447 (agents act rather than abstain) and 159622 (agents game checks; prompting alone cut gaming 6.2
points).
"""
from __future__ import annotations

import json
import re
import sys

ADD = re.compile(r"\bunknown\.py\b[^\n|;&]*\badd\b")
KIND_ASSUMED = re.compile(r"--kind[ =]+['\"]?assumed\b")
LOGGED_ID = re.compile(r"\blogged (U-[0-9a-f]{8})\b")
EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
SEARCH_TOOLS = {"Read", "Grep", "Glob", "LS", "NotebookRead"}
SEARCH_CMD = re.compile(r"(^|[\s;&|(])(rg|grep|egrep|cat|head|tail|sed\s+-n|find|ls|tree|wc|jq|awk|"
                        r"git\s+(grep|log|show|blame|diff)|gh\s+api)\b")
HEDGE = re.compile(r"\b(I('ll| will)? assume|assuming (that|it|the)|presumably|my guess|I'?m guessing|"
                   r"I believe (it|that|the)|should probably be|likely (is|uses|lives|named))\b", re.I)


def _blocks(content):
    return content if isinstance(content, list) else []


def _text(content) -> str:
    if isinstance(content, str):
        return content
    return " ".join(str(c.get("text", "")) for c in _blocks(content) if isinstance(c, dict) and c.get("type") == "text")


def _result_text(c) -> str:
    body = c.get("content")
    if isinstance(body, list):
        return " ".join(str(x.get("text", "")) for x in body if isinstance(x, dict))
    return str(body or "")


def scan(lines):
    """Walk the transcript in order. Returns (entries, edited, hedges, final_text): entries are dicts with id, assumed
    and searched (a search or read happened since the previous add)."""
    entries, pending, edited, hedges, final_text = [], {}, False, [], ""
    searched = False
    for line in lines:
        try:
            e = json.loads(line)
        except (ValueError, TypeError):
            continue
        msg = e.get("message") or {}
        role, content = msg.get("role") or e.get("type"), msg.get("content")
        if role == "assistant":
            text = _text(content)
            if text.strip():
                final_text = text
                hedges += [m.group(0) for m in HEDGE.finditer(text)]
            for c in _blocks(content):
                if not (isinstance(c, dict) and c.get("type") == "tool_use"):
                    continue
                name, inp = c.get("name"), c.get("input") or {}
                if name in EDIT_TOOLS:
                    edited = True
                elif name in SEARCH_TOOLS:
                    searched = True
                elif name == "Bash":
                    cmd = str(inp.get("command", ""))
                    if ADD.search(cmd):
                        pending[c.get("id")] = {"assumed": bool(KIND_ASSUMED.search(cmd)), "searched": searched}
                        searched = False
                    elif SEARCH_CMD.search(cmd):
                        searched = True
        elif role == "user":
            for c in _blocks(content):
                if isinstance(c, dict) and c.get("type") == "tool_result" and c.get("tool_use_id") in pending:
                    p = pending.pop(c.get("tool_use_id"))
                    m = LOGGED_ID.search(_result_text(c))
                    if m:
                        entries.append(dict(p, id=m.group(1)))
    return entries, edited, hedges, final_text


def verdict(lines) -> str:
    """The block reason, or '' when the session may stop."""
    entries, edited, hedges, final_text = scan(lines)
    why = []
    hidden = [x["id"] for x in entries if x["id"] not in final_text]
    if hidden:
        why.append(f"your final message does not list {', '.join(hidden)}: name every unknown you logged, its kind and "
                   f"what would settle it, so the person sees it")
    laundered = [x["id"] for x in entries if x["assumed"] and not x["searched"]]
    if laundered:
        why.append(f"{', '.join(laundered)} were logged ASSUMED with no search or read before them: run the cheap check "
                   f"(rg, read the file), then resolve the entry with `python3 agent/unknown.py resolve --id ID "
                   f"--evidence path:line` or keep it with the check you ran in --tried")
    if edited and hedges and not entries:
        quoted = "; ".join(f'"{h}"' for h in dict.fromkeys(hedges[-3:]))
        why.append(f"you changed files and hedged a fact ({quoted}) without logging it: verify it now, or log it with "
                   f"`python3 agent/unknown.py add --kind assumed|blocking ...`, or say in your reply why it is not a "
                   f"guess")
    if not why:
        return ""
    return "Before stopping (agent harness, unknowns ledger): " + " | ".join(why) + "."


def main(stdin=sys.stdin, stdout=sys.stdout) -> int:
    try:
        hook = json.load(stdin)
    except (ValueError, OSError):
        return 0
    if not isinstance(hook, dict) or hook.get("stop_hook_active"):
        return 0
    try:
        with open(hook.get("transcript_path") or "", encoding="utf-8") as fh:
            reason = verdict(fh)
    except OSError:
        return 0
    if reason:
        json.dump({"decision": "block", "reason": reason}, stdout)
    return 0


if __name__ == "__main__":
    sys.exit(main())
