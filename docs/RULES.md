# Rules

verse-persist-check is an independent community tool. It is not affiliated with,
endorsed by, or supported by Epic Games. Every rule below is the tool's reading of
public documentation, read on **2026-11-30**. Documentation changes; when it
does, this file and the rules must be updated. **UEFN's own backward-compatibility
check, run at Launch Session, Push Changes, publish and version activation, is the
authority.** Nothing here was verified against the UEFN compiler.

This file is generated from `src/verse_persist_check/rules.py` by
`tools/gen_rules_doc.py`. Edit the catalogue, then regenerate.

## Sources

| Source | URL | How it was read |
| --- | --- | --- |
| Epic Games, Using Persistable Data in Verse | <https://dev.epicgames.com/documentation/en-us/fortnite/using-persistable-data-in-verse> | Fetched and read directly. Primary source. |
| Epic Games, enum in Verse (section on published enums) | <https://dev.epicgames.com/documentation/en-us/fortnite/enum-in-verse> | The page renders client-side; its statements were read through search-engine excerpts only. |
| Epic Games, Modules and Paths in Verse | <https://dev.epicgames.com/documentation/en-us/uefn/modules-and-paths-in-verse> | Read through search-engine excerpts (folders are modules). |
| Book of Verse, Persistable Types | <https://verselang.github.io/book/17_persistable/> | Fetched and read directly. |
| Book of Verse, Code Evolution | <https://verselang.github.io/book/18_evolution/> | Fetched and read directly. |
| Epic Games, Book of Verse reference page | <https://dev.epicgames.com/documentation/en-us/fortnite/verse-language-book-of-verse-reference> | Read through search excerpts. Epic says the Book of Verse reflects the head of Verse development, so some of it may describe behavior not yet released. |
| Epic Developer Community forums, 'Verse persistable data is not backward compatible with your current published version' | <https://forums.unrealengine.com/t/verse-persistable-data-is-not-backward-compatible-with-your-current-published-version/2671148> | Read directly. User reports, not rules. |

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

## check rules (changes since the published snapshot)

BREAKING findings make `vpcheck check` exit with code 1. UNKNOWN findings do so only with `--fail-on unknown`.

