import io
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import asset_ledger as al  # noqa: E402
import imgmaker  # noqa: E402
import launch_checklist as lc  # noqa: E402
import pngmaker  # noqa: E402
from test_store_text import GOOD  # noqa: E402

SIZES = {"header.png": (920, 430), "small.png": (462, 174), "main.png": (1232, 706), "vertical.png": (748, 896),
         "library_capsule.png": (600, 900), "library_hero.png": (3840, 1240)}


class LaunchChecklistTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.old = os.getcwd()
        os.chdir(self.tmp)
        os.makedirs("store-art")
        os.makedirs("store")
        os.makedirs("Assets")

    def tearDown(self):
        os.chdir(self.old)
        shutil.rmtree(self.tmp)

    def art(self):
        for name, (w, h) in SIZES.items():
            imgmaker.png_header(os.path.join("store-art", name), w, h)
        for n in range(5):
            imgmaker.png_header(os.path.join("store-art", "screenshot_%d.png" % n), 1920, 1080)
        pngmaker.write(os.path.join("store-art", "library_logo.png"), 1280, 20, lambda x, y: (0, 0, 0, 0 if x < 100 else 255))

    def copy(self, text=GOOD):
        with open(os.path.join("store", "page-copy.md"), "w", encoding="utf-8") as fh:
            fh.write(text)

    def ledger(self, model="flux1-schnell"):
        with open(os.path.join("Assets", "knight.png"), "wb") as fh:
            fh.write(b"knight")
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(al.main(["add", os.path.join("Assets", "knight.png"), "--source", "generated", "--model", model]), 0)

    def run_cli(self, *args):
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            code = lc.main(list(args))
        return code, out.getvalue() + err.getvalue()

    def read(self):
        with open(os.path.join("store", "launch-checklist.md"), encoding="utf-8") as fh:
            return fh.read()

    def test_clean_project_ticks_the_checks_and_embeds_the_disclosure(self):
        self.art()
        self.copy()
        self.ledger()
        code, out = self.run_cli("--title", "Knight Run")
        self.assertEqual(code, 0, out + self.read())
        text = self.read()
        self.assertIn("# Launch checklist: Knight Run", text)
        self.assertIn("- [x] `header.png` fits header", text)
        self.assertIn("- [x] Short description:", text)
        self.assertIn("### Steam AI content disclosure (draft)", text)
        self.assertIn("Art: FLUX.1 [schnell] (1 file)", text)
        self.assertIn("- [ ] Fill in and submit the store page yourself", text)
        self.assertNotIn("itch.io AI disclosure", text)

    def test_both_stores_add_the_itch_tags(self):
        self.art()
        imgmaker.png_header(os.path.join("store-art", "cover.png"), 630, 500)
        self.copy()
        self.ledger()
        code, out = self.run_cli("--store", "both")
        self.assertEqual(code, 0, out + self.read())
        self.assertIn("- Graphics: 1 file", self.read())

    def test_problems_stay_open(self):
        imgmaker.png_header(os.path.join("store-art", "header.png"), 460, 215)
        self.copy(GOOD.replace("Dash through", "Now available! Dash through"))
        self.ledger(model="flux1-dev")
        code, out = self.run_cli()
        self.assertEqual(code, 1, out)
        text = self.read()
        self.assertIn("- [ ] `header.png` (header): 460 x 215 is the old header capsule size", text)
        self.assertIn("- [ ] Short description: \"Now available\"", text)
        self.assertIn("FLUX.1 [dev] family (dev, Kontext dev, Fill dev, Canny dev, Depth dev); its licence limits commercial use", text)
        self.assertIn("Steam small capsule is missing", text)

    def test_missing_inputs_are_open_items_not_errors(self):
        shutil.rmtree("store-art")
        code, out = self.run_cli()
        self.assertEqual(code, 1, out)
        text = self.read()
        self.assertIn("no folder at `store-art`", text)
        self.assertIn("Draft the page copy", text)
        self.assertIn("no ledger at `asset-ledger.csv`", text)

    def test_never_replaces_without_permission_or_writes_onto_inputs(self):
        self.copy()
        self.assertEqual(self.run_cli()[0], 1)
        self.assertEqual(self.run_cli()[0], 3)
        self.assertEqual(self.run_cli("--replace")[0], 1)
        with open(os.path.join("store", "page-copy.md"), encoding="utf-8") as fh:
            before = fh.read()
        self.assertEqual(self.run_cli("--out", os.path.join("store", "page-copy.md"), "--replace")[0], 3)
        with open(os.path.join("store", "page-copy.md"), encoding="utf-8") as fh:
            self.assertEqual(fh.read(), before)

    def test_refuses_links(self):
        self.copy()
        target = os.path.join(self.tmp, "elsewhere.md")
        with open(target, "w") as fh:
            fh.write("x")
        os.symlink(target, os.path.join("store", "launch-checklist.md"))
        self.assertEqual(self.run_cli("--replace")[0], 3)
        with open(target) as fh:
            self.assertEqual(fh.read(), "x")
        os.remove(os.path.join("store", "launch-checklist.md"))
        os.link(target, os.path.join("store", "launch-checklist.md"))
        self.assertEqual(self.run_cli("--replace")[0], 3)
        with open(target) as fh:
            self.assertEqual(fh.read(), "x")

    def test_bad_options(self):
        self.assertEqual(self.run_cli("--store", "moon")[0], 3)
        self.assertEqual(self.run_cli("--colour")[0], 3)


