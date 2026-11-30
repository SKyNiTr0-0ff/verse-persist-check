import unittest

from helpers import lint_src, rule_ids

GOOD = '''
slot := enum<persistable><open>:
    Head
profile := class<final><persistable>:
    Version:int = 1
    Coins:int = 0
    Slot:?slot = false
var Profiles:weak_map(player, profile) = map{}
'''


def ids(src, **kw):
    return rule_ids(lint_src(src, **kw))


class LintRules(unittest.TestCase):
    def test_clean_project(self):
        self.assertEqual(lint_src(GOOD), [])

    def test_lnt001_struct(self):
        src = "s := struct<persistable>:\n    X:int = 0\nvar V:weak_map(player, s) = map{}\n"
        self.assertIn("LNT001", ids(src))
        self.assertNotIn("LNT004", ids(src))
        self.assertNotIn("LNT001", ids("s := struct<persistable>:\n    X:int = 0\n"))

    def test_lnt002_lnt003_closed_enum(self):
        implicit = GOOD.replace("enum<persistable><open>", "enum<persistable>")
        self.assertTrue({"LNT002", "LNT003"} <= ids(implicit))
        explicit = GOOD.replace("enum<persistable><open>", "enum<persistable><closed>")
        self.assertIn("LNT002", ids(explicit))
        self.assertNotIn("LNT003", ids(explicit))

    def test_lnt004_simple_value(self):
        self.assertIn("LNT004", ids(GOOD + "var Gold:weak_map(player, int) = map{}\n"))
        self.assertIn("LNT004", ids(GOOD + "var L:weak_map(player, []profile) = map{}\n"))
        self.assertNotIn("LNT004", ids(GOOD))

    def test_lnt005_disabled_by_default(self):
        src = GOOD.replace("    Coins:int = 0", "    Coins:int")
        self.assertNotIn("LNT005", ids(src))
        self.assertIn("LNT005", ids(src, enabled={"LNT005"}))

    def test_lnt010_non_persistable_member(self):
        for t in ("agent", "?player", "[]any", "rational", "type{_():void}", "weak_map(player, int)",
                  "plain"):
            src = GOOD.replace("    Coins:int = 0", f"    Coins:{t}") + "plain := class:\n    X:int = 0\n"
            self.assertIn("LNT010", ids(src), t)

    def test_lnt011_requirements(self):
        for spec in ("class<persistable>", "class<final><unique><persistable>",
                     "class<final><persistable>(base)"):
            self.assertIn("LNT011", ids(GOOD.replace("class<final><persistable>", spec)), spec)
        param = "box(t:type) := struct<persistable>:\n    X:int = 0\n"
        self.assertIn("LNT011", ids(param))

    def test_lnt012_var_member(self):
        self.assertIn("LNT012", ids(GOOD.replace("    Coins:int = 0", "    var Coins:int = 0")))

    def test_lnt013_non_persistable_value(self):
        self.assertIn("LNT013", ids(GOOD + "var A:weak_map(player, agent) = map{}\n"))
        plain = "plain := class:\n    X:int = 0\nvar P:weak_map(player, plain) = map{}\n"
        self.assertIn("LNT013", ids(plain))

    def test_lnt020_lnt021_limits(self):
        four_ints = "".join(f"var V{i}:weak_map(player, int) = map{{}}\n" for i in range(4))
        self.assertIn("LNT021", ids(four_ints))
        self.assertNotIn("LNT020", ids(four_ints))
        five = GOOD + four_ints
        self.assertIn("LNT020", ids(five))
        self.assertNotIn("LNT021", ids(GOOD + four_ints[: four_ints.index("var V3")]))

    def test_lnt030_dynamic_size(self):
        self.assertIn("LNT030", ids(GOOD.replace("    Coins:int = 0", "    Log:[]string = array{}")))
        self.assertIn("LNT030", ids("var Names:weak_map(player, string) = map{}\n"))
        self.assertNotIn("LNT030", ids(GOOD))

    def test_lnt031_version_field(self):
        self.assertIn("LNT031", ids(GOOD.replace("    Version:int = 1\n", "")))
        self.assertNotIn("LNT031", ids(GOOD))

    def test_lnt032_session_map(self):
        self.assertIn("LNT032", ids(GOOD + "var R:weak_map(session, int) = map{}\n"))

    def test_lnt040_unresolved(self):
        self.assertIn("LNT040", ids(GOOD.replace("    Coins:int = 0", "    Coins:from_elsewhere")))
        self.assertIn("LNT040", ids(GOOD.replace("    Coins:int = 0", "    Coins := 0")))

    def test_lnt041_duplicate(self):
        self.assertIn("LNT041", ids(GOOD + "slot := enum<persistable><open>:\n    Head\n"))

    def test_disable(self):
        src = GOOD + "var Gold:weak_map(player, int) = map{}\n"
        self.assertNotIn("LNT004", ids(src, disabled={"LNT004"}))

    def test_type_resolution_across_modules(self):
        from helpers import files
        from verse_persist_check.lint import lint
        from verse_persist_check.parser import parse_sources
        from verse_persist_check.schema import build_schema
        src = files({
            "Types/types.verse": "rec := class<final><persistable>:\n    Version:int = 1\n",
            "Save/save.verse": "var R:weak_map(player, rec) = map{}\n",
        })
        found = lint(build_schema(parse_sources(src)))
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main()
