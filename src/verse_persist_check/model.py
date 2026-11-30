"""Data model produced by the parser and consumed by snapshot, check and lint."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from .typeexpr import TypeExpr


@dataclass
class Location:
    """A position in a source file. ``file`` is relative to the scan root."""

    file: str
    line: int

    def __str__(self) -> str:
        return f"{self.file}:{self.line}"


@dataclass
class NotAnalyzed:
    """A construct the parser saw but did not understand."""

    location: Location
    text: str
    reason: str


@dataclass
class FieldDef:
    name: str
    type_text: Optional[str]  # None when the type is not written
    type: Optional[TypeExpr]
    default: Optional[str]  # normalized default expression, None if absent
    is_var: bool
    specifiers: List[str]
    location: Location


@dataclass
class TypeDef:
    """A class, struct, enum or interface definition."""

    name: str
    module_path: List[str]  # folder parts + nested module names
    kind: str  # "class" | "struct" | "enum" | "interface"
    name_specifiers: List[str]  # e.g. ["public"] from name<public>
    specifiers: List[str]  # e.g. ["final", "persistable"] from class<...>
    supertypes: List[str]  # raw texts inside class(...)
    type_params: Optional[str]  # raw parameter list when parametric
    fields: List[FieldDef] = field(default_factory=list)
    enum_values: List[str] = field(default_factory=list)
    location: Optional[Location] = None
    incomplete: bool = False  # the body contained constructs not analyzed

    @property
    def qualified_id(self) -> str:
        return "/" + "/".join(self.module_path + [self.name])

    @property
    def is_persistable(self) -> bool:
        return "persistable" in self.specifiers

    @property
    def is_parametric(self) -> bool:
        return self.type_params is not None


@dataclass
class VariableDef:
    """A module-scoped ``var`` definition."""

    name: str
    module_path: List[str]
    type_text: str
    type: Optional[TypeExpr]
    default: Optional[str]
    specifiers: List[str]
    location: Location

    @property
    def qualified_id(self) -> str:
        return "/" + "/".join(self.module_path + [self.name])


@dataclass
class Project:
    """Everything found in one scanned tree."""

    types: List[TypeDef] = field(default_factory=list)
    variables: List[VariableDef] = field(default_factory=list)
    not_analyzed: List[NotAnalyzed] = field(default_factory=list)
    files: List[str] = field(default_factory=list)
    # (module_path, name, aliased type, location) for ``name := some_type``
    aliases: List[Tuple[List[str], str, TypeExpr, Location]] = field(default_factory=list)
