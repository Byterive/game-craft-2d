import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import directory_check as dc  # noqa: E402

REPO = os.path.dirname(HERE)
README_OK = " ".join(["word"] * 45)


def make_plugin(tmp, manifest=None, readme=README_OK, extra=None):
    os.makedirs(os.path.join(tmp, ".claude-plugin"))
    data = {"name": "sample-kit", "version": "0.1.0", "description": "d", "author": {"name": "A"}, "license": "MIT"}
    if manifest:
        data.update(manifest)
    with open(os.path.join(tmp, ".claude-plugin", "plugin.json"), "w") as fh:
        json.dump(data, fh)
    with open(os.path.join(tmp, "README.md"), "w") as fh:
        fh.write(readme)
    os.makedirs(os.path.join(tmp, "skills", "one"))
    with open(os.path.join(tmp, "skills", "one", "SKILL.md"), "w") as fh:
        fh.write("---\nname: one\ndescription: Use when testing.\n---\n\nBody.\n")
    for rel, content in (extra or {}).items():
        path = os.path.join(tmp, rel)
        os.makedirs(os.path.dirname(path) or tmp, exist_ok=True)
        mode = "wb" if isinstance(content, bytes) else "w"
        with open(path, mode) as fh:
            fh.write(content)


def rules(rep, level=None):
    return [f["rule"] for f in rep.findings if level is None or f["level"] == level]


class DirectoryCheckTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def run_check(self):
        rep, _ = dc.run(self.tmp)
        return rep

    def test_clean_plugin_passes(self):
        make_plugin(self.tmp)
        rep = self.run_check()
        self.assertEqual(rep.findings, [])
        self.assertEqual(rep.exit_code(), 0)

    def test_this_repository_passes(self):
        rep, count = dc.run(REPO)
        blocking = [f for f in rep.findings if f["level"] in ("block", "hold")]
        self.assertEqual(blocking, [], blocking)
        self.assertLessEqual(count, dc.MAX_FILES)

    def test_top_level_bin_blocks(self):
        make_plugin(self.tmp, extra={"bin/tool": "#!/bin/sh\necho hi\n"})
        rep = self.run_check()
        self.assertIn("top-level bin/", rules(rep, "block"))
        self.assertEqual(rep.exit_code(), 2)

    def test_bin_below_top_level_is_fine(self):
        make_plugin(self.tmp, extra={"scripts/bin/tool.sh": "echo hi\n"})
        self.assertNotIn("top-level bin/", rules(self.run_check()))

    def test_system_files_block(self):
        make_plugin(self.tmp, extra={"skills/.DS_Store": "x", "__MACOSX/a.txt": "x"})
        self.assertEqual(rules(self.run_check(), "block").count("system file"), 2)

    def test_bad_file_names_block(self):
        make_plugin(self.tmp, extra={"docs/con.md": "x", "docs/Notes.md": "a", "docs/notes.md": "b"})
        # Windows and macOS keep one file for names that differ only by case, so only the reserved name is left there.
        both = {"Notes.md", "notes.md"} <= set(os.listdir(os.path.join(self.tmp, "docs")))
        self.assertGreaterEqual(rules(self.run_check(), "block").count("file name"), 2 if both else 1)

    def test_gitattributes_filter_blocks(self):
        make_plugin(self.tmp, extra={".gitattributes": "*.png filter=lfs diff=lfs\n# export-ignore in a comment is fine\n"})
        found = [f for f in self.run_check().findings if f["rule"] == ".gitattributes"]
        self.assertEqual(len(found), 1)
        self.assertIn("line 1", found[0]["detail"])

    def test_binary_file_is_held(self):
        make_plugin(self.tmp, extra={"scripts/blob.bin": b"\x00\x01\x02"})
        self.assertIn("binary file", rules(self.run_check(), "hold"))

    def test_png_is_not_held(self):
        make_plugin(self.tmp, extra={"assets/icon.png": b"\x89PNG\r\n\x1a\n\x00\x00"})
        self.assertEqual(rules(self.run_check(), "hold"), [])

    def test_large_text_file_is_held(self):
        make_plugin(self.tmp, extra={"skills/one/big.md": "a" * (256 * 1024)})
        self.assertIn("file size", rules(self.run_check(), "hold"))

    def test_too_many_files_is_held(self):
        make_plugin(self.tmp, extra={"refs/f%03d.md" % i: "x" for i in range(dc.MAX_FILES)})
        self.assertIn("file count", rules(self.run_check(), "hold"))

    def test_short_readme_blocks(self):
        make_plugin(self.tmp, readme="Too short.\n```\n" + README_OK + "\n```\n")
        self.assertIn("README", rules(self.run_check(), "block"))

    def test_missing_licence_blocks(self):
        make_plugin(self.tmp, manifest={"license": ""})
        self.assertIn("licence", rules(self.run_check(), "block"))

    def test_reserved_name_blocks(self):
        make_plugin(self.tmp, manifest={"name": "claude-helper"})
        self.assertIn("name", rules(self.run_check(), "block"))

    def test_non_ascii_name_blocks(self):
        make_plugin(self.tmp, manifest={"name": "kit-\u00e9"})
        self.assertIn("name", rules(self.run_check(), "block"))

    def test_missing_icon_blocks(self):
        make_plugin(self.tmp, manifest={"icon": "./assets/none.png"})
        self.assertIn("manifest", rules(self.run_check(), "block"))

    def test_command_hook_blocks(self):
        hooks = {"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "x.sh"}]}]}}
        make_plugin(self.tmp, extra={"hooks/hooks.json": json.dumps(hooks)})
        self.assertIn("command hook", rules(self.run_check(), "block"))

    def test_local_mcp_server_blocks(self):
        mcp = {"mcpServers": {"local": {"command": "node", "args": ["server.js"]}}}
        make_plugin(self.tmp, extra={".mcp.json": json.dumps(mcp)})
        self.assertIn("local MCP server", rules(self.run_check(), "block"))

    def test_remote_mcp_server_needs_https(self):
        mcp = {"mcpServers": {"remote": {"type": "http", "url": "http://example.com/mcp"}}}
        make_plugin(self.tmp, extra={".mcp.json": json.dumps(mcp)})
        self.assertIn("mcp", rules(self.run_check(), "block"))

    def test_unpinned_launcher_blocks_and_pinned_passes(self):
        # Built at run time so this file never holds an unpinned launcher line itself.
        one, two = "np" + "x", "uv" + "x"
        text = "Run `%s some-tool` then `%s other==1.2.3` and `%s pinned@1.4.1`.\n" % (one, two, one)
        make_plugin(self.tmp, extra={"skills/one/run.md": text})
        found = [f for f in self.run_check().findings if f["rule"] == "unpinned launcher"]
        self.assertEqual(len(found), 1)
        self.assertIn("some-tool", found[0]["detail"])

    def test_image_path_in_backticks_is_held(self):
        make_plugin(self.tmp, extra={"assets/logo.png": b"\x89PNG", "skills/one/use.md": "Open `assets/logo.png` first.\n"})
        self.assertIn("image path in code", rules(self.run_check(), "hold"))

    def test_front_matter_list_description_blocks(self):
        make_plugin(self.tmp, extra={"skills/two/SKILL.md": "---\nname: two\ndescription: [a, b]\n---\n"})
        self.assertIn("front matter", rules(self.run_check(), "block"))

    def test_unclosed_front_matter_blocks(self):
        make_plugin(self.tmp, extra={"skills/two/SKILL.md": "---\nname: two\ndescription: x\n"})
        self.assertIn("front matter", rules(self.run_check(), "block"))

    def test_script_not_named_in_readme_warns(self):
        make_plugin(self.tmp, extra={"scripts/tool.py": "print(1)\n"})
        self.assertIn("README", rules(self.run_check(), "warning"))

    def test_symlink_blocks(self):
        make_plugin(self.tmp)
        try:
            os.symlink("README.md", os.path.join(self.tmp, "LINK.md"))
        except (OSError, NotImplementedError):
            self.skipTest("symlinks not available")
        self.assertIn("symbolic link", rules(self.run_check(), "block"))

    def test_cli_json_and_exit_codes(self):
        make_plugin(self.tmp, extra={"bin/x": "x"})
        self.assertEqual(dc.main([self.tmp, "--json"]), 2)
        self.assertEqual(dc.main([os.path.join(self.tmp, "missing")]), 3)


if __name__ == "__main__":
    unittest.main()
