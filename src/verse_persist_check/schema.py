"""Name resolution, persistability analysis and the schema snapshot model."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

from . import SNAPSHOT_FORMAT_VERSION, TOOL_NAME, __version__
from .model import Location, NotAnalyzed, Project, TypeDef, VariableDef
from .typeexpr import TypeExpr

SNAPSHOT_FORMAT = "verse-persist-check-snapshot"

#: Built-in types listed as persistable in Epic's "Using Persistable Data in
#: Verse" page (string is an array of char; the Book of Verse lists it too).
PERSISTABLE_BUILTINS = frozenset({
    "int", "float", "logic", "char", "char32", "string",
    "color", "vector2", "vector2i", "vector3",
})

#: Built-in types that are not persistable (Book of Verse prohibited list, or
#: well-known gameplay classes that do not carry the persistable specifier).
NON_PERSISTABLE_BUILTINS = frozenset({
    "any", "comparable", "type", "rational", "void",
    "agent", "player", "team", "session", "persistent_key",
    "fort_character", "message", "creative_device", "entity",
})

#: Key types of module-scoped weak maps whose data persists across sessions.
PERSISTENT_KEYS = frozenset({"player", "persistent_key"})


@dataclass
class Resolved:
    kind: str  # "type" | "alias" | "builtin" | "unresolved" | "ambiguous"
    type: Optional[TypeDef] = None
    alias: Optional[TypeExpr] = None
    alias_module: Optional[List[str]] = None
    name: str = ""


class Resolver:
    """Resolves type names written in Verse sources to project definitions."""

    def __init__(self, project: Project) -> None:
        self.project = project
        self.by_scope: Dict[Tuple[Tuple[str, ...], str], TypeDef] = {}
        self.by_name: Dict[str, List[TypeDef]] = {}
        for t in project.types:
            self.by_scope.setdefault((tuple(t.module_path), t.name), t)
            self.by_name.setdefault(t.name, []).append(t)
        self.aliases: Dict[Tuple[Tuple[str, ...], str], Tuple[TypeExpr, List[str]]] = {}
        self.alias_by_name: Dict[str, List[Tuple[TypeExpr, List[str]]]] = {}
        for mod, name, node, _loc in project.aliases:
            self.aliases.setdefault((tuple(mod), name), (node, mod))
            self.alias_by_name.setdefault(name, []).append((node, mod))

    def resolve(self, node: TypeExpr, module_path: List[str]) -> Resolved:
        name = node.name
        qual = node.qualifier
        if qual:
            parts = [p for p in qual.replace(".", "/").split("/") if p]
            matches = [t for t in self.by_name.get(name, []) if _suffix_match(parts, t.module_path)]
            if len(matches) == 1:
                return Resolved("type", type=matches[0])
            if name in PERSISTABLE_BUILTINS or name in NON_PERSISTABLE_BUILTINS:
                return Resolved("builtin", name=name)
            return Resolved("unresolved", name=node.written_name())
        scope = list(module_path)
        while True:
            t = self.by_scope.get((tuple(scope), name))
            if t is not None:
                return Resolved("type", type=t)
            a = self.aliases.get((tuple(scope), name))
            if a is not None:
                return Resolved("alias", alias=a[0], alias_module=a[1], name=name)
            if not scope:
                break
            scope.pop()
        if name in PERSISTABLE_BUILTINS or name in NON_PERSISTABLE_BUILTINS:
            return Resolved("builtin", name=name)
        candidates = self.by_name.get(name, [])
        if len(candidates) == 1:
            return Resolved("type", type=candidates[0])
        if len(candidates) > 1:
            return Resolved("ambiguous", name=name)
        aliases = self.alias_by_name.get(name, [])
        if len(aliases) == 1:
            return Resolved("alias", alias=aliases[0][0], alias_module=aliases[0][1], name=name)
        return Resolved("unresolved", name=node.written_name())

    # -- rendering -----------------------------------------------------------

    def render(self, node: Optional[TypeExpr], module_path: List[str],
               unresolved: Optional[Set[str]] = None, _depth: int = 0) -> str:
        """Canonical type string with project names replaced by qualified ids."""
        if node is None:
            return "?"
        if _depth > 20:
            return node.render()

        def name_of(n: TypeExpr) -> str:
            r = self.resolve(n, module_path)
            if r.kind == "type" and r.type is not None:
                return r.type.qualified_id
            if r.kind == "builtin":
                return r.name
            if r.kind == "alias" and r.alias is not None:
                return self.render(r.alias, r.alias_module or [], unresolved, _depth + 1)
            if unresolved is not None:
                unresolved.add(n.written_name())
            return n.written_name()

        return node.render(name_of)

    # -- persistability ------------------------------------------------------

    def persistability(self, node: Optional[TypeExpr], module_path: List[str],
                       _depth: int = 0) -> Tuple[str, str]:
        """Return ("yes" | "no" | "unknown", reason)."""
        if node is None:
            return "unknown", "type is not written"
        if _depth > 20:
            return "unknown", "type nesting too deep"
        k = node.kind
        if k == "unknown":
            return "unknown", f"type expression '{node.text}' not analyzed"
        if k == "function":
            return "no", "function types are not persistable"
        if k == "weak_map":
            return "no", "weak_map is not persistable as a value"
        if k in ("array", "option", "map", "tuple"):
            for a in node.args:
                state, why = self.persistability(a, module_path, _depth + 1)
                if state != "yes":
                    return state, why
            return "yes", ""
        r = self.resolve(node, module_path)
        if r.kind == "builtin":
            if r.name in PERSISTABLE_BUILTINS:
                return "yes", ""
            return "no", f"'{r.name}' is not a persistable type"
        if r.kind == "alias" and r.alias is not None:
            return self.persistability(r.alias, r.alias_module or [], _depth + 1)
        if r.kind == "type" and r.type is not None:
            t = r.type
            if node.args or t.is_parametric:
                return "no", f"'{t.name}' is parametric; parametric types are not persistable"
            if t.kind == "interface":
                return "no", f"'{t.name}' is an interface; interfaces are not persistable"
            if not t.is_persistable:
                return "no", f"{t.kind} '{t.name}' does not have the <persistable> specifier"
            return "yes", ""
        if r.kind == "ambiguous":
            return "unknown", f"'{r.name}' matches several definitions; not analyzed"
        return "unknown", f"'{r.name}' is not defined in the scanned files"

    def referenced_types(self, node: Optional[TypeExpr], module_path: List[str],
                         _depth: int = 0) -> List[TypeDef]:
        out: List[TypeDef] = []
        if node is None or _depth > 20:
            return out
        for n in node.walk():
            if n.kind != "named":
                continue
            r = self.resolve(n, module_path)
            if r.kind == "type" and r.type is not None:
                out.append(r.type)
            elif r.kind == "alias" and r.alias is not None:
                out.extend(self.referenced_types(r.alias, r.alias_module or [], _depth + 1))
        return out


def _suffix_match(parts: List[str], module_path: List[str]) -> bool:
    """True when ``module_path`` ends the written qualifier path."""
    n = min(len(parts), len(module_path))
    return n > 0 and parts[-n:] == module_path[-n:]


def persistent_key_of(var: VariableDef, resolver: Resolver) -> Optional[str]:
    """Key name when ``var`` is ``weak_map(player|persistent_key, t)``."""
    t = var.type
    if t is None or t.kind != "weak_map":
        return None
    key = t.args[0]
    if key.kind == "named" and not key.args and key.name in PERSISTENT_KEYS:
        r = resolver.resolve(key, var.module_path)
        if r.kind in ("builtin", "unresolved"):
            return key.name
    return None


@dataclass
class Schema:
    """The analyzed persistence schema of a source tree."""

    data: Dict[str, Any]
    locations: Dict[str, Location] = field(default_factory=dict)
    not_analyzed: List[NotAnalyzed] = field(default_factory=list)
    project: Optional[Project] = None
    resolver: Optional[Resolver] = None
    session_maps: List[VariableDef] = field(default_factory=list)


def build_schema(project: Project) -> Schema:
    resolver = Resolver(project)
    locations: Dict[str, Location] = {}
    persistent: List[Tuple[VariableDef, str]] = []
    session_maps: List[VariableDef] = []
    for v in project.variables:
        key = persistent_key_of(v, resolver)
        if key is not None:
            persistent.append((v, key))
        elif v.type is not None and v.type.kind == "weak_map":
            session_maps.append(v)

    # reachability from persistent variables
    reachable: Set[str] = set()
    stack: List[TypeDef] = []
    for v, _key in persistent:
        assert v.type is not None
        stack.extend(resolver.referenced_types(v.type.args[1], v.module_path))
    while stack:
        t = stack.pop()
        if t.qualified_id in reachable:
            continue
        reachable.add(t.qualified_id)
        for f in t.fields:
            stack.extend(resolver.referenced_types(f.type, t.module_path))

    var_entries = []
    for v, key in sorted(persistent, key=lambda p: p[0].qualified_id):
        assert v.type is not None
        unresolved: Set[str] = set()
        entry: Dict[str, Any] = {
            "id": v.qualified_id,
            "key": key,
            "value": resolver.render(v.type.args[1], v.module_path, unresolved),
            "file": v.location.file,
        }
        if unresolved:
            entry["unresolved"] = sorted(unresolved)
        var_entries.append(entry)
        locations[v.qualified_id] = v.location

    type_entries = []
    seen: Set[str] = set()
    for t in sorted(project.types, key=lambda t: (t.qualified_id, t.location.file if t.location else "")):
        tid = t.qualified_id
        if tid in seen:
            continue  # duplicate definition; first one wins (reported by lint)
        if not (t.is_persistable or tid in reachable):
            continue
        seen.add(tid)
        entry = {
            "id": tid,
            "kind": t.kind,
            "persistable": t.is_persistable,
            "reachable": tid in reachable,
            "specifiers": sorted(set(s for s in t.specifiers if s != "persistable")),
        }
        if t.kind == "class":
            entry["supertypes"] = list(t.supertypes)
        if t.is_parametric:
            entry["parametric"] = True
        if t.kind == "enum":
            entry["open"] = "open" in t.specifiers
            entry["values"] = list(t.enum_values)
        elif t.kind in ("class", "struct"):
            fields = []
            for f in t.fields:
                unresolved = set()
                fe: Dict[str, Any] = {
                    "name": f.name,
                    "type": resolver.render(f.type, t.module_path, unresolved) if f.type else "?",
                    "default": f.default,
                }
                if f.is_var:
                    fe["var"] = True
                if f.specifiers:
                    fe["specifiers"] = sorted(set(f.specifiers))
                if unresolved:
                    fe["unresolved"] = sorted(unresolved)
                fields.append(fe)
                locations[tid + "." + f.name] = f.location
            entry["fields"] = fields
        if t.incomplete:
            entry["incomplete"] = True
        entry["file"] = t.location.file if t.location else ""
        type_entries.append(entry)
        if t.location:
            locations[tid] = t.location

    data = {
        "format": SNAPSHOT_FORMAT,
        "format_version": SNAPSHOT_FORMAT_VERSION,
        "generator": f"{TOOL_NAME} {__version__}",
        "comment": ("Verse persistence schema snapshot. Commit it when you publish; "
                    "'vpcheck check' compares sources against it. Independent community "
                    "tool, not affiliated with Epic Games."),
        "persistent_variables": var_entries,
        "types": type_entries,
    }
    return Schema(data, locations, list(project.not_analyzed), project, resolver, session_maps)


def dumps(data: Dict[str, Any]) -> str:
    """Deterministic JSON text (stable key order, two-space indent, final newline)."""
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


class SnapshotError(Exception):
    pass


def loads(text: str, origin: str = "snapshot") -> Dict[str, Any]:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise SnapshotError(f"{origin}: not valid JSON ({exc.msg} at line {exc.lineno})") from None
    if not isinstance(data, dict) or data.get("format") != SNAPSHOT_FORMAT:
        raise SnapshotError(f"{origin}: not a {TOOL_NAME} snapshot")
    version = data.get("format_version")
    if version != SNAPSHOT_FORMAT_VERSION:
        raise SnapshotError(
            f"{origin}: snapshot format version {version!r} is not supported by this "
            f"version of {TOOL_NAME} (expected {SNAPSHOT_FORMAT_VERSION})")
    for key in ("persistent_variables", "types"):
        if not isinstance(data.get(key), list):
            raise SnapshotError(f"{origin}: missing or invalid '{key}'")
    return data
