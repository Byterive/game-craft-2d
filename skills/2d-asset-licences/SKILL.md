---
name: "2d-asset-licences"
description: "Use when choosing an AI model or tool to make game art, sound, music or voice, or when asked whether a model, LoRA or ComfyUI workflow is safe to use in a game that will be sold."
---

# Asset model licences

This skill helps pick models whose code and weights allow the use the person plans. It reports what each licence says; it is not legal advice, and the person decides.

1. Ask, or read from the project, how the game will be used: personal, free release, or sold. If sold, ask whether yearly revenue could pass USD 1M, because several licences cap commercial use there.
2. Look up each model before recommending it:
   `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/licences.py lookup <name or file> --use commercial`
   (use `python` on Windows). It prints green, amber or red with the weights licence, the terms, the source page and the date checked. Exit code 0 is green, 1 amber or unknown, 2 red.
3. For a ComfyUI workflow, scan the models it loads (checkpoint, diffusion model, text encoders, VAE, LoRAs, upscalers, background removers). Custom loader nodes can be missed, so compare the list with the workflow:
   `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/scan_workflow.py <workflow.json> --use commercial`
   It reads both the editor's saved workflow and the API format, prints a Markdown table, and exits 0 green, 1 amber, 2 red. Add `--out report.md` to save it; an existing report needs `--replace`, and a workflow file it recognises is never overwritten.
4. Recommend green models first. The full table is in `references/models.md` next to this file.
5. For amber, say the condition in one line (revenue cap, licence not stated, file name shared by two licences) and what would settle it.
6. For red, say plainly that the weights licence limits commercial use and that its terms on outputs need reading before a sale, and offer the green model for the same job.

## Traps to check every time

- Code and weights can differ: MusicGen, AudioGen and MAGNeT have MIT code but CC BY-NC weights. The weights are what runs.
- A workflow loads several models. Check the text encoders, the VAE, the upscaler and the background remover, not only the main model.
- A LoRA carries its own licence and inherits the limits of the base model it was trained on. A LoRA made for FLUX.1 [dev] is non-commercial.
- `ae.safetensors` ships with both FLUX.1 [schnell] (Apache-2.0) and FLUX.1 [dev] (non-commercial). Download it from the schnell repository.
- BRIA RMBG background removal is non-commercial; BiRefNet through rembg is MIT.
- Chatterbox adds an inaudible watermark to every file. Only clone a voice the owner agreed to.
- Licences change. If the table's checked date is more than six months old, or the model is not in the table, open the model card before relying on it.

## When a model is not in the table

Read its model card and repository licence. Report the code licence and the weights licence separately, and treat it as amber until both are known. Suggest adding it to `references/models.json` in this plugin's repository.
