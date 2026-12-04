#!/usr/bin/env python3
"""copy_lint: count generic-AI tells in shipped copy, calibrated on copy Thor already approved (Thor 2026-11-19).

Research Gate 192295 (FLAGGED, MEDIUM) found no published false-positive rate for word denylists, em-dash counts or
readability cutoffs on human text, and 66911 found AI-authorship detectors flag 45% of human articles in one domain.
So nothing here decides "AI or not". It counts exact matches of rules we wrote, and:

  * the counts go to the ratchet (scripts/ratchet.py): a pull request may not add tells that main does not have;
  * every rule is measured against a folder of approved examples first (calibrate). A rule that fires on more than
    --max-fp of approved pieces is switched off, so a noisy rule can never block good copy;
  * feedback cases (cases) are before -> after rewrites Thor made. Each one marked "expect": "caught" must score
    worse before than after under the active rules, so a lesson learned stays learned;
  * propose lists phrases found in rejected "before" text that appear in no approved example and no "after" text:
    candidates with 100% precision on everything we have, for a person to add.

    python scripts/copy_lint.py scan OUT.json PATH... [--rules RULES.json]
    python scripts/copy_lint.py calibrate GOLDEN_DIR RULES_OUT.json [--rules RULES.json] [--max-fp 0.05]
    python scripts/copy_lint.py cases CASES_DIR [--rules RULES.json]
    python scripts/copy_lint.py propose CASES_DIR GOLDEN_DIR [--min 2]

RULES.json: {"rules": {"name": "regex", ...}, "disabled": {"name": "why"}}. Without it the default rules below run.
"""
from __future__ import annotations

import html.parser
import json
import pathlib
import re
import sys

# The default rules: Thor's brief (2026-11-19) plus the writing rules already in force (no em dashes, no
# cause-and-effect connective tissue). Each is a case-insensitive regex. Names are what the report shows.
DEFAULT_RULES = {
    "em dash": r"—",
    "delve": r"\bdelv(e|es|ed|ing)\b",
    "tapestry": r"\btapestr(y|ies)\b",
    "elevate": r"\belevat(e|es|ed|ing)\b",
    "unlock the power": r"\bunlock(ing)? the (full )?power\b",
    "game-changer": r"\bgame[- ]chang(er|ers|ing)\b",
    "seamless": r"\bseamless(ly)?\b",
    "testament": r"\ba testament to\b",
    "fast-paced world": r"\bin today'?s (fast[- ]paced|ever[- ]changing|digital) (world|landscape)\b",
    "placeholder": r"\blorem ipsum\b|\byour company here\b|\[(insert|your) [^\]]+\]",
    "connective tissue": r"\bwhich is why\b|\bthat is why\b|\bwhich means\b|\bthe reason is\b",
}
TEXT_SUFFIXES = {".md", ".txt", ".html", ".htm", ".tsx", ".jsx", ".json", ".srt", ".vtt", ".astro", ".mdx"}
SKIP_DIRS = {"node_modules", ".git", "dist", ".astro", "__pycache__"}


class _Text(html.parser.HTMLParser):
    """Visible text only: script and style bodies are code, not copy."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self._skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._skip += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)


def _json_strings(o):
    if isinstance(o, dict):
        for v in o.values():
            yield from _json_strings(v)
    elif isinstance(o, list):
        for v in o:
            yield from _json_strings(v)
    elif isinstance(o, str):
        yield o


def text_of(path: pathlib.Path) -> str:
    raw = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix in (".html", ".htm"):
        p = _Text()
        p.feed(raw)
        return " ".join(p.parts)
    if path.suffix == ".json":
        try:
            return "\n".join(s for s in _json_strings(json.loads(raw)) if not s.startswith(("http://", "https://", "/")))
        except json.JSONDecodeError:
            return raw
    return raw


def files_under(paths) -> list[pathlib.Path]:
    out = []
    for p in map(pathlib.Path, paths):
        if p.is_file():
            out.append(p)
        elif p.is_dir():
            out += [f for f in sorted(p.rglob("*")) if f.is_file() and f.suffix in TEXT_SUFFIXES
                    and not SKIP_DIRS & set(f.parts)]
    return out


def load_rules(path: str | None, include_disabled: bool = False) -> dict[str, str]:
    """The active rules. Calibration passes include_disabled so a switched-off rule is measured again."""
    if not path:
        return dict(DEFAULT_RULES)
    data = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    disabled = {} if include_disabled else data.get("disabled", {})
    return {k: v for k, v in data.get("rules", DEFAULT_RULES).items() if k not in disabled}


def hits(text: str, rules: dict[str, str]) -> dict[str, int]:
    """Count each rule's matches in text. Rules with no match are left out."""
    out = {}
    for name, rx in rules.items():
        n = len(re.findall(rx, text, flags=re.I))
        if n:
            out[name] = n
    return out


