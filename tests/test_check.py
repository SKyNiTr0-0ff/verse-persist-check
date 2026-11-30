import unittest

from helpers import diff, pairs, rule_ids

BASE = '''
slot := enum<persistable><open>:
    Head
    Chest
hue := enum<persistable><closed>:
    Red
    Green
spot := struct<persistable>:
    X:int = 0
    Y:int = 0
item := class<final><persistable>:
    Name:string = ""
    Count:int = 0
    Slot:?slot = false
    Hue:hue = hue.Red
    Tag:string
var Items:weak_map(player, item) = map{}
var Spots:weak_map(player, spot) = map{}
var Total:weak_map(player, int) = map{}
'''


def changed(*replacements):
    src = BASE
    for old, new in replacements:
        assert old in src, old
        src = src.replace(old, new, 1)
    return src


class NoChangeTests(unittest.TestCase):
    def test_identical_sources(self):
        self.assertEqual(diff(BASE, BASE), [])

    def test_comments_whitespace_and_gameplay_code_are_ignored(self):
        new = BASE.replace("    Count:int = 0", "    Count : int = 0  # how many") + '''
game := class(creative_device):
    OnBegin<override>()<suspends>:void =
        Print("changed")
'''
        self.assertEqual(diff(BASE, new), [])


class VariableRules(unittest.TestCase):
    def test_chk001_removed(self):
        self.assertIn(("CHK001", "BREAKING"), pairs(diff(BASE, changed(
            ("var Total:weak_map(player, int) = map{}\n", "")))))

    def test_chk002_added(self):
        found = diff(BASE, BASE + "var Extra:weak_map(player, item) = map{}\n")
        self.assertEqual(pairs(found), {("CHK002", "SAFE")})

    def test_chk003_value_type_changed(self):
        self.assertIn(("CHK003", "BREAKING"), pairs(diff(BASE, changed(
            ("weak_map(player, int)", "weak_map(player, float)")))))

    def test_chk003_key_changed_to_session_is_a_removal(self):
        found = diff(BASE, changed(("weak_map(player, int)", "weak_map(session, int)")))
        self.assertIn(("CHK001", "BREAKING"), pairs(found))

    def test_chk003_unresolved_type_is_uncertain(self):
        old = "var V:weak_map(player, external_a) = map{}\n"
        new = "var V:weak_map(player, external_b) = map{}\n"
        self.assertEqual(pairs(diff(old, new)), {("CHK003", "UNKNOWN")})

    def test_chk005_limit(self):
        new = BASE + "var A:weak_map(player, int) = map{}\nvar B:weak_map(player, int) = map{}\n"
        self.assertIn(("CHK005", "BREAKING"), pairs(diff(BASE, new)))

    def test_chk006_class_required_at_limit(self):
        old = "var A:weak_map(player, int) = map{}\nvar B:weak_map(player, int) = map{}\n" \
              "var C:weak_map(player, int) = map{}\n"
        new = old + "var D:weak_map(player, int) = map{}\n"
        self.assertIn(("CHK006", "BREAKING"), pairs(diff(old, new)))
        ok = old + "d := class<final><persistable>:\n    X:int = 0\nvar D:weak_map(player, d) = map{}\n"
        self.assertNotIn("CHK006", rule_ids(diff(old, ok)))


class TypeRules(unittest.TestCase):
    def test_chk010_removed_reachable_with_rename_hint(self):
        old = "a := class<final><persistable>:\n    X:int = 0\nvar V:weak_map(player, a) = map{}\n"
        new = "b := class<final><persistable>:\n    X:int = 0\nvar V:weak_map(player, b) = map{}\n"
        found = diff(old, new)
        self.assertIn(("CHK010", "BREAKING"), pairs(found))
        self.assertIn(("CHK003", "BREAKING"), pairs(found))
        chk010 = [f for f in found if f.rule.id == "CHK010"][0]
        self.assertIn("/Data/b", chk010.notes[0])

    def test_chk010_unreachable_is_unknown(self):
        old = "a := class<final><persistable>:\n    X:int = 0\n"
        self.assertEqual(pairs(diff(old, "")), {("CHK010", "UNKNOWN")})

    def test_unreachable_type_changes_are_downgraded(self):
        old = "a := struct<persistable>:\n    X:int = 0\n"
        new = "a := struct<persistable>:\n    X:int = 0\n    Y:int = 0\n"
        self.assertEqual(pairs(diff(old, new)), {("CHK040", "UNKNOWN")})

    def test_chk011_added(self):
        found = diff(BASE, BASE + "extra := class<final><persistable>:\n    X:int = 0\n")
        self.assertEqual(pairs(found), {("CHK011", "SAFE")})

    def test_chk012_kind_changed(self):
        found = diff(BASE, changed(("spot := struct<persistable>:", "spot := class<final><persistable>:")))
        self.assertIn(("CHK012", "BREAKING"), pairs(found))

    def test_chk013_persistable_removed(self):
        found = diff(BASE, changed(("spot := struct<persistable>:", "spot := struct:")))
        self.assertIn(("CHK013", "BREAKING"), pairs(found))


