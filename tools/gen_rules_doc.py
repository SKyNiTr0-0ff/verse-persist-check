"""Generate docs/RULES.md from the rule catalogue in src/verse_persist_check/rules.py.

Usage (from the project root):

    python tools/gen_rules_doc.py          # rewrite docs/RULES.md
    python tools/gen_rules_doc.py --check  # exit 1 if docs/RULES.md is stale

The test suite runs the equivalent of --check.
"""

from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "src"))

from verse_persist_check.rules import (  # noqa: E402
    BOOK_EVOLUTION, BOOK_PERSIST, CHECK_RULES, DOCS_FETCHED, EPIC_BOOK_INTRO, EPIC_ENUM,
    EPIC_MODULES, EPIC_PERSIST, FORUM_NOT_COMPATIBLE, LINT_RULES,
)

PREAMBLE = f"""# Rules

verse-persist-check is an independent community tool. It is not affiliated with,
endorsed by, or supported by Epic Games. Every rule below is the tool's reading of
public documentation, read on **{DOCS_FETCHED}**. Documentation changes; when it
does, this file and the rules must be updated. **UEFN's own backward-compatibility
check, run at Launch Session, Push Changes, publish and version activation, is the
authority.** Nothing here was verified against the UEFN compiler.

This file is generated from `src/verse_persist_check/rules.py` by
`tools/gen_rules_doc.py`. Edit the catalogue, then regenerate.

## Sources

| Source | URL | How it was read |
| --- | --- | --- |
| {EPIC_PERSIST.title} | <{EPIC_PERSIST.url}> | Fetched and read directly. Primary source. |
| {EPIC_ENUM.title} | <{EPIC_ENUM.url}> | The page renders client-side; its statements were read through search-engine excerpts only. |
| {EPIC_MODULES.title} | <{EPIC_MODULES.url}> | Read through search-engine excerpts (folders are modules). |
| {BOOK_PERSIST.title} | <{BOOK_PERSIST.url}> | Fetched and read directly. |
| {BOOK_EVOLUTION.title} | <{BOOK_EVOLUTION.url}> | Fetched and read directly. |
| {EPIC_BOOK_INTRO.title} | <{EPIC_BOOK_INTRO.url}> | Read through search excerpts. Epic says the Book of Verse reflects the head of Verse development, so some of it may describe behavior not yet released. |
| {FORUM_NOT_COMPATIBLE.title} | <{FORUM_NOT_COMPATIBLE.url}> | Read directly. User reports, not rules. |

## Confidence levels

* **high**: stated by Epic's Fortnite documentation, or by two public sources that agree.
* **medium**: stated by one source only (often the Book of Verse), or read only
  through search-engine excerpts, or a general publication rule applied to persistence.
* **low**: no public statement found, or the sources disagree. The verdict is the
  tool's cautious choice and is reported as uncertain.

## Where the sources disagree or are silent

1. **Enum openness.** Epic's enum page says enums are closed by default. The Book of
   Verse says a persistable enum must carry `<closed>` or `<open>`. The tool treats an
   enum without `<open>` as closed (both readings agree on that outcome) and reports the
   missing specifier as `LNT003` at low confidence.
2. **Struct or class.** Epic's page says a persistable struct can never change and that
   classes are the only type that can gain fields. The Book of Verse advises preferring
   structs when inheritance and behavior are not needed. `LNT001` is therefore a warning
   about evolvability, not an error.
3. **Scope of the check.** Epic's page says the compatibility check runs on the value
   types of module-scoped `weak_map` variables. The Book of Verse says persistable types
   in general cannot be removed. Changes to persistable types that are not reachable from
   any persistent variable are reported as UNKNOWN instead of BREAKING.
4. **Open to closed.** Epic's enum page (read through excerpts) allows an open enum to
   become closed; the Book of Verse does not mention it. `CHK056` is medium confidence.
5. **Not documented at all**: changing the default value of an existing class field
   (`CHK026`), reordering class fields (`CHK027`), changing a struct field's default or
   order (`CHK043`), other specifier changes (`CHK034`). These are reported as UNKNOWN.

## What no static tool can catch

Public forum threads report the error "Verse persistable data is not backward compatible
with your current published version" on islands whose authors say they did not change
persistable code, some of them right after an editor update (threads titled "after
V38.00"). In the thread linked above, Epic's bug-report account closed the report
(FORT-1006917) as a duplicate of an existing known issue (FORT-1006008). Replies in other
threads (seen through search excerpts) advise reverting persistable changes so that the
data layout matches the last published version. This tool compares source code only; it
cannot detect platform-side failures, corrupted project state, or differences between
your snapshot and what is actually live.
"""


def _sources(rule) -> str:
    if not rule.sources:
        return "none (tool limitation)"
    return "; ".join(f"[{s.title}]({s.url})" for s in rule.sources)


def _entry(rule) -> str:
    lines = [f"### {rule.id} `{rule.name}`", ""]
    kind = "Verdict" if rule.category == "check" else "Severity"
    default = "" if rule.enabled_by_default else " (disabled by default)"
    lines.append(f"* {kind}: **{rule.level}**{default}. Confidence: **{rule.confidence}**.")
    lines.append(f"* Detects: {rule.summary}")
    lines.append(f"* What the docs say (paraphrased): {rule.doc_statement}")
    lines.append(f"* Sources: {_sources(rule)}")
    if rule.note:
        lines.append(f"* Note: {rule.note}")
    return "\n".join(lines) + "\n"


def _table(rules) -> str:
    rows = ["| ID | Name | Level | Confidence |", "| --- | --- | --- | --- |"]
    for r in rules:
        rows.append(f"| [{r.id}](#{r.id.lower()}-{r.name}) | `{r.name}` | {r.level} | {r.confidence} |")
    return "\n".join(rows) + "\n"


def render() -> str:
    parts = [PREAMBLE, "## check rules (changes since the published snapshot)\n",
             "BREAKING findings make `vpcheck check` exit with code 1. UNKNOWN findings do so only "
             "with `--fail-on unknown`.\n", _table(CHECK_RULES)]
    parts += [_entry(r) for r in CHECK_RULES]
    parts += ["## lint rules (before the first publication)\n",
              "Errors make `vpcheck lint` exit with code 1 by default (`--fail-on` changes the "
              "threshold). Disable a rule with `--disable ID`.\n", _table(LINT_RULES)]
    parts += [_entry(r) for r in LINT_RULES]
    return "\n".join(parts)


def main(argv) -> int:
    target = os.path.join(ROOT, "docs", "RULES.md")
    text = render()
    if "--check" in argv:
        with open(target, encoding="utf-8") as fh:
            if fh.read() != text:
                print("docs/RULES.md is out of date; run: python tools/gen_rules_doc.py")
                return 1
        return 0
    with open(target, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    print("wrote docs/RULES.md")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
