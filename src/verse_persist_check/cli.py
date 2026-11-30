"""Command-line interface: ``vpcheck snapshot | check | lint | rules``.

Exit codes:

* 0 - success, nothing at or above the ``--fail-on`` threshold
* 1 - findings at or above the threshold (``check``, ``lint``)
* 2 - usage or input error (missing snapshot, bad JSON, git failure...)
"""

from __future__ import annotations

import argparse
import os
import sys
from typing import List, Optional, Sequence, Set

from . import DISCLAIMER, TOOL_NAME, __version__
from .compare import compare
from .findings import Finding
from .gitsource import GitError, read_tree_at_rev
from .lint import lint
from .parser import parse_sources, read_tree
from .report import Style, format_github, format_json, format_text
from .rules import (ALL_RULES, BREAKING, CHECK_RULES, DOCS_FETCHED, ERROR, INFO, LINT_RULES,
                    UNKNOWN, WARNING, lookup)
from .schema import Schema, SnapshotError, build_schema, dumps, loads

DEFAULT_SNAPSHOT = "verse-persist.snapshot.json"


class UsageError(Exception):
    pass


def _display_prefix(root: str, override: Optional[str]) -> str:
    """Prefix used when printing file paths. Never absolute by default."""
    if override is not None:
        return override if override == "" or override.endswith("/") else override + "/"
    try:
        rel = os.path.relpath(os.path.abspath(root), os.getcwd())
    except ValueError:  # different drives on Windows
        return ""
    if rel == "." or rel.startswith(".."):
        return ""
    return rel.replace(os.sep, "/") + "/"


def _show(path: str) -> str:
    """A path for messages: never absolute (relative to cwd, else the base name)."""
    if not os.path.isabs(path):
        return path
    try:
        rel = os.path.relpath(path, os.getcwd())
    except ValueError:
        return os.path.basename(path)
    if rel.startswith(".."):
        return os.path.basename(path.rstrip("/\\")) or path
    return rel.replace(os.sep, "/")


def _use_color(choice: str, stream) -> bool:
    if choice == "always":
        return True
    if choice == "never" or os.environ.get("NO_COLOR"):
        return False
    return hasattr(stream, "isatty") and stream.isatty()


def _rule_ids(values: Optional[List[str]], category: str) -> Set[str]:
    ids: Set[str] = set()
    for value in values or []:
        for item in value.split(","):
            if not item.strip():
                continue
            try:
                rule = lookup(item)
            except KeyError:
                raise UsageError(f"unknown rule: {item.strip()} (see '{_prog()} rules')") from None
            if rule.category != category:
                raise UsageError(f"rule {rule.id} belongs to '{rule.category}', not '{category}'")
            ids.add(rule.id)
    return ids


def _prog() -> str:
    return "vpcheck"


def _scan(path: str) -> Schema:
    if not os.path.isdir(path):
        raise UsageError(f"not a directory: {_show(path)}")
    return build_schema(parse_sources(read_tree(path)))


def _emit(args, command: str, findings: List[Finding], schema_na, prefix: str, context: str) -> None:
    if args.format == "json":
        sys.stdout.write(format_json(command, findings, schema_na, prefix))
    elif args.format == "github":
        sys.stdout.write(format_github(command, findings, schema_na, prefix))
    else:
        style = Style(_use_color(args.color, sys.stdout))
        sys.stdout.write(format_text(command, findings, schema_na, style, prefix, context,
                                     brief=args.brief))


# -- commands -------------------------------------------------------------------


