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
import disclosure  # noqa: E402


class DisclosureTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.ledger = os.path.join(self.tmp, "asset-ledger.csv")
        os.makedirs(os.path.join(self.tmp, "Assets"))
        for name in ("knight.png", "slime.png", "theme.ogg", "hello.wav", "tiles.png", "coin.wav", "box.png"):
            with open(os.path.join(self.tmp, "Assets", name), "wb") as fh:
                fh.write(name.encode())

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def add(self, name, *args):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            code = al.main(["add", os.path.join(self.tmp, "Assets", name), "--ledger", self.ledger] + list(args))
        self.assertEqual(code, 0)

    def run_cli(self, *args):
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            code = disclosure.main(["--ledger", self.ledger, "--out-dir", os.path.join(self.tmp, "store")] + list(args))
        return code, out.getvalue() + err.getvalue()

    def read(self, name):
        with open(os.path.join(self.tmp, "store", name), encoding="utf-8") as fh:
            return fh.read()

    def full_ledger(self):
        self.add("knight.png", "--source", "generated", "--model", "flux1-schnell")
        self.add("slime.png", "--source", "generated", "--model", "flux1-schnell-fp8.safetensors")
        self.add("theme.ogg", "--source", "generated", "--model", "ace-step-1.5")
        self.add("hello.wav", "--source", "generated", "--model", "kokoro")
        self.add("tiles.png", "--source", "bought", "--author", "Pixel Shop", "--licence", "Commercial use allowed",
                 "--licence-url", "https://example.com/licence")
        self.add("coin.wav", "--source", "handmade", "--author", "Byterive")

    def test_clean_ledger_writes_three_files(self):
        self.full_ledger()
        code, out = self.run_cli("--title", "Knight Run")
        self.assertEqual(code, 0, out)
        credits = self.read("CREDITS.md")
        self.assertIn("# Credits for Knight Run", credits)
        self.assertIn("Art: 2 files, made with FLUX.1 [schnell]", credits)
        self.assertIn("Music: 1 file, made with ACE-Step 1.5", credits)
        self.assertIn("Voice: 1 file, made with Kokoro-82M", credits)
        self.assertIn("`Assets/tiles.png` by Pixel Shop, [Commercial use allowed](https://example.com/licence)", credits)
        self.assertIn("- Byterive: 1 asset", credits)
        steam = self.read("steam-ai-disclosure.md")
        self.assertIn("Art: FLUX.1 [schnell] (2 files)", steam)
        self.assertIn("Live-generated content", steam)
        self.assertIn("[Say how you reviewed", steam)
        itch = self.read("itch-ai-disclosure.md")
        self.assertIn("Uses generative AI: yes", itch)
        self.assertIn("Graphics: 2 files", itch)
        self.assertIn("Sound: 2 files", itch)

    def test_problems_are_listed_and_exit_1(self):
        self.add("knight.png", "--source", "generated", "--model", "flux1-dev.safetensors")
        self.add("box.png", "--source", "placeholder")
        self.add("tiles.png", "--source", "free")
        self.add("slime.png", "--source", "generated", "--model", "my_mix.safetensors")
        code, out = self.run_cli()
        self.assertEqual(code, 1)
        self.assertIn("limits commercial use", out)
        self.assertIn("is a placeholder", out)
        self.assertIn("no licence recorded", out)
        self.assertIn("not in the licence table", out)
        self.assertIn("Placeholders to replace before release", self.read("CREDITS.md"))
        self.assertIn("[licence missing]", self.read("CREDITS.md"))

    def test_licence_text_that_limits_selling_is_listed(self):
        self.add("box.png", "--source", "free", "--author", "A", "--licence", "CC BY-NC 4.0")
        code, out = self.run_cli()
        self.assertEqual(code, 1)
        self.assertIn('box.png has the licence "CC BY-NC 4.0": non-commercial', out)

    def test_no_ai_assets(self):
        self.add("coin.wav", "--source", "handmade", "--author", "Byterive")
        self.assertEqual(self.run_cli()[0], 0)
        self.assertIn("no AI-generated assets", self.read("steam-ai-disclosure.md"))
        self.assertIn("Uses generative AI: no", self.read("itch-ai-disclosure.md"))

    def test_existing_files_need_replace_and_nothing_is_half_written(self):
        self.full_ledger()
        self.assertEqual(self.run_cli()[0], 0)
        with open(os.path.join(self.tmp, "store", "itch-ai-disclosure.md"), "w") as fh:
            fh.write("my edits")
        os.remove(os.path.join(self.tmp, "store", "CREDITS.md"))
        code, out = self.run_cli()
        self.assertEqual(code, 3)
        self.assertIn("--replace", out)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "store", "CREDITS.md")))
        self.assertEqual(self.read("itch-ai-disclosure.md"), "my edits")
        self.assertEqual(self.run_cli("--replace")[0], 0)

    def test_missing_ledger_and_bad_option(self):
        self.assertEqual(self.run_cli()[0], 3)
        self.assertEqual(self.run_cli("--frob")[0], 3)

    def test_ledger_is_never_an_output(self):
        self.full_ledger()
        before = open(self.ledger).read()
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            code = disclosure.main(["--ledger", self.ledger, "--out-dir", self.tmp, "--replace"])
        self.assertEqual(code, 0)
        self.assertEqual(open(self.ledger).read(), before)


if __name__ == "__main__":
    unittest.main()
