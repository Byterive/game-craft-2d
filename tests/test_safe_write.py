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

    def link_folder(self, target, name):
        """A folder link; on Windows a junction, which needs no special rights."""
        if os.name == "nt":
            import subprocess
            subprocess.run(["cmd", "/c", "mklink", "/J", os.path.normpath(name), os.path.normpath(target)], check=True, capture_output=True)
        else:
            os.symlink(target, name, target_is_directory=True)

    def test_linked_folders(self):
        for name in ("project", "project/real", "outside"):
            os.mkdir(self.p(name))
        self.link_folder(self.p("outside"), self.p("project/out"))
        self.link_folder(self.p("project/real"), self.p("project/in"))
        self.link_folder(self.p("project"), self.p("alias"))
        self.link_folder(self.p("project/real"), self.p("outside/tosub"))      # leads into the project, and from there out again
        self.link_folder(self.p("outside"), self.p("project/real/jout"))
        old = os.getcwd()
        self.addCleanup(os.chdir, old)
        for start in ("project", "alias"):                      # a project that itself sits behind a link works too
            os.chdir(self.p(start))
            for target in ("out/a.txt", self.p("project/out/a.txt"), self.p("alias/out/a.txt"), self.p("outside/tosub/jout/a.txt")):
                with self.subTest(start=start, target=target), self.assertRaises(safe_write.RefusedWrite):
                    safe_write.write_text(target, "x")
            safe_write.write_text("in/a.txt", "x", replace_ok=True)
            safe_write.write_text("out/../dots.txt", "x", replace_ok=True)      # lands in the project, not beside "outside"
            self.assertTrue(os.path.exists(self.p("project/dots.txt")))
            self.assertFalse(os.path.exists(self.p("dots.txt")))
            safe_write.write_text("b.txt", "x", replace_ok=True)
        safe_write.write_text(self.p("outside/named.txt"), "x")  # a folder outside, named by its own path
        os.chdir(old)
        self.assertEqual(sorted(os.listdir(self.p("outside"))), ["named.txt", "tosub"])
        for name in ("project/real/jout", "outside/tosub", "project/out", "project/in", "alias"):     # remove the links, not what they lead to
            os.rmdir(self.p(name)) if os.name == "nt" else os.unlink(self.p(name))

    def test_refuses_missing_folder_and_folder_target(self):
        with self.assertRaises(safe_write.RefusedWrite):
            safe_write.write_text(self.p("nope/a.txt"), "x")
        os.mkdir(self.p("dir"))
        with self.assertRaises(safe_write.RefusedWrite):
            safe_write.write_text(self.p("dir"), "x", replace_ok=True)


if __name__ == "__main__":
    unittest.main()
