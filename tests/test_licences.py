import copy
import io
import os
import sys
import time
import unittest
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import asset_ledger  # noqa: E402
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


class TextLimits(unittest.TestCase):
    CASES = {
        "red": ["CC BY-NC 4.0", "cc-by-nc-sa", "CC_BY_NC", "BY-NC-ND 4.0", "CC BY-NC4.0", "Attribution-NonCommercial 4.0", "Non-commercial", "non commercial use",
                "Noncommercial", "Non\u2011commercial", "Free for personal use only", "Personal use only", "personal-use-only", "For personal use only.",
                "Only for personal use", "Editorial use only", "Not for commercial use", "No commercial use", "Commercial use not allowed",
                "Commercial use is prohibited", "Non-commercial; contact us for a commercial licence", "No commercial or non-commercial use",
                "Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International", "CCBYNC", "CC BYNC 4.0", "Not to be used commercially",
                "May not be used for commercial purposes", "May not be used for personal or commercial work", "Cannot be used commercially",
                "Not free for commercial use", "Commercial use: no", "Commercial use: not allowed", "Commercial use isn't allowed", "Don't use commercially", "Can\u2019t be used commercially",
                "Commercial use disallowed", "Commercial use is excluded", "commercial = false", "Free for personal projects only", "Free for private use only",
                "NC", "NC licence", "NC-SA", "CC BY 4.0 NC", "CC-BY-4.0-NC", "CC BY, NC", "CC BY/NC", "AttributionNonCommercial", "Commercial use is banned",
                "Commercial use denied", "Commercial use is illegal", "Commercial use unauthorised", "Commercial use is off limits", "Commercial use barred",
                "non-\ncommercial", "non- commercial", "non\u2212commercial", "non-comm\u00adercial"],
        "amber": ["All rights reserved", "Free for personal use", "Editorial", "Educational use", "Unknown", "Not stated", "ask the author", "Free?", "Personal",
                  "You may not sell games made with this", "Do not sell", "Not to be included in games that are sold", "Sale of products using this font is forbidden",
                  "MIT " * 600, "Non-profit only", "Fan use only", "Personal licence (1 user)", "Commercial use requires a licence",
                  "Free for personal use, commercial license available", "Personal use / commercial license sold separately", "For commercial use contact the author",
                  # wordings that no rule knows, most of them from a review: never green
                  "Commercial use violates the licence", "Commercial use is against the licence", "Commercial and non-commercial use prohibited",
                  "Free except commercial use", "All uses except commercial", "Any use other than commercial", "Everything except selling", "Free unless used commercially",
                  "Excl. commercial use", "No fees or commercial use", "No sale or credit", "Not for sale royalty free", "Paid licence required for commercial use",
                  "For commercial use buy a licence", "Strictly personal", "Limited to personal projects", "Personal project use only", "Home use only", "Private use",
                  "Not for profit use only", "No for-profit use", "Not for business use", "It's illegal to sell this", "Cannot be used to make money", "No resale",
                  "Resale forbidden", "No monetization", "Game jam only", "Internal use only", "No comercial use", "Commercial use allowed for members",
                  "Commercial use allowed: no", "Nothing here is free for commercial use", "Commercial use permitted under a paid plan", "MIT for the code", "Non MIT",
                  "CC BY 4.0 except in games", "Commercial use allowed \u274c", "MIT until 2025", "Commercial use", "Free", "Royalty-free", "and", "...",
                  "Asset store licence", "Unity Asset Store EULA", "Commercial licence", "Pixabay Content License", "ArtStation Standard Commercial License",
                  "Commercial use permitted, not for resale", "Personal/commercial", "Creative Commons", "GPL", "Lizenz: frei",
                  "No attribution or commercial use allowed", "No credit or commercial use permitted", "No attribution/commercial use allowed",
                  "No credit & commercial use allowed", "Without credit or commercial use allowed", "No attribution or commercial projects allowed",
                  "No credit or royalty-free commercial use allowed", "[ ] Commercial use allowed", "( ) Commercial use allowed", "[] CC0"],
        "green": ["CC0", "CC0-1.0", "cc0 1.0 Universal", "CC BY 4.0", "CC-BY-SA 4.0", "CC BY-ND 4.0", "CC_BY_4.0", "Creative Commons Attribution 4.0 International", "MIT", "MIT License",
                  "The MIT Licence", "Licence: MIT", "Apache-2.0", "Apache License, Version 2.0", "OFL-1.1", "SIL Open Font License 1.1", "SIL Open Font License", "Public domain",
                  "GPL-3.0", "GPLv3", "BSD-3-Clause", "CreativeML Open RAIL++-M", "MIT or Apache-2.0", "CC0 (public domain)", "CC BY 4.0, attribution required", "Released under CC BY 4.0",
                  "Free for personal and commercial use", "Free for commercial and non-commercial use", "Free for both commercial and personal use", "Commercial use allowed",
                  "Commercial use: yes", "Free for commercial use", "Free to use in non-commercial and commercial games", "No attribution, commercial use ok",
                  "Commercial use: allowed, no attribution required", "May be used in commercial games", "Royalty-free, commercial use allowed",
                  "No attribution required, commercial use allowed", "CC0, no attribution or credit required", "MIT or Apache-2.0, no attribution required"],
    }

    def test_texts(self):
        for status, texts in self.CASES.items():
            for text in texts:
                with self.subTest(text):
                    self.assertEqual(licences.text_limits(text)[0], status)

    def test_a_very_long_text_is_not_slow(self):
        start = time.perf_counter()
        for text in ("by-aa-" * 50000, "personal and " * 50000, "not " * 50000, " " * 200000):
            licences.text_limits(text)
        self.assertLess(time.perf_counter() - start, 2)

    def test_creative_commons_address(self):
        self.assertEqual(licences.text_limits("Creative Commons", "https://creativecommons.org/licenses/by-nc/4.0/")[0], "red")
        for path in ("by-nc-sa/4.0/", "by-nd-nc/1.0/", "nc/1.0/", "nc-sa/1.0/"):
            self.assertEqual(licences.text_limits("Creative Commons", "https://creativecommons.org/licenses/" + path)[0], "red", path)
        self.assertEqual(licences.text_limits("Creative Commons", "https://creativecommons.org/licenses/by/4.0/")[0], "green")
        self.assertEqual(licences.text_limits("Creative Commons, no selling", "https://creativecommons.org/licenses/by/4.0/")[0], "amber")

    def test_table_texts_never_make_a_green_model_worse(self):
        doc = licences.load()
        for m in doc["models"]:
            if m["status"] == "green":
                row = {"source": "generated", "model": m["id"], "licence": m["weights_licence"], "licence_url": m["source"]}
                self.assertEqual(asset_ledger.status_for(row, "commercial", doc), "green", m["id"])

    def test_one_extra_word_is_never_green(self):
        for text in self.CASES["green"]:
            for word in ("no", "not", "except", "banned", "unless", "paid", "if", "only", "x", "0", "\u274c", "?"):
                for mixed in (word + " " + text, text + " " + word, text + ", " + word):
                    if word == "only" and mixed.startswith("GPL") and "," not in mixed:
                        continue                                # "GPL-3.0 only" is the name of a licence
                    with self.subTest(mixed):
                        self.assertNotEqual(licences.text_limits(mixed)[0], "green")


if __name__ == "__main__":
    unittest.main()
