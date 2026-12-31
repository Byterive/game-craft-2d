import io
import os
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import feedback_read as fr  # noqa: E402
import playtest  # noqa: E402

FIX = os.path.join(HERE, "fixtures", "feedback")


def fx(name):
    return os.path.join(FIX, name)


class ReadersTest(unittest.TestCase):
    def test_steam_json(self):
        items = fr.read(fx("steam-reviews.json"), "steam")
        self.assertEqual(len(items), 3)
        first = items[0]
        self.assertEqual(first["id"], "steam:190001")
        self.assertEqual(first["date"], "2026-12-02")
        self.assertEqual(first["rating"], "positive")
        self.assertEqual(first["playtime_hours"], 3.1)
        self.assertEqual(items[1]["rating"], "negative")

    def test_steam_response_wrapper_and_pages(self):
        import json
        import tempfile
        with open(fx("steam-reviews.json"), encoding="utf-8") as fh:
            page = json.load(fh)
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "r.json")
            with open(p, "w", encoding="utf-8") as fh:
                json.dump([{"response": page}, page], fh)
            self.assertEqual(len(fr.read(p, "steam")), 6)
            with open(p, "w", encoding="utf-8") as fh:
                json.dump({"nothing": []}, fh)
            with self.assertRaises(fr.ReadError):
                fr.read(p, "steam")

    def test_discord_json_skips_bots_and_joins(self):
        items = fr.read(fx("discord.json"), "discord")
        self.assertEqual([i["id"] for i in items], ["discord:3001", "discord:3002"])
        self.assertEqual(items[0]["author"], "Pat")
        self.assertEqual(items[0]["author_id"], "501")
        self.assertIn("[attachment: freeze.png]", items[0]["text"])
        self.assertEqual(items[0]["date"], "2026-12-02")

    def test_discord_csv(self):
        items = fr.read(fx("discord.csv"), "discord")
        self.assertEqual(len(items), 2)
        self.assertEqual(items[1]["date"], "2026-12-12")
        self.assertTrue(items[1]["text"].endswith("[attachment]"))

    def test_itch_pasted_text(self):
        items = fr.read(fx("itch-comments.txt"), "itch")
        self.assertEqual([i["author"] for i in items], ["sam_plays", "rook", "unknown"])
        self.assertEqual(items[1]["date"], "2026-12-06")
        self.assertEqual(items[1]["text"], "Crashed twice on the ice level.\nWindows 11, GTX 1060.")
        self.assertEqual(items[2]["text"], "Just a comment with no name on it, pasted from the page.")

    def test_itch_first_line_that_is_part_of_the_comment(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "c.txt")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write("Great game!\nLoved the music.\n\nThe boss - way too hard\nfor a first level\n\n"
                         "kit_fox\nNice art\n\nAna B \u2014 3 days ago\nToo short\n")
            items = fr.read(p, "itch")
            self.assertEqual([i["author"] for i in items], ["unknown", "unknown", "kit_fox", "Ana B"])
            self.assertEqual(items[0]["text"], "Great game!\nLoved the music.")
            self.assertEqual(items[1]["text"], "The boss - way too hard\nfor a first level")

    def test_any_csv_with_a_map(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "form.csv")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write("Row,Name,When,Comment,Liked\n7,Ana,2026-12-01,Too dark in caves,no\n8,Bo,,,yes\n")
            items = fr.read(p, "csv", {"text": "Comment", "author": "Name", "date": "When", "id": "Row", "rating": "Liked"})
            self.assertEqual(items, [{"id": "csv:7", "source": "csv", "author": "Ana", "date": "2026-12-01",
                                      "text": "Too dark in caves", "rating": "negative", "language": "", "playtime_hours": None}])
            with self.assertRaises(fr.ReadError):
                fr.read(p, "csv", {"text": "Missing"})

    def test_cli_read(self):
        with redirect_stdout(io.StringIO()) as out:
            code = playtest.main(["read", fx("steam-reviews.json"), "--from", "steam"])
        self.assertEqual(code, 0)
        self.assertIn("3 items, 3 with a date", out.getvalue())
        self.assertNotIn("76561190000000001", out.getvalue())
        with redirect_stdout(io.StringIO()):
            self.assertEqual(playtest.main(["read", fx("itch-comments.txt"), "--from", "itch"]), 1)
        with redirect_stderr(io.StringIO()):
            self.assertEqual(playtest.main(["read", fx("discord.json"), "--from", "reddit"]), 3)
            self.assertEqual(playtest.main(["read", fx("discord.json")]), 3)
            self.assertEqual(playtest.main(["read", fx("discord.json"), "--from", "csv", "--map", "colour=x"]), 3)
            self.assertEqual(playtest.main(["dance"]), 3)


if __name__ == "__main__":
    unittest.main()