if __name__ == "__main__":
    unittest.main()


class TimelineTest(unittest.TestCase):
    def setUp(self):
        self.tl = lc.load_timeline()

    def test_table_is_valid_and_markdown_current(self):
        self.assertEqual(lc.validate_timeline(self.tl), [])
        path = os.path.join(HERE, "..", "skills", "2d-store-launch", "references", "launch-timeline.md")
        with open(path, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), lc.render_timeline(self.tl),
                             "run: python3 scripts/launch_checklist.py timeline > skills/2d-store-launch/references/launch-timeline.md")

    def test_validate_catches_problems(self):
        import copy
        bad = copy.deepcopy(self.tl)
        bad["steps"][0]["anchor"] = "nowhere"
        bad["steps"][1]["business_days_before"] = 3
        bad["steps"][2]["source"] = "http://x"
        bad["next_fest"]["editions"][0]["ends"] = "2026-01-01"
        problems = "\n".join(lc.validate_timeline(bad))
        for text in ("anchor nowhere", "not both", "https://", "out of order"):
            self.assertIn(text, problems)

    def test_business_days_skip_weekends(self):
        import datetime
        # Monday 2027-03-15 minus 7 business days is Thursday 2027-03-04
        self.assertEqual(lc.minus_business_days(datetime.date(2027, 3, 15), 7), datetime.date(2027, 3, 4))

    def test_due_dates_for_a_march_release(self):
        import datetime
        dates = {st["id"]: d for d, st in lc.due_dates(self.tl, datetime.date(2027, 3, 29), ("steam",))}
        self.assertEqual(dates["coming_soon"], datetime.date(2027, 3, 15))
        self.assertEqual(dates["store_review"], datetime.date(2027, 3, 4))
        self.assertEqual(dates["build_review"], datetime.date(2027, 3, 19))
        self.assertNotIn("itch_disclosure", dates)

    def test_timeline_section_marks_passed_dates_and_next_fest(self):
        import datetime
        lines, n = lc.timeline_section(self.tl, datetime.date(2027, 3, 29), datetime.date(2027, 3, 10), ("steam",))
        text = "\n".join(lines)
        self.assertIn("By 2027-03-04: Submit the store page for review (this date has passed)", text)
        self.assertGreaterEqual(n, 1)
        self.assertIn("Steam Next Fest June 2027 ends 2027-06-21, after your release date", text)
        lines, n = lc.timeline_section(self.tl, datetime.date(2027, 9, 1), datetime.date(2027, 1, 1), ("steam",))
        text = "\n".join(lines)
        self.assertIn("Optional: Steam Next Fest February 2027 runs 2027-02-22 to 2027-03-01. Register by 2027-01-10", text)
        self.assertIn("Optional: Steam Next Fest June 2027", text)
        self.assertEqual(n, 0)

    def test_without_a_release_date_it_lists_the_steps(self):
        lines, n = lc.timeline_section(self.tl, None, None, ("itch",))
        text = "\n".join(lines)
        self.assertIn("Pass `--release-date`", text)
        self.assertIn("AI disclosure section", text)
        self.assertNotIn("Coming Soon", text)

    def test_cli_release_date(self):
        tmp = tempfile.mkdtemp()
        old = os.getcwd()
        os.chdir(tmp)
        try:
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                self.assertEqual(lc.main(["--release-date", "2027-03-29", "--today", "2027-01-02"]), 1)
                self.assertEqual(lc.main(["--release-date", "soon", "--replace"]), 3)
            with open(os.path.join("store", "launch-checklist.md"), encoding="utf-8") as fh:
                text = fh.read()
            self.assertIn("By 2027-03-15: Have the Coming Soon page live", text)
            self.assertIn("on 2027-01-02", text)
        finally:
            os.chdir(old)
            shutil.rmtree(tmp)
