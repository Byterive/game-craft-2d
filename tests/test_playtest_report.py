import io
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import playtest  # noqa: E402
import playtest_common as pc  # noqa: E402


def item(n, author, build, label, issue, text, source="steam", rating=None, date="2026-12-01", note=""):
    it = {"id": "%s:%d" % (source, n), "source": source, "author": author, "date": date, "build": build, "text": text,
          "rating": rating, "language": "", "playtime_hours": None, "seen_in": []}
    if label:
        it.update(label=label, issue=issue, note=note)
    return it


def sample():
    return [
        item(1, "player-aaaaaa", "0.3.0", "bug", "pause freeze", "Froze when I paused in the boss intro, Windows 11, GTX 1060", rating="negative"),
        item(2, "player-bbbbbb", "0.3.0", "bug", "pause freeze", "Pausing during the boss cutscene locks the game", date="2026-12-03"),
        item(3, "player-cccccc", "0.3.1", "bug", "pause freeze", "Still freezes on pause | on Steam Deck", date="2026-12-10"),
        item(4, "player-aaaaaa", "0.3.1", "balance", "boss 2 health", "Boss 2 takes forever"),
        item(5, "player-dddddd", "0.3.1", "praise", "forest music", "Love the forest music", rating="positive"),
        item(6, "player-eeeeee", "0.3.1", "request", "controller rebinding", "Please add controller rebinding", source="discord"),
        item(7, "player-ffffff", "0.3.1", "other", "", "When is the release?", source="itch",
             note="labelled other and request on lines L0007 and L0031; check"),
        item(8, "player-gggggg", "0.3.1", None, None, "not labelled yet", source="itch"),
    ]


class ReportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.src = os.path.join(self.tmp, "playtest", "labelled.jsonl")
        pc.write_items(self.src, sample())

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def run_cli(self, *args):
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            code = playtest.main(list(args))
        return code, out.getvalue() + err.getvalue()

    def test_report(self):
        text = playtest.render_report(pc.read_items(self.src), quotes=3, today="2026-12-31")
        self.assertIn("from 8 items (discord 1, itch 2, steam 5). 1 has no label yet.", text)
        self.assertIn("| bug | 3 | 43% |", text)
        top = text.split("## Top issues")[1].split("##")[0]
        self.assertLess(top.index("pause freeze"), top.index("boss 2 health"))
        self.assertIn("| pause freeze | bug | 3 | 3 | 0.3.0, 0.3.1 |", top)
        self.assertIn("Still freezes on pause \\| on Steam Deck", text)
        self.assertIn("## What players like", text)
        self.assertIn("| 0.3.1 | 6 | 1 | 1 | 1 | 1 | 1 | 1 | 0 |", text)
        self.assertIn("- pause freeze: 0.3.0 2, 0.3.1 1", text)
        self.assertIn("1 item got two different labels: itch:7.", text)
        self.assertIn("1 item has no label yet.", text)
        self.assertNotIn("player-gggggg", text)

    def test_tickets(self):
        text = playtest.render_tickets(pc.read_items(self.src))
        self.assertIn("## pause freeze", text)
        self.assertNotIn("## boss 2 health", text)
        self.assertIn("**Reports:** 3 from 3 players (steam)", text)
        self.assertIn("**First and last report:** 2026-12-01 to 2026-12-10", text)
        self.assertIn("GTX 1060", text)
        self.assertIn("Steam Deck", text)
        self.assertIn("Windows 11", text)
        self.assertIn("> Froze when I paused in the boss intro, Windows 11, GTX 1060 (player-aaaaaa, 0.3.0)", text)

    def test_cli_writes_both_and_refuses_inputs(self):
        report = os.path.join(self.tmp, "playtest", "report.md")
        tickets = os.path.join(self.tmp, "playtest", "bug-tickets.md")
        code, out = self.run_cli("report", self.src, "--out", report, "--tickets", tickets)
        self.assertEqual(code, 1, out)
        self.assertTrue(os.path.isfile(report) and os.path.isfile(tickets))
        self.assertEqual(self.run_cli("report", self.src, "--out", report)[0], 3)
        self.assertEqual(self.run_cli("report", self.src, "--out", self.src, "--replace")[0], 3)
        os.remove(report)
        code, _ = self.run_cli("report", self.src, "--out", report, "--tickets", tickets)
        self.assertEqual(code, 3)
        self.assertFalse(os.path.exists(report), "nothing is written when one target is refused")


if __name__ == "__main__":
    unittest.main()
