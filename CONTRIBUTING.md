# Contributing

Thank you for helping. This is a small, dependency-free Python project, and
contributions of every size are welcome.

## Most useful contributions

1. **Verse that the parser does not handle.** If `vpcheck` lists something as
   "not analyzed", or misreads a definition, open an issue with a minimal
   `.verse` snippet you wrote yourself (please do not paste code you are not
   allowed to share).
2. **UEFN disagrees with a rule.** If UEFN accepted a change that `vpcheck`
   calls BREAKING, or rejected one it calls SAFE, report the change, what UEFN
   said, the UEFN version and the date. Disagreements are how the rules improve.
3. **Documentation changes.** If Epic's documentation changed, update the rule
   in `src/verse_persist_check/rules.py`: its paraphrase, its sources, its
   confidence, and `DOCS_FETCHED`. Then regenerate `docs/RULES.md`.

## Ground rules for rules

* Every rule cites at least one public source, or says plainly that it is a
  tool limitation.
* Paraphrase the documentation; do not copy it.
* When sources disagree or are silent, choose the cautious verdict (UNKNOWN for
  `check`), lower the confidence, and explain it in the rule's `note`.
* Never claim that a rule was verified against the UEFN compiler unless it was,
  and say how.

## Development

```sh
python -m venv .venv
. .venv/bin/activate            # Windows: .venv\Scripts\activate
python -m pip install --upgrade pip   # editable installs need pip 21.3 or later
python -m pip install -e .
python -m unittest discover -s tests      # or: python -m pip install pytest && pytest
```

The tests use only the standard library. They also check that the generated
files are up to date:

```sh
python tools/gen_rules_doc.py   # regenerates docs/RULES.md from rules.py
python tools/render_svg.py      # regenerates docs/img/*.svg from real CLI output
```

Run both after changing rules, messages or output formatting, and commit the
results.

## Style

* Python 3.9 compatible, type hints, no runtime dependencies.
* The parser must never raise on any input. Unknown constructs are recorded as
  "not analyzed" with a file and line.
* Output must never contain absolute paths unless the user passes them in
  `--path-prefix`.
* Keep commits small, with a clear message.

## Examples

Example projects under `examples/` are written from scratch for this
repository. Do not copy code from Epic's documentation or from other projects
into them.

## Code of conduct

Be kind and assume good faith. Maintainers may remove comments or contributions
that are abusive.
