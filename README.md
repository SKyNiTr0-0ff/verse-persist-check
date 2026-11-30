# verse-persist-check

Catch changes that break saved player data in Verse (UEFN) **before** you press
Push Changes or Publish, and review them in pull requests.

`vpcheck` reads your `.verse` files offline. It records the persistence schema
of your island in a small JSON snapshot, flags any later change that the public
documentation says will break saved data, and warns before the first
publication about choices that can never be changed afterwards.

> **Independent community tool. Not affiliated with, endorsed by, or supported
> by Epic Games.** The rules come from public documentation read on 2026-11-30
> ([docs/RULES.md](docs/RULES.md) lists every source). Nothing here has been
> verified against the UEFN compiler. **UEFN's own compatibility check remains
> the authority.**

Status: new project, version 0.1.0. Python 3.9+, standard library only, no
runtime dependencies.

## Who it is for

Verse developers who keep their island in Git and save player data with
module-scoped `weak_map(player, t)` variables, especially teams that review
changes in pull requests.

## The problem

Persistent data in Verse lives in module-scoped `weak_map(player, t)` variables
whose value type must be persistable. Once an island is published, Epic's
documentation restricts how those types may change:

* a persistable **struct** cannot be altered;
* a persistable **class** can only gain fields that have default values;
* a **closed enum** (the default) can never gain values;
* simple value types such as `int` cannot change;
* at most four player-keyed persistent variables per island.

UEFN reports a violation as a compile failure when you launch a session, push
changes or publish. The editor also says nothing, before the first publication,
about schema choices that can never evolve later. And a reviewer reading a diff
has no way to see that a one-line change will lock the island out of updates.

## Quick start (60 seconds)

The package is not on PyPI yet. Install it from a clone:

```sh
git clone https://github.com/SKyNiTr0-0ff/verse-persist-check.git
python -m pip install ./verse-persist-check
```

Then, in your project (point `vpcheck` at the folder that holds your `.verse`
files and always use the same folder):

```sh
# 1. Before the first publication: what will be impossible to change later?
vpcheck lint Content

# 2. When you publish: record what is live, and commit the file
vpcheck snapshot Content -o verse-persist.snapshot.json
git add verse-persist.snapshot.json && git commit -m "Persistence snapshot for the published version"

# 3. On every change or pull request: is the next update still compatible?
vpcheck check Content --snapshot verse-persist.snapshot.json
```

`check` exits with code 1 when it finds a BREAKING change, so it can gate CI.
You can also compare git revisions directly, without a snapshot file:
`vpcheck check Content --base-rev v1.0`.

## What it looks like

These images are produced by [`tools/render_svg.py`](tools/render_svg.py), which
runs the real CLI on the [examples](examples) and converts its colored output
to SVG. They are not mock-ups.

`check` on an update that would break saved data
([examples/evolution/v2-breaking](examples/evolution/v2-breaking)):

![vpcheck check reporting six breaking changes](docs/img/check-breaking.svg)

`check` on an update that only uses documented safe evolutions
([examples/evolution/v2-safe](examples/evolution/v2-safe)). Changing a default
value is not covered by the documentation, so it is reported as UNKNOWN and
does not fail the run unless you pass `--fail-on unknown`:

![vpcheck check reporting safe changes and one unknown](docs/img/check-safe.svg)

`lint` on a project that has not been published yet
([examples/before-publish](examples/before-publish)), with `--brief` to hide
the rule statements and links:

![vpcheck lint reporting errors, warnings and advice](docs/img/lint-before-publish.svg)

`snapshot` on the published version:

![vpcheck snapshot writing the snapshot file](docs/img/snapshot.svg)

## How it works

1. **Parse.** A tolerant parser reads the subset of Verse that matters:
   `class`, `struct`, `enum` and `interface` definitions with their specifiers
   (`<persistable>`, `<final>`, `<unique>`, `<concrete>`, `<open>`, `<closed>`,
   ...), fields with types and defaults, enum values, nested modules, and
   module-scoped `var` definitions, in indented or braced form. Functions and
   methods are recognized and skipped. Anything it does not understand is
   skipped and listed as **not analyzed** with its file and line; it never stops
   on unknown syntax.
2. **Resolve.** Each folder is a Verse module, so a type's identity is its
   module path plus its name, for example `/Progress/player_profile`. Type names
   are resolved through nested modules, folders and simple type aliases. A name
   the tool cannot find is kept as written and marked as unresolved, which makes
   any finding about it uncertain.
3. **Snapshot.** Every persistent variable (`weak_map(player, t)`), every type
   with `<persistable>`, and every type reachable from a persistent variable is
   written to a deterministic JSON file. It records no line numbers or
   timestamps, so it only changes when the schema changes:

   ```json
   {
     "id": "/Progress/Profiles",
     "key": "player",
     "value": "/Progress/player_profile",
     "file": "Progress/player_data.verse"
   }
   ```

4. **Compare.** `check` compares the snapshot of the published version with the
   current sources (or another snapshot, or another git revision). It classifies
   each difference as **SAFE**, **BREAKING** or **UNKNOWN**. Each finding names
   its rule, paraphrases the documentation statement behind it, links to that
   documentation and states the rule's confidence (high, medium or low).
