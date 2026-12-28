import io
import os
import shutil
import struct
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import pngmaker  # noqa: E402
import png_read  # noqa: E402
import sprite_check as sc  # noqa: E402

CLEAR = (0, 0, 0, 0)
RED = (200, 30, 30, 255)


def blob_frame(fx, fw=16, fh=16, shift=0):
    """A 6x10 opaque block standing on the bottom-ish of each frame."""
    def px(x, y):
        lx, ly = x % fw, y % fh
        if 5 + shift <= lx < 11 + shift and 4 <= ly < 14:
            return RED
        return CLEAR
    return px


class PngReadTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def p(self, name):
        return os.path.join(self.tmp, name)

    def test_rgba_with_every_filter_type(self):
        def px(x, y):
            return ((x * 37) % 256, (y * 53) % 256, (x * y) % 256, 255 if (x + y) % 3 else 0)
        pngmaker.write(self.p("a.png"), 13, 11, px)
        img = png_read.read(self.p("a.png"))
        for y in range(11):
            for x in range(13):
                self.assertEqual(img.pixel(x, y), px(x, y))

    def test_rgb_grey_and_grey_alpha(self):
        pngmaker.write(self.p("rgb.png"), 5, 4, lambda x, y: (x * 10, y * 10, 99), color_type=2)
        self.assertEqual(png_read.read(self.p("rgb.png")).pixel(3, 2), (30, 20, 99, 255))
        pngmaker.write(self.p("g.png"), 5, 4, lambda x, y: (x * 40,), color_type=0)
        self.assertEqual(png_read.read(self.p("g.png")).pixel(2, 0), (80, 80, 80, 255))
        pngmaker.write(self.p("ga.png"), 5, 4, lambda x, y: (100, y * 50), color_type=4)
        self.assertEqual(png_read.read(self.p("ga.png")).pixel(0, 3), (100, 100, 100, 150))

    def test_palette_with_low_bit_depth_and_trns(self):
        pal = [(0, 0, 0), (255, 0, 0), (0, 255, 0), (0, 0, 255)]
        pngmaker.write(self.p("p.png"), 7, 3, lambda x, y: ((x + y) % 4,), color_type=3, bit_depth=2,
                       palette=pal, trns=b"\x00")
        img = png_read.read(self.p("p.png"))
        self.assertTrue(img.has_alpha)
        self.assertEqual(img.pixel(0, 0), (0, 0, 0, 0))
        self.assertEqual(img.pixel(1, 0), (255, 0, 0, 255))
        self.assertEqual(img.pixel(6, 2), (0, 0, 0, 0))

    def test_one_bit_grey_and_sixteen_bit(self):
        pngmaker.write(self.p("b.png"), 9, 2, lambda x, y: (x % 2,), color_type=0, bit_depth=1)
        img = png_read.read(self.p("b.png"))
        self.assertEqual([img.pixel(x, 0)[0] for x in range(4)], [0, 255, 0, 255])
        pngmaker.write(self.p("w.png"), 3, 2, lambda x, y: (0x1234, 0xFF00, 0, 0xFFFF), bit_depth=16)
        self.assertEqual(png_read.read(self.p("w.png")).pixel(1, 1), (0x12, 0xFF, 0, 0xFF))

    def test_rgb_colour_key(self):
        pngmaker.write(self.p("k.png"), 2, 1, lambda x, y: (255, 0, 255) if x == 0 else (1, 2, 3),
                       color_type=2, trns=struct.pack(">HHH", 255, 0, 255))
        img = png_read.read(self.p("k.png"))
        self.assertEqual(img.pixel(0, 0)[3], 0)
        self.assertEqual(img.pixel(1, 0)[3], 255)

    def test_bad_files(self):
        with open(self.p("x.png"), "wb") as fh:
            fh.write(b"not a png")
        with self.assertRaises(png_read.PngError):
            png_read.read(self.p("x.png"))
        pngmaker.write(self.p("ok.png"), 4, 4, lambda x, y: RED)
        with open(self.p("ok.png"), "rb") as fh:
            data = fh.read()
        with open(self.p("cut.png"), "wb") as fh:
            fh.write(data[:40])
        with self.assertRaises(png_read.PngError):
            png_read.read(self.p("cut.png"))


class SpriteCheckTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def p(self, name):
        return os.path.join(self.tmp, name)

    def problems(self, res):
        return " | ".join(f["problem"] for f in res["findings"])

    def test_clean_strip(self):
        pngmaker.write(self.p("walk.png"), 64, 16, blob_frame(0))
        res = sc.check(self.p("walk.png"), {"cols": 4, "rows": 1, "pixel_art": True})
        self.assertEqual(res["status"], "green", self.problems(res))
        self.assertEqual(res["frames"], 4)
        self.assertIn("Multiple, slice by cell size 16x16", res["unity"][0])
        self.assertTrue(any("Point" in u for u in res["unity"]))
        self.assertAlmostEqual(res["pivot"]["x"], 8 / 16.0, places=2)

    def test_cell_size_and_bad_cut(self):
        pngmaker.write(self.p("s.png"), 64, 32, blob_frame(0))
        self.assertEqual(sc.check(self.p("s.png"), {"cell": (16, 16)})["frames"], 8)
        res = sc.check(self.p("s.png"), {"cell": (24, 16)})
        self.assertEqual(res["status"], "red")
        res = sc.check(self.p("s.png"), {"cols": 3, "rows": 1})
        self.assertEqual(res["status"], "red")

    def test_pivot_drift(self):
        def px(x, y):
            return blob_frame(0, shift=(x // 16) * 2 - 3)(x, y)
        pngmaker.write(self.p("drift.png"), 64, 16, px)
        res = sc.check(self.p("drift.png"), {"cols": 4, "rows": 1})
        self.assertIn("drifts", self.problems(res))

    def test_clipped_and_empty_frames(self):
        def px(x, y):
            if x < 16:
                return RED if y < 8 else CLEAR  # touches the top edge
            if x < 32:
                return CLEAR  # empty
            return blob_frame(0)(x, y)
        pngmaker.write(self.p("c.png"), 48, 16, px)
        text = self.problems(sc.check(self.p("c.png"), {"cols": 3, "rows": 1}))
        self.assertIn("touches the frame edge", text)
        self.assertIn("empty frames: 2", text)

    def test_long_frame_lists_are_shortened(self):
        self.assertEqual(sc.frame_list(list(range(1, 14))), "1, 2, 3, 4, 5, 6, 7, 8, 9, 10 and 3 more")
        self.assertEqual(sc.frame_list([2]), "2")

    def test_baked_background(self):
        pngmaker.write(self.p("rgb.png"), 16, 16, lambda x, y: (255, 255, 255) if not (4 < x < 10) else (9, 9, 9), color_type=2)
        self.assertIn("baked in", self.problems(sc.check(self.p("rgb.png"), {})))
        pngmaker.write(self.p("opaque.png"), 16, 16, lambda x, y: RED)
        self.assertIn("no transparent pixels", self.problems(sc.check(self.p("opaque.png"), {})))

    def test_pixel_art_soft_edges_and_colours(self):
        def px(x, y):
            if x == 0:
                return (10, 10, 10, 128)
            return (x * 3 % 256, y * 7 % 256, 50, 255) if 2 < x < 14 and 2 < y < 14 else CLEAR
        pngmaker.write(self.p("blur.png"), 16, 16, px)
        text = self.problems(sc.check(self.p("blur.png"), {"pixel_art": True, "max_colours": 8}))
        self.assertIn("partly transparent", text)
        self.assertIn("colours, more than the 8", text)

    def test_tile_seams(self):
        pngmaker.write(self.p("good.png"), 32, 32, lambda x, y: (40, 120 + (y % 2) * 10, 40, 255))
        res = sc.check(self.p("good.png"), {"tile": True})
        self.assertEqual(res["status"], "green", self.problems(res))
        self.assertTrue(any("Pixels Per Unit: 32" in u for u in res["unity"]))
        pngmaker.write(self.p("bad.png"), 32, 32, lambda x, y: (x * 8, 100, 40, 255))
        self.assertIn("edges don't match", self.problems(sc.check(self.p("bad.png"), {"tile": True})))
        pngmaker.write(self.p("rect.png"), 32, 16, lambda x, y: (40, 120, 40, 255))
        self.assertIn("not square", self.problems(sc.check(self.p("rect.png"), {"tile": True})))

    def test_interlaced_is_reported(self):
        pngmaker.write(self.p("i.png"), 8, 8, lambda x, y: RED, interlace=1)
        self.assertIn("interlaced", self.problems(sc.check(self.p("i.png"), {})))

    def test_non_power_of_two_note(self):
        pngmaker.write(self.p("n.png"), 48, 16, blob_frame(0))
        res = sc.check(self.p("n.png"), {"cols": 3, "rows": 1})
        self.assertTrue(any("power of two" in u for u in res["unity"]))

    def test_cli(self):
        pngmaker.write(self.p("walk.png"), 64, 16, blob_frame(0))
        pngmaker.write(self.p("bad.png"), 32, 32, lambda x, y: (x * 8, 100, 40, 255))
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
            self.assertEqual(sc.main([self.p("walk.png"), "--frames", "4", "--pixel-art"]), 0)
            self.assertEqual(sc.main([self.p("bad.png"), "--tile"]), 1)
            self.assertEqual(sc.main([self.p("walk.png"), "--grid", "3x1"]), 2)
            self.assertEqual(sc.main([self.p("missing.png")]), 3)
            self.assertEqual(sc.main([self.p("walk.png"), "--grid", "four"]), 3)
            self.assertEqual(sc.main([self.p("walk.png"), "--frames", "0"]), 3)
            self.assertEqual(sc.main([]), 3)
            self.assertEqual(sc.main([self.p("walk.png"), "--json", "--frames", "4"]), 0)
        self.assertIn("Suggested Unity import settings", out.getvalue())


if __name__ == "__main__":
    unittest.main()
