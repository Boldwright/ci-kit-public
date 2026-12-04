"""gcp_terraform: read the google_* resources a repo's Terraform declares, for the Google Cloud operations checks.

Shared by slo_check.py and infra_metrics.py (and the cost and RBAC checks). It reads HCL the way the label check in
check_otel_contract.py does, with a small string-aware scanner: top-level attributes and nested blocks of a resource,
`locals` maps, and the provider's default_labels. It resolves only what is written literally (a string, a number, a
map, `local.NAME`, `merge(local.NAME, {...})`); a variable or a computed value is reported as unresolved, never guessed.
"""
from __future__ import annotations

import pathlib
import re
from dataclasses import dataclass, field

RESOURCE = re.compile(r'^resource\s+"(google_[a-z0-9_]+)"\s+"([^"]+)"\s*\{', re.M)
LOCALS = re.compile(r"^locals\s*\{", re.M)
PROVIDER = re.compile(r'^provider\s+"google(?:-beta)?"\s*\{', re.M)
SKIP_DIRS = {".git", ".venv", "venv", "node_modules", ".bin", "tests", ".terraform"}
ATTR = re.compile(r'\s*("[^"]+"|[A-Za-z_][\w-]*)\s*=\s*')
BLOCK = re.compile(r'\s*([A-Za-z_][\w-]*)((?:\s+"[^"]*")*)\s*\{')
STRING = re.compile(r'^"((?:[^"\\]|\\.)*)"$')
NUMBER = re.compile(r"^-?\d+(?:\.\d+)?$")
LOCAL_REF = re.compile(r"\blocal\.([A-Za-z_][\w]*)")
# Where a kind keeps its resource labels (the same table the label check uses: Cloud SQL in settings.user_labels,
# monitoring resources in user_labels). Provider default_labels reach only top-level `labels`.
LABEL_PATH = {"google_sql_database_instance": ("settings", "user_labels"),
              "google_monitoring_alert_policy": ("user_labels",),
              "google_monitoring_uptime_check_config": ("user_labels",),
              "google_monitoring_notification_channel": ("user_labels",),
              "google_monitoring_slo": ("user_labels",)}


def _close(text: str, i: int) -> int:
    """Index just past the bracket that closes the one opened at text[i-1]. Skips "strings" (with \\ escapes)."""
    depth, n = 1, len(text)
    while i < n and depth:
        ch = text[i]
        if ch == '"':
            i += 1
            while i < n and text[i] != '"':
                i += 2 if text[i] == "\\" else 1
        elif ch == "#" or text.startswith("//", i):
            while i < n and text[i] != "\n":
                i += 1
            continue
        elif ch in "{[(":
            depth += 1
        elif ch in "}])":
            depth -= 1
        i += 1
    return i


def block_body(text: str, start: int) -> str:
    """The body of the block whose opening brace is at text[start-1]."""
    return text[start:_close(text, start) - 1]


def parse(body: str) -> tuple[dict[str, str], list[tuple[str, str]]]:
    """(attributes, blocks) at the top level of a block body: {name: raw value text} and [(block type, body)].
    A quoted attribute name ("managed-by") keeps its name without the quotes. Nested content is not split."""
    attrs: dict[str, str] = {}
    blocks: list[tuple[str, str]] = []
    i, n = 0, len(body)
    while i < n:
        j = body.find("\n", i)
        line_end = n if j < 0 else j
        line = body[i:line_end]
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", "//")):
            i = line_end + 1
            continue
        b = BLOCK.match(line)
        a = ATTR.match(line)
        if a and (not b or line[a.end() - 1] == "="):
            name = a.group(1).strip('"')
            v0 = i + a.end()
            k = v0
            # the value runs to the end of the line, or past the line while a bracket is open
            while k < n and body[k] != "\n":
                if body[k] in "{[(":
                    k = _close(body, k + 1)
                    continue
                if body[k] == '"':
                    k += 1
                    while k < n and body[k] != '"':
                        k += 2 if body[k] == "\\" else 1
                if body[k:k + 1] in ("#", ",") or body.startswith("//", k):
                    break   # a comment, or the next field of a one-line object: { a = "x", b = "y" }
                k += 1
            attrs[name] = body[v0:k].strip()
            i = k + 1
            continue
        if b:
            start = i + b.end()
            end = _close(body, start)
            label = b.group(2).strip().strip('"')
            kind = b.group(1)
            blocks.append((f'{kind} "{label}"' if kind == "dynamic" and label else kind, body[start:end - 1]))
            i = end
            continue
        i = line_end + 1
    return attrs, blocks


def literal(raw: str | None):
    """A literal string or number, else None (a reference, an expression or an interpolated string)."""
    raw = (raw or "").strip()
    m = STRING.match(raw)
    if m and "${" not in m.group(1):
        return m.group(1).replace('\\"', '"')
    if NUMBER.match(raw):
        return float(raw)
    return None


def unquote(raw: str | None) -> str:
    """A string attribute's text with its quotes removed and \\" unescaped (interpolations kept as written)."""
    raw = (raw or "").strip()
    m = STRING.match(raw)
    return (m.group(1) if m else raw).replace('\\"', '"')


@dataclass
class Module:
    """One Terraform module: a directory of .tf files."""
    path: pathlib.Path
    locals: dict[str, str] = field(default_factory=dict)
    default_labels: dict[str, str] = field(default_factory=dict)


