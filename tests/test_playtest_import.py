import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import feedback_mask  # noqa: E402
import playtest  # noqa: E402
import playtest_common as pc  # noqa: E402

FIX = os.path.join(HERE, "fixtures", "feedback")


class MaskTest(unittest.TestCase):
    def setUp(self):
        self.m = feedback_mask.Masker("ab" * 32)

    def test_masks_are_stable_and_keyed(self):
        a = self.m.mask("discord", "Pat")
        self.assertRegex(a, r"^player-[0-9a-f]{6}$")
        self.assertEqual(a, self.m.mask("discord", "pat"))
        self.assertNotEqual(a, feedback_mask.Masker("cd" * 32).mask("discord", "Pat"))
        self.assertEqual(self.m.mask("itch", "unknown"), "player-unknown")

    def test_text_masking(self):
        text = ("@Pat same, mail pat@example.com or call +44 7700 900123. <@501> see "
                "https://steamcommunity.com/id/patpat/ 76561190000000001 @everyone v0.3.1 at 12:30 on 2026-12-05")
        out = self.m.text("discord", text, {"pat": "501"})
        for gone in ("Pat", "pat@example.com", "7700 900123", "patpat", "76561190000000001", "<@501>"):
            self.assertNotIn(gone, out)
        self.assertEqual(out.count("@" + self.m.mask("discord", "id:501")), 2)
        for kept in ("@everyone", "v0.3.1", "12:30", "2026-12-05", "[email]", "[number]", "[profile link]", "[steam id]"):
            self.assertIn(kept, out)

    def test_salt_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            s1 = feedback_mask.load_salt(tmp)
            self.assertEqual(feedback_mask.load_salt(tmp), s1)
            with open(os.path.join(tmp, ".mask-salt"), "w") as fh:
                fh.write("not a key")
            with self.assertRaises(ValueError):
                feedback_mask.load_salt(tmp)


class ImportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.out = os.path.join(self.tmp, "playtest", "feedback.jsonl")
        self.builds = os.path.join(self.tmp, "builds.csv")
        with open(self.builds, "w") as fh:
            fh.write("version,date\n0.3.0,2026-11-20\n0.3.1,2026-12-08\n")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def run_cli(self, *args):
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            code = playtest.main(list(args))
        return code, out.getvalue() + err.getvalue()

    def all_sources(self, *extra):
        return self.run_cli("import", "--steam", os.path.join(FIX, "steam-reviews.json"),
                            "--discord", os.path.join(FIX, "discord.json"), "--discord", os.path.join(FIX, "discord.csv"),
                            "--itch", os.path.join(FIX, "itch-comments.txt"), "--builds", self.builds,
                            "--out", self.out, *extra)

    def test_import_merges_masks_and_tags_builds(self):
        code, out = self.all_sources("--build", "0.2.9")
        self.assertEqual(code, 0, out)
        items = pc.read_items(self.out)
        self.assertEqual(len(items), 10)
        raw = open(self.out, encoding="utf-8").read()
        for name in ("pixelpat", "Pat", "quinn", "sam_plays", "rook", "76561190000000001", "pat@example.com"):
            self.assertNotIn(name, raw)
        by = {i["id"]: i for i in items}
        self.assertEqual(by["steam:190001"]["build"], "0.3.0")
        self.assertEqual(by["steam:190002"]["build"], "0.3.1")
        self.assertEqual(by["discord:3001"]["build"], "0.3.0")
        self.assertEqual(by["itch:3"]["build"], "0.2.9")
        self.assertEqual(by["discord:3002"]["text"].split()[0], "@" + by["discord:3001"]["author"])
        self.assertTrue(os.path.isfile(os.path.join(self.tmp, "playtest", ".mask-salt")))

    def test_same_player_same_text_is_kept_once(self):
        dup = os.path.join(self.tmp, "dup.csv")
        with open(dup, "w") as fh:
            fh.write("AuthorID,Author,Date,Content,Attachments,Reactions\n"
                     "501,pixelpat,2026-12-02T10:15:00+00:00,\"The game froze when I paused, during the boss intro!\",,\n")
        code, out = self.run_cli("import", "--discord", os.path.join(FIX, "discord.json"), "--discord", dup, "--out", self.out)
        items = pc.read_items(self.out)
        first = [i for i in items if i["id"] == "discord:3001"][0]
        self.assertEqual(first["seen_in"], ["discord:501-1"])
        self.assertIn("1 repeats merged", out)

    def test_existing_keeps_labels(self):
        self.all_sources()
        items = pc.read_items(self.out)
        items[0]["label"], items[0]["issue"] = "bug", "pause freeze"
        pc.write_items(self.out, items, replace_ok=True)
        second = os.path.join(self.tmp, "playtest", "feedback-2.jsonl")
        code, out = self.run_cli("import", "--steam", os.path.join(FIX, "steam-reviews.json"), "--existing", self.out,
                                 "--out", second)
        again = pc.read_items(second)
        self.assertEqual(len(again), len(items))
        self.assertEqual(again[0]["label"], "bug")
        self.assertIn("0 new", out)

    def test_refusals(self):
        self.all_sources()
        self.assertEqual(self.all_sources()[0], 3)
        code, out = self.run_cli("import", "--steam", os.path.join(FIX, "steam-reviews.json"), "--existing", self.out,
                                 "--out", self.out, "--replace")
        self.assertEqual(code, 3)
        self.assertIn("one of this run's inputs", out)
        self.assertEqual(self.run_cli("import", "--out", self.out + "2")[0], 3)
        self.assertEqual(self.run_cli("import", os.path.join(FIX, "discord.json"), "--out", self.out + "3")[0], 3)
        bad = os.path.join(self.tmp, "bad-builds.csv")
        with open(bad, "w") as fh:
            fh.write("version,date\n0.3.0,soon\n")
        self.assertEqual(self.run_cli("import", "--itch", os.path.join(FIX, "itch-comments.txt"), "--builds", bad,
                                      "--out", self.out + "4")[0], 3)

    def test_missing_builds_are_reported(self):
        code, out = self.run_cli("import", "--itch", os.path.join(FIX, "itch-comments.txt"), "--out", self.out)
        self.assertEqual(code, 1)
        self.assertIn("3 items have no build", out)


if __name__ == "__main__":
    unittest.main()