| ID | Name | Level | Confidence |
| --- | --- | --- | --- |
| [CHK001](#chk001-persistent-variable-removed) | `persistent-variable-removed` | BREAKING | medium |
| [CHK002](#chk002-persistent-variable-added) | `persistent-variable-added` | SAFE | medium |
| [CHK003](#chk003-persistent-variable-type-changed) | `persistent-variable-type-changed` | BREAKING | high |
| [CHK005](#chk005-persistent-variable-limit) | `persistent-variable-limit` | BREAKING | high |
| [CHK006](#chk006-class-required-at-limit) | `class-required-at-limit` | BREAKING | high |
| [CHK010](#chk010-persistable-type-removed) | `persistable-type-removed` | BREAKING | medium |
| [CHK011](#chk011-persistable-type-added) | `persistable-type-added` | SAFE | medium |
| [CHK012](#chk012-type-kind-changed) | `type-kind-changed` | BREAKING | medium |
| [CHK013](#chk013-persistable-specifier-removed) | `persistable-specifier-removed` | BREAKING | medium |
| [CHK020](#chk020-class-field-added-with-default) | `class-field-added-with-default` | SAFE | high |
| [CHK021](#chk021-class-field-added-without-default) | `class-field-added-without-default` | BREAKING | high |
| [CHK022](#chk022-class-field-removed) | `class-field-removed` | BREAKING | medium |
| [CHK023](#chk023-class-field-type-changed) | `class-field-type-changed` | BREAKING | medium |
| [CHK024](#chk024-class-field-default-removed) | `class-field-default-removed` | BREAKING | medium |
| [CHK025](#chk025-class-field-default-added) | `class-field-default-added` | SAFE | medium |
| [CHK026](#chk026-class-field-default-changed) | `class-field-default-changed` | UNKNOWN | low |
| [CHK027](#chk027-class-fields-reordered) | `class-fields-reordered` | UNKNOWN | low |
| [CHK028](#chk028-class-field-became-var) | `class-field-became-var` | BREAKING | high |
| [CHK030](#chk030-class-requirement-broken) | `class-requirement-broken` | BREAKING | high |
| [CHK031](#chk031-concrete-added) | `concrete-added` | SAFE | medium |
| [CHK032](#chk032-concrete-removed) | `concrete-removed` | BREAKING | medium |
| [CHK033](#chk033-castable-changed) | `castable-changed` | BREAKING | medium |
| [CHK034](#chk034-other-specifier-changed) | `other-specifier-changed` | UNKNOWN | low |
| [CHK040](#chk040-struct-field-added) | `struct-field-added` | BREAKING | high |
| [CHK041](#chk041-struct-field-removed) | `struct-field-removed` | BREAKING | high |
| [CHK042](#chk042-struct-field-type-changed) | `struct-field-type-changed` | BREAKING | high |
| [CHK043](#chk043-struct-other-change) | `struct-other-change` | UNKNOWN | low |
| [CHK050](#chk050-closed-enum-value-added) | `closed-enum-value-added` | BREAKING | high |
| [CHK051](#chk051-open-enum-value-added) | `open-enum-value-added` | SAFE | high |
| [CHK052](#chk052-enum-value-removed) | `enum-value-removed` | BREAKING | high |
| [CHK053](#chk053-closed-enum-reordered) | `closed-enum-reordered` | BREAKING | medium |
| [CHK054](#chk054-open-enum-reordered) | `open-enum-reordered` | SAFE | medium |
| [CHK055](#chk055-enum-closed-to-open) | `enum-closed-to-open` | BREAKING | high |
| [CHK056](#chk056-enum-open-to-closed) | `enum-open-to-closed` | SAFE | medium |
| [CHK090](#chk090-definition-not-fully-analyzed) | `definition-not-fully-analyzed` | UNKNOWN | low |

### CHK001 `persistent-variable-removed`

* Verdict: **BREAKING**. Confidence: **medium**.
* Detects: A persistent weak_map(player, t) variable was removed.
* What the docs say (paraphrased): Persistent variables cannot be removed once published.
* Sources: [Book of Verse, Code Evolution](https://verselang.github.io/book/18_evolution/)
* Note: Stated by the Book of Verse only; Epic's Fortnite page says the check covers the value types of module-scoped weak_map variables.

### CHK002 `persistent-variable-added`

* Verdict: **SAFE**. Confidence: **medium**.
* Detects: A persistent weak_map(player, t) variable was added.
* What the docs say (paraphrased): New persistent variables can be added; they start from their default values. The island-wide limit of four player-keyed variables still applies (CHK005).
* Sources: [Book of Verse, Code Evolution](https://verselang.github.io/book/18_evolution/); [Epic Games, Using Persistable Data in Verse](https://dev.epicgames.com/documentation/en-us/fortnite/using-persistable-data-in-verse)

### CHK003 `persistent-variable-type-changed`

* Verdict: **BREAKING**. Confidence: **high**.
* Detects: The key or value type of a persistent variable changed.
* What the docs say (paraphrased): For simple value types such as int, the type may not change after publication; persistent variable types cannot change.
* Sources: [Epic Games, Using Persistable Data in Verse](https://dev.epicgames.com/documentation/en-us/fortnite/using-persistable-data-in-verse); [Book of Verse, Code Evolution](https://verselang.github.io/book/18_evolution/)
* Note: Renaming or moving the value type to another module also changes the type.

### CHK005 `persistent-variable-limit`

* Verdict: **BREAKING**. Confidence: **high**.
* Detects: More than four weak_map variables keyed by player.
* What the docs say (paraphrased): An island can have at most four persistent weak_map variables keyed by player; the Verse compiler enforces it.
* Sources: [Epic Games, Using Persistable Data in Verse](https://dev.epicgames.com/documentation/en-us/fortnite/using-persistable-data-in-verse)

### CHK006 `class-required-at-limit`

* Verdict: **BREAKING**. Confidence: **high**.
* Detects: Four player-keyed persistent variables and none of them holds a class.
* What the docs say (paraphrased): When the four-variable limit is reached, at least one weak_map value type must be a class.
* Sources: [Epic Games, Using Persistable Data in Verse](https://dev.epicgames.com/documentation/en-us/fortnite/using-persistable-data-in-verse)

### CHK010 `persistable-type-removed`

* Verdict: **BREAKING**. Confidence: **medium**.
* Detects: A persistable type disappeared (removed, renamed or moved to another module).
* What the docs say (paraphrased): Persistable types cannot be removed once published; definitions cannot be renamed. A folder is a Verse module, so moving a file to another folder changes the path of the types it defines.
* Sources: [Book of Verse, Code Evolution](https://verselang.github.io/book/18_evolution/); [Epic Games, Modules and Paths in Verse](https://dev.epicgames.com/documentation/en-us/uefn/modules-and-paths-in-verse)
* Note: Reported as UNKNOWN when the type was not reachable from any persistent variable, because Epic's page describes the check as running on weak_map value types. That a move between folders counts as a removal is the tool's inference from module paths.

### CHK011 `persistable-type-added`

* Verdict: **SAFE**. Confidence: **medium**.
* Detects: A new persistable type was added.
* What the docs say (paraphrased): New persistable types can be added.
* Sources: [Book of Verse, Code Evolution](https://verselang.github.io/book/18_evolution/)

### CHK012 `type-kind-changed`

* Verdict: **BREAKING**. Confidence: **medium**.
* Detects: A type changed kind (for example class to struct).
* What the docs say (paraphrased): A definition cannot change between class and struct, or change its kind.
* Sources: [Book of Verse, Code Evolution](https://verselang.github.io/book/18_evolution/)

### CHK013 `persistable-specifier-removed`

* Verdict: **BREAKING**. Confidence: **medium**.
* Detects: The <persistable> specifier was removed from a type.
* What the docs say (paraphrased): The <persistable> attribute cannot be removed (nor added to an existing published type).
* Sources: [Book of Verse, Code Evolution](https://verselang.github.io/book/18_evolution/); [Epic Games, Using Persistable Data in Verse](https://dev.epicgames.com/documentation/en-us/fortnite/using-persistable-data-in-verse)
* Note: If the type is still used by persistent data this is also a compile error, since persistable data must only contain persistable types.

### CHK020 `class-field-added-with-default`

* Verdict: **SAFE**. Confidence: **high**.
* Detects: A field with a default value was added to a persistable class.
* What the docs say (paraphrased): Classes are the only persistable type that can gain fields after publication; new fields must have default values, which older saved data receives when loaded.
* Sources: [Epic Games, Using Persistable Data in Verse](https://dev.epicgames.com/documentation/en-us/fortnite/using-persistable-data-in-verse); [Book of Verse, Code Evolution](https://verselang.github.io/book/18_evolution/)

### CHK021 `class-field-added-without-default`

* Verdict: **BREAKING**. Confidence: **high**.
* Detects: A field without a default value was added to a persistable class.
* What the docs say (paraphrased): Fields added to a published persistable class must have default values.
* Sources: [Epic Games, Using Persistable Data in Verse](https://dev.epicgames.com/documentation/en-us/fortnite/using-persistable-data-in-verse); [Book of Verse, Code Evolution](https://verselang.github.io/book/18_evolution/)

### CHK022 `class-field-removed`

* Verdict: **BREAKING**. Confidence: **medium**.
* Detects: A field was removed from (or renamed in) a persistable class.
* What the docs say (paraphrased): Fields cannot be removed from persistable classes; definitions cannot be renamed.
* Sources: [Book of Verse, Code Evolution](https://verselang.github.io/book/18_evolution/)
* Note: Epic's Fortnite page only says that classes can gain fields; it does not discuss removal.

### CHK023 `class-field-type-changed`

* Verdict: **BREAKING**. Confidence: **medium**.
* Detects: The type of a field in a persistable class changed.
* What the docs say (paraphrased): Field types and other structural changes of persistable types break deserialization.
* Sources: [Book of Verse, Code Evolution](https://verselang.github.io/book/18_evolution/)

### CHK024 `class-field-default-removed`

* Verdict: **BREAKING**. Confidence: **medium**.
* Detects: A field of a persistable class lost its default value.
* What the docs say (paraphrased): A default initializer cannot be removed from a class field.
* Sources: [Book of Verse, Code Evolution](https://verselang.github.io/book/18_evolution/)

### CHK025 `class-field-default-added`

* Verdict: **SAFE**. Confidence: **medium**.
* Detects: A field of a persistable class gained a default value.
* What the docs say (paraphrased): A default initializer can be added to a class field.
* Sources: [Book of Verse, Code Evolution](https://verselang.github.io/book/18_evolution/)

### CHK026 `class-field-default-changed`

* Verdict: **UNKNOWN**. Confidence: **low**.
* Detects: The default value of an existing field changed.
* What the docs say (paraphrased): Not covered by the documentation read. Saved records keep their stored values; the default is used for records that lack the field.
* Sources: [Epic Games, Using Persistable Data in Verse](https://dev.epicgames.com/documentation/en-us/fortnite/using-persistable-data-in-verse)
* Note: No public rule found. Epic recommends a Version field, which suggests that changing default values is expected, but this is an inference.

### CHK027 `class-fields-reordered`

* Verdict: **UNKNOWN**. Confidence: **low**.
* Detects: Fields of a persistable class were reordered.
* What the docs say (paraphrased): Not covered by the documentation read.
* Sources: [Book of Verse, Code Evolution](https://verselang.github.io/book/18_evolution/)
* Note: The Book of Verse describes a name-keyed JSON form for persistable values, which suggests order does not matter, but no rule states it.

### CHK028 `class-field-became-var`

* Verdict: **BREAKING**. Confidence: **high**.
* Detects: A field of a persistable class became a var field.
* What the docs say (paraphrased): A persistable class cannot have variable (var) members.
* Sources: [Epic Games, Using Persistable Data in Verse](https://dev.epicgames.com/documentation/en-us/fortnite/using-persistable-data-in-verse); [Book of Verse, Persistable Types](https://verselang.github.io/book/17_persistable/)

### CHK030 `class-requirement-broken`

* Verdict: **BREAKING**. Confidence: **high**.
* Detects: A persistable class lost <final>, became <unique>, gained a superclass or became parametric.
* What the docs say (paraphrased): A persistable class must be <final>, not <unique>, have no superclass and not be parametric. A final class cannot be made non-final.
* Sources: [Epic Games, Using Persistable Data in Verse](https://dev.epicgames.com/documentation/en-us/fortnite/using-persistable-data-in-verse); [Book of Verse, Code Evolution](https://verselang.github.io/book/18_evolution/)

### CHK031 `concrete-added`

* Verdict: **SAFE**. Confidence: **medium**.
* Detects: A final persistable class became <concrete>.
* What the docs say (paraphrased): A non-concrete final class can be made concrete.
* Sources: [Book of Verse, Code Evolution](https://verselang.github.io/book/18_evolution/)
* Note: General publication rule of the Book of Verse, not specific to persistence.

### CHK032 `concrete-removed`

* Verdict: **BREAKING**. Confidence: **medium**.
* Detects: A persistable class lost <concrete>.
* What the docs say (paraphrased): Concreteness cannot change except from non-concrete final to concrete.
* Sources: [Book of Verse, Code Evolution](https://verselang.github.io/book/18_evolution/)
* Note: General publication rule of the Book of Verse, not specific to persistence.

### CHK033 `castable-changed`

* Verdict: **BREAKING**. Confidence: **medium**.
* Detects: The <castable> specifier was added or removed.
* What the docs say (paraphrased): The <castable> attribute cannot be added or removed after publication.
* Sources: [Book of Verse, Code Evolution](https://verselang.github.io/book/18_evolution/)
* Note: General publication rule of the Book of Verse, not specific to persistence.

### CHK034 `other-specifier-changed`

* Verdict: **UNKNOWN**. Confidence: **low**.
* Detects: Another specifier of a persistable type changed.
* What the docs say (paraphrased): Not covered by the documentation read.
* Sources: [Book of Verse, Code Evolution](https://verselang.github.io/book/18_evolution/)

### CHK040 `struct-field-added`

* Verdict: **BREAKING**. Confidence: **high**.
* Detects: A field was added to a persistable struct.
* What the docs say (paraphrased): A persistable struct cannot be altered once the island is published; no field can be added.
* Sources: [Epic Games, Using Persistable Data in Verse](https://dev.epicgames.com/documentation/en-us/fortnite/using-persistable-data-in-verse); [Book of Verse, Code Evolution](https://verselang.github.io/book/18_evolution/)

### CHK041 `struct-field-removed`

* Verdict: **BREAKING**. Confidence: **high**.
* Detects: A field was removed from (or renamed in) a persistable struct.
* What the docs say (paraphrased): A persistable struct cannot be altered once published; no field can be removed.
* Sources: [Epic Games, Using Persistable Data in Verse](https://dev.epicgames.com/documentation/en-us/fortnite/using-persistable-data-in-verse); [Book of Verse, Code Evolution](https://verselang.github.io/book/18_evolution/)

### CHK042 `struct-field-type-changed`

* Verdict: **BREAKING**. Confidence: **high**.
* Detects: The type of a field in a persistable struct changed.
* What the docs say (paraphrased): A persistable struct cannot be altered once published.
* Sources: [Epic Games, Using Persistable Data in Verse](https://dev.epicgames.com/documentation/en-us/fortnite/using-persistable-data-in-verse); [Book of Verse, Code Evolution](https://verselang.github.io/book/18_evolution/)

### CHK043 `struct-other-change`

* Verdict: **UNKNOWN**. Confidence: **low**.
* Detects: A persistable struct changed without changing its fields' names or types (default value or field order).
* What the docs say (paraphrased): A persistable struct cannot be altered once published; whether default values or field order count as alterations is not stated.
* Sources: [Epic Games, Using Persistable Data in Verse](https://dev.epicgames.com/documentation/en-us/fortnite/using-persistable-data-in-verse); [Book of Verse, Code Evolution](https://verselang.github.io/book/18_evolution/)

### CHK050 `closed-enum-value-added`

* Verdict: **BREAKING**. Confidence: **high**.
* Detects: A value was added to a closed persistable enum.
* What the docs say (paraphrased): A closed enum cannot gain values once published (enums are closed by default).
* Sources: [Epic Games, enum in Verse (section on published enums)](https://dev.epicgames.com/documentation/en-us/fortnite/enum-in-verse); [Book of Verse, Code Evolution](https://verselang.github.io/book/18_evolution/)

### CHK051 `open-enum-value-added`

* Verdict: **SAFE**. Confidence: **high**.
* Detects: A value was added to an open persistable enum.
* What the docs say (paraphrased): An open enum can gain new values after publication.
* Sources: [Epic Games, enum in Verse (section on published enums)](https://dev.epicgames.com/documentation/en-us/fortnite/enum-in-verse); [Book of Verse, Code Evolution](https://verselang.github.io/book/18_evolution/)

### CHK052 `enum-value-removed`

* Verdict: **BREAKING**. Confidence: **high**.
* Detects: A value was removed from (or renamed in) a persistable enum.
* What the docs say (paraphrased): Enumerators cannot be removed from closed or open persistable enums, nor renamed.
* Sources: [Book of Verse, Code Evolution](https://verselang.github.io/book/18_evolution/); [Epic Games, enum in Verse (section on published enums)](https://dev.epicgames.com/documentation/en-us/fortnite/enum-in-verse)

### CHK053 `closed-enum-reordered`

* Verdict: **BREAKING**. Confidence: **medium**.
* Detects: Values of a closed enum were reordered.
* What the docs say (paraphrased): The enumerators of a closed enum cannot be reordered.
* Sources: [Epic Games, enum in Verse (section on published enums)](https://dev.epicgames.com/documentation/en-us/fortnite/enum-in-verse); [Book of Verse, Code Evolution](https://verselang.github.io/book/18_evolution/)
* Note: The Book of Verse states it as a general enum rule; Epic's enum page was read through search excerpts only.

### CHK054 `open-enum-reordered`

* Verdict: **SAFE**. Confidence: **medium**.
* Detects: Values of an open enum were reordered.
* What the docs say (paraphrased): Open enums may be reordered.
* Sources: [Epic Games, enum in Verse (section on published enums)](https://dev.epicgames.com/documentation/en-us/fortnite/enum-in-verse); [Book of Verse, Code Evolution](https://verselang.github.io/book/18_evolution/)
* Note: General enum rule; not restated for persistence specifically.

### CHK055 `enum-closed-to-open`

* Verdict: **BREAKING**. Confidence: **high**.
* Detects: A closed persistable enum became open.
* What the docs say (paraphrased): A closed (persistable) enum cannot later become open.
* Sources: [Epic Games, enum in Verse (section on published enums)](https://dev.epicgames.com/documentation/en-us/fortnite/enum-in-verse); [Book of Verse, Persistable Types](https://verselang.github.io/book/17_persistable/)

### CHK056 `enum-open-to-closed`

* Verdict: **SAFE**. Confidence: **medium**.
* Detects: An open persistable enum became closed.
* What the docs say (paraphrased): An open enum can be updated to become closed.
* Sources: [Epic Games, enum in Verse (section on published enums)](https://dev.epicgames.com/documentation/en-us/fortnite/enum-in-verse)
* Note: Read through search excerpts of Epic's enum page; the Book of Verse does not mention it.

### CHK090 `definition-not-fully-analyzed`

* Verdict: **UNKNOWN**. Confidence: **low**.
* Detects: A compared definition contains constructs the parser did not analyze.
* What the docs say (paraphrased): Tool limitation, not a documented rule: changes inside those constructs are not seen.
* Sources: none (tool limitation)

## lint rules (before the first publication)

Errors make `vpcheck lint` exit with code 1 by default (`--fail-on` changes the threshold). Disable a rule with `--disable ID`.

| ID | Name | Level | Confidence |
| --- | --- | --- | --- |
| [LNT001](#lnt001-struct-in-saved-data) | `struct-in-saved-data` | warning | high |
| [LNT002](#lnt002-closed-enum-in-saved-data) | `closed-enum-in-saved-data` | warning | high |
| [LNT003](#lnt003-enum-openness-implicit) | `enum-openness-implicit` | info | low |
| [LNT004](#lnt004-simple-value-type) | `simple-value-type` | warning | high |
| [LNT005](#lnt005-class-field-without-default) | `class-field-without-default` | info | low |
| [LNT010](#lnt010-non-persistable-member) | `non-persistable-member` | error | high |
| [LNT011](#lnt011-persistable-type-requirements) | `persistable-type-requirements` | error | high |
| [LNT012](#lnt012-var-member-in-persistable-type) | `var-member-in-persistable-type` | error | high |
| [LNT013](#lnt013-non-persistable-value-type) | `non-persistable-value-type` | error | high |
| [LNT020](#lnt020-too-many-persistent-variables) | `too-many-persistent-variables` | error | high |
| [LNT021](#lnt021-no-class-at-variable-limit) | `no-class-at-variable-limit` | error | high |
| [LNT030](#lnt030-dynamic-size-data) | `dynamic-size-data` | info | high |
| [LNT031](#lnt031-no-version-field) | `no-version-field` | info | medium |
| [LNT032](#lnt032-session-weak-map) | `session-weak-map` | info | high |
| [LNT040](#lnt040-unresolved-type) | `unresolved-type` | info | low |
| [LNT041](#lnt041-duplicate-definition) | `duplicate-definition` | warning | low |

### LNT001 `struct-in-saved-data`

* Severity: **warning**. Confidence: **high**.
* Detects: A persistable struct is part of saved data; it can never change after publishing.
* What the docs say (paraphrased): A persistable struct cannot be altered once the island is published, while a persistable class can gain fields with default values.
* Sources: [Epic Games, Using Persistable Data in Verse](https://dev.epicgames.com/documentation/en-us/fortnite/using-persistable-data-in-verse); [Book of Verse, Code Evolution](https://verselang.github.io/book/18_evolution/)
* Note: Design advice. The Book of Verse also advises preferring structs when inheritance is not needed: keep a struct only for data whose shape is certain never to change.

### LNT002 `closed-enum-in-saved-data`

* Severity: **warning**. Confidence: **high**.
* Detects: A closed persistable enum is part of saved data; it can never gain values.
* What the docs say (paraphrased): Closed enums (the default) cannot gain, remove or reorder values once published and cannot become open; open enums can gain values.
* Sources: [Epic Games, enum in Verse (section on published enums)](https://dev.epicgames.com/documentation/en-us/fortnite/enum-in-verse); [Book of Verse, Persistable Types](https://verselang.github.io/book/17_persistable/)
* Note: Open enums cannot be matched exhaustively in a case expression, so code must handle unknown values.

### LNT003 `enum-openness-implicit`

* Severity: **info**. Confidence: **low**.
* Detects: A persistable enum does not say <open> or <closed>.
* What the docs say (paraphrased): Epic's enum page says enums are closed by default; the Book of Verse says a persistable enum must carry <closed> or <open>. The sources disagree.
* Sources: [Epic Games, enum in Verse (section on published enums)](https://dev.epicgames.com/documentation/en-us/fortnite/enum-in-verse); [Book of Verse, Persistable Types](https://verselang.github.io/book/17_persistable/)
* Note: Writing the openness explicitly is valid under both readings.

### LNT004 `simple-value-type`

* Severity: **warning**. Confidence: **high**.
* Detects: A persistent variable stores a value that is not a class; its type can never change.
* What the docs say (paraphrased): For simple types like int the type may not change after publication; classes are the only type that can gain fields.
* Sources: [Epic Games, Using Persistable Data in Verse](https://dev.epicgames.com/documentation/en-us/fortnite/using-persistable-data-in-verse)

### LNT005 `class-field-without-default`

* Severity: **info** (disabled by default). Confidence: **low**.
* Detects: A field of a persistable class has no default value.
* What the docs say (paraphrased): Fields added after publication must have defaults; fields present at first publication may omit them. This rule is a convention, not a documented requirement.
* Sources: [Epic Games, Using Persistable Data in Verse](https://dev.epicgames.com/documentation/en-us/fortnite/using-persistable-data-in-verse)
* Note: Disabled by default; enable it with --enable LNT005.

### LNT010 `non-persistable-member`

* Severity: **error**. Confidence: **high**.
* Detects: A field of a persistable class or struct has a type that is not persistable.
* What the docs say (paraphrased): Persistable classes and structs may only contain persistable members (for example not agent, any, rational, function types, weak_map, interfaces, or types without <persistable>).
* Sources: [Epic Games, Using Persistable Data in Verse](https://dev.epicgames.com/documentation/en-us/fortnite/using-persistable-data-in-verse); [Book of Verse, Persistable Types](https://verselang.github.io/book/17_persistable/)
* Note: For gameplay classes such as player or agent the tool relies on their absence from Epic's list of persistable types.

### LNT011 `persistable-type-requirements`

* Severity: **error**. Confidence: **high**.
* Detects: A persistable class is not <final>, is <unique>, has a superclass, or a persistable class or struct is parametric.
* What the docs say (paraphrased): A persistable class must be <final>, not unique, have no superclass and not be parametric; a persistable struct must not be parametric.
* Sources: [Epic Games, Using Persistable Data in Verse](https://dev.epicgames.com/documentation/en-us/fortnite/using-persistable-data-in-verse); [Book of Verse, Persistable Types](https://verselang.github.io/book/17_persistable/)

### LNT012 `var-member-in-persistable-type`

* Severity: **error**. Confidence: **high**.
* Detects: A persistable class or struct has a var field.
* What the docs say (paraphrased): A persistable class cannot have variable members.
* Sources: [Epic Games, Using Persistable Data in Verse](https://dev.epicgames.com/documentation/en-us/fortnite/using-persistable-data-in-verse); [Book of Verse, Persistable Types](https://verselang.github.io/book/17_persistable/)

### LNT013 `non-persistable-value-type`

* Severity: **error**. Confidence: **high**.
* Detects: A persistent weak_map(player, t) variable stores a type that is not persistable.
* What the docs say (paraphrased): Persistent data is declared as a module-scoped weak_map(player, t) where t is a persistable type.
* Sources: [Epic Games, Using Persistable Data in Verse](https://dev.epicgames.com/documentation/en-us/fortnite/using-persistable-data-in-verse)

### LNT020 `too-many-persistent-variables`

* Severity: **error**. Confidence: **high**.
* Detects: More than four weak_map variables keyed by player.
* What the docs say (paraphrased): An island can have up to four persistent weak_map variables keyed by player.
* Sources: [Epic Games, Using Persistable Data in Verse](https://dev.epicgames.com/documentation/en-us/fortnite/using-persistable-data-in-verse)

### LNT021 `no-class-at-variable-limit`

* Severity: **error**. Confidence: **high**.
* Detects: Four player-keyed persistent variables and none of them holds a class.
* What the docs say (paraphrased): At least one persistent variable's value must be a class when the limit is reached.
* Sources: [Epic Games, Using Persistable Data in Verse](https://dev.epicgames.com/documentation/en-us/fortnite/using-persistable-data-in-verse)

### LNT030 `dynamic-size-data`

* Severity: **info**. Confidence: **high**.
* Detects: Saved data contains arrays, maps or strings whose size can grow.
* What the docs say (paraphrased): A player's record in one weak_map is limited to 256 KB; saving more fails with a runtime error. FitsInPlayerMap can check a record before saving it.
* Sources: [Epic Games, Using Persistable Data in Verse](https://dev.epicgames.com/documentation/en-us/fortnite/using-persistable-data-in-verse)
* Note: The tool cannot estimate sizes; this is a reminder to bound collections.

### LNT031 `no-version-field`

* Severity: **info**. Confidence: **medium**.
* Detects: A persistable class stored in a persistent variable has no Version-like int field.
* What the docs say (paraphrased): Epic recommends a version field so code can detect data that must be reset or updated.
* Sources: [Epic Games, Using Persistable Data in Verse](https://dev.epicgames.com/documentation/en-us/fortnite/using-persistable-data-in-verse)
* Note: The tool looks for an int field whose name contains 'version'.

### LNT032 `session-weak-map`

* Severity: **info**. Confidence: **high**.
* Detects: A module-scoped weak_map keyed by session does not persist between rounds.
* What the docs say (paraphrased): Module-scoped weak_map(session, t) stores data for the current session only.
* Sources: [Epic Games, Using Persistable Data in Verse](https://dev.epicgames.com/documentation/en-us/fortnite/using-persistable-data-in-verse)

### LNT040 `unresolved-type`

* Severity: **info**. Confidence: **low**.
* Detects: Saved data refers to a type the tool could not find or resolve; it was not analyzed.
* What the docs say (paraphrased): Tool limitation, not a documented rule.
* Sources: none (tool limitation)

### LNT041 `duplicate-definition`

* Severity: **warning**. Confidence: **low**.
* Detects: Two definitions share the same module path and name; only the first is analyzed.
* What the docs say (paraphrased): Tool limitation, not a documented rule.
* Sources: none (tool limitation)
