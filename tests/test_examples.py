"""The examples double as regression tests and must stay in sync with the docs."""

import os
import unittest

from helpers import EXAMPLES, ROOT, pairs, rule_ids
from verse_persist_check.compare import compare
from verse_persist_check.lint import lint
from verse_persist_check.parser import parse_tree
from verse_persist_check.schema import build_schema, dumps, loads

EVOLUTION = os.path.join(EXAMPLES, "evolution")


def scan(*parts):
    return build_schema(parse_tree(os.path.join(EXAMPLES, *parts)))


class ExampleTests(unittest.TestCase):
    def published(self):
        with open(os.path.join(EVOLUTION, "published-v1.snapshot.json"), encoding="utf-8") as fh:
            return fh.read()

    def test_committed_snapshot_is_up_to_date(self):
        self.assertEqual(self.published(), dumps(scan("evolution", "v1").data))

    def test_v2_breaking(self):
        cur = scan("evolution", "v2-breaking")
        found = compare(loads(self.published()), cur.data, cur.locations)
        self.assertEqual(pairs(found), {
            ("CHK003", "BREAKING"), ("CHK040", "BREAKING"), ("CHK050", "BREAKING"),
            ("CHK022", "BREAKING"), ("CHK023", "BREAKING"), ("CHK021", "BREAKING"),
            ("CHK051", "SAFE"),
        })
        self.assertEqual(cur.not_analyzed, [])

    def test_v2_safe(self):
        cur = scan("evolution", "v2-safe")
        found = compare(loads(self.published()), cur.data, cur.locations)
        self.assertEqual(pairs(found), {
            ("CHK002", "SAFE"), ("CHK011", "SAFE"), ("CHK020", "SAFE"), ("CHK051", "SAFE"),
            ("CHK026", "UNKNOWN"),
        })

    def test_before_publish_lint(self):
        found = lint(scan("before-publish"))
        self.assertEqual(rule_ids(found), {
            "LNT001", "LNT002", "LNT003", "LNT004", "LNT010", "LNT011", "LNT012",
            "LNT030", "LNT031", "LNT032",
        })

    def test_rules_doc_is_generated_from_catalogue(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("gen_rules_doc", os.path.join(ROOT, "tools", "gen_rules_doc.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        with open(os.path.join(ROOT, "docs", "RULES.md"), encoding="utf-8") as fh:
            self.assertEqual(fh.read(), mod.render(), "run: python tools/gen_rules_doc.py")


if __name__ == "__main__":
    unittest.main()
