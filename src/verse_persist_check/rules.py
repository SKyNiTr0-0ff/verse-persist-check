"""Catalogue of rules, each tied to the public documentation it comes from.

Every rule records a paraphrase of the documentation statement it relies on,
the URL, and a confidence level:

* ``high``   - stated by Epic's Fortnite documentation, or by two public
  sources that agree;
* ``medium`` - stated by one source only (often the Book of Verse, which Epic
  describes as tracking the head of Verse development), or read only through
  search-engine excerpts;
* ``low``    - not stated anywhere; the classification is the tool's own
  cautious choice, or the sources disagree.

The documentation was read on ``DOCS_FETCHED``. ``docs/RULES.md`` is generated
from this module by ``tools/gen_rules_doc.py``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple

DOCS_FETCHED = "2026-11-30"


@dataclass(frozen=True)
class Source:
    title: str
    url: str


EPIC_PERSIST = Source(
    "Epic Games, Using Persistable Data in Verse",
    "https://dev.epicgames.com/documentation/en-us/fortnite/using-persistable-data-in-verse",
)
EPIC_ENUM = Source(
    "Epic Games, enum in Verse (section on published enums)",
    "https://dev.epicgames.com/documentation/en-us/fortnite/enum-in-verse",
)
BOOK_EVOLUTION = Source(
    "Book of Verse, Code Evolution",
    "https://verselang.github.io/book/18_evolution/",
)
BOOK_PERSIST = Source(
    "Book of Verse, Persistable Types",
    "https://verselang.github.io/book/17_persistable/",
)
EPIC_BOOK_INTRO = Source(
    "Epic Games, Book of Verse reference page",
    "https://dev.epicgames.com/documentation/en-us/fortnite/verse-language-book-of-verse-reference",
)
EPIC_MODULES = Source(
    "Epic Games, Modules and Paths in Verse",
    "https://dev.epicgames.com/documentation/en-us/uefn/modules-and-paths-in-verse",
)
FORUM_NOT_COMPATIBLE = Source(
    "Epic Developer Community forums, 'Verse persistable data is not backward compatible "
    "with your current published version'",
    "https://forums.unrealengine.com/t/verse-persistable-data-is-not-backward-compatible-"
    "with-your-current-published-version/2671148",
)

SAFE = "SAFE"
BREAKING = "BREAKING"
UNKNOWN = "UNKNOWN"
ERROR = "error"
WARNING = "warning"
INFO = "info"


@dataclass(frozen=True)
class Rule:
    id: str
    name: str
    category: str  # "check" or "lint"
    level: str  # check: SAFE/BREAKING/UNKNOWN; lint: error/warning/info
    summary: str
    doc_statement: str  # paraphrase of what the sources say
    sources: Tuple[Source, ...]
    confidence: str  # high | medium | low
    note: str = ""
    enabled_by_default: bool = True

    @property
    def url(self) -> str:
        return self.sources[0].url if self.sources else ""


def _r(*args, **kwargs) -> Rule:
    return Rule(*args, **kwargs)


CHECK_RULES: List[Rule] = [
    _r("CHK001", "persistent-variable-removed", "check", BREAKING,
       "A persistent weak_map(player, t) variable was removed.",
       "Persistent variables cannot be removed once published.",
       (BOOK_EVOLUTION,), "medium",
       "Stated by the Book of Verse only; Epic's Fortnite page says the check covers the value "
       "types of module-scoped weak_map variables."),
    _r("CHK002", "persistent-variable-added", "check", SAFE,
       "A persistent weak_map(player, t) variable was added.",
       "New persistent variables can be added; they start from their default values. "
       "The island-wide limit of four player-keyed variables still applies (CHK005).",
       (BOOK_EVOLUTION, EPIC_PERSIST), "medium"),
    _r("CHK003", "persistent-variable-type-changed", "check", BREAKING,
       "The key or value type of a persistent variable changed.",
       "For simple value types such as int, the type may not change after publication; "
       "persistent variable types cannot change.",
       (EPIC_PERSIST, BOOK_EVOLUTION), "high",
       "Renaming or moving the value type to another module also changes the type."),
    _r("CHK005", "persistent-variable-limit", "check", BREAKING,
       "More than four weak_map variables keyed by player.",
       "An island can have at most four persistent weak_map variables keyed by player; the "
       "Verse compiler enforces it.",
       (EPIC_PERSIST,), "high"),
    _r("CHK006", "class-required-at-limit", "check", BREAKING,
       "Four player-keyed persistent variables and none of them holds a class.",
       "When the four-variable limit is reached, at least one weak_map value type must be a "
       "class.",
       (EPIC_PERSIST,), "high"),
    _r("CHK010", "persistable-type-removed", "check", BREAKING,
       "A persistable type disappeared (removed, renamed or moved to another module).",
       "Persistable types cannot be removed once published; definitions cannot be renamed. "
       "A folder is a Verse module, so moving a file to another folder changes the path of "
       "the types it defines.",
       (BOOK_EVOLUTION, EPIC_MODULES), "medium",
       "Reported as UNKNOWN when the type was not reachable from any persistent variable, "
       "because Epic's page describes the check as running on weak_map value types. That a "
       "move between folders counts as a removal is the tool's inference from module paths."),
    _r("CHK011", "persistable-type-added", "check", SAFE,
       "A new persistable type was added.",
       "New persistable types can be added.",
       (BOOK_EVOLUTION,), "medium"),
    _r("CHK012", "type-kind-changed", "check", BREAKING,
       "A type changed kind (for example class to struct).",
       "A definition cannot change between class and struct, or change its kind.",
       (BOOK_EVOLUTION,), "medium"),
    _r("CHK013", "persistable-specifier-removed", "check", BREAKING,
       "The <persistable> specifier was removed from a type.",
       "The <persistable> attribute cannot be removed (nor added to an existing published type).",
       (BOOK_EVOLUTION, EPIC_PERSIST), "medium",
       "If the type is still used by persistent data this is also a compile error, since "
       "persistable data must only contain persistable types."),
    _r("CHK020", "class-field-added-with-default", "check", SAFE,
       "A field with a default value was added to a persistable class.",
       "Classes are the only persistable type that can gain fields after publication; new "
       "fields must have default values, which older saved data receives when loaded.",
       (EPIC_PERSIST, BOOK_EVOLUTION), "high"),
    _r("CHK021", "class-field-added-without-default", "check", BREAKING,
       "A field without a default value was added to a persistable class.",
       "Fields added to a published persistable class must have default values.",
       (EPIC_PERSIST, BOOK_EVOLUTION), "high"),
    _r("CHK022", "class-field-removed", "check", BREAKING,
       "A field was removed from (or renamed in) a persistable class.",
       "Fields cannot be removed from persistable classes; definitions cannot be renamed.",
       (BOOK_EVOLUTION,), "medium",
       "Epic's Fortnite page only says that classes can gain fields; it does not discuss removal."),
    _r("CHK023", "class-field-type-changed", "check", BREAKING,
       "The type of a field in a persistable class changed.",
       "Field types and other structural changes of persistable types break deserialization.",
       (BOOK_EVOLUTION,), "medium"),
    _r("CHK024", "class-field-default-removed", "check", BREAKING,
       "A field of a persistable class lost its default value.",
       "A default initializer cannot be removed from a class field.",
       (BOOK_EVOLUTION,), "medium"),
    _r("CHK025", "class-field-default-added", "check", SAFE,
       "A field of a persistable class gained a default value.",
       "A default initializer can be added to a class field.",
       (BOOK_EVOLUTION,), "medium"),
    _r("CHK026", "class-field-default-changed", "check", UNKNOWN,
       "The default value of an existing field changed.",
       "Not covered by the documentation read. Saved records keep their stored values; the "
       "default is used for records that lack the field.",
       (EPIC_PERSIST,), "low",
       "No public rule found. Epic recommends a Version field, which suggests that changing "
       "default values is expected, but this is an inference."),
    _r("CHK027", "class-fields-reordered", "check", UNKNOWN,
       "Fields of a persistable class were reordered.",
       "Not covered by the documentation read.",
       (BOOK_EVOLUTION,), "low",
       "The Book of Verse describes a name-keyed JSON form for persistable values, which "
       "suggests order does not matter, but no rule states it."),
    _r("CHK028", "class-field-became-var", "check", BREAKING,
       "A field of a persistable class became a var field.",
       "A persistable class cannot have variable (var) members.",
       (EPIC_PERSIST, BOOK_PERSIST), "high"),
    _r("CHK030", "class-requirement-broken", "check", BREAKING,
       "A persistable class lost <final>, became <unique>, gained a superclass or became "
       "parametric.",
       "A persistable class must be <final>, not <unique>, have no superclass and not be "
       "parametric. A final class cannot be made non-final.",
       (EPIC_PERSIST, BOOK_EVOLUTION), "high"),
    _r("CHK031", "concrete-added", "check", SAFE,
       "A final persistable class became <concrete>.",
       "A non-concrete final class can be made concrete.",
       (BOOK_EVOLUTION,), "medium",
       "General publication rule of the Book of Verse, not specific to persistence."),
    _r("CHK032", "concrete-removed", "check", BREAKING,
       "A persistable class lost <concrete>.",
       "Concreteness cannot change except from non-concrete final to concrete.",
       (BOOK_EVOLUTION,), "medium",
       "General publication rule of the Book of Verse, not specific to persistence."),
    _r("CHK033", "castable-changed", "check", BREAKING,
       "The <castable> specifier was added or removed.",
       "The <castable> attribute cannot be added or removed after publication.",
       (BOOK_EVOLUTION,), "medium",
       "General publication rule of the Book of Verse, not specific to persistence."),
    _r("CHK034", "other-specifier-changed", "check", UNKNOWN,
       "Another specifier of a persistable type changed.",
       "Not covered by the documentation read.",
       (BOOK_EVOLUTION,), "low"),
    _r("CHK040", "struct-field-added", "check", BREAKING,
       "A field was added to a persistable struct.",
       "A persistable struct cannot be altered once the island is published; no field can be "
       "added.",
       (EPIC_PERSIST, BOOK_EVOLUTION), "high"),
    _r("CHK041", "struct-field-removed", "check", BREAKING,
       "A field was removed from (or renamed in) a persistable struct.",
       "A persistable struct cannot be altered once published; no field can be removed.",
       (EPIC_PERSIST, BOOK_EVOLUTION), "high"),
    _r("CHK042", "struct-field-type-changed", "check", BREAKING,
       "The type of a field in a persistable struct changed.",
       "A persistable struct cannot be altered once published.",
       (EPIC_PERSIST, BOOK_EVOLUTION), "high"),
    _r("CHK043", "struct-other-change", "check", UNKNOWN,
       "A persistable struct changed without changing its fields' names or types (default "
       "value or field order).",
       "A persistable struct cannot be altered once published; whether default values or "
       "field order count as alterations is not stated.",
       (EPIC_PERSIST, BOOK_EVOLUTION), "low"),
    _r("CHK050", "closed-enum-value-added", "check", BREAKING,
       "A value was added to a closed persistable enum.",
       "A closed enum cannot gain values once published (enums are closed by default).",
       (EPIC_ENUM, BOOK_EVOLUTION), "high"),
    _r("CHK051", "open-enum-value-added", "check", SAFE,
       "A value was added to an open persistable enum.",
       "An open enum can gain new values after publication.",
       (EPIC_ENUM, BOOK_EVOLUTION), "high"),
    _r("CHK052", "enum-value-removed", "check", BREAKING,
       "A value was removed from (or renamed in) a persistable enum.",
       "Enumerators cannot be removed from closed or open persistable enums, nor renamed.",
       (BOOK_EVOLUTION, EPIC_ENUM), "high"),
    _r("CHK053", "closed-enum-reordered", "check", BREAKING,
       "Values of a closed enum were reordered.",
       "The enumerators of a closed enum cannot be reordered.",
       (EPIC_ENUM, BOOK_EVOLUTION), "medium",
       "The Book of Verse states it as a general enum rule; Epic's enum page was read through "
       "search excerpts only."),
    _r("CHK054", "open-enum-reordered", "check", SAFE,
       "Values of an open enum were reordered.",
       "Open enums may be reordered.",
       (EPIC_ENUM, BOOK_EVOLUTION), "medium",
       "General enum rule; not restated for persistence specifically."),
    _r("CHK055", "enum-closed-to-open", "check", BREAKING,
       "A closed persistable enum became open.",
       "A closed (persistable) enum cannot later become open.",
       (EPIC_ENUM, BOOK_PERSIST), "high"),
    _r("CHK056", "enum-open-to-closed", "check", SAFE,
       "An open persistable enum became closed.",
       "An open enum can be updated to become closed.",
       (EPIC_ENUM,), "medium",
       "Read through search excerpts of Epic's enum page; the Book of Verse does not mention it."),
    _r("CHK090", "definition-not-fully-analyzed", "check", UNKNOWN,
       "A compared definition contains constructs the parser did not analyze.",
       "Tool limitation, not a documented rule: changes inside those constructs are not seen.",
       (), "low"),
]

LINT_RULES: List[Rule] = [
    _r("LNT001", "struct-in-saved-data", "lint", WARNING,
       "A persistable struct is part of saved data; it can never change after publishing.",
       "A persistable struct cannot be altered once the island is published, while a "
       "persistable class can gain fields with default values.",
       (EPIC_PERSIST, BOOK_EVOLUTION), "high",
       "Design advice. The Book of Verse also advises preferring structs when inheritance is not "
       "needed: keep a struct only for data whose shape is certain never to change."),
    _r("LNT002", "closed-enum-in-saved-data", "lint", WARNING,
       "A closed persistable enum is part of saved data; it can never gain values.",
       "Closed enums (the default) cannot gain, remove or reorder values once published and "
       "cannot become open; open enums can gain values.",
       (EPIC_ENUM, BOOK_PERSIST), "high",
       "Open enums cannot be matched exhaustively in a case expression, so code must handle "
       "unknown values."),
    _r("LNT003", "enum-openness-implicit", "lint", INFO,
       "A persistable enum does not say <open> or <closed>.",
       "Epic's enum page says enums are closed by default; the Book of Verse says a persistable "
       "enum must carry <closed> or <open>. The sources disagree.",
       (EPIC_ENUM, BOOK_PERSIST), "low",
       "Writing the openness explicitly is valid under both readings."),
    _r("LNT004", "simple-value-type", "lint", WARNING,
       "A persistent variable stores a value that is not a class; its type can never change.",
       "For simple types like int the type may not change after publication; classes are the "
       "only type that can gain fields.",
       (EPIC_PERSIST,), "high"),
    _r("LNT005", "class-field-without-default", "lint", INFO,
       "A field of a persistable class has no default value.",
       "Fields added after publication must have defaults; fields present at first publication "
       "may omit them. This rule is a convention, not a documented requirement.",
       (EPIC_PERSIST,), "low",
       "Disabled by default; enable it with --enable LNT005.", False),
    _r("LNT010", "non-persistable-member", "lint", ERROR,
       "A field of a persistable class or struct has a type that is not persistable.",
       "Persistable classes and structs may only contain persistable members (for example not "
       "agent, any, rational, function types, weak_map, interfaces, or types without "
       "<persistable>).",
       (EPIC_PERSIST, BOOK_PERSIST), "high",
       "For gameplay classes such as player or agent the tool relies on their absence from "
       "Epic's list of persistable types."),
    _r("LNT011", "persistable-type-requirements", "lint", ERROR,
       "A persistable class is not <final>, is <unique>, has a superclass, or a persistable "
       "class or struct is parametric.",
       "A persistable class must be <final>, not unique, have no superclass and not be "
       "parametric; a persistable struct must not be parametric.",
       (EPIC_PERSIST, BOOK_PERSIST), "high"),
    _r("LNT012", "var-member-in-persistable-type", "lint", ERROR,
       "A persistable class or struct has a var field.",
       "A persistable class cannot have variable members.",
       (EPIC_PERSIST, BOOK_PERSIST), "high"),
    _r("LNT013", "non-persistable-value-type", "lint", ERROR,
       "A persistent weak_map(player, t) variable stores a type that is not persistable.",
       "Persistent data is declared as a module-scoped weak_map(player, t) where t is a "
       "persistable type.",
       (EPIC_PERSIST,), "high"),
    _r("LNT020", "too-many-persistent-variables", "lint", ERROR,
       "More than four weak_map variables keyed by player.",
       "An island can have up to four persistent weak_map variables keyed by player.",
       (EPIC_PERSIST,), "high"),
    _r("LNT021", "no-class-at-variable-limit", "lint", ERROR,
       "Four player-keyed persistent variables and none of them holds a class.",
       "At least one persistent variable's value must be a class when the limit is reached.",
       (EPIC_PERSIST,), "high"),
    _r("LNT030", "dynamic-size-data", "lint", INFO,
       "Saved data contains arrays, maps or strings whose size can grow.",
       "A player's record in one weak_map is limited to 256 KB; saving more fails with a "
       "runtime error. FitsInPlayerMap can check a record before saving it.",
       (EPIC_PERSIST,), "high",
       "The tool cannot estimate sizes; this is a reminder to bound collections."),
    _r("LNT031", "no-version-field", "lint", INFO,
       "A persistable class stored in a persistent variable has no Version-like int field.",
       "Epic recommends a version field so code can detect data that must be reset or updated.",
       (EPIC_PERSIST,), "medium",
       "The tool looks for an int field whose name contains 'version'."),
    _r("LNT032", "session-weak-map", "lint", INFO,
       "A module-scoped weak_map keyed by session does not persist between rounds.",
       "Module-scoped weak_map(session, t) stores data for the current session only.",
       (EPIC_PERSIST,), "high"),
    _r("LNT040", "unresolved-type", "lint", INFO,
       "Saved data refers to a type the tool could not find or resolve; it was not analyzed.",
       "Tool limitation, not a documented rule.",
       (), "low"),
    _r("LNT041", "duplicate-definition", "lint", WARNING,
       "Two definitions share the same module path and name; only the first is analyzed.",
       "Tool limitation, not a documented rule.",
       (), "low"),
]

ALL_RULES: List[Rule] = CHECK_RULES + LINT_RULES
RULES_BY_ID: Dict[str, Rule] = {r.id: r for r in ALL_RULES}
RULES_BY_NAME: Dict[str, Rule] = {r.name: r for r in ALL_RULES}


def lookup(key: str) -> Rule:
    """Find a rule by ID (``CHK021``) or name (``class-field-removed``)."""
    k = key.strip()
    if k.upper() in RULES_BY_ID:
        return RULES_BY_ID[k.upper()]
    if k.lower() in RULES_BY_NAME:
        return RULES_BY_NAME[k.lower()]
    raise KeyError(key)
