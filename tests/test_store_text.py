import io
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import store_text  # noqa: E402

TEMPLATE = os.path.join(HERE, "..", "skills", "2d-store-launch", "templates", "page-copy.md")

GOOD = """# Page copy: Knight Run

## Short description

Dash through a castle that rebuilds itself every night, and keep only what you can carry.

## About this game

Each night the castle shifts. Pick a route, fight what lives there and decide what to keep.

Runs take about twenty minutes.

## Features

- 40 hand-made rooms that recombine each night
- 12 weapons with their own combos

## Tags

Roguelike, Action, Pixel Graphics, 2D, Singleplayer, Dungeon Crawler
"""


class StoreTextTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def write(self, text):
        p = os.path.join(self.tmp, "copy.md")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(text)
        return p

    def run_cli(self, *args):
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            code = store_text.main(list(args))
        return code, out.getvalue() + err.getvalue()

    def texts(self, text, stores=("steam",)):
        return [(f["level"], f["text"]) for f in store_text.check(store_text.parse(text), stores)["findings"]]

    def test_good_copy_passes(self):
        code, out = self.run_cli("check", self.write(GOOD))
        self.assertEqual(code, 0, out)
        self.assertIn("6 tags", out)

    def test_long_short_description_is_red(self):
        text = GOOD.replace("Dash through", "Dash " * 70 + "through")
        found = self.texts(text)
        self.assertTrue(any(l == "red" and "the limit developers report is 300" in t for l, t in found), found)

    def test_time_based_text_and_links(self):
        text = GOOD.replace("Dash through", "Now available! Dash through").replace(
            "Runs take", "See knightrun.com or www.example.org for more. Runs take")
        found = self.texts(text)
        reds = [t for l, t in found if l == "red"]
        self.assertTrue(any("Now available" in t for t in reds), reds)
        self.assertTrue(any("knightrun.com" in t for t in reds), reds)
        self.assertTrue(any("www.example.org" in t for t in reds), reds)

    def test_implied_address_is_red(self):
        found = self.texts(GOOD.replace("Runs take", "Visit KNIGHTRUN DOT COM. Runs take"))
        self.assertTrue(any(l == "red" and "DOT COM" in t for l, t in found), found)

    def test_markup_in_short_description_is_amber(self):
        found = self.texts(GOOD.replace("Dash through", "- **Dash** through"))
        self.assertTrue(any(l == "amber" and "plain text" in t for l, t in found), found)

    def test_tag_counts_and_repeats(self):
        few = GOOD.replace("Roguelike, Action, Pixel Graphics, 2D, Singleplayer, Dungeon Crawler", "Roguelike, Action")
        self.assertTrue(any(l == "red" and "at least 5" in t for l, t in self.texts(few)))
        many = GOOD.replace("Dungeon Crawler", ", ".join("Tag%d" % i for i in range(20)) + ", action")
        found = self.texts(many)
        self.assertTrue(any(l == "amber" and "only the top 20" in t for l, t in found), found)
        self.assertTrue(any("listed twice" in t for l, t in found), found)

    def test_tags_one_per_line(self):
        text = GOOD.split("## Tags")[0] + "## Tags\n\n- A\n- B\n- C\n- D\n- E\n"
        self.assertEqual(store_text.check(store_text.parse(text))["tags"], ["A", "B", "C", "D", "E"])

    def test_long_paragraph_is_amber(self):
        found = self.texts(GOOD.replace("Runs take about twenty minutes.", "word " * 90))
        self.assertTrue(any(l == "amber" and "90 words" in t for l, t in found), found)

    def test_the_template_is_flagged_as_unfilled(self):
        with open(TEMPLATE, encoding="utf-8") as fh:
            found = self.texts(fh.read())
        self.assertTrue(any(l == "red" and "no short description yet" in t for l, t in found), found)

    def test_itch_only_is_gentler(self):
        found = self.texts(GOOD.replace("Roguelike, Action, Pixel Graphics, 2D, Singleplayer, Dungeon Crawler", "Roguelike"),
                           stores=("itch",))
        self.assertFalse(any(l == "red" for l, t in found), found)

    def test_bad_input(self):
        self.assertEqual(self.run_cli("check", os.path.join(self.tmp, "missing.md"))[0], 3)
        self.assertEqual(self.run_cli("check", self.write("no headings here"))[0], 3)
        self.assertEqual(self.run_cli("check", self.write(GOOD), "--store", "moon")[0], 3)
        self.assertEqual(self.run_cli("lint")[0], 3)


if __name__ == "__main__":
    unittest.main()
