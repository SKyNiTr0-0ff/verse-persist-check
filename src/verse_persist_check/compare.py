"""Compare two schema snapshots and classify every persistence change."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from .findings import Finding
from .model import Location
from .rules import BREAKING, RULES_BY_ID, SAFE, UNKNOWN

_UNREACHABLE_NOTE = ("The type was not reachable from any persistent variable in the baseline; "
                     "Epic's page describes the check as running on weak_map value types, so "
                     "the impact is uncertain.")
_UNRESOLVED_NOTE = ("The type refers to names the tool could not resolve in the scanned files, "
                    "so the comparison may be wrong.")


class _Ctx:
    def __init__(self, locations: Optional[Dict[str, Location]]) -> None:
        self.locations = locations or {}
        self.findings: List[Finding] = []

    def add(self, rule_id: str, subject: str, message: str, loc_keys=(), level: Optional[str] = None,
            notes=()) -> Finding:
        rule = RULES_BY_ID[rule_id]
        loc = None
        for key in loc_keys:
            if key in self.locations:
                loc = self.locations[key]
                break
        f = Finding(rule, level or rule.level, subject, message, loc, list(notes))
        self.findings.append(f)
        return f


def _fmt_default(value: Optional[str]) -> str:
    return "(none)" if value is None else value


def _signature(t: Dict[str, Any]):
    if t.get("kind") == "enum":
        return ("enum", tuple(t.get("values", [])))
    return (t.get("kind"), tuple((f.get("name"), f.get("type")) for f in t.get("fields", [])))


def compare(baseline: Dict[str, Any], current: Dict[str, Any],
            locations: Optional[Dict[str, Location]] = None) -> List[Finding]:
    """Classify the differences between ``baseline`` (published) and ``current``."""
    ctx = _Ctx(locations)
    _compare_variables(ctx, baseline, current)
    _compare_types(ctx, baseline, current)
    return sorted(ctx.findings, key=Finding.sort_key)


def _compare_variables(ctx: _Ctx, baseline: Dict[str, Any], current: Dict[str, Any]) -> None:
    bvars = {v["id"]: v for v in baseline.get("persistent_variables", [])}
    cvars = {v["id"]: v for v in current.get("persistent_variables", [])}
    for vid in sorted(set(bvars) | set(cvars)):
        b, c = bvars.get(vid), cvars.get(vid)
        if c is None:
            ctx.add("CHK001", vid, f"persistent variable {vid} was removed "
                    f"(it was weak_map({b['key']}, {b['value']}) in {b.get('file', '?')})")
        elif b is None:
            ctx.add("CHK002", vid, f"persistent variable {vid} was added: "
                    f"weak_map({c['key']}, {c['value']})", (vid,))
        elif b["key"] != c["key"] or b["value"] != c["value"]:
            f = ctx.add("CHK003", vid, f"type of {vid} changed from weak_map({b['key']}, "
                        f"{b['value']}) to weak_map({c['key']}, {c['value']})", (vid,))
            if b.get("unresolved") or c.get("unresolved"):
                f.downgrade(_UNRESOLVED_NOTE)

    player_vars = [v for v in current.get("persistent_variables", []) if v.get("key") == "player"]
    if len(player_vars) > 4:
        extra = sorted(v["id"] for v in player_vars)
        ctx.add("CHK005", "persistent variables",
                f"{len(player_vars)} weak_map variables keyed by player (limit is 4): "
                + ", ".join(extra), tuple(extra[4:]))
    elif len(player_vars) == 4:
        ctypes = {t["id"]: t for t in current.get("types", [])}
        if not any(ctypes.get(v["value"], {}).get("kind") == "class" for v in player_vars):
            ids = sorted(v["id"] for v in player_vars)
            ctx.add("CHK006", "persistent variables",
                    "four weak_map variables keyed by player and none stores a class: "
                    + ", ".join(ids), tuple(ids))


def _compare_types(ctx: _Ctx, baseline: Dict[str, Any], current: Dict[str, Any]) -> None:
    btypes = {t["id"]: t for t in baseline.get("types", [])}
    ctypes = {t["id"]: t for t in current.get("types", [])}
    added = [ctypes[i] for i in ctypes if i not in btypes]
    for tid in sorted(set(btypes) | set(ctypes)):
        b, c = btypes.get(tid), ctypes.get(tid)
        if c is None:
            if not b.get("persistable"):
                continue
            sig = _signature(b)
            similar = sorted(t["id"] for t in added if _signature(t) == sig)
            notes = [f"Looks renamed or moved to: {', '.join(similar)}."] if similar else []
            f = ctx.add("CHK010", tid, f"persistable {b['kind']} {tid} no longer exists",
                        tuple(similar), notes=notes)
            if not b.get("reachable"):
                f.downgrade(_UNREACHABLE_NOTE)
            continue
        if b is None:
            if c.get("persistable"):
                ctx.add("CHK011", tid, f"new persistable {c['kind']} {tid}", (tid,))
            continue
        if not b.get("persistable"):
            continue  # was never valid persistable data
        start = len(ctx.findings)
        _compare_type(ctx, tid, b, c)
        if not b.get("reachable"):
            for f in ctx.findings[start:]:
                f.downgrade(_UNREACHABLE_NOTE)
        if (b.get("incomplete") or c.get("incomplete")):
            ctx.add("CHK090", tid, f"{tid} contains constructs that were not analyzed; changes "
                    "inside them are not reported", (tid,))


def _compare_type(ctx: _Ctx, tid: str, b: Dict[str, Any], c: Dict[str, Any]) -> None:
    kind = b.get("kind")
    if c.get("kind") != kind:
        ctx.add("CHK012", tid, f"{tid} changed from {kind} to {c.get('kind')}", (tid,))
        return
    if not c.get("persistable"):
        ctx.add("CHK013", tid, f"{tid} no longer has the <persistable> specifier", (tid,))
        return
    if kind == "class":
        _compare_class_specifiers(ctx, tid, b, c)
        _compare_fields(ctx, tid, b, c, struct=False)
    elif kind == "struct":
        _compare_other_specifiers(ctx, tid, b, c, set())
        if c.get("parametric") and not b.get("parametric"):
            ctx.add("CHK030", tid, f"{tid} became parametric", (tid,))
        _compare_fields(ctx, tid, b, c, struct=True)
    elif kind == "enum":
        _compare_enum(ctx, tid, b, c)


def _compare_class_specifiers(ctx: _Ctx, tid: str, b: Dict[str, Any], c: Dict[str, Any]) -> None:
    bs, cs = set(b.get("specifiers", [])), set(c.get("specifiers", []))
    if "final" in bs and "final" not in cs:
        ctx.add("CHK030", tid, f"{tid} lost the <final> specifier", (tid,))
    if "unique" in cs and "unique" not in bs:
        ctx.add("CHK030", tid, f"{tid} became <unique>", (tid,))
    if c.get("supertypes") and c.get("supertypes") != b.get("supertypes"):
        ctx.add("CHK030", tid, f"{tid} now inherits from {', '.join(c['supertypes'])}", (tid,))
    if c.get("parametric") and not b.get("parametric"):
        ctx.add("CHK030", tid, f"{tid} became parametric", (tid,))
    if "concrete" in cs and "concrete" not in bs:
        ctx.add("CHK031", tid, f"{tid} became <concrete>", (tid,))
    if "concrete" in bs and "concrete" not in cs:
        ctx.add("CHK032", tid, f"{tid} lost the <concrete> specifier", (tid,))
    if ("castable" in bs) != ("castable" in cs):
        ctx.add("CHK033", tid, f"<castable> was {'added to' if 'castable' in cs else 'removed from'} "
                f"{tid}", (tid,))
    _compare_other_specifiers(ctx, tid, b, c, {"final", "unique", "concrete", "castable"})


def _compare_other_specifiers(ctx: _Ctx, tid: str, b: Dict[str, Any], c: Dict[str, Any],
                              handled: set) -> None:
    bs = set(b.get("specifiers", [])) - handled - {"open", "closed"}
    cs = set(c.get("specifiers", [])) - handled - {"open", "closed"}
    if bs != cs:
        parts = []
        if cs - bs:
            parts.append("added <" + ">, <".join(sorted(cs - bs)) + ">")
        if bs - cs:
            parts.append("removed <" + ">, <".join(sorted(bs - cs)) + ">")
        ctx.add("CHK034", tid, f"specifiers of {tid} changed: " + "; ".join(parts), (tid,))


def _compare_fields(ctx: _Ctx, tid: str, b: Dict[str, Any], c: Dict[str, Any], struct: bool) -> None:
    bf = {f["name"]: f for f in b.get("fields", [])}
    cf = {f["name"]: f for f in c.get("fields", [])}
    what = "struct" if struct else "class"
    for name in [f["name"] for f in b.get("fields", [])]:
        if name not in cf:
            key = tid + "." + name
            ctx.add("CHK041" if struct else "CHK022", key,
                    f"field {key} ({bf[name]['type']}) was removed from {what} {tid}", (tid,))
    for f in c.get("fields", []):
        name = f["name"]
        if name in bf:
            continue
        key = tid + "." + name
        if struct:
            ctx.add("CHK040", key, f"field {key}: {f['type']} was added to struct {tid}", (key, tid))
        elif f.get("default") is None:
            ctx.add("CHK021", key, f"field {key}: {f['type']} was added without a default value",
                    (key, tid))
        else:
            ctx.add("CHK020", key, f"field {key}: {f['type']} = {f['default']} was added", (key, tid))
    for name in [f["name"] for f in c.get("fields", [])]:
        if name not in bf:
            continue
        old, new = bf[name], cf[name]
        key = tid + "." + name
        if old.get("type") != new.get("type"):
            fnd = ctx.add("CHK042" if struct else "CHK023", key,
                          f"type of {key} changed from {old.get('type')} to {new.get('type')}",
                          (key, tid))
            if old.get("unresolved") or new.get("unresolved"):
                fnd.downgrade(_UNRESOLVED_NOTE)
        if new.get("var") and not old.get("var"):
            ctx.add("CHK043" if struct else "CHK028", key, f"field {key} became a var field",
                    (key, tid))
        od, nd = old.get("default"), new.get("default")
        if od != nd and old.get("type") == new.get("type"):
            if struct:
                ctx.add("CHK043", key, f"default of {key} changed from {_fmt_default(od)} to "
                        f"{_fmt_default(nd)}", (key, tid))
            elif od is None:
                ctx.add("CHK025", key, f"field {key} gained the default value {nd}", (key, tid))
            elif nd is None:
                ctx.add("CHK024", key, f"field {key} lost its default value {od}", (key, tid))
            else:
                ctx.add("CHK026", key, f"default of {key} changed from {od} to {nd}", (key, tid))
    common_b = [f["name"] for f in b.get("fields", []) if f["name"] in cf]
    common_c = [f["name"] for f in c.get("fields", []) if f["name"] in bf]
    if common_b != common_c:
        ctx.add("CHK043" if struct else "CHK027", tid,
                f"fields of {tid} were reordered: {', '.join(common_b)} -> {', '.join(common_c)}",
                (tid,))


def _compare_enum(ctx: _Ctx, tid: str, b: Dict[str, Any], c: Dict[str, Any]) -> None:
    b_open, c_open = bool(b.get("open")), bool(c.get("open"))
    if not b_open and c_open:
        ctx.add("CHK055", tid, f"enum {tid} changed from closed to open", (tid,))
    if b_open and not c_open:
        ctx.add("CHK056", tid, f"enum {tid} changed from open to closed", (tid,))
    bv, cv = list(b.get("values", [])), list(c.get("values", []))
    for v in bv:
        if v not in cv:
            ctx.add("CHK052", f"{tid}.{v}", f"value {v} was removed from enum {tid}", (tid,))
    for v in cv:
        if v not in bv:
            ctx.add("CHK051" if b_open else "CHK050", f"{tid}.{v}",
                    f"value {v} was added to {'open' if b_open else 'closed'} enum {tid}", (tid,))
    common_b = [v for v in bv if v in cv]
    common_c = [v for v in cv if v in bv]
    if common_b != common_c:
        ctx.add("CHK054" if b_open else "CHK053", tid,
                f"values of {tid} were reordered: {', '.join(common_b)} -> {', '.join(common_c)}",
                (tid,))


__all__ = ["compare", "BREAKING", "SAFE", "UNKNOWN"]
