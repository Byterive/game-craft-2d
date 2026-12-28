import json
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import scan_workflow as sw  # noqa: E402

ROOT = os.path.dirname(HERE)
TEMPLATES = os.path.join(ROOT, "skills", "2d-pack-index", "templates", "comfyui")
MODULE = os.path.join(ROOT, "skills", "2d-pack-index", "modules", "2d-comfyui-local.md")


def templates():
    return sorted(os.path.join(TEMPLATES, f) for f in os.listdir(TEMPLATES) if f.endswith(".json"))


class ComfyTemplateTest(unittest.TestCase):
    def test_there_are_templates(self):
        self.assertGreaterEqual(len(templates()), 3)

    def test_every_model_in_every_template_is_green(self):
        for path in templates():
            with self.subTest(template=os.path.basename(path)):
                rows = sw.scan([path])
                self.assertGreaterEqual(len(rows), 4)
                self.assertEqual({r["status"] for r in rows}, {"green"}, rows)

    def test_links_point_to_nodes_that_exist(self):
        for path in templates():
            with open(path) as fh:
                graph = json.load(fh)
            with self.subTest(template=os.path.basename(path)):
                for node in graph.values():
                    for value in node["inputs"].values():
                        if isinstance(value, list):
                            self.assertIn(value[0], graph)
                types = {n["class_type"] for n in graph.values()}
                self.assertIn("SaveImage", types)
                self.assertIn("KSampler", types)

    def test_schnell_settings(self):
        for path in templates():
            with open(path) as fh:
                graph = json.load(fh)
            sampler = [n for n in graph.values() if n["class_type"] == "KSampler"][0]["inputs"]
            self.assertEqual((sampler["steps"], sampler["cfg"]), (4, 1.0))
            latent = [n for n in graph.values() if n["class_type"] == "EmptySD3LatentImage"][0]["inputs"]
            self.assertEqual(latent["width"] % 64, 0)
            self.assertEqual(latent["height"] % 64, 0)

    def test_module_lists_every_template(self):
        with open(MODULE) as fh:
            text = fh.read()
        listed = set(re.findall(r"`([\w-]+\.api\.json)`", text))
        self.assertEqual(listed, {os.path.basename(p) for p in templates()})


if __name__ == "__main__":
    unittest.main()
