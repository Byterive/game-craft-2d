import copy
import io
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import loc_check  # noqa: E402
import loc_common  # noqa: E402
import safe_write  # noqa: E402

MD = os.path.join(HERE, "..", "skills", "2d-localise", "references", "locales.md")


def make_unity_project(root):
    os.makedirs(os.path.join(root, "ProjectSettings"))
    os.makedirs(os.path.join(root, "Assets", "Scenes"))
    with open(os.path.join(root, "ProjectSettings", "ProjectVersion.txt"), "w") as fh:
        fh.write("m_EditorVersion: 2022.3.40f1\n")


class LocaleTableTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = loc_common.load_locales()

    def test_table_is_valid_and_markdown_current(self):
        self.assertEqual(loc_common.validate_locales(self.doc), [])
        with open(MD, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), loc_common.render_markdown(self.doc),
                             "run: python3 scripts/loc_check.py table > skills/2d-localise/references/locales.md")

    def test_right_to_left_and_wide_languages(self):
        for code in ("ar", "he", "fa", "ur"):
            self.assertTrue(loc_common.locale(self.doc, code)["rtl"], code)
        self.assertFalse(loc_common.locale(self.doc, "he")["joins"])
        self.assertTrue(loc_common.locale(self.doc, "ja")["wide"])

    def test_expansion_follows_the_w3c_table(self):
        self.assertEqual(loc_common.expansion(self.doc, 4), 3.0)
        self.assertEqual(loc_common.expansion(self.doc, 15), 2.0)
        self.assertEqual(loc_common.expansion(self.doc, 60), 1.7)
        self.assertEqual(loc_common.expansion(self.doc, 200), 1.3)

    def test_headers(self):
        self.assertEqual(loc_common.header_for(self.doc, "de"), "German(de)")
        self.assertEqual(loc_common.header_for(self.doc, "Deutsch(de)"), "Deutsch(de)")
        self.assertEqual(loc_common.code_of("Chinese (Simplified)(zh-Hans)"), "zh-Hans")
        with self.assertRaises(loc_common.LocError):
            loc_common.header_for(self.doc, "tlh")

    def test_validate_catches_problems(self):
        bad = copy.deepcopy(self.doc)
        bad["locales"][1]["code"] = "en"
        bad["locales"][2]["header"] = "German"
        bad["locales"][3]["rtl"] = "no"
        bad["expansion"]["bands"][2]["up_to"] = 5
        problems = "\n".join(loc_common.validate_locales(bad))
        for text in ("is repeated", "must end with", "true or false", "must rise"):
            self.assertIn(text, problems)

    def test_cli(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(loc_check.main(["validate"]), 0)
            self.assertEqual(loc_check.main(["table"]), 0)
        with redirect_stderr(io.StringIO()):
            self.assertEqual(loc_check.main(["dance"]), 3)


class ProjectGateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        make_unity_project(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_refuses_project_folders(self):
        for folder in ("Assets", "ProjectSettings", "Packages"):
            with self.assertRaises(loc_common.LocError):
                loc_common.check_out_path(os.path.join(self.tmp, folder, "strings.csv"))
        with self.assertRaises(loc_common.LocError):
            loc_common.write_csv(os.path.join(self.tmp, "Assets", "Scenes", "strings.csv"), ["Key"], [])
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "Assets", "Scenes", "strings.csv")))

    def test_allows_a_folder_next_to_the_project(self):
        out = os.path.join(self.tmp, "localisation", "strings.csv")
        loc_common.write_csv(out, ["Key", "Id", "English(en)"], [{"Key": "menu.play", "English(en)": "Play, now"}])
        header, rows = loc_common.read_csv(out)
        self.assertEqual(header, ["Key", "Id", "English(en)"])
        self.assertEqual(rows[0]["English(en)"], "Play, now")
        with self.assertRaises(safe_write.RefusedWrite):
            loc_common.write_csv(out, ["Key"], [])

    def test_read_csv_rules(self):
        p = os.path.join(self.tmp, "x.csv")
        with open(p, "w", encoding="utf-8-sig") as fh:
            fh.write("Key,English(en)\nmenu.play,Play\n\n")
        self.assertEqual(loc_common.read_csv(p)[1], [{"Key": "menu.play", "English(en)": "Play"}])
        with open(p, "w", encoding="utf-8") as fh:
            fh.write("Name,English(en)\na,b\n")
        with self.assertRaises(loc_common.LocError):
            loc_common.read_csv(p)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write("Key,English(en)\na,b,c\n")
        with self.assertRaises(loc_common.LocError):
            loc_common.read_csv(p)


if __name__ == "__main__":
    unittest.main()
