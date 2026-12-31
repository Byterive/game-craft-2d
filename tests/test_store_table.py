import copy
import io
import os
import sys
import unittest
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import store_table  # noqa: E402

MD = os.path.join(HERE, "..", "skills", "2d-store-launch", "references", "store-assets.md")


class StoreTableTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = store_table.load()

    def test_table_is_valid(self):
        self.assertEqual(store_table.validate(self.doc), [])

    def test_markdown_copy_is_current(self):
        with open(MD, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), store_table.render_markdown(self.doc),
                             "run: python3 scripts/store_table.py table > skills/2d-store-launch/references/store-assets.md")

    def test_steam_sizes_match_steamworks(self):
        want = {"header": (920, 430), "small": (462, 174), "main": (1232, 706), "vertical": (748, 896),
                "screenshot": (1920, 1080), "library_capsule": (600, 900), "library_hero": (3840, 1240),
                "library_logo": (1280, 720)}
        for aid, (w, h) in want.items():
            a = store_table.asset(self.doc, "steam", aid)
            self.assertEqual((a["width"], a["height"]), (w, h), aid)
        self.assertEqual(store_table.asset(self.doc, "steam", "screenshot")["count"], 5)
        self.assertEqual(store_table.asset(self.doc, "steam", "library_logo")["alpha"], "required")

    def test_every_entry_says_where_it_came_from(self):
        for store in self.doc["stores"].values():
            for entry in store["assets"] + store.get("text", []):
                self.assertTrue(entry["source"].startswith("https://"))
                self.assertIn(entry["basis"], ("official", "community"))

    def test_itch_figures_are_marked_community(self):
        self.assertEqual(store_table.asset(self.doc, "itch", "cover")["basis"], "community")

    def test_validate_catches_problems(self):
        bad = copy.deepcopy(self.doc)
        steam = bad["stores"]["steam"]["assets"]
        steam[0]["match"] = "roughly"
        steam[1]["id"] = steam[0]["id"]
        steam[2]["source"] = "http://example.com"
        steam[3]["checked"] = "last week"
        steam[4]["width"] = -1
        steam[8]["formats"] = ["bmp"]
        steam[9]["formats"] = ["jpg"]
        bad["stores"]["itch"]["assets"][0].pop("min_width")
        bad["stores"]["steam"]["old_sizes"][0]["was"] = "nothing"
        problems = "\n".join(store_table.validate(bad))
        for text in ("match must be", "is repeated", "https://", "checked must be a date", "positive whole number",
                     "format bmp", "formats must be [png]", "needs min_width", "old_sizes[0]"):
            self.assertIn(text, problems)
        self.assertEqual(store_table.validate({"stores": {}}), ["stores must be a non-empty object"])

    def test_cli(self):
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(store_table.main(["show", "steam"]), 0)
        self.assertIn("1280 wide or 720 tall", out.getvalue())
        with redirect_stdout(io.StringIO()):
            self.assertEqual(store_table.main(["validate"]), 0)


if __name__ == "__main__":
    unittest.main()


class ArtBriefTest(unittest.TestCase):
    def test_art_brief_lists_every_size_in_the_table(self):
        doc = store_table.load()
        path = os.path.join(HERE, "..", "skills", "2d-store-launch", "templates", "capsule-art-brief.md")
        with open(path, encoding="utf-8") as fh:
            brief = fh.read()
        for store in doc["stores"].values():
            for a in store["assets"]:
                if a["match"] == "any" or "screenshot" in a["id"]:
                    continue
                size = "%d x %d" % (a["width"], a["height"]) if a["match"] != "either" else "%d wide or %d tall" % (a["width"], a["height"])
                self.assertIn(size, brief, a["id"])
