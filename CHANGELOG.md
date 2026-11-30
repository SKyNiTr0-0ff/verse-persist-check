# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [0.1.0] - 2026-11-30

First version.

### Added

* Tolerant parser for the subset of Verse used by persistent data: classes,
  structs, enums and interfaces with specifiers, fields and defaults, enum
  values, nested modules, module-scoped `var` definitions, comments in all
  three forms, indented and braced bodies. Unknown constructs are reported as
  "not analyzed" with file and line.
* `vpcheck snapshot`: deterministic JSON snapshot of the persistence schema
  (snapshot format version 1).
* `vpcheck check`: compares sources, snapshots or git revisions. It classifies
  changes as SAFE, BREAKING or UNKNOWN with 35 rules. Each rule links to its
  public source, or says that it reports a tool limitation, and has a
  confidence level.
* `vpcheck lint`: 16 pre-publication rules (one disabled by default).
* `vpcheck rules`: lists the rules and their sources.
* Text (colored on terminals), JSON and GitHub Actions annotation output.
  Exit codes for CI.
* Example projects, generated `docs/RULES.md`, SVG captures generated from
  real output.

Rules are based on public documentation read on 2026-11-30.
