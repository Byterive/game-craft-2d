import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import safe_write  # noqa: E402


class SafeWriteTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def p(self, name):
        return os.path.join(self.tmp, name)

    def test_writes_new_file_and_leaves_no_temp(self):
        safe_write.write_text(self.p("a.txt"), "hello\n")
        self.assertEqual(open(self.p("a.txt")).read(), "hello\n")
        self.assertEqual(os.listdir(self.tmp), ["a.txt"])

    def test_existing_file_needs_replace(self):
        safe_write.write_text(self.p("a.txt"), "one")
        with self.assertRaises(safe_write.RefusedWrite):
            safe_write.write_text(self.p("a.txt"), "two")
        safe_write.write_text(self.p("a.txt"), "two", replace_ok=True)
        self.assertEqual(open(self.p("a.txt")).read(), "two")

    def test_refuses_an_input(self):
        open(self.p("in.json"), "w").write("{}")
        with self.assertRaises(safe_write.RefusedWrite):
            safe_write.write_text(self.p("in.json"), "x", inputs=[self.p("in.json")], replace_ok=True)
        self.assertEqual(open(self.p("in.json")).read(), "{}")

    def test_refuses_symlink(self):
        open(self.p("real.txt"), "w").write("keep")
        try:
            os.symlink(self.p("real.txt"), self.p("link.txt"))
        except (OSError, NotImplementedError):
            self.skipTest("symlinks not available")
        with self.assertRaises(safe_write.RefusedWrite):
            safe_write.write_text(self.p("link.txt"), "x", replace_ok=True)
        self.assertEqual(open(self.p("real.txt")).read(), "keep")

    def test_refuses_hard_link(self):
        open(self.p("real.txt"), "w").write("keep")
        try:
            os.link(self.p("real.txt"), self.p("hard.txt"))
        except (OSError, NotImplementedError):
            self.skipTest("hard links not available")
        with self.assertRaises(safe_write.RefusedWrite):
            safe_write.write_text(self.p("hard.txt"), "x", replace_ok=True)
        self.assertEqual(open(self.p("real.txt")).read(), "keep")

    def test_refuses_input_reached_through_hard_link(self):
        with open(self.p("in.json"), "w") as fh:
            fh.write("{}")
        try:
            os.link(self.p("in.json"), self.p("out.json"))
        except (OSError, NotImplementedError):
            self.skipTest("hard links not available")
        with self.assertRaises(safe_write.RefusedWrite):
            safe_write.write_text(self.p("out.json"), "x", inputs=[self.p("in.json")], replace_ok=True)

    def test_refuses_missing_folder_and_folder_target(self):
        with self.assertRaises(safe_write.RefusedWrite):
            safe_write.write_text(self.p("nope/a.txt"), "x")
        os.mkdir(self.p("dir"))
        with self.assertRaises(safe_write.RefusedWrite):
            safe_write.write_text(self.p("dir"), "x", replace_ok=True)


if __name__ == "__main__":
    unittest.main()