@dataclass
class Resource:
    kind: str
    name: str
    file: str
    body: str
    module: Module

    @property
    def address(self) -> str:
        return f"{self.kind}.{self.name}"

    def attrs(self) -> dict[str, str]:
        return parse(self.body)[0]

    def blocks(self, kind: str) -> list[str]:
        return [b for k, b in parse(self.body)[1] if k == kind]

    def instances(self) -> list[str]:
        """The body once per for_each entry when for_each is a literal locals map, with each.key and each.value.FIELD
        written in (so a comparison or metric set per entry is read per entry); otherwise the body itself."""
        m = re.fullmatch(r"local\.([A-Za-z_]\w*)", self.attrs().get("for_each", "").strip())
        top = self.module.locals.get(m.group(1), "").strip() if m else ""
        if not top.startswith("{"):
            return [self.body]
        out = []
        for key, val in parse(top[1:_close(top, 1) - 1])[0].items():
            val = val.strip()
            fields = parse(val[1:_close(val, 1) - 1])[0] if val.startswith("{") else {}
            body = self.body.replace("${each.key}", key)
            body = re.sub(r"\$\{each\.value\.(\w+)\}", lambda x: unquote(fields.get(x.group(1), x.group(0))), body)
            body = re.sub(r"\beach\.value\.(\w+)\b", lambda x: fields.get(x.group(1), x.group(0)), body)
            out.append(re.sub(r"\beach\.key\b", f'"{key}"', body))
        return out

    def text(self) -> str:
        """The body plus the text of every local it references (a for_each map, a labels local), so a metric type
        or threshold written in a locals map counts as written in the resource."""
        extra = [self.module.locals[n] for n in dict.fromkeys(LOCAL_REF.findall(self.body)) if n in self.module.locals]
        return "\n".join([self.body, *extra])

    def labels(self) -> dict[str, str] | None:
        """The resource's literal labels (its own, plus provider default_labels where those reach it). None when its
        labels come from something this reader cannot resolve (a variable, a module output)."""
        path = LABEL_PATH.get(self.kind, ("labels",))
        body = self.body
        for p in path[:-1]:
            inner = [b for k, b in parse(body)[1] if k == p]
            if not inner:
                return dict(self.module.default_labels) if self.kind not in LABEL_PATH else {}
            body = inner[0]
        raw = parse(body)[0].get(path[-1])
        own = {} if raw is None else map_value(raw, self.module)
        if own is None:
            return None
        base = dict(self.module.default_labels) if self.kind not in LABEL_PATH else {}
        return {**base, **own}

    def service(self) -> str | None:
        return (self.labels() or {}).get("service")


def map_value(raw: str, module: Module) -> dict[str, str] | None:
    """A literal map `{ k = "v" }`, `local.NAME`, or `merge(...)` of those. None if any part cannot be resolved."""
    raw = raw.strip()
    if raw.startswith("{"):
        inner = raw[1:_close(raw, 1) - 1]
        return {k: v for k, v in ((k, literal(v)) for k, v in parse(inner)[0].items()) if isinstance(v, str)}
    m = re.fullmatch(r"local\.([A-Za-z_]\w*)", raw)
    if m:
        return map_value(module.locals[m.group(1)], module) if m.group(1) in module.locals else None
    if raw.startswith("merge(") and raw.endswith(")"):
        out: dict[str, str] = {}
        for part in _args(raw[len("merge("):-1]):
            v = map_value(part, module)
            if v is None:
                return None
            out.update(v)
        return out
    return None


def _args(text: str) -> list[str]:
    """Top-level comma-separated arguments of a call."""
    out, i, start, n = [], 0, 0, len(text)
    while i < n:
        ch = text[i]
        if ch in "{[(":
            i = _close(text, i + 1)
            continue
        if ch == '"':
            i += 1
            while i < n and text[i] != '"':
                i += 2 if text[i] == "\\" else 1
        elif ch == ",":
            out.append(text[start:i].strip())
            start = i + 1
        i += 1
    tail = text[start:].strip()
    return out + ([tail] if tail else [])


def _tf_files(root: pathlib.Path):
    for tf in sorted(root.rglob("*.tf")):
        if not SKIP_DIRS.intersection(tf.relative_to(root).parts):
            yield tf


def load(root: pathlib.Path) -> list[Resource]:
    """Every google_* resource in the repo's Terraform, with its module's locals and provider default labels."""
    modules: dict[pathlib.Path, Module] = {}
    texts = {tf: tf.read_text(errors="ignore") for tf in _tf_files(root)}
    for tf, text in texts.items():
        mod = modules.setdefault(tf.parent, Module(tf.parent))
        for m in LOCALS.finditer(text):
            mod.locals.update(parse(block_body(text, m.end()))[0])
    for tf, text in texts.items():
        mod = modules[tf.parent]
        for m in PROVIDER.finditer(text):
            raw = parse(block_body(text, m.end()))[0].get("default_labels")
            if raw:
                mod.default_labels.update(map_value(raw, mod) or {})
    out = []
    for tf, text in texts.items():
        for m in RESOURCE.finditer(text):
            out.append(Resource(m.group(1), m.group(2), str(tf.relative_to(root)), block_body(text, m.end()), modules[tf.parent]))
    return out


def mentions(text: str, metric: str) -> bool:
    """True when the text names the metric type: in full, or as its service domain plus its path written as its own
    string (a filter built as "cloudsql.googleapis.com/${each.value.metric}" from a locals map of paths)."""
    if re.search(re.escape(metric) + r"(?![\w/])", text):
        return True
    domain, _, path = metric.partition("/")
    return f"{domain}/" in text and re.search(r'"' + re.escape(path) + r'"', text) is not None
