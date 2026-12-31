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
import capsule_check  # noqa: E402
import image_info  # noqa: E402
import imgmaker  # noqa: E402
import pngmaker  # noqa: E402

FULL_STEAM = {"header.png": (920, 430), "small.png": (462, 174), "main.png": (1232, 706),
              "vertical.png": (748, 896), "library_capsule.png": (600, 900), "library_hero.png": (3840, 1240)}


class ImageInfoTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_reads_png_jpeg_and_gif_sizes(self):
        p = os.path.join(self.tmp, "a.png")
        imgmaker.png_header(p, 920, 430, color_type=6)
        info = image_info.read(p)
        self.assertEqual((info.format, info.width, info.height, info.has_alpha), ("png", 920, 430, True))
        j = os.path.join(self.tmp, "a.jpg")
        imgmaker.jpeg_header(j, 1920, 1080, components=4, progressive=True)
        info = image_info.read(j)
        self.assertEqual((info.format, info.width, info.height, info.color, info.progressive), ("jpg", 1920, 1080, "cmyk", True))
        g = os.path.join(self.tmp, "a.gif")
        imgmaker.gif_header(g, 630, 500)
        self.assertEqual((image_info.read(g).width, image_info.read(g).height), (630, 500))

    def test_refuses_other_files(self):
        p = os.path.join(self.tmp, "a.png")
        with open(p, "wb") as fh:
            fh.write(b"not an image")
        with self.assertRaises(image_info.ImageError):
            image_info.read(p)
        with open(p, "wb") as fh:
            fh.write(b"\xff\xd8\xff\xe0\x00\x10JFIF")
        with self.assertRaises(image_info.ImageError):
            image_info.read(p)


class CapsuleCheckTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.dir = os.path.join(self.tmp, "store")
        os.makedirs(self.dir)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def png(self, name, w, h, **kw):
        imgmaker.png_header(os.path.join(self.dir, name), w, h, **kw)

    def logo(self, name="library_logo.png", solid=False):
        pngmaker.write(os.path.join(self.dir, name), 1280, 40,
                       lambda x, y: (200, 30, 30, 255 if solid or 400 < x < 900 else 0))

    def full_set(self):
        for name, (w, h) in FULL_STEAM.items():
            self.png(name, w, h)
        for n in range(5):
            self.png("screenshot_%d.png" % n, 1920, 1080)
        self.logo()

    def run_cli(self, *args):
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            code = capsule_check.main(list(args))
        return code, out.getvalue() + err.getvalue()

    def levels(self, res):
        out = {}
        for r in res["files"]:
            out[os.path.basename(r["file"])] = [x["level"] for x in r["findings"]]
        return out

    def test_full_steam_set_passes(self):
        self.full_set()
        code, out = self.run_cli(self.dir)
        self.assertEqual(code, 0, out)
        self.assertIn("Result: green", out)
        self.assertIn("Check by eye:", out)
        self.assertIn("No text at all", out)

    def test_missing_required_slot_and_few_screenshots_are_red(self):
        self.png("header.png", 920, 430)
        self.png("shot1.png", 1920, 1080)
        res = capsule_check.check([self.dir])
        self.assertEqual(res["worst"], "red")
        texts = " ".join(x["text"] for x in res["slots"])
        self.assertIn("Steam small capsule is missing", texts)
        self.assertIn("1 Steam screenshots; Steam asks for at least 5", texts)
        self.assertIn("library logo is missing", texts)

    def test_matches_by_size_when_the_name_says_nothing(self):
        self.png("a.png", 1232, 706)
        self.png("b.png", 2560, 1440)
        res = capsule_check.check([self.dir])
        slots = {os.path.basename(r["file"]): r["slot"] for r in res["files"]}
        self.assertEqual(slots, {"a.png": "main", "b.png": "screenshot"})

    def test_library_header_name_beats_header(self):
        self.png("library_header.png", 920, 430)
        self.png("header.png", 920, 430)
        res = capsule_check.check([self.dir])
        slots = {os.path.basename(r["file"]): r["slot"] for r in res["files"]}
        self.assertEqual(slots, {"header.png": "header", "library_header.png": "library_header"})

    def test_wrong_and_old_sizes(self):
        self.png("header.png", 1840, 860)
        self.png("main.png", 1000, 500)
        self.png("x.png", 460, 215)
        self.png("small.png", 231, 87)
        self.png("shot.png", 1600, 900)
        res = capsule_check.check([self.dir])
        by = {os.path.basename(r["file"]): r for r in res["files"]}
        self.assertIn("right shape", by["header.png"]["findings"][0]["text"])
        self.assertEqual(by["main.png"]["findings"][0]["level"], "red")
        self.assertEqual(by["x.png"]["slot"], "header")
        self.assertIn("old header capsule size", by["x.png"]["findings"][0]["text"])
        self.assertIn("needs at least 1920 x 1080", by["shot.png"]["findings"][0]["text"])
        self.assertIn("old small capsule size", by["small.png"]["findings"][0]["text"])

    def test_screenshot_must_be_16_by_9(self):
        self.png("screenshot.png", 1920, 1200)
        res = capsule_check.check([self.dir])
        self.assertEqual(res["files"][0]["findings"][0]["level"], "red")

    def test_logo_needs_real_transparency(self):
        self.logo("library_logo.png", solid=True)
        res = capsule_check.check([self.dir])
        self.assertIn("every pixel is solid", res["files"][0]["findings"][0]["text"])
        os.remove(os.path.join(self.dir, "library_logo.png"))
        imgmaker.jpeg_header(os.path.join(self.dir, "logo.jpg"), 1280, 400)
        res = capsule_check.check([self.dir])
        texts = [x["text"] for x in res["files"][0]["findings"]]
        self.assertTrue(any("takes PNG" in t for t in texts), texts)
        self.assertTrue(any("no alpha channel" in t for t in texts), texts)
        os.remove(os.path.join(self.dir, "logo.jpg"))
        self.logo("library_logo.png")
        res = capsule_check.check([self.dir])
        self.assertEqual(self.levels(res)["library_logo.png"], ["green"])

    def test_logo_either_rule(self):
        self.png("logo_a.png", 600, 720, color_type=6)
        res = capsule_check.check([os.path.join(self.dir, "logo_a.png")])
        self.assertNotIn("needs 1280 wide", json.dumps(res))
        self.png("logo_b.png", 1300, 720, color_type=6)
        res = capsule_check.check([os.path.join(self.dir, "logo_b.png")])
        self.assertIn("needs 1280 wide or 720 tall", json.dumps(res))

    def test_hero_must_be_png(self):
        imgmaker.jpeg_header(os.path.join(self.dir, "hero.jpg"), 3840, 1240)
        res = capsule_check.check([self.dir])
        self.assertEqual(res["files"][0]["findings"][0]["level"], "red")

    def test_cmyk_and_gif_on_steam_are_amber(self):
        imgmaker.jpeg_header(os.path.join(self.dir, "small.jpg"), 462, 174, components=4)
        imgmaker.gif_header(os.path.join(self.dir, "vertical.gif"), 748, 896)
        res = capsule_check.check([self.dir])
        self.assertEqual(self.levels(res), {"small.jpg": ["amber"], "vertical.gif": ["amber"]})

    def test_itch_cover_and_weight(self):
        self.png("cover.png", 630, 500, pad=4 * 1024 * 1024)
        self.png("cover2.png", 400, 400)
        res = capsule_check.check([self.dir], stores=("itch",))
        by = {os.path.basename(r["file"]): r for r in res["files"]}
        self.assertIn("community figure", by["cover.png"]["findings"][0]["text"])
        self.assertEqual(by["cover.png"]["findings"][0]["level"], "amber")
        self.assertIn("will be cropped", by["cover2.png"]["findings"][0]["text"])
        self.assertIn("2 files for the cover image", json.dumps(res["slots"]))
        self.assertIn("0 itch.io screenshots; this kit suggests at least 3", json.dumps(res["slots"]))

    def test_both_stores_share_screenshots(self):
        self.full_set()
        self.png("cover.png", 630, 500)
        res = capsule_check.check([self.dir], stores=("steam", "itch"))
        self.assertEqual(res["worst"], "green", json.dumps(res, indent=1))

    def test_slot_option_and_unknown_files(self):
        self.png("art.png", 920, 430)
        self.png("odd.png", 333, 333)
        res = capsule_check.check([os.path.join(self.dir, "odd.png")],
                                  slots={"library_header": os.path.join(self.dir, "art.png")})
        by = {os.path.basename(r["file"]): r for r in res["files"]}
        self.assertEqual(by["art.png"]["slot"], "library_header")
        self.assertIsNone(by["odd.png"]["slot"])
        with self.assertRaises(ValueError):
            capsule_check.check([self.dir], slots={"nope": "x.png"})

    def test_cli_exit_codes_and_no_writes(self):
        self.full_set()
        before = sorted(os.listdir(self.dir))
        self.assertEqual(self.run_cli(self.dir, "--json")[0], 0)
        self.assertEqual(sorted(os.listdir(self.dir)), before)
        with open(os.path.join(self.dir, "broken.png"), "wb") as fh:
            fh.write(b"\x89PNG\r\n\x1a\nxx")
        self.assertEqual(self.run_cli(self.dir)[0], 3)
        self.assertEqual(self.run_cli(os.path.join(self.tmp, "missing"))[0], 3)
        self.assertEqual(self.run_cli(self.dir, "--store", "mars")[0], 3)
        self.assertEqual(self.run_cli()[0], 3)


if __name__ == "__main__":
    unittest.main()
