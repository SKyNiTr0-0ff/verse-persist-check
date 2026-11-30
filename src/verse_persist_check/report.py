"""Output formats: human text (optionally colored), JSON, GitHub Actions annotations."""

from __future__ import annotations

import json
from typing import Any, Dict, List

from . import DISCLAIMER, TOOL_NAME, __version__
from .findings import Finding
from .model import NotAnalyzed
from .rules import BREAKING, DOCS_FETCHED, ERROR, INFO, SAFE, UNKNOWN, WARNING

_COLORS = {
    BREAKING: "1;31", ERROR: "1;31",
    UNKNOWN: "1;33", WARNING: "1;33",
    SAFE: "1;32", INFO: "1;36",
}
_GH_LEVEL = {BREAKING: "error", ERROR: "error", UNKNOWN: "warning", WARNING: "warning",
             SAFE: "notice", INFO: "notice"}


class Style:
    def __init__(self, color: bool) -> None:
        self.color = color

    def paint(self, text: str, code: str) -> str:
        if not self.color or not code:
            return text
        return f"\x1b[{code}m{text}\x1b[0m"


def _plural(n: int, label: str) -> str:
    return label + "s" if label in ("error", "warning") and n != 1 else label


def summarize(findings: List[Finding], command: str) -> Dict[str, int]:
    levels = [BREAKING, UNKNOWN, SAFE] if command == "check" else [ERROR, WARNING, INFO]
    counts = {lvl.lower(): 0 for lvl in levels}
    for f in findings:
        counts[f.level.lower()] = counts.get(f.level.lower(), 0) + 1
    return counts


def format_text(command: str, findings: List[Finding], not_analyzed: List[NotAnalyzed],
                style: Style, path_prefix: str = "", context: str = "", brief: bool = False) -> str:
    out: List[str] = []
    out.append(style.paint(f"{TOOL_NAME} {__version__} {command}", "1")
               + (f"  {context}" if context else ""))
    out.append(style.paint(DISCLAIMER, "2"))
    out.append("")
    width = max([len(f.level) for f in findings] + [8])
    for f in findings:
        level = style.paint(f.level.ljust(width), _COLORS.get(f.level, ""))
        out.append(f"{level}  {style.paint(f.rule.id, '1')}  {f.rule.name}")
        out.append(f"  {f.message}")
        if f.location is not None:
            out.append(style.paint(f"  at {path_prefix}{f.location.file}:{f.location.line}", "36"))
        if not brief:
            out.append(style.paint(f"  rule: {f.rule.doc_statement}", "2"))
            if f.rule.sources:
                out.append(style.paint(f"  docs: {f.rule.url}  (confidence: {f.rule.confidence})", "2"))
            else:
                out.append(style.paint("  docs: none, tool limitation", "2"))
        for note in f.notes:
            out.append(style.paint(f"  note: {note}", "33"))
        if not brief and f.rule.confidence == "low" and f.level != UNKNOWN:
            out.append(style.paint("  note: low confidence (sources are silent or disagree; see docs/RULES.md)", "33"))
    if not findings:
        out.append("No findings.")
    if not_analyzed:
        out.append("")
        out.append(style.paint(f"Not analyzed ({len(not_analyzed)}): the tool skipped these "
                               "constructs; findings may be incomplete.", "33"))
        for na in not_analyzed:
            out.append(f"  {path_prefix}{na.location.file}:{na.location.line}  {na.text}  ({na.reason})")
    out.append("")
    counts = summarize(findings, command)
    parts = []
    for lvl, n in counts.items():
        label = _plural(n, lvl)
        parts.append(style.paint(f"{n} {label}", _COLORS.get(lvl.upper(), _COLORS.get(lvl, "")) if n else ""))
    out.append("Summary: " + ", ".join(parts) + ".")
    if command == "check":
        out.append(style.paint("A clean result does not guarantee that UEFN will accept the "
                               "update: its own check at Launch Session, Push Changes and publish "
                               "is the authority.", "2"))
    return "\n".join(out) + "\n"


def format_json(command: str, findings: List[Finding], not_analyzed: List[NotAnalyzed],
                path_prefix: str = "", extra: Dict[str, Any] = None) -> str:
    data: Dict[str, Any] = {
        "tool": {"name": TOOL_NAME, "version": __version__},
        "disclaimer": DISCLAIMER,
        "docs_fetched": DOCS_FETCHED,
        "command": command,
        "summary": summarize(findings, command),
        "findings": [],
        "not_analyzed": [
            {"file": path_prefix + na.location.file, "line": na.location.line,
             "text": na.text, "reason": na.reason}
            for na in not_analyzed
        ],
    }
    for f in findings:
        d = f.to_dict()
        if d["file"] is not None:
            d["file"] = path_prefix + d["file"]
        data["findings"].append(d)
    if extra:
        data.update(extra)
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def _gh_escape_data(s: str) -> str:
    return s.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def _gh_escape_prop(s: str) -> str:
    return _gh_escape_data(s).replace(":", "%3A").replace(",", "%2C")


def format_github(command: str, findings: List[Finding], not_analyzed: List[NotAnalyzed],
                  path_prefix: str = "") -> str:
    lines: List[str] = []
    for f in findings:
        props = []
        if f.location is not None:
            props.append("file=" + _gh_escape_prop(path_prefix + f.location.file))
            props.append(f"line={f.location.line}")
        props.append("title=" + _gh_escape_prop(f"{f.rule.id} {f.level} ({f.rule.name})"))
        msg = f.message + ". Rule: " + f.rule.doc_statement
        if f.rule.sources:
            msg += f" Docs: {f.rule.url} (confidence: {f.rule.confidence})."
        for note in f.notes:
            msg += " Note: " + note
        lines.append(f"::{_GH_LEVEL.get(f.level, 'notice')} {','.join(props)}::{_gh_escape_data(msg)}")
    for na in not_analyzed:
        props = ["file=" + _gh_escape_prop(path_prefix + na.location.file), f"line={na.location.line}",
                 "title=" + _gh_escape_prop(f"{TOOL_NAME}: not analyzed")]
        lines.append(f"::notice {','.join(props)}::{_gh_escape_data(na.text + ' (' + na.reason + ')')}")
    counts = summarize(findings, command)
    lines.append(f"{TOOL_NAME} {command}: " + ", ".join(f"{n} {_plural(n, k)}" for k, n in counts.items())
                 + f"; {len(not_analyzed)} not analyzed. {DISCLAIMER}")
    return "\n".join(lines) + "\n"
