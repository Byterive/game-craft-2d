# Changelog

## 0.3.0

- New skill `2d-store-launch`: Steam and itch.io image sizes and text limits with their sources, a game brief and page copy template, a capsule art brief, a trailer shot list, and a launch checklist.
- New scripts: `store_table.py`, `capsule_check.py`, `store_text.py`, `launch_checklist.py`, and the shared `image_info.py`.
- The launch checklist carries the Steam AI content answer and itch.io AI tags drafted from the asset ledger, and with `--release-date` it dates the Coming Soon, review and build steps and lists the Steam Next Fest editions the date leaves open.
- New skill `2d-localise`: finds UI text in scenes, prefabs and C#, writes a Unity Localization CSV with stable keys that keeps translations on a rescan, and checks translations (placeholders, glossary, consistency), lengths against box sizes with the W3C growth table, right-to-left needs and font coverage. It never writes inside the Unity project's own folders.
- New scripts: `loc_scan.py`, `loc_check.py`, and the shared `loc_common.py`, `unity_yaml.py`, `cs_strings.py` and `font_cmap.py`.
- New skill `2d-playtest`: reads saved Steam reviews, Discord exports, pasted itch.io comments and any CSV, masks player names and contact details with a keyed hash, tags each item with a build, merges repeats, has Claude label items in batches with a repeat check, and writes a report of the top issues by build and bug ticket drafts. The scripts never call the network.
- New scripts: `playtest.py`, and the shared `feedback_read.py`, `feedback_mask.py` and `playtest_common.py`.

## 0.2.1 (2026-12-29)

- The asset ledger flags licence text that limits selling: words such as non-commercial, CC BY-NC, personal use only or editorial use only are red for commercial use. Only licences it knows, such as CC0, MIT or CC BY 4.0, and plain permissions such as "commercial use allowed" are green. Any other text is amber: read the terms. Rows already in a ledger are checked too, so an existing ledger can show new findings, also for a store's own licence. The check reads only the English text in the row, not the licence itself, so read each licence before you sell.
- `asset_ledger.py check` looks at more file types, such as SVG, TGA, TIFF, BMP, AIFF and MP4.
- The scripts refuse to write through a linked folder that leads out of the folder they run in, and `scan_workflow.py --out` never replaces a workflow file it recognises.
- Clearer wording: a red model's licence limits commercial use, so read its terms on outputs. The itch.io note, the trademark line and the privacy contact are corrected, and the README says that the skills are not tested in claude.ai and Cowork.

## 0.2.0 (2026-12-29)

- New skills: `2d-asset-licences`, `2d-asset-ledger`, `2d-store-disclosure`.
- New modules: `2d-comfyui-local` (three FLUX.1 schnell recipes) and `2d-audio-assets`.
- New scripts, standard-library Python only: `licences.py`, `scan_workflow.py`, `asset_ledger.py`, `sprite_check.py`, `wav_check.py`, `disclosure.py`, plus the shared `png_read.py` and `safe_write.py`.
- A licence table of 41 models and tools, each with its source page and the date it was checked.
- `2d-art-pipeline` now uses the ledger and the sprite check.
- `tests/directory_check.py` checks the plugin against the directory rules before each release.
- README: a "Made by Byterive" line and a Support section.

## 0.1.2

- Listing icon declared in `plugin.json`.

## 0.1.1

- Text changes for the plugin directory.

## 0.1.0

- First release: 8 Markdown skills and 11 modules for 2D Unity games.
