"""A tolerant parser for the subset of Verse that matters for persistence.

It is not a Verse compiler. It recognizes:

* comments: ``# ...``, ``<# ... #>`` (nested) and indented ``<#>`` blocks
* ``using { ... }`` lines (ignored)
* type definitions ``name<specs> := class<specs>(supers):`` and the same for
  ``struct``, ``enum``, ``interface``, with indented or ``{ ... }`` bodies
* nested ``module`` definitions (indented or braced)
* module-scoped ``var Name<specs>:type = value`` definitions
* fields ``Name<specs>:type = default`` and ``var`` fields inside classes
* enum values, one per line or comma-separated
* functions and methods are recognized and skipped together with their bodies

Everything else is skipped and recorded as "not analyzed" with its file and
line. The parser never raises on malformed or unexpected input.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Tuple

from .model import FieldDef, Location, NotAnalyzed, Project, TypeDef, VariableDef
from .typeexpr import TypeExpr, parse_type

IDENT = r"[A-Za-z_][A-Za-z0-9_]*"
SPECS = r"(?:\s*<[^<>\n]*>)*"

_DEF_RE = re.compile(
    rf"^(?P<name>{IDENT})(?P<nspecs>{SPECS})\s*(?P<params>\([^()]*\))?(?P<nspecs2>{SPECS})"
    rf"\s*:=\s*(?P<kind>class|struct|enum|module|interface)(?![A-Za-z0-9_])",
    re.S,
)
_VAR_RE = re.compile(rf"^var(?P<vspecs>{SPECS})\s+(?P<name>{IDENT})(?P<nspecs>{SPECS})\s*(?P<op>:=|:)", re.S)
_FIELD_RE = re.compile(rf"^(?P<name>{IDENT})(?P<nspecs>{SPECS})\s*(?P<op>:=|:)", re.S)
_FUNC_RE = re.compile(rf"^(?:{IDENT})(?:{SPECS})\s*\(", re.S)
_ATTR_RE = re.compile(rf"^@{IDENT}")
_SPEC_ITEM_RE = re.compile(r"<\s*([^<>]*?)\s*>")

SKIP_DIRS = {".git", ".hg", ".svn", "__pycache__", "node_modules", "Intermediate", "Saved", ".urc"}


@dataclass
class _Line:
    no: int  # 1-based line number in the file
    indent: int
    text: str  # comment-free, stripped


# ---------------------------------------------------------------------------
# Comments and lexical helpers


def strip_comments(source: str) -> str:
    """Replace comments by spaces, keeping line structure and string literals."""
    s = source.replace("\r\n", "\n").replace("\r", "\n")
    if s.startswith("\ufeff"):
        s = s[1:]
    out: List[str] = []
    i, n = 0, len(s)
    depth = 0  # nesting of <# #>
    indent_comment_lines: List[Tuple[int, int]] = []  # (line index, indent)
    line_idx = 0
    line_start = 0
    while i < n:
        c = s[i]
        if c == "\n":
            out.append(c)
            line_idx += 1
            line_start = i + 1
            i += 1
            continue
        if depth > 0:
            if s.startswith("<#", i):
                depth += 1
                out.append("  ")
                i += 2
            elif s.startswith("#>", i):
                depth -= 1
                out.append("  ")
                i += 2
            else:
                out.append(" ")
                i += 1
            continue
        if s.startswith("<#>", i):
            indent = len(s[line_start:i].expandtabs(4)) if s[line_start:i].strip() == "" else -1
            if indent >= 0:
                indent_comment_lines.append((line_idx, indent))
            j = s.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i))
            i = j
            continue
        if s.startswith("<#", i):
            depth = 1
            out.append("  ")
            i += 2
            continue
        if c == "#":
            j = s.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i))
            i = j
            continue
        if c == '"':
            j = _skip_string(s, i)
            out.append(s[i:j])
            i = j
            continue
        if c == "'":
            j = _skip_char(s, i)
            out.append(s[i:j])
            i = j
            continue
        out.append(c)
        i += 1
    text = "".join(out)
    if indent_comment_lines:
        lines = text.split("\n")
        for idx, indent in indent_comment_lines:
            k = idx + 1
            while k < len(lines):
                ln = lines[k]
                if ln.strip() == "":
                    k += 1
                    continue
                if len(ln.expandtabs(4)) - len(ln.expandtabs(4).lstrip()) > indent:
                    lines[k] = " " * len(ln)
                    k += 1
                    continue
                break
        text = "\n".join(lines)
    return text


def _skip_string(s: str, i: int) -> int:
    """Return the index just after the string literal starting at ``s[i]``."""
    j = i + 1
    n = len(s)
    while j < n:
        c = s[j]
        if c == "\\":
            j += 2
            continue
        if c == '"' or c == "\n":
            return j + 1 if c == '"' else j
        j += 1
    return n


def _skip_char(s: str, i: int) -> int:
    if i + 2 < len(s) and s[i + 1] != "\\" and s[i + 2] == "'":
        return i + 3
    if i + 3 < len(s) and s[i + 1] == "\\" and s[i + 3] == "'":
        return i + 4
    return i + 1


def _bracket_delta(text: str) -> int:
    depth = 0
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == '"':
            i = _skip_string(text, i)
            continue
        if c == "'":
            i = _skip_char(text, i)
            continue
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        i += 1
    return depth


def _split_top_level(text: str, seps: str) -> List[Tuple[int, str]]:
    """Split on separator characters at bracket depth 0; return (offset, part)."""
    parts: List[Tuple[int, str]] = []
    depth = 0
    start = 0
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == '"':
            i = _skip_string(text, i)
            continue
        if c == "'":
            i = _skip_char(text, i)
            continue
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif depth == 0 and c in seps:
            parts.append((start, text[start:i]))
            start = i + 1
        i += 1
    parts.append((start, text[start:]))
    return parts


def _split_default(rest: str) -> Tuple[str, Optional[str]]:
    """Split ``type = default`` at the first top-level ``=`` (not ``:=``, ``==``...)."""
    depth = 0
    i, n = 0, len(rest)
    while i < n:
        c = rest[i]
        if c == '"':
            i = _skip_string(rest, i)
            continue
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif c == "=" and depth == 0:
            prev = rest[i - 1] if i > 0 else ""
            nxt = rest[i + 1] if i + 1 < n else ""
            if prev not in ":<>=!" and nxt not in "=>":
                return rest[:i], rest[i + 1:]
        i += 1
    return rest, None


def _specs(text: str) -> List[str]:
    return [m.group(1) for m in _SPEC_ITEM_RE.finditer(text or "") if m.group(1)]


def _norm(text: str) -> str:
    return " ".join(text.split())


def _to_lines(text: str, first_line_no: int = 1) -> List[_Line]:
    lines: List[_Line] = []
    for offset, raw in enumerate(text.split("\n")):
        if raw.strip() == "":
            continue
        expanded = raw.expandtabs(4)
        lines.append(_Line(first_line_no + offset, len(expanded) - len(expanded.lstrip()), raw.strip()))
    return lines


def _segment_brace_body(body: str, first_line_no: int, commas: bool) -> List[_Line]:
    """Turn the text between ``{`` and ``}`` into pseudo-lines.

    Members are separated by newlines or ``;`` (and ``,`` for enums) at
    bracket depth 0. Members sharing a line with the opening brace get the
    smallest indentation found in the body so that they stay siblings.
    """
    seps = "\n;" + ("," if commas else "")
    raw_parts = _split_top_level(body, seps)
    segs: List[Tuple[int, Optional[int], str]] = []
    for offset, part in raw_parts:
        if part.strip() == "":
            continue
        line_no = first_line_no + body.count("\n", 0, offset)
        lead = part[: len(part) - len(part.lstrip(" \t"))]
        at_line_start = offset > 0 and body[offset - 1] == "\n"
        indent: Optional[int] = len(lead.expandtabs(4)) if at_line_start else None
        text = part.strip()
        # a part may contain newlines inside brackets; keep them for later joins
        segs.append((line_no, indent, text))
    known = [ind for _, ind, _ in segs if ind is not None]
    base = min(known) if known else 0
    result: List[_Line] = []
    last_indent = base
    last_line = None
    for line_no, indent, text in segs:
        if indent is None:
            indent = last_indent if last_line == line_no else base
        result.append(_Line(line_no, indent, text))
        last_indent, last_line = indent, line_no
    return result


# ---------------------------------------------------------------------------
# The parser


class _FileParser:
    def __init__(self, project: Project, path: str, module_path: List[str]) -> None:
        self.project = project
        self.path = path
        self.base_module = module_path

    def loc(self, line: int) -> Location:
        return Location(self.path, line)

    def not_analyzed(self, line: int, text: str, reason: str, owner: Optional[TypeDef] = None) -> None:
        snippet = _norm(text)
        if len(snippet) > 80:
            snippet = snippet[:77] + "..."
        self.project.not_analyzed.append(NotAnalyzed(self.loc(line), snippet, reason))
        if owner is not None:
            owner.incomplete = True

    def parse(self, source: str) -> None:
        lines = _to_lines(strip_comments(source))
        self.block(lines, self.base_module, "module", None)

    # A block is a list of lines; statements start at the smallest indentation.
    def block(self, lines: List[_Line], module_path: List[str], ctx: str, owner: Optional[TypeDef]) -> None:
        i = 0
        n = len(lines)
        while i < n:
            first = lines[i]
            text = first.text
            depth = _bracket_delta(text)
            j = i
            while depth > 0 and j + 1 < n:
                j += 1
                gap = lines[j].no - lines[j - 1].no
                text += "\n" * max(gap, 1) + lines[j].text
                depth += _bracket_delta(lines[j].text)
            k = j + 1
            while k < n and lines[k].indent > first.indent:
                k += 1
            try:
                self.statement(first.no, text, lines[j + 1:k], module_path, ctx, owner)
            except Exception as exc:  # pragma: no cover - defensive: never crash
                self.not_analyzed(first.no, text, f"internal parser error ({type(exc).__name__})", owner)
            i = k

    def statement(self, no: int, text: str, sub: List[_Line], module_path: List[str],
                  ctx: str, owner: Optional[TypeDef]) -> None:
        flat = _norm(text)
        if ctx == "enum":
            self.enum_values(no, text, sub, owner)
            return
        if flat.startswith("using") and (len(flat) == 5 or not (flat[5].isalnum() or flat[5] == "_")):
            return
        if _ATTR_RE.match(flat):
            rest = self.strip_attributes(flat)
            if rest:
                self.statement(no, rest, sub, module_path, ctx, owner)
            return
        m = _DEF_RE.match(text)
        if m:
            self.definition(no, text, m, sub, module_path, ctx, owner)
            return
        if flat.startswith("(") or flat.startswith("operator'") or _FUNC_RE.match(flat):
            return  # function, method or extension method: not persistence data
        if ctx == "class" and (flat == "block:" or flat.startswith("block:") or flat.startswith("block{")):
            return
        m = _VAR_RE.match(flat)
        if m:
            self.variable(no, flat, m, sub, module_path, ctx, owner)
            return
        m = _FIELD_RE.match(flat)
        if m:
            if ctx in ("class", "struct"):
                self.field(no, flat, m, sub, owner, is_var=False)
            elif m.group("op") == ":=":
                self.maybe_alias(no, flat, m, module_path)
            return  # module-level constant: not persistence data
        if ctx == "interface":
            return
        self.not_analyzed(no, text, "unrecognized construct", owner if ctx != "module" else None)

    @staticmethod
    def strip_attributes(flat: str) -> str:
        rest = flat
        while rest.startswith("@"):
            m = _ATTR_RE.match(rest)
            if not m:
                break
            rest = rest[m.end():].lstrip()
            while rest[:1] in ("(", "{"):
                parts = _split_top_level(rest, " ")
                rest = rest[len(parts[0][1]):].lstrip()
        return rest

    # -- definitions ---------------------------------------------------------

    def definition(self, no: int, text: str, m: "re.Match[str]", sub: List[_Line],
                   module_path: List[str], ctx: str, owner: Optional[TypeDef]) -> None:
        name = m.group("name")
        kind = m.group("kind")
        rest = text[m.end():]
        kind_specs: List[str] = []
        supers: List[str] = []
        pos = 0
        while pos < len(rest):
            c = rest[pos]
            if c in " \t\n":
                pos += 1
            elif c == "<":
                close = rest.find(">", pos)
                if close < 0:
                    break
                kind_specs.append(rest[pos + 1:close].strip())
                pos = close + 1
            elif c == "(":
                depth, end = 0, pos
                for end in range(pos, len(rest)):
                    if rest[end] == "(":
                        depth += 1
                    elif rest[end] == ")":
                        depth -= 1
                        if depth == 0:
                            break
                inner = rest[pos + 1:end]
                supers.extend(p.strip() for _, p in _split_top_level(inner, ",") if p.strip())
                pos = end + 1
            else:
                break
        tail = rest[pos:]
        body_lines: List[_Line] = []
        if tail.startswith("{"):
            inner, ok = _balanced_body(tail)
            if not ok:
                self.not_analyzed(no, text, f"unterminated {kind} body", owner)
                return
            body_line = no + text.count("\n", 0, len(text) - len(tail) + 1)
            body_lines = _segment_brace_body(inner, body_line, commas=(kind == "enum"))
            trailing = tail[len(inner) + 2:].strip()
            if trailing:
                self.not_analyzed(no, trailing, "text after a closing brace")
        elif tail.startswith(":"):
            inline = tail[1:].strip()
            if inline:
                body_lines = _segment_brace_body(inline, no + text.count("\n"), commas=(kind == "enum"))
            body_lines += sub
            sub = []
        elif tail.strip() == "":
            body_lines = sub
            sub = []
        else:
            self.not_analyzed(no, text, f"{kind} definition form not supported", owner)
            return
        if sub:
            self.not_analyzed(sub[0].no, sub[0].text, "indented lines after a braced body")

        if kind == "module":
            if ctx not in ("module",):
                self.not_analyzed(no, text, "module inside a type", owner)
                return
            self.block(body_lines, module_path + [name], "module", None)
            return
        if ctx != "module":
            self.not_analyzed(no, text, f"nested {kind} definition", owner)
            return
        params = m.group("params")
        tdef = TypeDef(
            name=name,
            module_path=list(module_path),
            kind=kind,
            name_specifiers=_specs((m.group("nspecs") or "") + (m.group("nspecs2") or "")),
            specifiers=[s for s in kind_specs if s],
            supertypes=supers,
            type_params=params[1:-1].strip() if params else None,
            location=self.loc(no),
        )
        self.project.types.append(tdef)
        body_ctx = {"class": "class", "struct": "struct", "enum": "enum", "interface": "interface"}[kind]
        self.block(body_lines, module_path, body_ctx, tdef)

    def enum_values(self, no: int, text: str, sub: List[_Line], owner: Optional[TypeDef]) -> None:
        for offset, part in _split_top_level(text, ",\n"):
            token = part.strip()
            if not token:
                continue
            line = no + text.count("\n", 0, offset)
            mm = re.fullmatch(rf"({IDENT})({SPECS})", token)
            if mm and owner is not None:
                owner.enum_values.append(mm.group(1))
            else:
                self.not_analyzed(line, token, "enum member not understood", owner)
        if sub:
            self.block(sub, [], "enum", owner)

    # -- variables and fields ------------------------------------------------

    def _type_and_default(self, flat: str, m: "re.Match[str]", sub: List[_Line]) -> Tuple[Optional[str], Optional[str]]:
        rest = flat[m.end():]
        if m.group("op") == ":=":
            type_text, default = None, rest
        else:
            type_text, default = _split_default(rest)
            type_text = _norm(type_text)
        if sub:
            extra = " ".join(ln.text for ln in sub)
            default = (default or "") + " " + extra
        return type_text, (_norm(default) if default is not None else None)

    def variable(self, no: int, flat: str, m: "re.Match[str]", sub: List[_Line],
                 module_path: List[str], ctx: str, owner: Optional[TypeDef]) -> None:
        if ctx in ("class", "struct"):
            self.field(no, flat, m, sub, owner, is_var=True)
            return
        if ctx != "module":
            self.not_analyzed(no, flat, "var outside a module or class", owner)
            return
        type_text, default = self._type_and_default(flat, m, sub)
        if type_text is None:
            return  # var with an inferred type cannot be a weak_map declaration we analyze
        self.project.variables.append(VariableDef(
            name=m.group("name"),
            module_path=list(module_path),
            type_text=type_text,
            type=parse_type(type_text),
            default=default,
            specifiers=_specs((m.group("vspecs") or "") + (m.group("nspecs") or "")),
            location=self.loc(no),
        ))

    def field(self, no: int, flat: str, m: "re.Match[str]", sub: List[_Line],
              owner: Optional[TypeDef], is_var: bool) -> None:
        if owner is None:
            return
        type_text, default = self._type_and_default(flat, m, sub)
        if type_text is None:
            self.not_analyzed(no, flat, "field without a written type", owner)
        specs = _specs(m.group("nspecs") or "")
        if is_var:
            specs = _specs(m.group("vspecs") or "") + specs
        owner.fields.append(FieldDef(
            name=m.group("name"),
            type_text=type_text,
            type=parse_type(type_text) if type_text else None,
            default=default,
            is_var=is_var,
            specifiers=specs,
            location=self.loc(no),
        ))

    def maybe_alias(self, no: int, flat: str, m: "re.Match[str]", module_path: List[str]) -> None:
        rhs = flat[m.end():].strip()
        node = parse_type(rhs)
        if node.kind in ("unknown", "function", "weak_map"):
            return
        if node.kind == "named" and node.name in ("true", "false"):
            return
        self.project.aliases.append((list(module_path), m.group("name"), node, self.loc(no)))


def _balanced_body(tail: str) -> Tuple[str, bool]:
    """``tail`` starts with ``{``; return the inner text and whether it closed."""
    depth = 0
    i, n = 0, len(tail)
    while i < n:
        c = tail[i]
        if c == '"':
            i = _skip_string(tail, i)
            continue
        if c == "'":
            i = _skip_char(tail, i)
            continue
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
            if depth == 0:
                return tail[1:i], True
        i += 1
    return tail[1:], False


# ---------------------------------------------------------------------------
# Public entry points


def module_path_for(rel_path: str) -> List[str]:
    """Folder parts of a root-relative posix path; each folder is a Verse module."""
    parts = rel_path.split("/")[:-1]
    return [p for p in parts if p not in ("", ".")]


def parse_sources(files: Dict[str, str]) -> Project:
    """Parse ``{relative_posix_path: source_text}``. Order of keys does not matter."""
    project = Project()
    for rel in sorted(files):
        project.files.append(rel)
        _FileParser(project, rel, module_path_for(rel)).parse(files[rel])
    return project


def iter_verse_files(root: str) -> Iterable[str]:
    """Yield root-relative posix paths of ``.verse`` files, sorted, skipping digests."""
    found: List[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith("."))
        for fn in filenames:
            if fn.endswith(".verse") and not fn.endswith(".digest.verse"):
                rel = os.path.relpath(os.path.join(dirpath, fn), root)
                found.append(rel.replace(os.sep, "/"))
    return sorted(found)


def read_tree(root: str) -> Dict[str, str]:
    files: Dict[str, str] = {}
    for rel in iter_verse_files(root):
        with open(os.path.join(root, *rel.split("/")), "r", encoding="utf-8", errors="replace") as fh:
            files[rel] = fh.read()
    return files


def parse_tree(root: str) -> Project:
    return parse_sources(read_tree(root))
