# Model and tool licences

Generated from models.json by `scripts/licences.py table`. Licence table for models and tools used to make 2D game assets. Not legal advice. Each entry gives what the linked page said on the checked date. For 24 of the 41 that page is a third-party summary, not the model card. Licences change, so check the model card before you ship.

| Status | Model | Kind | Code licence | Weights licence | Terms | Checked |
| --- | --- | --- | --- | --- | --- | --- |
| green | [Pixelorama](https://github.com/Orama-Interactive/Pixelorama) | art-tool | MIT | No model | Pixel editor with command-line export. | 2026-12-28 |
| green | [BiRefNet](https://huggingface.co/ZhengPeng7/BiRefNet) | cutout | MIT | MIT | Use through rembg (MIT) with the birefnet models. | 2026-12-28 |
| green | [Qwen-Image-Edit](https://localaimaster.com/blog/local-image-model-licenses-commercial-use) | edit | Apache-2.0 | Apache-2.0 | Image editing model. | 2026-12-28 |
| green | [Chroma1-HD](https://money-lab.app/blog/open-source-ai-models-commercial-use-licence-table-2026) | image | Apache-2.0 | Apache-2.0 | Built on the FLUX schnell architecture, avoiding the dev licence. | 2026-12-28 |
| green | [FLUX.1 [schnell]](https://huggingface.co/black-forest-labs/FLUX.1-schnell) | image | Apache-2.0 (reference code) | Apache-2.0 | Model card allows personal, scientific and commercial use. | 2026-12-28 |
| green | [FLUX.2 [klein] 4B](https://money-lab.app/blog/open-source-ai-models-commercial-use-licence-table-2026) | image | See model card | Apache-2.0 | Only the 4B size is listed as Apache-2.0; check other sizes separately. | 2026-12-28 |
| green | [HiDream-I1](https://money-lab.app/blog/open-source-ai-models-commercial-use-licence-table-2026) | image | MIT | MIT | Loads a Llama 3.1 text encoder, which has its own licence. | 2026-12-28 |
| green | [Qwen-Image](https://huggingface.co/Qwen/Qwen-Image) | image | Apache-2.0 | Apache-2.0 | 20B; strong text rendering. | 2026-12-28 |
| green | [Stable Diffusion XL base 1.0](https://localaimaster.com/blog/local-image-model-licenses-commercial-use) | image | CreativeML Open RAIL++-M | CreativeML Open RAIL++-M | Commercial use allowed with use-based limits that must be passed on to anyone you give the model to. Check each LoRA separately. | 2026-12-28 |
| green | [Z-Image-Turbo](https://huggingface.co/Tongyi-MAI/Z-Image-Turbo) | image | Apache-2.0 | Apache-2.0 | 6B; the card says it fits 16 GB, so quantise for 12 GB. | 2026-12-28 |
| green | [LDtk](https://github.com/deepnight/ldtk) | level-tool | MIT | No model | Level editor with JSON levels. | 2026-12-28 |
| green | [ACE-Step 1.5](https://huggingface.co/ACE-Step/Ace-Step1.5) | music | MIT | MIT | The card says generated music can be used commercially. The card says it runs in under 4 GB of VRAM. | 2026-12-28 |
| green | [YuE](https://money-lab.app/blog/open-source-ai-models-commercial-use-licence-table-2026) | music | Apache-2.0 | Apache-2.0 | Songs with vocals; often needs 24 GB or more. | 2026-12-28 |
| green | [jsfxr](https://github.com/chr15m/jsfxr) | sfx-tool | Unlicense | No model | Generates retro sound effects from parameters; no GPU. | 2026-12-28 |
| green | [T5-XXL and CLIP-L text encoders (FLUX)](https://huggingface.co/comfyanonymous/flux_text_encoders) | text-encoder | Apache-2.0 | Apache-2.0 (comfyanonymous/flux_text_encoders) | The repository that ComfyUI points to is Apache-2.0. | 2026-12-28 |
| green | [UMT5-XXL text encoder (Wan)](https://huggingface.co/Wan-AI/Wan2.1-T2V-1.3B) | text-encoder | Apache-2.0 | Apache-2.0 | Ships with Wan under the same licence. | 2026-12-29 |
| green | [Wan 2.1 and 2.2](https://money-lab.app/blog/open-source-ai-models-commercial-use-licence-table-2026) | video | Apache-2.0 | Apache-2.0 | The 1.3B and 5B sizes suit 12 GB for animation frames. | 2026-12-28 |
| green | [Chatterbox](https://huggingface.co/ResembleAI/chatterbox) | voice | MIT | MIT | Every file carries an inaudible PerTh watermark. Clone only voices you have consent for. | 2026-12-28 |
| green | [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) | voice | Apache-2.0 (hexgrad/kokoro) | Apache-2.0 | 82M, 8 languages, 54 voices in v1.0; runs on CPU. | 2026-12-28 |
| amber | [U2-Net and IS-Net (rembg defaults)](https://github.com/danielgatis/rembg) | cutout | See source repos | Not stated on the rembg page | Check xuebinqin/U-2-Net and xuebinqin/DIS before commercial use. | 2026-12-28 |
| amber | [SDXL-Turbo](https://money-lab.app/blog/open-source-ai-models-commercial-use-licence-table-2026) | image | See model card | Stability AI Community License | Commercial use only under USD 1M total annual revenue. | 2026-12-28 |
| amber | [Stable Diffusion 3 and 3.5](https://localaimaster.com/blog/local-image-model-licenses-commercial-use) | image | See model card | Stability AI Community License | Commercial use only under USD 1M total annual revenue; above that an Enterprise licence is needed. | 2026-12-28 |
| amber | [ACE-Step (versions before 1.5)](https://github.com/ace-step/ACE-Step-1.5) | music | See repo | Not checked | Only version 1.5 was checked. | 2026-12-28 |
| amber | [DiffRhythm](https://money-lab.app/blog/open-source-ai-models-commercial-use-licence-table-2026) | music | Apache-2.0 | Apache-2.0 song model; Stability AI Community License decoder | The decoder limits commercial use to under USD 1M annual revenue. | 2026-12-28 |
| amber | [Stable Audio Open and Open Small](https://money-lab.app/blog/open-source-ai-models-commercial-use-licence-table-2026) | music | See model card | Stability AI Community License | Commercial use only under USD 1M annual revenue. | 2026-12-28 |
| amber | [Llama 3.x text encoders](https://money-lab.app/blog/open-source-ai-models-commercial-use-licence-table-2026) | text-encoder | Llama licence | Llama Community License | Commercial use with conditions; read the Llama licence. | 2026-12-28 |
| amber | [Qwen2.5-VL and Qwen3 text encoders](https://money-lab.app/blog/open-source-ai-models-commercial-use-licence-table-2026) | text-encoder | See model card | Not checked | Check the exact size: some Qwen sizes use a research licence. | 2026-12-28 |
| amber | [Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN) | upscale | BSD-3-Clause | Not stated on the project page | Code is BSD-3-Clause; the release weights state no licence on the page. | 2026-12-28 |
| amber | [FLUX VAE (ae.safetensors)](https://huggingface.co/black-forest-labs/FLUX.1-schnell) | vae | Apache-2.0 (reference code) | Apache-2.0 in the schnell repository; dev terms in the dev repository | The same file name ships in both repositories. Download it from FLUX.1 [schnell]. | 2026-12-28 |
| amber | [Hunyuan image and video](https://money-lab.app/blog/open-source-ai-models-commercial-use-licence-table-2026) | video | See model card | Tencent Hunyuan Community License | Excludes the EU, UK and South Korea for the video model; read the terms. | 2026-12-28 |
| amber | [LTX-2](https://money-lab.app/blog/open-source-ai-models-commercial-use-licence-table-2026) | video | See model card | LTX-2 Community License | Commercial use only under USD 10M annual revenue. | 2026-12-28 |
| amber | [LTX-Video (before LTX-2)](https://money-lab.app/blog/open-source-ai-models-commercial-use-licence-table-2026) | video | See model card | Not checked | Only LTX-2 was checked. | 2026-12-28 |
| red | [BRIA RMBG-1.4 and RMBG-2.0](https://github.com/danielgatis/rembg) | cutout | See model card | CC BY-NC 4.0 or BRIA licence | Self-hosted commercial use needs a paid agreement with BRIA. Use BiRefNet instead. | 2026-12-28 |
| red | [FLUX.1 [dev] family (dev, Kontext dev, Fill dev, Canny dev, Depth dev)](https://localaimaster.com/blog/local-image-model-licenses-commercial-use) | image | Apache-2.0 (reference code) | FLUX.1 [dev] Non-Commercial License | Commercial use of the model needs a licence from Black Forest Labs. LoRAs trained on it inherit these terms. | 2026-12-28 |
| red | [FLUX.2 [dev]](https://localaimaster.com/blog/local-image-model-licenses-commercial-use) | image | See model card | FLUX Non-Commercial License | Same restriction as FLUX.1 [dev]. | 2026-12-28 |
| red | [Stable Cascade](https://money-lab.app/blog/open-source-ai-models-commercial-use-licence-table-2026) | image | See model card | Stability non-commercial licence | Non-commercial. | 2026-12-28 |
| red | [MusicGen, AudioGen and MAGNeT (AudioCraft)](https://money-lab.app/blog/open-source-ai-models-commercial-use-licence-table-2026) | music | MIT | CC BY-NC 4.0 | The code is MIT but the weights you run are non-commercial. | 2026-12-28 |
| red | [Coqui XTTS-v2](https://money-lab.app/blog/open-source-ai-models-commercial-use-licence-table-2026) | voice | See repo | Coqui Public Model License | Non-commercial. | 2026-12-28 |
| red | [F5-TTS](https://money-lab.app/blog/open-source-ai-models-commercial-use-licence-table-2026) | voice | See repo | CC BY-NC 4.0 | Non-commercial weights. | 2026-12-28 |
| red | [Fish Speech and OpenAudio S1-mini](https://money-lab.app/blog/open-source-ai-models-commercial-use-licence-table-2026) | voice | See repo | CC BY-NC-SA 4.0 | Non-commercial weights. | 2026-12-28 |
| red | [Spark-TTS](https://money-lab.app/blog/open-source-ai-models-commercial-use-licence-table-2026) | voice | See repo | CC BY-NC-SA 4.0 | Non-commercial weights. | 2026-12-28 |
