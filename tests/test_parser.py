import os
import random
import unittest

from helpers import EXAMPLES, dedent, project
from verse_persist_check.parser import parse_sources, strip_comments
from verse_persist_check.typeexpr import parse_type


def types_by_name(p):
    return {t.name: t for t in p.types}


class CommentTests(unittest.TestCase):
    def test_line_comment_keeps_hash_in_strings(self):
        p = project('''
            thing := class<final><persistable>:
                Label:string = "a # b" # trailing comment
            ''')
        f = types_by_name(p)["thing"].fields[0]
        self.assertEqual(f.default, '"a # b"')

    def test_nested_block_comments_preserve_line_numbers(self):
        p = project('''
            <# outer <# inner #> still a comment
            thing := class<persistable>:
               nothing here #>
            thing := struct<persistable>:
                X:int = 0
            ''')
        t = types_by_name(p)["thing"]
        self.assertEqual(t.kind, "struct")
        self.assertEqual(t.location.line, 4)
        self.assertEqual(t.fields[0].location.line, 5)

    def test_indented_comment_block(self):
        p = project('''
            thing := class<final><persistable>:
                A:int = 0
                <#>
                    B:int = 0
                    C:int = 0
                D:int = 0
            ''')
        self.assertEqual([f.name for f in types_by_name(p)["thing"].fields], ["A", "D"])

    def test_strip_comments_keeps_line_count(self):
        src = "a\n<# x\ny #>\nb # c\n"
        self.assertEqual(strip_comments(src).count("\n"), src.count("\n"))


class DefinitionTests(unittest.TestCase):
    def test_indented_class(self):
        p = project('''
            using { /Verse.org/Simulation }
            profile<public> := class<final><persistable>:
                @editable Version<public>:int = 1
                var Coins:int = 0
                Items:[]string = array{}
                Owner:?agent
                GetCoins()<transacts>:int =
                    Coins
                block:
                    X := 1
            ''')
        t = types_by_name(p)["profile"]
        self.assertEqual(t.kind, "class")
        self.assertEqual(t.specifiers, ["final", "persistable"])
        self.assertEqual(t.name_specifiers, ["public"])
        names = [(f.name, f.type_text, f.default, f.is_var) for f in t.fields]
        self.assertEqual(names, [
            ("Version", "int", "1", False),
            ("Coins", "int", "0", True),
            ("Items", "[]string", "array{}", False),
            ("Owner", "?agent", None, False),
        ])
        self.assertEqual(t.fields[0].specifiers, ["public"])
        self.assertEqual(p.not_analyzed, [])

    def test_brace_class_one_line_and_multi_line(self):
        p = project('''
            a := class<final><persistable>{ X:int = 1; Y:string = "}" }
            b := struct<persistable>{
                X:int = 0
                Y:float = 0.0
            }
            ''')
        t = types_by_name(p)
        self.assertEqual([f.name for f in t["a"].fields], ["X", "Y"])
        self.assertEqual(t["a"].fields[1].default, '"}"')
        self.assertEqual([(f.name, f.location.line) for f in t["b"].fields], [("X", 3), ("Y", 4)])

    def test_enum_forms(self):
        p = project('''
            e1 := enum<persistable><open>:
                A, B
                C
            e2 := enum<persistable>{X, Y, Z}
            e3 := enum:
                One
            e4 := enum<persistable><closed>{
                P,
                Q
            }
            ''')
        t = types_by_name(p)
        self.assertEqual(t["e1"].enum_values, ["A", "B", "C"])
        self.assertEqual(t["e1"].specifiers, ["persistable", "open"])
        self.assertEqual(t["e2"].enum_values, ["X", "Y", "Z"])
        self.assertEqual(t["e3"].enum_values, ["One"])
        self.assertEqual(t["e4"].enum_values, ["P", "Q"])

    def test_supertypes_and_parametric(self):
        p = project('''
            base := class:
                X:int = 0
            child := class<persistable>(base, some_interface):
                Y:int = 0
            box(t:type) := struct<persistable>:
                Value:t
            ''')
        t = types_by_name(p)
        self.assertEqual(t["child"].supertypes, ["base", "some_interface"])
        self.assertEqual(t["box"].type_params, "t:type")
        self.assertTrue(t["box"].is_parametric)

    def test_modules_and_folders(self):
        p = parse_sources({"Save/Deep/data.verse": dedent('''
            stats := module:
                record := class<final><persistable>:
                    X:int = 0
                var Records<public>:weak_map(player, record) = map{}
                inner := module:
                    var Other:weak_map(player, int) = map{}
            var Top:weak_map(session, int) = map{}
            ''')})
        self.assertEqual(p.types[0].qualified_id, "/Save/Deep/stats/record")
        ids = [v.qualified_id for v in p.variables]
        self.assertEqual(ids, ["/Save/Deep/stats/Records", "/Save/Deep/stats/inner/Other", "/Save/Deep/Top"])
        self.assertEqual(p.variables[0].specifiers, ["public"])

    def test_multiline_defaults(self):
        p = project('''
            thing := class<final><persistable>:
                Items:[]int = array:
                    1
                    2
                Pairs:[string]int = map{
                    "a" => 1,
                    "b" => 2
                }
                After:int = 3
            ''')
        f = {x.name: x for x in types_by_name(p)["thing"].fields}
        self.assertEqual(f["Items"].default, "array: 1 2")
        self.assertEqual(f["Pairs"].default, 'map{ "a" => 1, "b" => 2 }')
        self.assertEqual(f["After"].location.line, 9)

    def test_methods_and_constants_are_not_reported(self):
        p = project('''
            MaxLevel:int = 50
            Name := "x"
            (P:player).Hello()<computes>:void = {}
            Helper(X:int):int =
                X + 1
            device := class(creative_device):
                OnBegin<override>()<suspends>:void =
                    Print("hi")
            ''')
        self.assertEqual(p.not_analyzed, [])

    def test_byte_order_mark(self):
        p = parse_sources({"x.verse": "\ufeffthing := struct<persistable>:\n    A:int = 0\n"})
        self.assertEqual(p.types[0].name, "thing")
        self.assertEqual(p.not_analyzed, [])

    def test_tabs_and_crlf(self):
        src = "thing := class<final><persistable>:\r\n\tA:int = 0\r\n\tB:int = 1\r\n"
        p = parse_sources({"x.verse": src})
        self.assertEqual([f.name for f in p.types[0].fields], ["A", "B"])
        self.assertEqual(p.types[0].module_path, [])


