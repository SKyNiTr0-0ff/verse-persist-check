import json
import unittest

from helpers import files, schema
from verse_persist_check import SNAPSHOT_FORMAT_VERSION
from verse_persist_check.parser import parse_sources
from verse_persist_check.schema import SnapshotError, build_schema, dumps, loads

SOURCES = files({
    "Save/data.verse": '''
        rec := class<final><persistable>:
            Version:int = 1
            Items:[]entry = array{}
            Mood:mood = mood.Calm
        var Records:weak_map(player, rec) = map{}
        var Names:weak_map(player, alias_list) = map{}
        alias_list := []string
        ''',
    "Save/more.verse": '''
        entry := struct<persistable>:
            Id:string = ""
        unused := class<final><persistable>:
            X:int = 0
        helper := class:
            Y:int = 0
        ''',
    "Shared/mood.verse": '''
        mood := enum<persistable><open>:
            Calm
            Angry
        ''',
})


def snap_text(mapping):
    return dumps(build_schema(parse_sources(mapping)).data)


class SnapshotTests(unittest.TestCase):
    def test_deterministic_and_order_independent(self):
        a = snap_text(SOURCES)
        b = snap_text(dict(reversed(list(SOURCES.items()))))
        self.assertEqual(a, b)
        self.assertEqual(a, snap_text(SOURCES))
        self.assertTrue(a.endswith("\n"))

    def test_content(self):
        data = json.loads(snap_text(SOURCES))
        self.assertEqual(data["format_version"], SNAPSHOT_FORMAT_VERSION)
        self.assertEqual([v["id"] for v in data["persistent_variables"]], ["/Save/Names", "/Save/Records"])
        names = data["persistent_variables"][0]
        self.assertEqual(names["value"], "[]string")  # alias resolved
        types = {t["id"]: t for t in data["types"]}
        self.assertEqual(sorted(types), ["/Save/entry", "/Save/rec", "/Save/unused", "/Shared/mood"])
        self.assertTrue(types["/Shared/mood"]["reachable"])
        self.assertFalse(types["/Save/unused"]["reachable"])
        rec = types["/Save/rec"]
        self.assertEqual([(f["name"], f["type"]) for f in rec["fields"]],
                         [("Version", "int"), ("Items", "[]/Save/entry"), ("Mood", "/Shared/mood")])
        self.assertNotIn("line", json.dumps(data))  # line numbers would churn the lockfile

    def test_formatting_changes_do_not_change_snapshot(self):
        changed = dict(SOURCES)
        changed["Save/more.verse"] = "# a new comment\n\n" + SOURCES["Save/more.verse"].replace(
            'Id:string = ""', 'Id : string = ""   # comment')
        self.assertEqual(snap_text(SOURCES), snap_text(changed))

    def test_unresolved_names_are_recorded(self):
        data = schema("r := class<final><persistable>:\n    X:mystery = mystery{}\n"
                      "var V:weak_map(player, r) = map{}\n").data
        self.assertEqual(data["types"][0]["fields"][0]["unresolved"], ["mystery"])

    def test_loads_validation(self):
        good = snap_text(SOURCES)
        self.assertEqual(loads(good)["format_version"], SNAPSHOT_FORMAT_VERSION)
        with self.assertRaises(SnapshotError):
            loads("{not json")
        with self.assertRaises(SnapshotError):
            loads(json.dumps({"format": "other"}))
        bad_version = json.loads(good)
        bad_version["format_version"] = 999
        with self.assertRaises(SnapshotError):
            loads(json.dumps(bad_version))


if __name__ == "__main__":
    unittest.main()
