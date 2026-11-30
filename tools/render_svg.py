"""Render real verse-persist-check output on the examples as terminal-style SVG files.

Usage (from anywhere; the script works from the project root):

    python tools/render_svg.py

For each demo below the script runs ``python -m verse_persist_check`` (the same
entry point as the ``vpcheck`` command) with relative paths and ``--color always``,
captures stdout and stderr, converts the ANSI colors to SVG, soft-wraps lines at
120 columns like a 120-column terminal would, and writes ``docs/img/<name>.svg``.
Nothing is edited by hand, so the images can be regenerated at any time.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from typing import List, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

DEMOS = [
    ("snapshot", ["snapshot", "examples/evolution/v1", "-o", "examples/evolution/published-v1.snapshot.json"]),
    ("check-breaking", ["check", "examples/evolution/v2-breaking",
                        "--snapshot", "examples/evolution/published-v1.snapshot.json"]),
    ("check-safe", ["check", "examples/evolution/v2-safe",
                    "--snapshot", "examples/evolution/published-v1.snapshot.json"]),
    ("lint-before-publish", ["lint", "examples/before-publish", "--brief"]),
]

COLUMNS = 120
FONT_SIZE = 13
CHAR_W = 7.83  # advance width of a 13px monospace glyph (about 0.6em)
LINE_H = 18
PAD = 16
TOP = 40

FG = "#d6d9de"
BG = "#16181d"
ANSI_FG = {"31": "#f87171", "32": "#4ade80", "33": "#facc15", "36": "#67e8f9"}

_ANSI = re.compile(r"\x1b\[([0-9;]*)m")

Span = Tuple[str, str, bool, bool]  # text, color, bold, dim


def parse_ansi(text: str) -> List[List[Span]]:
    lines: List[List[Span]] = [[]]
    color, bold, dim = FG, False, False
    pos = 0
    for m in list(_ANSI.finditer(text)) + [None]:
        chunk = text[pos:m.start()] if m else text[pos:]
        parts = chunk.split("\n")
        for i, part in enumerate(parts):
            if i:
                lines.append([])
            if part:
                lines[-1].append((part, color, bold, dim))
        if m is None:
            break
        pos = m.end()
        for code in (m.group(1) or "0").split(";"):
            if code in ("", "0"):
                color, bold, dim = FG, False, False
            elif code == "1":
                bold = True
            elif code == "2":
                dim = True
            elif code in ANSI_FG:
                color = ANSI_FG[code]
    if lines and not lines[-1]:
        lines.pop()
    return lines


def wrap(lines: List[List[Span]], width: int) -> List[List[Span]]:
    out: List[List[Span]] = []
    for line in lines:
        cur: List[Span] = []
        used = 0
        for text, color, bold, dim in line:
            while text:
                room = width - used
                if room <= 0:
                    out.append(cur)
                    cur, used = [], 0
                    room = width
                piece, text = text[:room], text[room:]
                cur.append((piece, color, bold, dim))
                used += len(piece)
        out.append(cur)
    return out


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def to_svg(title: str, lines: List[List[Span]]) -> str:
    width_chars = max([sum(len(t) for t, *_ in ln) for ln in lines] + [len(title) + 8, 60])
    width = int(PAD * 2 + width_chars * CHAR_W)
    height = TOP + PAD + len(lines) * LINE_H
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{esc(title)}">',
        f'<rect width="{width}" height="{height}" rx="8" fill="{BG}"/>',
        '<circle cx="18" cy="16" r="5" fill="#ff5f57"/>',
        '<circle cx="34" cy="16" r="5" fill="#febc2e"/>',
        '<circle cx="50" cy="16" r="5" fill="#28c840"/>',
        f'<text x="{width / 2:.1f}" y="20" fill="#8b919a" font-family="ui-monospace, SFMono-Regular, '
        f'Menlo, Consolas, monospace" font-size="12" text-anchor="middle">{esc(title)}</text>',
        f'<g font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, \'Liberation Mono\', monospace" '
        f'font-size="{FONT_SIZE}" xml:space="preserve">',
    ]
    for i, line in enumerate(lines):
        y = TOP + PAD / 2 + i * LINE_H + FONT_SIZE
        spans = []
        for text, color, bold, dim in line:
            attrs = f'fill="{color}"'
            if bold:
                attrs += ' font-weight="bold"'
            if dim:
                attrs += ' fill-opacity="0.62"'
            # non-breaking spaces keep alignment in every SVG renderer
            spans.append(f"<tspan {attrs}>{esc(text).replace(' ', chr(0xA0))}</tspan>")
        if spans:
            out.append(f'<text x="{PAD}" y="{y:.0f}">{"".join(spans)}</text>')
    out.append("</g></svg>")
    return "\n".join(out) + "\n"


def run(argv: List[str]) -> Tuple[str, int]:
    env = dict(os.environ)
    env["PYTHONPATH"] = os.path.join(ROOT, "src") + os.pathsep + env.get("PYTHONPATH", "")
    env.pop("NO_COLOR", None)
    proc = subprocess.run([sys.executable, "-m", "verse_persist_check", *argv, "--color", "always"]
                          if argv[0] != "snapshot" else
                          [sys.executable, "-m", "verse_persist_check", *argv],
                          cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return proc.stdout.decode("utf-8"), proc.returncode


def main() -> int:
    target = os.path.join(ROOT, "docs", "img")
    os.makedirs(target, exist_ok=True)
    for name, argv in DEMOS:
        output, code = run(argv)
        if ROOT in output:
            raise SystemExit(f"refusing to render {name}: output contains an absolute path")
        prompt = "$ vpcheck " + " ".join(argv)
        lines = parse_ansi(output)
        lines.append([(f"[exit code {code}]", "#8b919a", False, False)])
        lines = [[(prompt, FG, True, False)]] + wrap(lines, COLUMNS)
        with open(os.path.join(target, name + ".svg"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(to_svg("verse-persist-check", lines))
        print(f"docs/img/{name}.svg  ({len(lines)} lines, exit code {code})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