def scan(out: str, paths: list[str], rules: dict[str, str]) -> int:
    metrics, total = {}, {}
    for f in files_under(paths):
        for name, n in hits(text_of(f), rules).items():
            total[name] = total.get(name, 0) + n
            metrics[f"{f.as_posix()}|{name}"] = {"value": n, "better": "lower", "tolerance": 0}
    for name in rules:  # totals for every rule, zero included, so a first hit in a new file still shows
        metrics[f"total|{name}"] = {"value": total.get(name, 0), "better": "lower", "tolerance": 0}
    pathlib.Path(out).write_text(json.dumps({"tool": "copy-lint", "metrics": metrics}, indent=1), encoding="utf-8")
    print("### Copy tells (counted, compared with main by the ratchet)\n")
    for name in rules:
        print(f"- {name}: {total.get(name, 0)}")
    return 0


def calibrate(golden: str, rules_out: str, rules: dict[str, str], max_fp: float) -> int:
    """Measure each rule's false-positive rate on approved pieces; switch off any rule above max_fp."""
    pieces = files_under([golden])
    if not pieces:
        print(f"calibrate: no approved examples under {golden}: nothing to measure, so no rule can be trusted")
        return 1
    fired = {name: [] for name in rules}
    for f in pieces:
        for name in hits(text_of(f), rules):
            fired[name].append(f.as_posix())
    disabled, lines = {}, ["| rule | approved pieces it fires on | false-positive rate | result |", "|---|---|---|---|"]
    for name in rules:
        rate = len(fired[name]) / len(pieces)
        if rate > max_fp:
            disabled[name] = f"fires on {len(fired[name])} of {len(pieces)} approved pieces ({rate:.0%} > {max_fp:.0%})"
        lines.append(f"| {name} | {len(fired[name])} of {len(pieces)} | {rate:.0%} | {'off' if name in disabled else 'on'} |")
    pathlib.Path(rules_out).write_text(json.dumps({"rules": rules, "disabled": disabled,
                                                   "calibrated_on": len(pieces), "max_fp": max_fp}, indent=1),
                                       encoding="utf-8")
    print(f"### Calibration on {len(pieces)} approved pieces (max false-positive rate {max_fp:.0%})\n")
    print("\n".join(lines))
    return 0


def load_cases(cases_dir: str) -> list[dict]:
    out = []
    for f in sorted(pathlib.Path(cases_dir).glob("*.json")):
        c = json.loads(f.read_text(encoding="utf-8"))
        c["_file"] = f.name
        out.append(c)
    return out


def cases(cases_dir: str, rules: dict[str, str]) -> int:
    """A case marked expect=caught must score more tells before than after; others are reported only."""
    failed, lines = 0, ["| case | before | after | expect | result |", "|---|---|---|---|---|"]
    for c in load_cases(cases_dir):
        b, a = sum(hits(c["before"], rules).values()), sum(hits(c["after"], rules).values())
        caught = b > a
        expect = c.get("expect", "learning")
        if expect == "caught" and not caught:
            failed += 1
            result = "NOT CAUGHT: a rule this case relied on was removed or switched off"
        else:
            result = "caught" if caught else "not caught yet (see propose)"
        lines.append(f"| {c['_file']} | {b} | {a} | {expect} | {result} |")
    print("### Feedback cases (before -> after rewrites)\n")
    print("\n".join(lines))
    return 1 if failed else 0


def _phrases(text: str, n_min=2, n_max=4) -> set[str]:
    words = re.findall(r"[a-z']+", text.lower())
    return {" ".join(words[i:i + n]) for n in range(n_min, n_max + 1) for i in range(len(words) - n + 1)}


def propose(cases_dir: str, golden: str, min_cases: int) -> int:
    """Phrases in at least min_cases distinct rejected drafts, in no after and in no approved example."""
    befores, clean = {}, set()
    for c in load_cases(cases_dir):
        draft = c.get("before_id") or c["before"]   # one draft rewritten three times is one rejection, not three
        for p in _phrases(c["before"]):
            befores.setdefault(p, set()).add(draft)
        clean |= _phrases(c["after"])
    for f in files_under([golden]):
        clean |= _phrases(text_of(f))
    found = sorted(((p, s) for p, s in befores.items() if len(s) >= min_cases and p not in clean),
                   key=lambda x: (-len(x[1]), x[0]))
    print(f"### Candidate rules: in {min_cases}+ rejected drafts, in no rewrite, in no approved example\n")
    for p, s in found[:40]:
        print(f"- `{p}` (in {len(s)} rejected drafts)")
    if not found:
        print("none yet")
    return 0


def main(argv: list[str]) -> int:
    args, opts = [], {}
    it = iter(argv[1:])
    for a in it:
        if a.startswith("--"):
            opts[a[2:]] = next(it)
        else:
            args.append(a)
    if not args:
        print(__doc__)
        return 2
    cmd, rest = args[0], args[1:]
    rules = load_rules(opts.get("rules"))
    if cmd == "scan" and len(rest) >= 2:
        return scan(rest[0], rest[1:], rules)
    if cmd == "calibrate" and len(rest) == 2:
        return calibrate(rest[0], rest[1], load_rules(opts.get("rules"), include_disabled=True),
                         float(opts.get("max-fp", 0.05)))
    if cmd == "cases" and len(rest) == 1:
        return cases(rest[0], rules)
    if cmd == "propose" and len(rest) == 2:
        return propose(rest[0], rest[1], int(opts.get("min", 2)))
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
