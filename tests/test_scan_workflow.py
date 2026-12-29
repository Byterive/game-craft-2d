import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import scan_workflow as sw  # noqa: E402

FIX = os.path.join(HERE, "fixtures", "workflows")


def fx(name):
    return os.path.join(FIX, name)


def by_file(rows):
    return {r["file"]: r for r in rows}


class ScanWorkflowTest(unittest.TestCase):
    def quiet(self, argv):
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
            code = sw.main(argv)
        return code, out.getvalue()

    def test_clean_schnell_workflow_is_green(self):
        rows = sw.scan([fx("schnell-sprite.editor.json")])
        self.assertEqual(len(rows), 4)
        self.assertEqual({r["status"] for r in rows}, {"green"})
        self.assertEqual(sw.worst(rows), 0)
        roles = sorted(r["role"] for r in rows)
        self.assertEqual(roles, ["VAE", "diffusion model", "text encoder", "text encoder"])

    def test_dev_workflow_with_lora(self):
        rows = by_file(sw.scan([fx("dev-with-lora.api.json")]))
        self.assertEqual(rows["flux1-dev-fp8.safetensors"]["status"], "red")
        self.assertEqual(rows["pixel-art-style.safetensors"]["role"], "LoRA")
        self.assertEqual(rows["pixel-art-style.safetensors"]["status"], "amber")
        self.assertIn("inherits", rows["pixel-art-style.safetensors"]["note"])
        self.assertEqual(rows["ae.safetensors"]["status"], "amber")
        self.assertEqual(rows["RealESRGAN_x4plus_anime_6B.pth"]["role"], "upscaler")
        self.assertNotIn("fp8_e4m3fn", rows)

    def test_background_removers_without_extensions(self):
        rows = by_file(sw.scan([fx("cutout.editor.json")]))
        self.assertEqual(rows["birefnet-general"]["status"], "green")
        self.assertEqual(rows["RMBG-2.0"]["status"], "red")
        self.assertEqual(rows["my_mystery_mix_v7.safetensors"]["status"], "amber")
        self.assertNotIn("knight.png", rows)

    def test_api_format_wrapped_in_prompt(self):
        rows = sw.scan([fx("wrapped.api.json")])
        self.assertEqual([r["file"] for r in rows], ["sd_xl_base_1.0.safetensors"])

    def test_green_lora_is_still_amber(self):
        tmp = tempfile.mkdtemp()
        try:
            path = os.path.join(tmp, "w.json")
            with open(path, "w") as fh:
                json.dump({"1": {"class_type": "LoraLoader", "inputs": {"lora_name": "flux1-schnell-lora.safetensors"}}}, fh)
            self.assertEqual(sw.scan([path])[0]["status"], "amber")
        finally:
            shutil.rmtree(tmp)

    def test_personal_use_turns_red_to_amber(self):
        rows = sw.scan([fx("dev-with-lora.api.json")], use="personal")
        self.assertNotIn("red", {r["status"] for r in rows})

    def test_duplicates_are_listed_once(self):
        rows = sw.scan([fx("schnell-sprite.editor.json")])
        self.assertEqual(len(rows), len({(r["role"], r["file"]) for r in rows}))

    def test_exit_codes(self):
        self.assertEqual(self.quiet([fx("schnell-sprite.editor.json")])[0], 0)
        self.assertEqual(self.quiet([fx("cutout.editor.json")])[0], 2)
        self.assertEqual(self.quiet([fx("dev-with-lora.api.json"), "--use", "personal"])[0], 1)
        self.assertEqual(self.quiet([fx("not-a-workflow.json")])[0], 3)
        self.assertEqual(self.quiet([fx("missing.json")])[0], 3)
        self.assertEqual(self.quiet([])[0], 3)
        self.assertEqual(self.quiet([fx("schnell-sprite.editor.json"), "--use", "resale"])[0], 3)

    def test_markdown_and_json_output(self):
        code, out = self.quiet([fx("cutout.editor.json")])
        self.assertIn("1 red, 1 amber, 1 green", out)
        self.assertIn("not legal advice", out)
        code, out = self.quiet([fx("cutout.editor.json"), "--json"])
        self.assertEqual(len(json.loads(out)), 3)

    def test_out_file_is_written_and_never_overwrites_input(self):
        tmp = tempfile.mkdtemp()
        try:
            wf = os.path.join(tmp, "w.json")
            shutil.copy(fx("schnell-sprite.editor.json"), wf)
            report = os.path.join(tmp, "report.md")
            self.assertEqual(self.quiet([wf, "--out", report])[0], 0)
            with open(report) as fh:
                self.assertIn("Workflow licence scan", fh.read())
            # An existing report needs --replace.
            self.assertEqual(self.quiet([wf, "--out", report])[0], 3)
            self.assertEqual(self.quiet([wf, "--out", report, "--replace"])[0], 0)
            # The input itself is refused even with --replace.
            before = open(wf).read()
            self.assertEqual(self.quiet([wf, "--out", wf, "--replace"])[0], 3)
            self.assertEqual(open(wf).read(), before)
            # Another workflow, in any format, is refused too; a JSON report is not a workflow.
            for name in ("cutout.editor.json", "dev-with-lora.api.json", "wrapped.api.json"):
                other = os.path.join(tmp, name)
                shutil.copy(fx(name), other)
                kept = open(other).read()
                self.assertEqual(self.quiet([wf, "--out", other, "--replace"])[0], 3)
                self.assertEqual(open(other).read(), kept)
            js = os.path.join(tmp, "report.json")
            self.assertEqual(self.quiet([wf, "--json", "--out", js])[0], 0)
            self.assertEqual(self.quiet([wf, "--json", "--out", js, "--replace"])[0], 0)
        finally:
            shutil.rmtree(tmp)


if __name__ == "__main__":
    unittest.main()
