"""Every skill and module is named where people and Claude look for it."""
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import directory_check as dc  # noqa: E402

ROOT = os.path.dirname(HERE)
SKILLS = os.path.join(ROOT, "skills")
MODULES = os.path.join(SKILLS, "2d-pack-index", "modules")


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
        return fh.read()


class ReleaseTest(unittest.TestCase):
    def test_readme_shows_the_manifest_version(self):
        import json
        version = json.loads(read(".claude-plugin", "plugin.json"))["version"]
        self.assertIn("Version %s " % version, read("README.md"))

    def test_readme_links_the_runbook(self):
        self.assertIn("docs/live-tests.md", read("README.md"))


class SkillListTest(unittest.TestCase):
    def skill_names(self):
        return sorted(n for n in os.listdir(SKILLS) if os.path.isdir(os.path.join(SKILLS, n)))

    def test_each_skill_has_matching_front_matter(self):
        for name in self.skill_names():
            with self.subTest(skill=name):
                fm = dc.front_matter(read("skills", name, "SKILL.md"))
                self.assertEqual(fm["name"].strip("\"'"), name)
                self.assertTrue(fm["description"].strip("\"'").startswith("Use when") or
                                fm["description"].strip("\"'").startswith("Use at"))

    def test_each_skill_is_in_the_readme_table(self):
        readme = read("README.md")
        for name in self.skill_names():
            self.assertIn("| `%s` |" % name, readme, name)

    def test_each_skill_is_named_in_the_pack_index(self):
        index = read("skills", "2d-pack-index", "SKILL.md")
        for name in self.skill_names():
            if name != "2d-pack-index":
                self.assertIn("`%s`" % name, index, name)

    def test_each_module_is_in_the_readme(self):
        readme = read("README.md")
        for f in sorted(os.listdir(MODULES)):
            if f.endswith(".md"):
                self.assertIn("`%s`" % f[:-3], readme, f)

    def test_each_module_is_listed_in_the_pack_index(self):
        index = read("skills", "2d-pack-index", "SKILL.md")
        for f in sorted(os.listdir(MODULES)):
            if f.endswith(".md"):
                self.assertIn("`%s`" % f[:-3], index, f)

    def test_scripts_named_in_skills_exist(self):
        for name in self.skill_names():
            for root, _, files in os.walk(os.path.join(SKILLS, name)):
                for f in files:
                    if not f.endswith(".md"):
                        continue
                    text = read(os.path.relpath(os.path.join(root, f), ROOT))
                    for script in re.findall(r"\$\{CLAUDE_PLUGIN_ROOT\}/(scripts/[\w./-]+\.py)", text):
                        self.assertTrue(os.path.isfile(os.path.join(ROOT, script)), "%s names %s" % (f, script))


if __name__ == "__main__":
    unittest.main()