5. **Lint.** Before the first publication, `lint` reports compile-time
   requirements (for example a persistable class that is not `<final>`) and
   choices that cannot evolve later (structs, closed enums, bare `int` values).
   It also reports advice from the documentation (the 256 KB per-player record
   limit, a `Version` field).

Changes to code that is not persistence data are ignored: gameplay classes,
devices, functions, comments and formatting.

## Commands

| Command | Purpose | Exit codes |
| --- | --- | --- |
| `vpcheck snapshot [PATH] [-o FILE]` | Write the schema snapshot of PATH (default output `verse-persist.snapshot.json`, `-` for stdout). | 0 ok, 2 input error |
| `vpcheck check [PATH] [--snapshot FILE]` | Compare PATH with a snapshot. `--current-snapshot FILE` compares two snapshots. `--base-rev REV [--head-rev REV]` compares git revisions. | 0 ok, 1 BREAKING found (or UNKNOWN with `--fail-on unknown`), 2 input error |
| `vpcheck lint [PATH]` | Pre-publication lint. `--disable ID,...` and `--enable ID,...` select rules. | 0 ok, 1 errors found (threshold set by `--fail-on error\|warning\|info\|never`), 2 input error |
| `vpcheck rules` | List every rule with its sources and confidence (`--format json` available). | 0 |

Common options: `--format text|json|github`, `--color auto|always|never`
(`NO_COLOR` is honored), `--brief`, `--path-prefix PREFIX` (prefix for printed
file paths, useful for GitHub annotations). File paths are always printed
relative to the scanned folder (or to the current directory when the scanned
folder is inside it), never as absolute paths.

`verse-persist-check` is installed as an alias of `vpcheck`.

## Using it in CI

See [docs/CI.md](docs/CI.md) for a GitHub Actions workflow (with inline
annotations through `--format github`) and a pre-commit hook.

## Limitations

Read these before trusting a clean result.

* **UEFN is the authority.** The rules are an interpretation of public
  documentation, not of the compiler. A clean `check` does not guarantee that
  UEFN will accept the update, and a BREAKING finding could in rare cases be
  stricter than UEFN.
* **Platform-side failures cannot be caught.** Public forum threads report the
  "Verse persistable data is not backward compatible with your current
  published version" error on islands whose authors say they did not change
  persistable code, some right after an editor update; Epic closed at least one
  such report as a duplicate of a known issue. No static tool can detect that.
  See [docs/RULES.md](docs/RULES.md#what-no-static-tool-can-catch).
* **The snapshot must match what is live.** The tool cannot see the published
  version. Take the snapshot from the exact sources you published, or use
  `--base-rev` with the tag of the published commit.
* **Documentation gaps.** Some changes are not covered by any public statement
  (changing a default value, reordering class fields, changing a struct field's
  default). They are reported as UNKNOWN. Where Epic's pages and the Book of
  Verse disagree, the rule takes the lower confidence and cites both.
* **Parser coverage.** See the list below.

### What the parser does not handle

* Full Verse expressions: default values are kept as normalized text and only
  compared as text, so `0` and `0 + 0` are different defaults.
* `using` statements are not followed. A type name is resolved in the current
  module, then its parent modules, then anywhere in the scanned folder when the
  name is unique. Ambiguous or unknown names are treated as unresolved: the
  findings that depend on them are marked uncertain, and `lint` reports them
  (rule `LNT040`).
* Types defined outside the scanned folder (other plugins, Epic modules other
  than the common built-in types) are unresolved.
* Module path prefixes: the identity of a type is its folder path relative to
  the scanned folder. Scanning a different folder later changes every identity.
* Type aliases are followed only when written as `name := type` with a
  recognizable type expression.
* Unusual definition forms (for example the `.` single-line body form,
  definitions split across several lines before `:=`, macros or attributes with
  complex arguments) are reported as not analyzed.
* `.digest.verse` files and `Intermediate`, `Saved`, `.urc` and hidden folders
  are skipped.
* Per-player record size (256 KB) cannot be computed statically; the tool only
  reminds you where collections can grow.

## Project layout

```
src/verse_persist_check/   parser, schema, compare, lint, report, CLI
tests/                     unittest suite (also runs under pytest)
examples/                  sample Verse projects used by the docs and the tests
docs/RULES.md              every rule, its sources and confidence (generated)
docs/CI.md                 GitHub Actions and pre-commit examples
tools/                     generators for docs/RULES.md and docs/img/*.svg
```

## Roadmap

Planned next, roughly in this order. None of it is done yet.

1. **Verify the rules against UEFN.** Run every `CHK` rule on a throwaway
   island (publish v1, apply the change, record what the editor's own check
   says) and note the outcome per rule in [docs/RULES.md](docs/RULES.md).
2. **Parser coverage.** Follow `using` statements, the `.` single-line body
   form and parametric types; shrink the "not analyzed" list on real projects.
3. **Packaging.** Publish to PyPI so that CI can `pip install` a pinned
   version, and add a Windows job to the test matrix.
4. **Record size hints.** Estimate which collections can approach the 256 KB
   per-player limit.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Reports of Verse syntax the parser does
not handle, and of cases where UEFN disagrees with a rule, are the most useful
contributions.

## License and trademarks

MIT, see [LICENSE](LICENSE). Verse, UEFN, Unreal Editor for Fortnite, Fortnite
and Epic Games are trademarks or registered trademarks of Epic Games, Inc. This
project is not affiliated with or endorsed by Epic Games.