class ClassRules(unittest.TestCase):
    def test_chk020_field_with_default(self):
        found = diff(BASE, changed(("    Tag:string\n", "    Tag:string\n    Gems:int = 0\n")))
        self.assertEqual(pairs(found), {("CHK020", "SAFE")})

    def test_chk021_field_without_default(self):
        found = diff(BASE, changed(("    Tag:string\n", "    Tag:string\n    Gems:int\n")))
        self.assertEqual(pairs(found), {("CHK021", "BREAKING")})

    def test_chk022_field_removed(self):
        found = diff(BASE, changed(('    Name:string = ""\n', "")))
        self.assertEqual(pairs(found), {("CHK022", "BREAKING")})

    def test_rename_is_removal_plus_addition(self):
        found = diff(BASE, changed(('    Name:string = ""', '    Title:string = ""')))
        self.assertEqual(pairs(found), {("CHK022", "BREAKING"), ("CHK020", "SAFE")})

    def test_chk023_field_type_changed(self):
        found = diff(BASE, changed(("    Count:int = 0", "    Count:float = 0.0")))
        self.assertEqual(pairs(found), {("CHK023", "BREAKING")})

    def test_chk023_nested_type_renamed(self):
        found = diff(BASE, changed(("    Slot:?slot = false", "    Slot:?[]slot = false")))
        self.assertIn(("CHK023", "BREAKING"), pairs(found))

    def test_chk024_default_removed(self):
        found = diff(BASE, changed(("    Count:int = 0", "    Count:int")))
        self.assertEqual(pairs(found), {("CHK024", "BREAKING")})

    def test_chk025_default_added(self):
        found = diff(BASE, changed(("    Tag:string\n", '    Tag:string = "x"\n')))
        self.assertEqual(pairs(found), {("CHK025", "SAFE")})

    def test_chk026_default_changed(self):
        found = diff(BASE, changed(("    Count:int = 0", "    Count:int = 5")))
        self.assertEqual(pairs(found), {("CHK026", "UNKNOWN")})

    def test_chk027_reordered(self):
        found = diff(BASE, changed(('    Name:string = ""\n    Count:int = 0\n',
                                    '    Count:int = 0\n    Name:string = ""\n')))
        self.assertEqual(pairs(found), {("CHK027", "UNKNOWN")})

    def test_chk028_became_var(self):
        found = diff(BASE, changed(("    Count:int = 0", "    var Count:int = 0")))
        self.assertEqual(pairs(found), {("CHK028", "BREAKING")})

    def test_chk030_class_requirements(self):
        for new in (changed(("item := class<final><persistable>:", "item := class<persistable>:")),
                    changed(("item := class<final><persistable>:", "item := class<final><unique><persistable>:")),
                    changed(("item := class<final><persistable>:", "item := class<final><persistable>(base):"))):
            self.assertIn(("CHK030", "BREAKING"), pairs(diff(BASE, new)))

    def test_chk031_chk032_concrete(self):
        concrete = changed(("item := class<final><persistable>:", "item := class<final><concrete><persistable>:"))
        self.assertEqual(pairs(diff(BASE, concrete)), {("CHK031", "SAFE")})
        self.assertEqual(pairs(diff(concrete, BASE)), {("CHK032", "BREAKING")})

    def test_chk033_castable(self):
        castable = changed(("item := class<final><persistable>:", "item := class<final><castable><persistable>:"))
        self.assertEqual(pairs(diff(BASE, castable)), {("CHK033", "BREAKING")})

    def test_chk034_other_specifier(self):
        other = changed(("item := class<final><persistable>:", "item := class<final><computes><persistable>:"))
        self.assertEqual(pairs(diff(BASE, other)), {("CHK034", "UNKNOWN")})

    def test_access_specifier_on_name_is_ignored(self):
        self.assertEqual(diff(BASE, changed(("item := class", "item<public> := class"))), [])


