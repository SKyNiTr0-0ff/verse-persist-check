"""Parsing and rendering of Verse type expressions.

Only the shapes that matter for persistence are understood:

* named types, optionally qualified: ``int``, ``player_profile``,
  ``/Verse.org/Simulation/player``, ``(/Verse.org/Simulation:)player``,
  ``my_module.my_type``, and parametric applications ``my_type(int)``
* ``[]t`` (array), ``[k]v`` (map), ``?t`` (option)
* ``tuple(a, b, ...)`` and ``weak_map(k, v)``
* function types (``type{...}`` and ``a -> b``) are recognized as functions

Anything else becomes an ``unknown`` node that keeps its text, so callers can
report it as "not analyzed" instead of crashing.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, List, Optional

_IDENT_START = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_"
_IDENT_CHARS = _IDENT_START + "0123456789"


def _join_qualifier(qualifier: str, name: str) -> str:
    if not qualifier:
        return name
    if qualifier.startswith("/"):
        return qualifier.rstrip("/") + "/" + name
    return qualifier + "." + name


@dataclass
class TypeExpr:
    kind: str  # named | array | map | option | tuple | weak_map | function | unknown
    name: str = ""  # for named: the written name (last path segment kept as is)
    qualifier: str = ""  # for named: written path or module prefix, if any
    args: List["TypeExpr"] = field(default_factory=list)
    text: str = ""  # original text (normalized whitespace)

    def render(self, resolve: Optional[Callable[["TypeExpr"], str]] = None) -> str:
        """Canonical, whitespace-free rendering.

        ``resolve`` maps a named node to the string to print (for example a
        qualified id); by default the written name is printed.
        """
        k = self.kind
        if k == "named":
            base = resolve(self) if resolve else self.written_name()
            if self.args:
                return base + "(" + ",".join(a.render(resolve) for a in self.args) + ")"
            return base
        if k == "array":
            return "[]" + self.args[0].render(resolve)
        if k == "map":
            return "[" + self.args[0].render(resolve) + "]" + self.args[1].render(resolve)
        if k == "option":
            return "?" + self.args[0].render(resolve)
        if k == "tuple":
            return "tuple(" + ",".join(a.render(resolve) for a in self.args) + ")"
        if k == "weak_map":
            return "weak_map(" + ",".join(a.render(resolve) for a in self.args) + ")"
        return "".join(self.text.split())

    def written_name(self) -> str:
        return _join_qualifier(self.qualifier, self.name)

    def walk(self):
        """Yield this node and all nested nodes."""
        yield self
        for a in self.args:
            yield from a.walk()


class _TypeParser:
    def __init__(self, text: str) -> None:
        self.s = text
        self.i = 0

    def ws(self) -> None:
        while self.i < len(self.s) and self.s[self.i] in " \t\r\n":
            self.i += 1

    def peek(self, token: str) -> bool:
        self.ws()
        return self.s.startswith(token, self.i)

    def eat(self, token: str) -> bool:
        if self.peek(token):
            self.i += len(token)
            return True
        return False

    def ident(self) -> str:
        self.ws()
        start = self.i
        if self.i < len(self.s) and self.s[self.i] in _IDENT_START:
            self.i += 1
            while self.i < len(self.s) and self.s[self.i] in _IDENT_CHARS:
                self.i += 1
        return self.s[start:self.i]

    def skip_balanced(self, open_ch: str, close_ch: str) -> None:
        depth = 0
        while self.i < len(self.s):
            c = self.s[self.i]
            if c == open_ch:
                depth += 1
            elif c == close_ch:
                depth -= 1
                if depth == 0:
                    self.i += 1
                    return
            self.i += 1
        raise ValueError("unbalanced")

    def parse_type(self) -> TypeExpr:
        start = self.i
        node = self.parse_primary()
        if self.peek("->"):
            self.i += 2
            self.parse_type()
            return TypeExpr("function", text=self.s[start:self.i].strip())
        return node

    def parse_list(self, close: str) -> List[TypeExpr]:
        items: List[TypeExpr] = []
        if self.eat(close):
            return items
        while True:
            items.append(self.parse_type())
            if self.eat(","):
                continue
            if self.eat(close):
                return items
            raise ValueError("expected , or " + close)

    def parse_primary(self) -> TypeExpr:
        self.ws()
        start = self.i
        if self.eat("?"):
            inner = self.parse_type()
            return TypeExpr("option", args=[inner], text=self.s[start:self.i].strip())
        if self.eat("["):
            if self.eat("]"):
                inner = self.parse_type()
                return TypeExpr("array", args=[inner], text=self.s[start:self.i].strip())
            key = self.parse_type()
            if not self.eat("]"):
                raise ValueError("expected ]")
            value = self.parse_type()
            return TypeExpr("map", args=[key, value], text=self.s[start:self.i].strip())
        if self.peek("type{"):
            self.ws()
            self.i += 4
            self.skip_balanced("{", "}")
            return TypeExpr("function", text=self.s[start:self.i].strip())
        qualifier = ""
        if self.peek("(/"):
            # (/Path/To/Module:)name
            self.ws()
            close = self.s.find(":)", self.i)
            if close < 0:
                raise ValueError("bad qualifier")
            qualifier = self.s[self.i + 1:close]
            self.i = close + 2
        elif self.peek("/"):
            # /Path.com/Module/name
            self.ws()
            j = self.i
            while j < len(self.s) and (self.s[j] in _IDENT_CHARS or self.s[j] in "/.-@"):
                j += 1
            path = self.s[self.i:j]
            self.i = j
            if "/" not in path.strip("/"):
                raise ValueError("bad path")
            qualifier, _, last = path.rpartition("/")
            self._push_back(last)
        name = self.ident()
        if not name:
            raise ValueError("expected a type")
        # dotted module access: module.sub.type_name
        while self.peek("."):
            self.i += 1
            nxt = self.ident()
            if not nxt:
                raise ValueError("bad dotted name")
            qualifier = _join_qualifier(qualifier, name)
            name = nxt
        if name == "tuple" and self.eat("("):
            args = self.parse_list(")")
            return TypeExpr("tuple", args=args, text=self.s[start:self.i].strip())
        if name == "weak_map" and self.eat("("):
            args = self.parse_list(")")
            if len(args) != 2:
                raise ValueError("weak_map takes two types")
            return TypeExpr("weak_map", args=args, text=self.s[start:self.i].strip())
        args: List[TypeExpr] = []
        if self.peek("("):
            self.i += 1
            args = self.parse_list(")")
        return TypeExpr("named", name=name, qualifier=qualifier, args=args,
                        text=self.s[start:self.i].strip())

    def _push_back(self, last: str) -> None:
        # rewind so that ident() reads the last path segment
        self.i -= len(last)


def parse_type(text: str) -> TypeExpr:
    """Parse ``text``; never raises. Unparseable input gives an ``unknown`` node."""
    norm = " ".join(text.split())
    try:
        p = _TypeParser(norm)
        node = p.parse_type()
        p.ws()
        if p.i != len(p.s):
            return TypeExpr("unknown", text=norm)
        return node
    except (ValueError, IndexError, RecursionError):
        return TypeExpr("unknown", text=norm)
