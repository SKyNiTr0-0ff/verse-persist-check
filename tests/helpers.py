"""Shared helpers for the test suite (standard library only)."""

from __future__ import annotations

import contextlib
import io
import os
import sys
import textwrap
from typing import Dict, List, Sequence, Set, Tuple

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from verse_persist_check.cli import main  # noqa: E402
from verse_persist_check.compare import compare  # noqa: E402
from verse_persist_check.findings import Finding  # noqa: E402
from verse_persist_check.lint import lint  # noqa: E402
from verse_persist_check.parser import parse_sources  # noqa: E402
from verse_persist_check.schema import Schema, build_schema  # noqa: E402

EXAMPLES = os.path.join(ROOT, "examples")


def dedent(src: str) -> str:
    return textwrap.dedent(src).lstrip("\n")


def project(src: str, path: str = "Data/data.verse"):
    return parse_sources({path: dedent(src)})


def schema(src: str, path: str = "Data/data.verse") -> Schema:
    return build_schema(project(src, path))


def diff(old: str, new: str, path: str = "Data/data.verse") -> List[Finding]:
    b = schema(old, path)
    c = schema(new, path)
    return compare(b.data, c.data, c.locations)


def pairs(findings: Sequence[Finding]) -> Set[Tuple[str, str]]:
    return {(f.rule.id, f.level) for f in findings}


def rule_ids(findings: Sequence[Finding]) -> Set[str]:
    return {f.rule.id for f in findings}


def lint_src(src: str, disabled=None, enabled=None) -> List[Finding]:
    return lint(schema(src), disabled, enabled)


def run_cli(args: Sequence[str]) -> Tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(list(args))
        except SystemExit as exc:  # argparse errors
            code = exc.code if isinstance(exc.code, int) else 2
    return code, out.getvalue(), err.getvalue()


def files(mapping: Dict[str, str]) -> Dict[str, str]:
    return {k: dedent(v) for k, v in mapping.items()}
