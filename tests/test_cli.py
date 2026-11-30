import json
import os
import shutil
import subprocess
import tempfile
import unittest

from helpers import EXAMPLES, ROOT, run_cli

V1 = os.path.join(EXAMPLES, "evolution", "v1")
V2_BREAKING = os.path.join(EXAMPLES, "evolution", "v2-breaking")
V2_SAFE = os.path.join(EXAMPLES, "evolution", "v2-safe")
PUBLISHED = os.path.join(EXAMPLES, "evolution", "published-v1.snapshot.json")
BEFORE = os.path.join(EXAMPLES, "before-publish")


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.cwd = os.getcwd()
        self.addCleanup(os.chdir, self.cwd)

    def test_snapshot_writes_file(self):
        out = os.path.join(self.tmp, "snap.json")
        code, _stdout, err = run_cli(["snapshot", V1, "-o", out])
        self.assertEqual(code, 0)
        self.assertIn("2 persistent variable(s)", err)
        with open(out, encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["format"], "verse-persist-check-snapshot")

    def test_snapshot_stdout(self):
        code, stdout, _ = run_cli(["snapshot", V1, "-o", "-"])
        self.assertEqual(code, 0)
        self.assertIn('"persistent_variables"', stdout)

    def test_check_exit_codes(self):
        self.assertEqual(run_cli(["check", V2_BREAKING, "--snapshot", PUBLISHED])[0], 1)
        self.assertEqual(run_cli(["check", V2_SAFE, "--snapshot", PUBLISHED])[0], 0)
        self.assertEqual(run_cli(["check", V2_SAFE, "--snapshot", PUBLISHED, "--fail-on", "unknown"])[0], 1)
        self.assertEqual(run_cli(["check", V2_BREAKING, "--snapshot", PUBLISHED, "--fail-on", "never"])[0], 0)

    def test_check_input_errors_exit_2(self):
        missing = os.path.join(self.tmp, "missing.json")
        code, _, err = run_cli(["check", V1, "--snapshot", missing])
        self.assertEqual(code, 2)
        self.assertIn("snapshot not found", err)
        bad = os.path.join(self.tmp, "bad.json")
        with open(bad, "w") as fh:
            fh.write("{")
        self.assertEqual(run_cli(["check", V1, "--snapshot", bad])[0], 2)
        self.assertEqual(run_cli(["check", os.path.join(self.tmp, "nope"), "--snapshot", PUBLISHED])[0], 2)
        self.assertEqual(run_cli(["check", V1, "--snapshot", PUBLISHED, "--disable", "NOPE1"])[0], 2)
        self.assertEqual(run_cli(["check", V1, "--snapshot", PUBLISHED, "--disable", "LNT001"])[0], 2)
        self.assertEqual(run_cli(["check", V1, "--format", "xml"])[0], 2)
        self.assertEqual(run_cli([])[0], 2)

    def test_check_two_snapshots(self):
        current = os.path.join(self.tmp, "v2.json")
        run_cli(["snapshot", V2_BREAKING, "-o", current])
        code, stdout, _ = run_cli(["check", "--snapshot", PUBLISHED, "--current-snapshot", current,
                                   "--format", "json"])
        self.assertEqual(code, 1)
        data = json.loads(stdout)
        self.assertEqual(data["summary"]["breaking"], 6)

    def test_check_json_and_github(self):
        code, stdout, _ = run_cli(["check", V2_BREAKING, "--snapshot", PUBLISHED, "--format", "json"])
        data = json.loads(stdout)
        self.assertEqual(code, 1)
        self.assertIn("not affiliated with Epic Games", data["disclaimer"])
        f = data["findings"][0]
        for key in ("rule", "level", "message", "file", "line", "confidence", "sources"):
            self.assertIn(key, f)
        code, stdout, _ = run_cli(["check", V2_BREAKING, "--snapshot", PUBLISHED, "--format", "github",
                                   "--path-prefix", "Content"])
        lines = stdout.splitlines()
        self.assertTrue(lines[0].startswith("::error file=Content/Progress/player_data.verse,line="))
        self.assertTrue(any(l.startswith("::notice ") for l in lines))

    def test_disable_and_hide_safe(self):
        code, stdout, _ = run_cli(["check", V2_BREAKING, "--snapshot", PUBLISHED, "--format", "json",
                                   "--disable", "CHK003,CHK040,CHK050,CHK022,CHK023,CHK021", "--hide-safe"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(stdout)["findings"], [])

    def test_text_output_plain_without_tty_and_colored_when_forced(self):
        _, plain, _ = run_cli(["check", V2_BREAKING, "--snapshot", PUBLISHED])
        self.assertNotIn("\x1b[", plain)
        self.assertIn("BREAKING", plain)
        self.assertIn("docs: https://", plain)
        _, colored, _ = run_cli(["check", V2_BREAKING, "--snapshot", PUBLISHED, "--color", "always"])
        self.assertIn("\x1b[1;31m", colored)

    def test_no_absolute_paths_in_output(self):
        os.chdir(self.tmp)  # the scanned folder is outside the current directory
        for args in (["check", V2_BREAKING, "--snapshot", PUBLISHED],
                     ["check", V2_BREAKING, "--snapshot", PUBLISHED, "--format", "json"],
                     ["check", V2_BREAKING, "--snapshot", PUBLISHED, "--format", "github"],
                     ["lint", BEFORE, "--format", "json"]):
            _, stdout, stderr = run_cli(args)
            self.assertNotIn(ROOT, stdout + stderr)
            self.assertNotIn(os.path.sep + "examples", stdout)
        code, _, stderr = run_cli(["check", V1, "--snapshot", os.path.join(self.tmp, "x.json")])
        self.assertEqual(code, 2)
        self.assertNotIn(ROOT, stderr)
        self.assertNotIn(self.tmp, stderr)
        os.chdir(ROOT)
        _, stdout, _ = run_cli(["check", os.path.relpath(V2_BREAKING), "--snapshot", PUBLISHED])
        self.assertIn("at examples/evolution/v2-breaking/Progress/player_data.verse:", stdout)

    def test_lint_exit_codes_and_enable(self):
        self.assertEqual(run_cli(["lint", BEFORE])[0], 1)
        self.assertEqual(run_cli(["lint", BEFORE, "--fail-on", "never"])[0], 0)
        self.assertEqual(run_cli(["lint", V1])[0], 0)
        self.assertEqual(run_cli(["lint", V1, "--fail-on", "warning"])[0], 1)
        _, stdout, _ = run_cli(["lint", V1, "--enable", "LNT005", "--format", "json"])
        self.assertNotIn("LNT005", stdout)  # every field in v1 has a default
        self.assertEqual(run_cli(["lint", V1, "--enable", "CHK001"])[0], 2)

    def test_rules_command(self):
        code, stdout, _ = run_cli(["rules", "--format", "json"])
        self.assertEqual(code, 0)
        data = json.loads(stdout)
        self.assertEqual(data["docs_fetched"], "2026-11-30")
        self.assertTrue(all(r["confidence"] in ("high", "medium", "low") for r in data["rules"]))
        code, stdout, _ = run_cli(["rules"])
        self.assertIn("CHK021", stdout)

    @unittest.skipUnless(shutil.which("git"), "git not available")
    def test_git_revisions(self):
        repo = os.path.join(self.tmp, "repo")
        proj = os.path.join(repo, "island")
        shutil.copytree(V1, proj)

        def git(*args):
            subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                           cwd=repo, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        git("init", "-q")
        git("add", ".")
        git("commit", "-q", "-m", "v1")
        git("tag", "published")
        shutil.rmtree(proj)
        shutil.copytree(V2_BREAKING, proj)
        code, stdout, _ = run_cli(["check", proj, "--base-rev", "published", "--format", "json"])
        self.assertEqual(code, 1, stdout)
        self.assertEqual(json.loads(stdout)["summary"]["breaking"], 6)
        git("add", ".")
        git("commit", "-q", "-m", "v2")
        code, stdout, _ = run_cli(["check", proj, "--base-rev", "published", "--head-rev", "HEAD",
                                   "--format", "json"])
        self.assertEqual(json.loads(stdout)["summary"]["breaking"], 6)
        self.assertEqual(run_cli(["check", proj, "--base-rev", "no-such-rev"])[0], 2)


if __name__ == "__main__":
    unittest.main()
