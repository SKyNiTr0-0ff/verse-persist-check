"""Pre-publication lint: schema choices that cannot evolve later."""

from __future__ import annotations

from typing import Dict, List, Optional, Set

from .findings import Finding
from .model import Location, TypeDef
from .rules import RULES_BY_ID
from .schema import Resolver, Schema, persistent_key_of
from .typeexpr import TypeExpr


def _grows(node: Optional[TypeExpr], resolver: Resolver, module_path: List[str]) -> bool:
    """True when the type itself (not nested project types) has dynamic size."""
    if node is None:
        return False
    for n in node.walk():
        if n.kind in ("array", "map"):
            return True
        if n.kind == "named" and not n.qualifier:
            r = resolver.resolve(n, module_path)
            if r.kind == "builtin" and r.name == "string":
                return True
    return False


def lint(schema: Schema, disabled: Optional[Set[str]] = None,
         enabled: Optional[Set[str]] = None) -> List[Finding]:
    """Run every enabled lint rule. ``disabled``/``enabled`` hold rule IDs."""
    disabled = set(disabled or ())
    enabled = set(enabled or ())
    project = schema.project
    resolver = schema.resolver
    assert project is not None and resolver is not None
    findings: List[Finding] = []

    def active(rule_id: str) -> bool:
        rule = RULES_BY_ID[rule_id]
        if rule_id in disabled:
            return False
        return rule.enabled_by_default or rule_id in enabled

    def add(rule_id: str, subject: str, message: str, loc: Optional[Location], notes=()) -> None:
        if active(rule_id):
            rule = RULES_BY_ID[rule_id]
            findings.append(Finding(rule, rule.level, subject, message, loc, list(notes)))

    reachable = {t["id"] for t in schema.data["types"] if t.get("reachable")}

    # -- persistent variables ---------------------------------------------------
    player_vars = []
    top_level_classes: Set[str] = set()
    for v in sorted(project.variables, key=lambda v: (v.location.file, v.location.line)):
        key = persistent_key_of(v, resolver)
        if key is None:
            continue
        assert v.type is not None
        value = v.type.args[1]
        vid = v.qualified_id
        if key == "player":
            player_vars.append(v)
        state, why = resolver.persistability(value, v.module_path)
        rendered = resolver.render(value, v.module_path)
        if state == "no":
            add("LNT013", vid, f"{vid} stores {rendered}, which is not persistable: {why}", v.location)
        elif state == "unknown":
            add("LNT040", vid, f"{vid} stores {rendered}; not analyzed: {why}", v.location)
        target: Optional[TypeDef] = None
        if value.kind == "named" and not value.args:
            r = resolver.resolve(value, v.module_path)
            target = r.type if r.kind == "type" else None
        if target is not None and target.kind == "class":
            top_level_classes.add(target.qualified_id)
        elif target is None or target.kind != "struct":
            add("LNT004", vid, f"{vid} stores {rendered}; this value type can never change "
                "after publishing. Consider a persistable class so fields can be added later.",
                v.location)
        if _grows(value, resolver, v.module_path):
            add("LNT030", vid, f"{vid} stores {rendered}, whose size can grow; each player "
                "record is limited to 256 KB", v.location)

    if len(player_vars) > 4:
        for v in player_vars[4:]:
            add("LNT020", v.qualified_id, f"{v.qualified_id} is player-keyed persistent variable "
                f"number {player_vars.index(v) + 1}; the limit is 4", v.location)
    elif len(player_vars) == 4 and not top_level_classes:
        add("LNT021", "persistent variables", "four player-keyed persistent variables and none "
            "stores a class", player_vars[-1].location)

    for v in schema.session_maps:
        assert v.type is not None
        k = v.type.args[0]
        if k.kind == "named" and k.name == "session":
            add("LNT032", v.qualified_id, f"{v.qualified_id} is keyed by session: its data does "
                "not persist between rounds", v.location)

    # -- types ------------------------------------------------------------------
    seen: Dict[str, TypeDef] = {}
    for t in sorted(project.types, key=lambda t: (t.location.file, t.location.line) if t.location
                    else ("", 0)):
        tid = t.qualified_id
        if tid in seen:
            first = seen[tid]
            add("LNT041", tid, f"{tid} is defined more than once (first at {first.location}); "
                "only the first definition is analyzed", t.location)
            continue
        seen[tid] = t
        if not t.is_persistable:
            continue
        is_reachable = tid in reachable
        _lint_type(t, tid, is_reachable, tid in top_level_classes, resolver, add)

    return sorted(findings, key=Finding.sort_key)


def _lint_type(t: TypeDef, tid: str, is_reachable: bool, top_level: bool,
               resolver: Resolver, add) -> None:
    loc = t.location
    if t.kind == "class":
        problems = []
        if "final" not in t.specifiers:
            problems.append("is not <final>")
        if "unique" in t.specifiers:
            problems.append("is <unique>")
        if t.supertypes:
            problems.append("has a superclass or interface (" + ", ".join(t.supertypes) + ")")
        if t.is_parametric:
            problems.append("is parametric")
        if problems:
            add("LNT011", tid, f"persistable class {tid} " + "; ".join(problems), loc)
    elif t.kind == "struct" and t.is_parametric:
        add("LNT011", tid, f"persistable struct {tid} is parametric", loc)

    if t.kind == "enum":
        if "open" not in t.specifiers and "closed" not in t.specifiers:
            add("LNT003", tid, f"enum {tid} does not say <open> or <closed> (closed by default "
                "according to Epic's enum page)", loc)
        if is_reachable and "open" not in t.specifiers:
            add("LNT002", tid, f"closed enum {tid} is saved: once published it can never gain, "
                "remove or reorder values. Use <open> if the list may grow.", loc)
        return

    if t.kind == "struct" and is_reachable:
        add("LNT001", tid, f"struct {tid} is saved: once published it can never change. Use a "
            "<final><persistable> class if fields may be added later.", loc)

    grows = []
    has_version = False
    for f in t.fields:
        fid = f"{tid}.{f.name}"
        if f.is_var:
            add("LNT012", fid, f"{fid} is a var field; persistable types cannot have var members",
                f.location)
        if f.type is None:
            add("LNT040", fid, f"type of {fid} is not written; not analyzed", f.location)
        else:
            state, why = resolver.persistability(f.type, t.module_path)
            if state == "no":
                add("LNT010", fid, f"{fid} has type {resolver.render(f.type, t.module_path)}: {why}",
                    f.location)
            elif state == "unknown":
                add("LNT040", fid, f"{fid}: {why}", f.location)
            if _grows(f.type, resolver, t.module_path):
                grows.append(f.name)
            if "version" in f.name.lower() and resolver.render(f.type, t.module_path) == "int":
                has_version = True
        if t.kind == "class" and f.default is None:
            add("LNT005", fid, f"{fid} has no default value", f.location)
    if grows and is_reachable:
        add("LNT030", tid, f"{tid} has fields whose size can grow ({', '.join(grows)}); each "
            "player record is limited to 256 KB. Bound them or check with FitsInPlayerMap.", loc)
    if t.kind == "class" and top_level and not has_version:
        add("LNT031", tid, f"{tid} is stored directly in a persistent variable and has no "
            "Version int field; Epic recommends one to detect data that needs updating", loc)
