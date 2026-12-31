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
import loc_scan  # noqa: E402
import unity_yaml  # noqa: E402
from test_loc_common import make_unity_project  # noqa: E402

MENU = os.path.join(HERE, "fixtures", "unity", "Menu.unity")


class UnityYamlTest(unittest.TestCase):
    def test_scalars(self):
        lines = [(1, '  m_text: "a\\tb \\"c\\" \\u00e9'), (2, '    d\\'), (3, '    e"')]
        self.assertEqual(unity_yaml.scalar(lines, 0, lines[0][1].split(": ", 1)[1], 2)[0], 'a\tb "c" \u00e9 de')
        lines = [(1, "  m_text: 'one ''two'''")]
        self.assertEqual(unity_yaml.scalar(lines, 0, "'one ''two'''", 2)[0], "one 'two'")
        lines = [(1, "  m_text: plain words"), (2, "    carry on"), (3, "  m_next: 1")]
        self.assertEqual(unity_yaml.scalar(lines, 0, "plain words", 2), ("plain words carry on", 2))

    def test_scene_paths_and_texts(self):
        with open(MENU, encoding="utf-8") as fh:
            scene = unity_yaml.Scene(fh.read())
        texts = {t["file_id"]: t for t in scene.texts()}
        self.assertEqual(texts["202"]["text"], "Play")
        self.assertEqual(texts["202"]["object"], "Canvas/PlayButton")
        self.assertEqual(texts["202"]["component"], "TextMeshPro UI")
        self.assertEqual(texts["302"]["text"], "Quit to the\n  title screen \u2192 now")
        self.assertEqual(texts["302"]["component"], "UI Text")
        self.assertEqual(texts["303"]["text"], "It's a long\nway down, wrapped by Unity")
        self.assertEqual(texts["308"]["text"], "A long double-quoted line that Unity wrapped onto a second line")
        self.assertEqual(texts["400:1144"]["text"], "Settings")
        options = [t["text"] for t in scene.texts() if t["file_id"] == "304"]
        self.assertEqual(options, ["Easy", "Hard"])


class LocScanTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        make_unity_project(self.tmp)
        shutil.copy(MENU, os.path.join(self.tmp, "Assets", "Scenes", "Menu.unity"))
        self.assets = os.path.join(self.tmp, "Assets")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def run_cli(self, *args):
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            code = loc_scan.main(list(args))
        return code, out.getvalue() + err.getvalue()

    def test_finds_text_and_skips_numbers_and_blanks(self):
        found, warnings = loc_scan.scan([self.assets])
        texts = [f["text"] for f in found]
        self.assertIn("Play", texts)
        self.assertIn("Settings", texts)
        self.assertNotIn("100", texts)
        self.assertNotIn("", texts)
        self.assertEqual(warnings, [])
        play = [f for f in found if f["text"] == "Play"][0]
        self.assertEqual(play["file"], "Assets/Scenes/Menu.unity")
        self.assertEqual(play["location"], "Assets/Scenes/Menu.unity#202/m_text")

    def test_notes_on_default_and_unknown_components(self):
        found, _ = loc_scan.scan([self.assets])
        by = {f["text"]: f for f in found}
        self.assertIn("default text", " ".join(by["New Text"]["notes"]))
        self.assertIn("doesn't know", " ".join(by["Score label from a custom script"]["notes"]))

    def test_binary_files_are_skipped_with_a_warning(self):
        with open(os.path.join(self.assets, "Scenes", "Level.unity"), "wb") as fh:
            fh.write(b"\0\0\0\x16binary scene")
        found, warnings = loc_scan.scan([self.assets])
        self.assertEqual(len(warnings), 1)
        self.assertIn("Assets/Scenes/Level.unity is binary; set Asset Serialization to Force Text", warnings[0])

    def test_cli_reads_only(self):
        before = sorted(os.listdir(os.path.join(self.assets, "Scenes")))
        code, out = self.run_cli(self.assets, "--json")
        self.assertEqual(code, 1)
        self.assertGreater(len(json.loads(out)["found"]), 5)
        self.assertEqual(sorted(os.listdir(os.path.join(self.assets, "Scenes"))), before)
        self.assertEqual(self.run_cli(os.path.join(self.tmp, "nope"))[0], 3)
        self.assertEqual(self.run_cli(self.assets, "--csv")[0], 3)
        empty = os.path.join(self.tmp, "Empty")
        os.makedirs(empty)
        self.assertEqual(self.run_cli(empty)[0], 0)


if __name__ == "__main__":
    unittest.main()
