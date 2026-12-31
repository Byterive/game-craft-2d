import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import loc_check  # noqa: E402
import loc_common  # noqa: E402
from test_loc_common import make_unity_project  # noqa: E402

GLOSSARY = os.path.join(HERE, "..", "skills", "2d-localise", "templates", "glossary.csv")
HEADER = ["Key", "Id", "English(en)", "German(de)", "French(fr)", "Shared Comments"]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        make_unity_project(self.tmp)
        self.csv = os.path.join(self.tmp, "localisation", "strings.csv")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def table(self, rows, header=HEADER):
        loc_common.write_csv(self.csv, header, rows, replace_ok=True)
        return self.csv

    def run_cli(self, *args):
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            code = loc_check.main(list(args))
        return code, out.getvalue() + err.getvalue()

    def findings(self, *args):
        code, out = self.run_cli(*(list(args) + ["--json"]))
        return code, json.loads(out.split("\nResult")[0])["findings"] if out.strip().startswith("{") else out


class TermsTest(Base):
    def rows(self):
        return [
            {"Key": "hud.lives", "English(en)": "Lives: {0}", "German(de)": "Leben: {0}", "French(fr)": "Vies :"},
            {"Key": "hud.score", "English(en)": "Score: %d", "German(de)": "Punkte: %s"},
            {"Key": "menu.bold", "English(en)": "<b>Play</b>", "German(de)": "Spielen", "French(fr)": "<b>Jouer</b>"},
            {"Key": "menu.mana", "English(en)": "Not enough Mana", "German(de)": "Nicht genug Magie"},
            {"Key": "menu.studio", "English(en)": "A Byterive game", "German(de)": "Ein Spiel von Byte Rive"},
            {"Key": "menu.check", "English(en)": "Checkpoint reached", "French(fr)": "point de contrôle atteint"},
            {"Key": "a.quit", "English(en)": "Quit", "German(de)": "Beenden"},
            {"Key": "b.quit", "English(en)": "Quit", "German(de)": "Verlassen"},
            {"Key": "c.options", "English(en)": "Options menu", "German(de)": "Options menu"},
            {"Key": "d.lines", "English(en)": "One\nTwo", "German(de)": "Eins Zwei"},
            {"Key": "e.percent", "English(en)": "100% sure", "German(de)": "100 % sicher"},
        ]

    def test_findings(self):
        code, found = self.findings("terms", self.table(self.rows()), "--glossary", GLOSSARY)
        self.assertEqual(code, 2)
        by = {}
        for f in found:
            by.setdefault((f["key"], f["column"]), []).append((f["level"], f["text"]))
        self.assertIn(("red", "missing {0}, which the English has"), by[("hud.lives", "French(fr)")])
        self.assertIn(("red", "missing %d, which the English has"), by[("hud.score", "German(de)")])
        self.assertIn(("red", "has %s, which the English doesn't"), by[("hud.score", "German(de)")])
        self.assertIn(("amber", "rich text tags differ from the English"), by[("menu.bold", "German(de)")])
        self.assertIn(("amber", 'the glossary says "Mana" is "Mana"'), by[("menu.mana", "German(de)")])
        self.assertIn(("amber", 'the glossary says keep "Byterive" as it is'), by[("menu.studio", "German(de)")])
        self.assertNotIn(("menu.check", "French(fr)"), by)
        self.assertTrue(any("translated 2 ways" in t for l, t in by[("a.quit, b.quit", "German(de)")]))
        self.assertIn(("amber", "same as the English; is it translated?"), by[("c.options", "German(de)")])
        self.assertIn(("amber", "0 line breaks, the English has 1"), by[("d.lines", "German(de)")])
        self.assertNotIn(("e.percent", "German(de)"), by)
        self.assertTrue(any(f["level"] == "note" and "have no translation yet" in f["text"] for f in found))

    def test_clean_table_is_green(self):
        rows = [{"Key": "a", "English(en)": "Lives: {0}", "German(de)": "Leben: {0}", "French(fr)": "Vies : {0}"}]
        code, out = self.run_cli("terms", self.table(rows))
        self.assertEqual(code, 0, out)

    def test_report_file_and_refusals(self):
        path = self.table(self.rows())
        report = os.path.join(self.tmp, "localisation", "terms.md")
        code, out = self.run_cli("terms", path, "--glossary", GLOSSARY, "--report", report)
        self.assertEqual(code, 2, out)
        with open(report, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("## Fix", text)
        self.assertIn("| hud.lives | French(fr) | missing {0}, which the English has |", text)
        self.assertEqual(self.run_cli("terms", path, "--report", report)[0], 3)
        self.assertEqual(self.run_cli("terms", path, "--report", path, "--replace")[0], 3)
        self.assertEqual(self.run_cli("terms", path, "--report", os.path.join(self.tmp, "Assets", "r.md"))[0], 3)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "Assets", "r.md")))

    def test_bad_input(self):
        path = self.table([{"Key": "a", "English(en)": "x"}], header=["Key", "English(en)"])
        self.assertEqual(self.run_cli("terms", path, "--source", "fr")[0], 3)
        self.assertEqual(self.run_cli("terms")[0], 3)
        self.assertEqual(self.run_cli("terms", path, "--bogus")[0], 3)
        code, out = self.run_cli("terms", path)
        self.assertIn("no language columns", out)


