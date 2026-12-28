---
name: "2d-asset-ledger"
description: "Use when adding, generating, buying or importing game assets (sprites, tiles, icons, sounds, music, voice, fonts), or before a release, to record where each asset came from and check the licence recorded for each one."
---

# Asset ledger

Every asset in the game gets one row in `asset-ledger.csv` at the project root: its path, a SHA-256 of the file, where it came from, the model or author, the licence, and for generated assets the prompt, seed and workflow. The ledger is what the store pages, the credits and any later licence question are built from.

## When an asset arrives

1. Ask where it came from if the task doesn't say: generated, bought, free, handmade or placeholder.
2. Log it right after it lands in the project, before editing it further:
   `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/asset_ledger.py add <file> --source generated --model <model or file name> --prompt "<prompt>" --seed <seed> --workflow <workflow.json>`
   For bought or free assets use `--source bought` or `--source free` with `--licence`, `--licence-url` and `--author`. For the person's own work use `--source handmade --author <name>`. Several files from one batch can go in one call.
3. The script fills the licence for generated assets from the licence table and refuses to overwrite a row unless `--replace` is given. Use `--replace` only when the person says the asset was remade.
4. Run the ledger from the project root, or pass `--ledger <path>`. Files outside the ledger's folder are refused.

## Before a build or a release

Run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/asset_ledger.py check Assets --use commercial` (or `--use personal`). It exits 0 when every asset it looks at has a row and nothing is flagged, 1 when something needs a look, and 2 when an asset was made with a model whose weights don't allow the use. It looks only at png, jpg, jpeg, webp, gif, psd, aseprite, wav, ogg, mp3, flac, ttf and otf files unless you pass your own list with `--ext`. For bought and free assets it checks only that a licence is recorded, not what it allows, so read those licences yourself. Report each finding in one line:

- no ledger row: ask where the file came from, then log it
- file changed since it was logged: log it again with `--replace` and the new prompt or edit note
- in the ledger but the file is gone: ask whether to drop the row
- placeholder: list it as a release blocker
- no licence recorded, or a capped or unchecked model: say the condition, as the `2d-asset-licences` skill describes
- red: say plainly that the model's licence limits commercial use and that its terms on outputs need reading before a sale, and offer to remake it with a green model

## Rules

- Never invent a licence, author or prompt. Leave the field empty and ask.
- Keep the ledger in version control next to the game. Keep large source files and generation batches outside `Assets`.
- The ledger records what each licence says; it is not legal advice.
