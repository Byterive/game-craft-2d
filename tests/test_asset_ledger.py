import csv
import io
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import asset_ledger as al  # noqa: E402


class LedgerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        os.makedirs(self.p("Assets/Sprites"))
        os.makedirs(self.p("Assets/Audio"))
        self.write("Assets/Sprites/knight.png", b"knight")
        self.write("Assets/Sprites/tree.png", b"tree")
        self.write("Assets/Audio/coin.wav", b"coin")
        self.write("Assets/Sprites/knight.png.meta", b"meta")
        self.ledger = self.p("asset-ledger.csv")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def p(self, rel):
        return os.path.join(self.tmp, rel)

    def write(self, rel, data):
        with open(self.p(rel), "wb") as fh:
            fh.write(data)

    def run_cli(self, *args):
        argv = list(args) + ["--ledger", self.ledger]
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            code = al.main(argv)
        return code, out.getvalue() + err.getvalue()

    def rows(self):
        with open(self.ledger, newline="") as fh:
            return list(csv.DictReader(fh))

    def log_all(self):
        self.assertEqual(self.run_cli("add", self.p("Assets/Sprites/knight.png"), "--source", "generated",
                                      "--model", "flux1-schnell-fp8.safetensors", "--prompt", "knight, side view, flat",
                                      "--seed", "42", "--today", "2026-12-28")[0], 0)
        self.assertEqual(self.run_cli("add", self.p("Assets/Sprites/tree.png"), "--source", "handmade",
                                      "--author", "Byterive")[0], 0)
        self.assertEqual(self.run_cli("add", self.p("Assets/Audio/coin.wav"), "--source", "free",
                                      "--licence", "CC0-1.0", "--licence-url", "https://example.com/cc0")[0], 0)

    def test_add_fills_licence_from_the_table(self):
        self.log_all()
        rows = {r["path"]: r for r in self.rows()}
        knight = rows["Assets/Sprites/knight.png"]
        self.assertEqual(knight["licence"], "Apache-2.0")
        self.assertEqual(knight["status"], "green")
        self.assertEqual(knight["prompt"], "knight, side view, flat")
        self.assertEqual(knight["added"], "2026-12-28")
        self.assertEqual(len(knight["sha256"]), 64)
        self.assertEqual(list(rows), sorted(rows))

    def test_clean_project_checks_clean(self):
        self.log_all()
        code, out = self.run_cli("check")
        self.assertEqual(code, 0, out)
        self.assertIn("Every asset", out)

    def test_meta_files_are_ignored_and_missing_rows_found(self):
        code, out = self.run_cli("check")
        self.assertEqual(code, 1)
        self.assertIn("knight.png: no ledger row", out)
        self.assertNotIn(".meta", out)

    def test_changed_file_and_deleted_file(self):
        self.log_all()
        self.write("Assets/Sprites/knight.png", b"knight v2")
        os.remove(self.p("Assets/Audio/coin.wav"))
        code, out = self.run_cli("check")
        self.assertEqual(code, 1)
        self.assertIn("file changed since it was logged", out)
        self.assertIn("coin.wav: in the ledger but the file is gone", out)

    def test_red_model_returns_2_and_personal_use_1(self):
        self.run_cli("add", self.p("Assets/Sprites/knight.png"), "--source", "generated", "--model", "flux1-dev.safetensors")
        self.assertEqual(self.rows()[0]["status"], "red")
        code, out = self.run_cli("check", self.p("Assets/Sprites"))
        self.assertEqual(code, 2)
        self.assertIn("don't allow commercial use", out)
        code, _ = self.run_cli("check", self.p("Assets/Sprites"), "--use", "personal")
        self.assertEqual(code, 1)

    def test_bought_without_licence_and_placeholder_are_amber(self):
        self.run_cli("add", self.p("Assets/Sprites/knight.png"), "--source", "bought")
        self.run_cli("add", self.p("Assets/Sprites/tree.png"), "--source", "placeholder")
        code, out = self.run_cli("check", self.p("Assets/Sprites"))
        self.assertEqual(code, 1)
        self.assertIn("no licence recorded", out)
        self.assertIn("replace before release", out)

    def test_unknown_model_is_amber(self):
        self.run_cli("add", self.p("Assets/Sprites/knight.png"), "--source", "generated", "--model", "my_mix.safetensors")
        code, out = self.run_cli("check", self.p("Assets/Sprites"), "--ext", "png")
        self.assertEqual(code, 1)
        self.assertIn("not in the licence table", out)

    def test_existing_row_needs_replace(self):
        self.log_all()
        code, out = self.run_cli("add", self.p("Assets/Sprites/tree.png"), "--source", "handmade")
        self.assertEqual(code, 3)
        self.assertIn("--replace", out)
        code, _ = self.run_cli("add", self.p("Assets/Sprites/tree.png"), "--source", "free", "--licence", "CC0-1.0", "--replace")
        self.assertEqual(code, 0)
        self.assertEqual({r["path"]: r for r in self.rows()}["Assets/Sprites/tree.png"]["source"], "free")
        self.assertEqual(len(self.rows()), 3)

    def test_bad_input_is_refused_without_writing(self):
        cases = [
            ("add", self.p("Assets/Sprites/knight.png"), "--source", "stolen"),
            ("add", self.p("Assets/Sprites/knight.png"), "--source", "generated"),
            ("add", self.p("Assets/none.png"), "--source", "handmade"),
            ("add", "--source", "handmade"),
            ("check", "--use", "resale"),
            ("check", self.p("NoFolder")),
            ("frobnicate",),
        ]
        for args in cases:
            with self.subTest(args=args):
                self.assertEqual(self.run_cli(*args)[0], 3)
        self.assertFalse(os.path.exists(self.ledger))

    def test_file_outside_the_ledger_folder_is_refused(self):
        outside = tempfile.mkdtemp()
        try:
            path = os.path.join(outside, "x.png")
            open(path, "wb").write(b"x")
            self.assertEqual(self.run_cli("add", path, "--source", "handmade")[0], 3)
        finally:
            shutil.rmtree(outside)

    def test_ledger_with_other_columns_is_refused(self):
        with open(self.ledger, "w") as fh:
            fh.write("file,licence\nx.png,MIT\n")
        code, out = self.run_cli("check")
        self.assertEqual(code, 3)
        self.assertIn("columns", out)

    def test_ledger_link_is_refused(self):
        self.log_all()
        real = self.p("real.csv")
        os.replace(self.ledger, real)
        try:
            os.symlink(real, self.ledger)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks not available")
        before = open(real).read()
        code, out = self.run_cli("add", self.p("Assets/Sprites/tree.png"), "--source", "handmade", "--replace")
        self.assertEqual(code, 3)
        self.assertEqual(open(real).read(), before)

    def test_json_output(self):
        code, out = self.run_cli("check", "--json")
        self.assertEqual(code, 1)
        self.assertIn('"problem"', out)


if __name__ == "__main__":
    unittest.main()