class NotAnalyzedTests(unittest.TestCase):
    def test_unknown_construct_is_reported_with_location(self):
        p = project('''
            thing := class<final><persistable>:
                A:int = 0
                something odd here
            ''')
        self.assertEqual(len(p.not_analyzed), 1)
        na = p.not_analyzed[0]
        self.assertEqual((na.location.file, na.location.line), ("Data/data.verse", 3))
        self.assertTrue(p.types[0].incomplete)

    def test_unsupported_definition_form(self):
        p = project("thing := class<persistable> weird\n")
        self.assertEqual(p.not_analyzed[0].reason, "class definition form not supported")

    def test_unterminated_brace(self):
        p = project("thing := struct<persistable>{ X:int = 0\n")
        self.assertIn("unterminated", p.not_analyzed[0].reason)

    def test_field_without_type(self):
        p = project('''
            thing := class<final><persistable>:
                Bonus := 5
            ''')
        self.assertEqual(p.types[0].fields[0].type, None)
        self.assertEqual(p.not_analyzed[0].reason, "field without a written type")

    def test_never_crashes_on_random_input(self):
        rng = random.Random(1234)
        vocab = ["thing", ":=", "class", "struct", "enum", "<persistable>", "<final>", "(", ")",
                 "{", "}", "[", "]", ":", "=", "var", "weak_map(player,", "int", "\"", "'",
                 "<#", "#>", "#", "<#>", "\n", "\n    ", "\t", ",", ";", "?", "->", "module",
                 "@editable", "using", "type{", "/Verse.org/", "."]
        corpus = []
        for root, _dirs, names in os.walk(EXAMPLES):
            for n in names:
                if n.endswith(".verse"):
                    with open(os.path.join(root, n), encoding="utf-8") as fh:
                        corpus.append(fh.read())
        for i in range(400):
            if i % 2 and corpus:
                text = rng.choice(corpus)
                cut = rng.randrange(len(text))
                text = text[:cut] + rng.choice(vocab) + text[cut + rng.randrange(20):]
            else:
                text = " ".join(rng.choice(vocab) for _ in range(rng.randrange(1, 60)))
            p = parse_sources({"F/f.verse": text})  # must not raise
            self.assertIsNotNone(p)


class TypeExprTests(unittest.TestCase):
    def test_render_shapes(self):
        cases = {
            "int": "int",
            "[]int": "[]int",
            "[ string ]float": "[string]float",
            "?[]item": "?[]item",
            "tuple(int, ?float)": "tuple(int,?float)",
            "weak_map(player, profile)": "weak_map(player,profile)",
            "/Verse.org/Simulation/player": "/Verse.org/Simulation/player",
            "(/Verse.org/Simulation:)player": "/Verse.org/Simulation/player",
            "stats.record": "stats.record",
            "box(int)": "box(int)",
        }
        for text, expected in cases.items():
            node = parse_type(text)
            self.assertNotEqual(node.kind, "unknown", text)
            self.assertEqual(node.render(), expected, text)

    def test_functions_and_garbage(self):
        self.assertEqual(parse_type("type{_(:int):void}").kind, "function")
        self.assertEqual(parse_type("int -> float").kind, "function")
        self.assertEqual(parse_type("[]").kind, "unknown")
        self.assertEqual(parse_type("int int").kind, "unknown")
        self.assertEqual(parse_type("").kind, "unknown")


if __name__ == "__main__":
    unittest.main()
