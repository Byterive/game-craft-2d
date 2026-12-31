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


HUD = os.path.join(HERE, "fixtures", "unity", "Hud.cs")


class CodeScanTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        make_unity_project(self.tmp)
        os.makedirs(os.path.join(self.tmp, "Assets", "Scripts", "Editor"))
        shutil.copy(HUD, os.path.join(self.tmp, "Assets", "Scripts", "Hud.cs"))
        with open(os.path.join(self.tmp, "Assets", "Scripts", "Editor", "Tool.cs"), "w") as fh:
            fh.write('class Tool { void OnGUI() { GUILayout.Label("Bake lightmaps"); } }\n')
        self.assets = os.path.join(self.tmp, "Assets")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_finds_on_screen_literals_only(self):
        found, warnings = loc_scan.scan([self.assets])
        texts = [f["text"] for f in found]
        self.assertEqual(texts, ["Welcome back", "You win!", "Try again", "Score: ", "Press {0} to jump",
                                 "Level {level} of {total}", "Lives: {0}", "Options", "Options menu",
                                 'C:\\saves "quoted"', "Debug FPS"])
        for gone in ("commented out", "block comment", "player_name", 'title.text = "not ui"', "Boom: ", "Bake lightmaps"):
            self.assertNotIn(gone, texts)
        self.assertIn("1 script in Editor or Tests folders", warnings[0])

    def test_notes_and_locations(self):
        found, _ = loc_scan.scan([self.assets])
        by = {f["text"]: f for f in found}
        self.assertIn("Smart String", by["Score: "]["notes"][0])
        self.assertIn("string.Format", by["Press {0} to jump"]["notes"][0])
        self.assertIn("interpolated", by["Level {level} of {total}"]["notes"][0])
        self.assertEqual(by["Welcome back"]["location"], "Assets/Scripts/Hud.cs:Hud:Welcome back#1")
        self.assertEqual(by["Welcome back"]["line"], 12)
        self.assertEqual(by["Lives: {0}"]["component"], "SetText")

    def test_include_editor(self):
        found, warnings = loc_scan.scan([self.assets], include_editor=True)
        self.assertIn("Bake lightmaps", [f["text"] for f in found])
        self.assertEqual(warnings, [])

    def test_unicode_and_raw_strings(self):
        import cs_strings
        src = 'class A { void B() { t.text = "Caf\\u00e9 \\x41"; u.text = """\nRaw "text"\n"""; } }'
        texts = [h["text"] for h in cs_strings.find_ui_text(src)]
        self.assertEqual(texts, ["Caf\u00e9 A", 'Raw "text"'])


class CsvWriterTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        make_unity_project(self.tmp)
        os.makedirs(os.path.join(self.tmp, "Assets", "Scripts"))
        shutil.copy(MENU, os.path.join(self.tmp, "Assets", "Scenes", "Menu.unity"))
        shutil.copy(HUD, os.path.join(self.tmp, "Assets", "Scripts", "Hud.cs"))
        self.assets = os.path.join(self.tmp, "Assets")
        self.out = os.path.join(self.tmp, "localisation", "strings.csv")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def run_cli(self, *args):
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            code = loc_scan.main(list(args))
        return code, out.getvalue() + err.getvalue()

    def read(self, path=None):
        import loc_common
        return loc_common.read_csv(path or self.out)

    def test_writes_unity_columns_and_stable_keys(self):
        code, out = self.run_cli(self.assets, "--csv", self.out, "--locales", "de,ar")
        self.assertEqual(code, 1, out)
        header, rows = self.read()
        self.assertEqual(header, ["Key", "Id", "English(en)", "German(de)", "Arabic(ar)", "Shared Comments"])
        play = [r for r in rows if r["English(en)"] == "Play"][0]
        self.assertRegex(play["Key"], r"^menu\.playbutton\.play-[0-9a-f]{6}$")
        self.assertEqual(play["Id"], "")
        self.assertTrue(play["Shared Comments"].startswith("Assets/Scenes/Menu.unity#202/m_text"))
        keys = [r["Key"] for r in rows]
        self.assertEqual(len(keys), len(set(keys)))
        second = os.path.join(self.tmp, "localisation", "again.csv")
        self.run_cli(self.assets, "--csv", second, "--locales", "de,ar")
        self.assertEqual([r["Key"] for r in self.read(second)[1]], keys)

    def test_existing_file_keeps_keys_ids_and_translations(self):
        self.run_cli(self.assets, "--csv", self.out, "--locales", "de")
        header, rows = self.read()
        import loc_common
        for r in rows:
            if r["English(en)"] == "Play":
                r["Key"] = "menu.play"
                r["Id"] = "1234"
                r["German(de)"] = "Spielen"
        rows.append({"Key": "hand.made", "Id": "99", "English(en)": "Typed in Unity", "German(de)": "", "Shared Comments": ""})
        rows.append({"Key": "old.gone", "Id": "98", "English(en)": "Old", "German(de)": "Alt",
                     "Shared Comments": "Assets/Scenes/Old.unity#1/m_text"})
        loc_common.write_csv(self.out, header, rows, replace_ok=True)
        scene = os.path.join(self.assets, "Scenes", "Menu.unity")
        with open(scene, encoding="utf-8") as fh:
            text = fh.read()
        with open(scene, "w", encoding="utf-8") as fh:
            fh.write(text.replace("m_text: Play\n", "m_text: Play now\n"))
        new = os.path.join(self.tmp, "localisation", "strings-2.csv")
        code, out = self.run_cli(self.assets, "--csv", new, "--existing", self.out, "--locales", "de")
        self.assertIn("1 with changed English", out)
        self.assertIn("1 no longer found", out)
        _, rows2 = self.read(new)
        by_key = {r["Key"]: r for r in rows2}
        self.assertEqual(by_key["menu.play"]["Id"], "1234")
        self.assertEqual(by_key["menu.play"]["German(de)"], "Spielen")
        self.assertEqual(by_key["menu.play"]["English(en)"], "Play now")
        self.assertIn("the English changed from 'Play'", by_key["menu.play"]["Shared Comments"])
        self.assertEqual(by_key["hand.made"]["Id"], "99")
        self.assertIn("not found in the last scan", by_key["old.gone"]["Shared Comments"])

    def test_refusals(self):
        self.run_cli(self.assets, "--csv", self.out)
        self.assertEqual(self.run_cli(self.assets, "--csv", self.out)[0], 3)
        self.assertEqual(self.run_cli(self.assets, "--csv", self.out, "--existing", self.out, "--replace")[0], 3)
        inside = os.path.join(self.assets, "strings.csv")
        code, out = self.run_cli(self.assets, "--csv", inside)
        self.assertEqual(code, 3)
        self.assertIn("never write there", out)
        self.assertFalse(os.path.exists(inside))
        self.assertEqual(self.run_cli(self.assets, "--csv", self.out + "2", "--locales", "en")[0], 3)
        self.assertEqual(self.run_cli(self.assets, "--csv", self.out + "3", "--locales", "tlh")[0], 3)

    def test_csv_quotes_commas_and_newlines(self):
        self.run_cli(self.assets, "--csv", self.out)
        _, rows = self.read()
        texts = [r["English(en)"] for r in rows]
        self.assertIn("Quit to the\n  title screen \u2192 now", texts)


class LocationTest(unittest.TestCase):
    def test_every_location_is_unique(self):
        tmp = tempfile.mkdtemp()
        try:
            make_unity_project(tmp)
            os.makedirs(os.path.join(tmp, "Assets", "Scripts"))
            shutil.copy(MENU, os.path.join(tmp, "Assets", "Scenes", "Menu.unity"))
            shutil.copy(HUD, os.path.join(tmp, "Assets", "Scripts", "Hud.cs"))
            found, _ = loc_scan.scan([os.path.join(tmp, "Assets")])
            locs = [f["location"] for f in found]
            self.assertEqual(len(locs), len(set(locs)))
            self.assertIn("Assets/Scenes/Menu.unity#304/m_Options[1].m_Text", locs)
        finally:
            shutil.rmtree(tmp)