if __name__ == "__main__":
    unittest.main()


class LengthTest(Base):
    HEAD = ["Key", "Id", "English(en)", "German(de)", "Japanese(ja)", "Arabic(ar)", "Hebrew(he)"]

    def rows(self):
        return [
            {"Key": "menu.play", "English(en)": "Play", "German(de)": "Spielen", "Japanese(ja)": "\u30d7\u30ec\u30a4\u3059\u308b",
             "Arabic(ar)": "\u0627\u0644\u0639\u0628", "Hebrew(he)": "Play"},
            {"Key": "menu.options", "English(en)": "Options", "German(de)": "Einstellungsm\u00f6glichkeiten des Spiels"},
            {"Key": "menu.quit", "English(en)": "Quit the game now"},
        ]

    def widths(self, rows):
        path = os.path.join(self.tmp, "localisation", "widths.csv")
        loc_common.write_csv(path, ["Key", "max"], rows, replace_ok=True)
        return path

    def test_without_widths(self):
        code, found = self.findings("length", self.table(self.rows(), header=self.HEAD))
        self.assertEqual(code, 1)
        texts = [(f["key"], f["column"], f["level"], f["text"]) for f in found]
        self.assertTrue(any(k == "menu.options" and c == "German(de)" and l == "amber" and "longer than the 21 expected" in t
                            for k, c, l, t in texts), texts)
        self.assertFalse(any(k == "menu.play" and c == "German(de)" for k, c, l, t in texts))
        self.assertTrue(any(k == "menu.play" and c == "Hebrew(he)" and "no Hebrew letters" in t for k, c, l, t in texts))
        self.assertTrue(any(c == "Arabic(ar)" and "does not shape them" in t for k, c, l, t in texts))
        self.assertTrue(any(c == "Hebrew(he)" and "right to left" in t and "shape" not in t for k, c, l, t in texts))
        self.assertTrue(any("2 short strings" in t for k, c, l, t in texts))

    def test_with_widths(self):
        widths = self.widths([{"Key": "menu.play", "max": "8"}, {"Key": "menu.quit", "max": "20"}, {"Key": "gone", "max": "5"}])
        code, found = self.findings("length", self.table(self.rows(), header=self.HEAD), "--widths", widths)
        self.assertEqual(code, 2)
        texts = [(f["key"], f["column"], f["level"], f["text"]) for f in found]
        self.assertIn(("menu.play", "Japanese(ja)", "red", "10 characters wide; the box holds 8"), texts)
        self.assertFalse(any(k == "menu.play" and c == "German(de)" for k, c, l, t in texts))
        self.assertTrue(any(k == "menu.quit" and c == "German(de)" and "may grow to 34, past the box of 20" in t for k, c, l, t in texts))
        self.assertTrue(any(k == "gone" and "not in the string table" in t for k, c, l, t in texts))

    def test_bad_widths_file(self):
        bad = self.widths([{"Key": "menu.play", "max": "wide"}])
        self.assertEqual(self.run_cli("length", self.table(self.rows(), header=self.HEAD), "--widths", bad)[0], 3)
