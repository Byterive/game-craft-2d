# Local ComfyUI recipes (permissive models only)

For people who run ComfyUI on their own machine. Running these recipes needs Claude Code on the same machine as ComfyUI; on claude.ai, use the recipes as instructions the person follows.

## Models (all green in the licence table)

- Image: FLUX.1 [schnell] as `flux1-schnell-fp8-e4m3fn.safetensors` in `models/diffusion_models`.
- Text encoders: `t5xxl_fp8_e4m3fn.safetensors` and `clip_l.safetensors` from comfyanonymous/flux_text_encoders, in `models/text_encoders`.
- VAE: download `ae.safetensors` from the FLUX.1 [schnell] repository and save it as `flux1-schnell-ae.safetensors` in `models/vae`. The dev repository ships a file with the same name under non-commercial terms; the new name lets the licence scan tell them apart.
- Background removal: rembg with a BiRefNet model (both MIT), outside ComfyUI: `rembg i -m birefnet-general in.png out.png`. Ask before installing rembg, and pin the version you install. Don't use BRIA RMBG, which is non-commercial.
- Don't use FLUX.1 [dev], Kontext dev or their LoRAs for a game that will be sold.

## Recipes

API-format workflows in `templates/comfyui/` next to the pack index:

| template | makes | size, batch |
|---|---|---|
| `sprite-flux-schnell.api.json` | a character or prop on a plain background | 1024x1024, 2 |
| `tile-flux-schnell.api.json` | a top-down ground texture | 512x512, 4 |
| `background-flux-schnell.api.json` | a wide parallax layer | 1536x640, 1 |

Schnell works in 4 steps with cfg 1.0, euler and simple. Change the prompt text in node 4 and the seed in node 7; keep the style words from the game's style file in every prompt so a set stays consistent.

1. Scan the template, or any workflow the person brings, before running it: `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/scan_workflow.py <file> --use commercial`.
2. Queue it with the person's own ComfyUI, at the address they give (usually `http://127.0.0.1:8188`): POST `{"prompt": <the template JSON>}` to `/prompt`. Send nothing to any other host.
3. Remove the background with rembg, then check the result: `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/sprite_check.py out.png` (add `--tile` for tiles).
4. Log every kept file with `asset_ledger.py add --source generated --model flux1-schnell --prompt ... --seed ... --workflow <template>`.

## 12 GB of VRAM

These are starting points to test on the machine, not measured settings. Use the fp8 model and fp8 T5. If ComfyUI runs out of memory, start it with `--lowvram`, lower the batch size, or use a GGUF build of schnell through the ComfyUI-GGUF custom node (check the quantised file's licence: it should say Apache-2.0, the same as schnell).

## Pixel art

Generate larger than the target, then scale down with nearest-neighbour and reduce to the game's palette by hand or in Pixelorama (MIT). Don't upscale pixel art with an AI upscaler; it softens the grid.

## Tiles

Generation doesn't guarantee seamless edges. Check with `sprite_check.py --tile`; if the seam is flagged, offset the tile by half its size, repaint the cross-shaped seam, offset back and check again.
