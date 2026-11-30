# Using verse-persist-check in CI and Git hooks

The examples below assume:

* your Verse sources live in `Plugins/MyIsland/Content` (replace it with your
  own folder, and always scan the same folder: type identities depend on it);
* you committed `verse-persist.snapshot.json`, taken with
  `vpcheck snapshot Plugins/MyIsland/Content` from the sources you published.

The package is not on PyPI yet. The examples install it from its Git repository
at the `v0.1.0` tag; pin a tag or a commit, as you would for any CI dependency.

`vpcheck` exits with 0 when nothing is at or above the failure threshold, 1
when something is, and 2 on input errors (missing snapshot, invalid JSON, git
failure).

## GitHub Actions: check every pull request

`--format github` prints workflow commands, so findings appear as annotations
on the changed `.verse` lines. `--path-prefix` turns the paths, which are
relative to the scanned folder, into paths relative to the repository root.

```yaml
name: Verse persistence

on:
  pull_request:
    paths: ["**.verse", "verse-persist.snapshot.json"]

jobs:
  persistence:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Install verse-persist-check
        run: python -m pip install "git+https://github.com/SKyNiTr0-0ff/verse-persist-check@v0.1.0"
      - name: Check persistence compatibility with the published version
        run: >
          vpcheck check Plugins/MyIsland/Content
          --snapshot verse-persist.snapshot.json
          --format github
          --path-prefix Plugins/MyIsland/Content
```

To fail on changes the documentation does not cover as well, add
`--fail-on unknown`.

### Without a snapshot file: compare with the tag of the published commit

If you tag each published version, you can compare against the tag instead of
keeping a snapshot file. The checkout needs the history and tags:

```yaml
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      # ...
      - run: >
          vpcheck check Plugins/MyIsland/Content
          --base-rev published-v3
          --format github
          --path-prefix Plugins/MyIsland/Content
```

### Before the first publication: lint

```yaml
      - name: Lint persistence schema
        run: >
          vpcheck lint Plugins/MyIsland/Content
          --format github
          --path-prefix Plugins/MyIsland/Content
          --fail-on error
```

Use `--fail-on warning` to also block structs, closed enums and bare value
types in saved data, and `--disable LNT001,LNT004` to silence rules you have
decided to accept.

## pre-commit

With the [pre-commit](https://pre-commit.com) framework, a local hook that
uses the installed `vpcheck` command:

```yaml
# .pre-commit-config.yaml
repos:
  - repo: local
    hooks:
      - id: verse-persist-check
        name: Verse persistence compatibility
        entry: vpcheck check Plugins/MyIsland/Content --snapshot verse-persist.snapshot.json --brief
        language: system
        files: \.verse$
        pass_filenames: false
```

The repository also ships a `.pre-commit-hooks.yaml`. With it, pre-commit
installs the tool itself:

```yaml
repos:
  - repo: https://github.com/SKyNiTr0-0ff/verse-persist-check
    rev: v0.1.0
    hooks:
      - id: vpcheck-check
        args: ["Plugins/MyIsland/Content", "--snapshot", "verse-persist.snapshot.json", "--brief"]
```

## Plain Git hook

Without any framework, save this as `.git/hooks/pre-commit` and make it
executable (`chmod +x .git/hooks/pre-commit`):

```sh
#!/bin/sh
# Block commits that break saved player data of the published version.
if git diff --cached --name-only | grep -q '\.verse$'; then
    vpcheck check Plugins/MyIsland/Content --snapshot verse-persist.snapshot.json --brief || {
        echo "verse-persist-check: breaking persistence change (see above)." >&2
        echo "Bypass once with: git commit --no-verify" >&2
        exit 1
    }
fi
```

The hook checks the working tree, not only the staged content.

## Updating the snapshot

Refresh the snapshot only when you publish, from the exact sources you
published:

```sh
vpcheck snapshot Plugins/MyIsland/Content -o verse-persist.snapshot.json
git add verse-persist.snapshot.json
git commit -m "Persistence snapshot of published version 4"
```

Refreshing it at any other time would hide breaking changes from later
checks.
