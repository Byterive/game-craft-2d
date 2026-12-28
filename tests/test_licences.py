import copy
import io
import os
import sys
import unittest
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import licences  # noqa: E402

MD = os.path.join(HERE, "..", "skills", "2d-asset-licences", "references", "models.md")


class LicenceTableTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = licences.load()

    def test_table_is_valid(self):
        self.assertEqual(licences.validate(self.doc), [])

    def test_markdown_copy_is_current(self):
        with open(MD, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), licences.render_markdown(self.doc),
                             "run: python3 scripts/licences.py table > skills/2d-asset-licences/references/models.md")

    def test_validate_catches_problems(self):
        bad = copy.deepcopy(self.doc)
        bad["models"][0]["status"] = "blue"
        bad["models"][1]["id"] = bad["models"][0]["id"]
        bad["models"][2]["source"] = "http://example.com"
        bad["models"][3]["match"] = ["Not-Normal"]
        bad["models"][4]["commercial"] = "no"
        problems = "\n".join(licences.validate(bad))
        for text in ("status must be", "is repeated", "https://", "normalized", "commercial no must be red"):
            self.assertIn(text, problems)
        self.assertEqual(licences.validate({"models": []}), ["models must be a non-empty list"])

    def test_every_red_entry_says_why(self):
        for m in self.doc["models"]:
            if m["status"] == "red":
                self.assertTrue(m["terms"])

    def check(self, name, expected_id, status):
        entry, _ = licences.match(self.doc, name)
        self.assertIsNotNone(entry, name)
        self.assertEqual(entry["id"], expected_id, name)
        self.assertEqual(licences.verdict(entry), status, name)

    def test_common_comfyui_file_names(self):
        cases = [
            ("flux1-schnell.safetensors", "flux1-schnell", "green"),
            ("flux1-schnell-fp8-e4m3fn.safetensors", "flux1-schnell", "green"),
            ("flux1-dev-fp8.safetensors", "flux1-dev", "red"),
            ("flux1-kontext-dev.safetensors", "flux1-dev", "red"),
            ("FLUX1/flux1-fill-dev.safetensors", "flux1-dev", "red"),
            ("z_image_turbo_bf16.safetensors", "z-image-turbo", "green"),
            ("qwen_image_fp8_e4m3fn.safetensors", "qwen-image", "green"),
            ("qwen_image_edit_2509_fp8.safetensors", "qwen-image-edit", "green"),
            ("sd_xl_base_1.0.safetensors", "sdxl-base", "green"),
            ("sd_xl_turbo_1.0_fp16.safetensors", "sdxl-turbo", "amber"),
            ("sd3.5_large.safetensors", "sd3", "amber"),
            ("stable_audio_open_1.0.safetensors", "stable-audio-open", "amber"),
            ("ace_step_1.5_turbo.safetensors", "ace-step-1.5", "green"),
            ("ace_step_v1_3.5b.safetensors", "ace-step", "amber"),
            ("musicgen-small.bin", "musicgen", "red"),
            ("RealESRGAN_x4plus_anime_6B.pth", "real-esrgan", "amber"),
            ("BiRefNet-general-epoch_244.pth", "birefnet", "green"),
            ("RMBG-2.0.safetensors", "rmbg", "red"),
            ("wan2.2_ti2v_5B_fp16.safetensors", "wan", "green"),
            ("umt5_xxl_fp8_e4m3fn_scaled.safetensors", "umt5", "green"),
            ("t5xxl_fp8_e4m3fn.safetensors", "flux-text-encoders", "green"),
            ("clip_l.safetensors", "flux-text-encoders", "green"),
            ("ae.safetensors", "flux-vae", "amber"),
            ("kokoro-v1_0.pth", "kokoro", "green"),
            ("chatterbox", "chatterbox", "green"),
            ("F5TTS_Base.safetensors", "f5-tts", "red"),
        ]
        for name, mid, status in cases:
            with self.subTest(name=name):
                self.check(name, mid, status)

    def test_lookup_by_id(self):
        self.check("flux1-schnell", "flux1-schnell", "green")

    def test_unknown_name_is_amber(self):
        entry, _ = licences.match(self.doc, "my_custom_model_v3.safetensors")
        self.assertIsNone(entry)
        self.assertEqual(licences.verdict(entry), "amber")

    def test_personal_use_turns_red_to_amber(self):
        entry, _ = licences.match(self.doc, "flux1-dev.safetensors")
        self.assertEqual(licences.verdict(entry, "commercial"), "red")
        self.assertEqual(licences.verdict(entry, "personal"), "amber")

    def test_cli_exit_codes(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(licences.main(["lookup", "flux1-schnell.safetensors"]), 0)
            self.assertEqual(licences.main(["lookup", "unknown.ckpt"]), 1)
            self.assertEqual(licences.main(["lookup", "flux1-dev.safetensors", "flux1-schnell"]), 2)
            self.assertEqual(licences.main(["lookup", "flux1-dev.safetensors", "--use", "personal"]), 1)
            self.assertEqual(licences.main(["lookup", "x", "--use", "resale"]), 3)
            self.assertEqual(licences.main(["validate"]), 0)
            self.assertEqual(licences.main(["nope"]), 3)

    def test_cli_json(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            licences.main(["lookup", "kokoro", "--json"])
        self.assertIn('"status": "green"', buf.getvalue())


if __name__ == "__main__":
    unittest.main()