class StructRules(unittest.TestCase):
    def test_chk040_added(self):
        found = diff(BASE, changed(("    Y:int = 0\n", "    Y:int = 0\n    Z:int = 0\n")))
        self.assertEqual(pairs(found), {("CHK040", "BREAKING")})

    def test_chk041_removed(self):
        found = diff(BASE, changed(("    Y:int = 0\n", "")))
        self.assertEqual(pairs(found), {("CHK041", "BREAKING")})

    def test_chk042_type_changed(self):
        found = diff(BASE, changed(("    Y:int = 0\n", "    Y:float = 0.0\n")))
        self.assertEqual(pairs(found), {("CHK042", "BREAKING")})

    def test_chk043_default_or_order(self):
        self.assertEqual(pairs(diff(BASE, changed(("    Y:int = 0\n", "    Y:int = 1\n")))),
                         {("CHK043", "UNKNOWN")})
        self.assertEqual(pairs(diff(BASE, changed(("    X:int = 0\n    Y:int = 0\n",
                                                   "    Y:int = 0\n    X:int = 0\n")))),
                         {("CHK043", "UNKNOWN")})


class EnumRules(unittest.TestCase):
    def test_chk050_closed_value_added(self):
        found = diff(BASE, changed(("    Green\n", "    Green\n    Blue\n")))
        self.assertEqual(pairs(found), {("CHK050", "BREAKING")})

    def test_chk050_default_openness_is_closed(self):
        old = "e := enum<persistable>:\n    A\nvar V:weak_map(player, e) = map{}\n"
        new = "e := enum<persistable>:\n    A\n    B\nvar V:weak_map(player, e) = map{}\n"
        self.assertEqual(pairs(diff(old, new)), {("CHK050", "BREAKING")})

    def test_chk051_open_value_added(self):
        found = diff(BASE, changed(("    Chest\n", "    Chest\n    Feet\n")))
        self.assertEqual(pairs(found), {("CHK051", "SAFE")})

    def test_chk052_value_removed(self):
        self.assertEqual(pairs(diff(BASE, changed(("    Chest\n", "")))), {("CHK052", "BREAKING")})
        self.assertEqual(pairs(diff(BASE, changed(("    Green\n", "")))), {("CHK052", "BREAKING")})

    def test_chk053_chk054_reorder(self):
        self.assertEqual(pairs(diff(BASE, changed(("    Red\n    Green\n", "    Green\n    Red\n")))),
                         {("CHK053", "BREAKING")})
        self.assertEqual(pairs(diff(BASE, changed(("    Head\n    Chest\n", "    Chest\n    Head\n")))),
                         {("CHK054", "SAFE")})

    def test_chk055_chk056_openness(self):
        self.assertEqual(pairs(diff(BASE, changed(("hue := enum<persistable><closed>:",
                                                   "hue := enum<persistable><open>:")))),
                         {("CHK055", "BREAKING")})
        self.assertEqual(pairs(diff(BASE, changed(("slot := enum<persistable><open>:",
                                                   "slot := enum<persistable><closed>:")))),
                         {("CHK056", "SAFE")})

    def test_explicit_closed_equals_default(self):
        self.assertEqual(diff(BASE, changed(("hue := enum<persistable><closed>:",
                                             "hue := enum<persistable>:"))), [])


class UncertaintyRules(unittest.TestCase):
    def test_chk090_incomplete_definition(self):
        new = changed(("    Tag:string\n", "    Tag:string\n    something we do not parse\n"))
        found = diff(BASE, new)
        self.assertEqual(pairs(found), {("CHK090", "UNKNOWN")})
        self.assertTrue(found[0].uncertain)

    def test_findings_carry_locations_and_sources(self):
        found = diff(BASE, changed(("    Count:int = 0", "    Count:float = 0.0")))
        f = found[0]
        self.assertEqual((f.location.file, f.location.line), ("Data/data.verse", 12))
        self.assertTrue(f.rule.url.startswith("https://"))


if __name__ == "__main__":
    unittest.main()
