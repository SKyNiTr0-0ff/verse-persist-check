"""The Finding type shared by ``check`` and ``lint``."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .model import Location
from .rules import BREAKING, ERROR, INFO, SAFE, UNKNOWN, WARNING, Rule

LEVEL_ORDER = {BREAKING: 0, ERROR: 0, UNKNOWN: 1, WARNING: 1, SAFE: 2, INFO: 2}


@dataclass
class Finding:
    rule: Rule
    level: str
    subject: str
    message: str
    location: Optional[Location] = None
    notes: List[str] = field(default_factory=list)

    @property
    def uncertain(self) -> bool:
        return self.level == UNKNOWN or self.rule.confidence == "low"

    def downgrade(self, note: str) -> "Finding":
        """Turn a BREAKING verdict into UNKNOWN, recording why."""
        if self.level == BREAKING:
            self.level = UNKNOWN
        if note not in self.notes:
            self.notes.append(note)
        return self

    def sort_key(self):
        loc = self.location
        return (LEVEL_ORDER.get(self.level, 9), self.subject, self.rule.id,
                loc.file if loc else "", loc.line if loc else 0, self.message)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "rule": self.rule.id,
            "name": self.rule.name,
            "level": self.level,
            "subject": self.subject,
            "message": self.message,
            "file": self.location.file if self.location else None,
            "line": self.location.line if self.location else None,
            "confidence": self.rule.confidence,
            "uncertain": self.uncertain,
            "rule_statement": self.rule.doc_statement,
            "sources": [{"title": s.title, "url": s.url} for s in self.rule.sources],
            "notes": list(self.notes),
        }