def cmd_snapshot(args) -> int:
    schema = _scan(args.path)
    text = dumps(schema.data)
    if args.output == "-":
        sys.stdout.write(text)
    else:
        with open(args.output, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    nvars = len(schema.data["persistent_variables"])
    ntypes = len(schema.data["types"])
    nreach = sum(1 for t in schema.data["types"] if t.get("reachable"))
    where = "stdout" if args.output == "-" else _show(args.output)
    msg = (f"{TOOL_NAME}: wrote {where}: {nvars} persistent variable(s), {ntypes} type(s) "
           f"({nreach} reachable from persistent variables)")
    if schema.not_analyzed:
        msg += f"; {len(schema.not_analyzed)} construct(s) not analyzed (run 'lint' to list them)"
    print(msg, file=sys.stderr)
    return 0


def cmd_check(args) -> int:
    disabled = _rule_ids(args.disable, "check")
    not_analyzed = []
    locations = None
    prefix = _display_prefix(args.path, args.path_prefix)
    if args.current_snapshot:
        if args.base_rev or args.head_rev:
            raise UsageError("--current-snapshot cannot be combined with --base-rev/--head-rev")
        baseline = _load_snapshot(args.snapshot)
        current = _load_snapshot(args.current_snapshot)
        context = f"{_show(args.snapshot)} -> {_show(args.current_snapshot)}"
        prefix = args.path_prefix or ""
    else:
        if args.base_rev:
            baseline_schema = _schema_at_rev(args.path, args.base_rev)
            baseline = baseline_schema.data
            context = f"{args.base_rev} -> {args.head_rev or 'working tree'}"
        else:
            if args.head_rev:
                raise UsageError("--head-rev needs --base-rev")
            baseline = _load_snapshot(args.snapshot)
            context = f"{_show(args.snapshot)} -> working tree"
        if args.head_rev:
            schema = _schema_at_rev(args.path, args.head_rev)
        else:
            schema = _scan(args.path)
        current = schema.data
        locations = schema.locations
        not_analyzed = schema.not_analyzed
    findings = [f for f in compare(baseline, current, locations) if f.rule.id not in disabled]
    if args.hide_safe:
        findings = [f for f in findings if f.level != "SAFE"]
    _emit(args, "check", findings, not_analyzed, prefix, context)
    fail_levels = {"breaking": {BREAKING}, "unknown": {BREAKING, UNKNOWN}, "never": set()}[args.fail_on]
    return 1 if any(f.level in fail_levels for f in findings) else 0


def cmd_lint(args) -> int:
    disabled = _rule_ids(args.disable, "lint")
    enabled = _rule_ids(args.enable, "lint")
    schema = _scan(args.path)
    findings = lint(schema, disabled, enabled)
    prefix = _display_prefix(args.path, args.path_prefix)
    _emit(args, "lint", findings, schema.not_analyzed, prefix, "")
    fail_levels = {"error": {ERROR}, "warning": {ERROR, WARNING},
                   "info": {ERROR, WARNING, INFO}, "never": set()}[args.fail_on]
    return 1 if any(f.level in fail_levels for f in findings) else 0


def cmd_rules(args) -> int:
    rules = ALL_RULES
    if args.category != "all":
        rules = CHECK_RULES if args.category == "check" else LINT_RULES
    if args.format == "json":
        import json
        data = [{"id": r.id, "name": r.name, "category": r.category, "level": r.level,
                 "summary": r.summary, "doc_statement": r.doc_statement,
                 "confidence": r.confidence, "enabled_by_default": r.enabled_by_default,
                 "note": r.note, "sources": [{"title": s.title, "url": s.url} for s in r.sources]}
                for r in rules]
        sys.stdout.write(json.dumps({"docs_fetched": DOCS_FETCHED, "rules": data}, indent=2) + "\n")
        return 0
    print(f"{TOOL_NAME} {__version__} rules (documentation read on {DOCS_FETCHED})")
    print(DISCLAIMER)
    for r in rules:
        flag = "" if r.enabled_by_default else "  [disabled by default]"
        print(f"\n{r.id}  {r.name}  {r.level}  confidence: {r.confidence}{flag}")
        print(f"  {r.summary}")
        for s in r.sources:
            print(f"  {s.url}")
    return 0


def _load_snapshot(path: str):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            text = fh.read()
    except FileNotFoundError:
        raise UsageError(f"snapshot not found: {_show(path)} (create it with '{_prog()} snapshot' when "
                         "you publish, or use --base-rev)") from None
    except OSError as exc:
        raise UsageError(f"cannot read {_show(path)}: {exc.strerror}") from None
    try:
        return loads(text, _show(path))
    except SnapshotError as exc:
        raise UsageError(str(exc)) from None


def _schema_at_rev(path: str, rev: str) -> Schema:
    if not os.path.isdir(path):
        raise UsageError(f"not a directory: {_show(path)}")
    try:
        files = read_tree_at_rev(path, rev)
    except GitError as exc:
        raise UsageError(f"git: {exc}") from None
    return build_schema(parse_sources(files))


# -- argument parsing -------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog=_prog(),
        description=("Offline checks for Verse persistable data (UEFN). " + DISCLAIMER),
    )
    p.add_argument("--version", action="version", version=f"{TOOL_NAME} {__version__}")
    sub = p.add_subparsers(dest="command", metavar="COMMAND")

    def output_opts(sp, fail_choices, fail_default):
        sp.add_argument("--format", choices=["text", "json", "github"], default="text",
                        help="output format (default: text)")
        sp.add_argument("--color", choices=["auto", "always", "never"], default="auto",
                        help="color text output (default: auto, only on a terminal)")
        sp.add_argument("--brief", action="store_true", help="omit rule statements and links in text output")
        sp.add_argument("--fail-on", choices=fail_choices, default=fail_default,
                        help=f"lowest level that makes the exit code 1 (default: {fail_default})")
        sp.add_argument("--path-prefix", default=None, metavar="PREFIX",
                        help="prefix for printed file paths (default: PATH relative to the "
                             "current directory when it is inside it, else nothing)")

    sp = sub.add_parser("snapshot", help="write the persistence schema snapshot of PATH")
    sp.add_argument("path", nargs="?", default=".", help="folder with .verse files (default: .)")
    sp.add_argument("-o", "--output", default=DEFAULT_SNAPSHOT,
                    help=f"output file, or - for stdout (default: {DEFAULT_SNAPSHOT})")
    sp.set_defaults(func=cmd_snapshot)

    sp = sub.add_parser("check", help="compare PATH (or a revision) against a published snapshot")
    sp.add_argument("path", nargs="?", default=".", help="folder with .verse files (default: .)")
    sp.add_argument("--snapshot", default=DEFAULT_SNAPSHOT,
                    help=f"baseline snapshot file (default: {DEFAULT_SNAPSHOT})")
    sp.add_argument("--current-snapshot", default=None,
                    help="compare --snapshot with this snapshot instead of sources")
    sp.add_argument("--base-rev", default=None, help="use PATH at this git revision as baseline")
    sp.add_argument("--head-rev", default=None, help="compare against this git revision instead of the working tree")
    sp.add_argument("--disable", action="append", metavar="IDS", help="comma-separated rule IDs to skip")
    sp.add_argument("--hide-safe", action="store_true", help="do not list SAFE changes")
    output_opts(sp, ["breaking", "unknown", "never"], "breaking")
    sp.set_defaults(func=cmd_check)

    sp = sub.add_parser("lint", help="warn about schema choices that cannot evolve after publishing")
    sp.add_argument("path", nargs="?", default=".", help="folder with .verse files (default: .)")
    sp.add_argument("--disable", action="append", metavar="IDS", help="comma-separated rule IDs to skip")
    sp.add_argument("--enable", action="append", metavar="IDS", help="enable rules that are off by default")
    output_opts(sp, ["error", "warning", "info", "never"], "error")
    sp.set_defaults(func=cmd_lint)

    sp = sub.add_parser("rules", help="list rules with their documentation sources")
    sp.add_argument("--category", choices=["all", "check", "lint"], default="all")
    sp.add_argument("--format", choices=["text", "json"], default="text")
    sp.set_defaults(func=cmd_rules)
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 2
    try:
        return args.func(args)
    except UsageError as exc:
        print(f"{_prog()}: error: {exc}", file=sys.stderr)
        return 2
    except BrokenPipeError:  # pragma: no cover
        return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
