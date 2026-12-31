import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import playtest_common as pc  # noqa: E402
import safe_write  # noqa: E402

LABELS_MD = os.path.join(HERE, "..", "skills", "2d-playtest", "references", "labels.md")


class PlaytestCommonTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def item(self, **kw):
        it = {"id": "steam:1", "source": "steam", "author": "player-abc123", "text": "Crashes on boss", "date": "2026-12-01"}
        it.update(kw)
        return it

    def test_round_trip(self):
        path = os.path.join(self.tmp, "playtest", "feedback.jsonl")
        pc.write_items(path, [self.item(), self.item(id="discord:2", source="discord", text="Gr\u00fc\u00dfe")])
        items = pc.read_items(path)
        self.assertEqual([i["id"] for i in items], ["steam:1", "discord:2"])
        self.assertEqual(items[1]["text"], "Gr\u00fc\u00dfe")
        with self.assertRaises(safe_write.RefusedWrite):
            pc.write_items(path, [])

    def test_validation(self):
        self.assertEqual(pc.validate_item(self.item()), [])
        problems = " ".join(pc.validate_item(self.item(source="reddit", date="Dec 1", rating="meh", label="hype", colour=1)))
        for text in ("source must be", "date must", "rating must", "label must", "unknown field colour"):
            self.assertIn(text, problems)
        self.assertIn("has no text", " ".join(pc.validate_item(self.item(text=""))))

    def test_read_rejects_bad_lines(self):
        path = os.path.join(self.tmp, "bad.jsonl")
        with open(path, "w") as fh:
            fh.write("{not json\n")
        with self.assertRaises(pc.FeedbackError):
            pc.read_items(path)

    def test_every_label_is_explained(self):
        with open(LABELS_MD, encoding="utf-8") as fh:
            text = fh.read()
        for label in pc.LABELS:
            self.assertIn("| `%s` |" % label, text)


if __name__ == "__main__":
    unittest.main()
