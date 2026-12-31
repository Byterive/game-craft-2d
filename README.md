# game-craft-2d

2D game development notes for Unity that Claude loads when they fit the task.

Made by [Byterive](https://byterive.com).

NetSuite and integration studio. We connect business systems and share our tools.

Version 0.3.0 · early · MIT · Works with Claude Code; the skills are written for claude.ai and Cowork too, but we have not tested them there; the scripts need a place where Claude can run Python

## What it does

game-craft-2d gives Claude short checklists for common 2D game work in Unity, such as touch input, save files or screen shake. Claude picks the matching skill from what you ask, so there is no setup step.

It also gets the store page ready. It checks Steam and itch.io capsules, logos and screenshots against each store's sizes, checks the page copy against Steam's text rules, gives an artist brief and a trailer shot list, and writes a dated launch checklist that carries the AI disclosure from the asset ledger.

For new languages, it finds hard-coded UI text in scenes, prefabs and C#, writes a Unity Localization CSV with keys that stay the same from scan to scan, and checks translations for broken placeholders, glossary terms, text that won't fit, right-to-left needs and letters your fonts can't draw. It reads the project and never edits it.

After a playtest, it merges Steam reviews, Discord exports and itch.io comments into one list with player names masked, has Claude label each item as a bug, request, balance note, praise or other, and counts the top issues by build, with bug ticket drafts.

It also keeps your assets clean to ship. Before Claude suggests an AI model for art, music or voice, it checks whether the model's code and weights allow your use. It logs where every asset came from in `asset-ledger.csv`, checks sprites and WAV files before import, and drafts the Steam and itch.io AI disclosure and a credits file from the ledger.

There are no hooks and no server. The scripts listed below run only when a skill tells Claude to run them or when you ask. The `tests` folder holds checks for maintainers (see CONTRIBUTING.md).

## Get it

The commands to add game-craft-2d to one game's folder are on the [Byterive kit page](https://github.com/Byterive/kit).

Do not use it together with [unity-game-kit](https://github.com/Byterive/unity-game-kit). That plugin already contains the 2D notes, so they would appear twice. It does not have the asset licence, ledger and disclosure skills or the asset-making modules. Choose unity-game-kit if you want the notes with its Android build, checks and local art pipeline on Windows.

## Try it

Ask in plain words:

1. "Add hit-stop and a small camera shake when the player lands a hit."
2. "Design the save system for this game, with a backup if the file is corrupt."
3. "Review the match-3 board code for allocations and unseeded randomness."
4. "Is this ComfyUI workflow safe to use for art in a game that will be sold on Steam?"
5. "Check the knight sprite sheet before it is imported. It has 6 frames."
6. "Draft the Steam AI disclosure and credits from the asset ledger."
7. "Check my Steam capsules and write the launch checklist for a 29 March release."
8. "Find every hard-coded UI string and make a Localization CSV for German and Arabic."
9. "Sort the Steam reviews and the Discord feedback from the 0.3.1 build."

You can also call a skill by name, for example `/game-craft-2d:2d-game-feel`.

## The skills

| skill | what it covers |
|---|---|
| `2d-code-hygiene` | C# gameplay habits, ScriptableObject data, seeded random numbers, no per-frame allocations |
| `2d-game-feel` | feedback on events, hit-stop, camera shake and easing, with reduce-motion settings |
| `2d-ui-touch-mobile` | touch UI, safe areas, touch target sizes and input |
| `2d-performance-android` | profiling on a device and Android release rules |
| `2d-save-systems` | versioned saves, migrations, atomic writes and backups |
| `2d-art-pipeline` | checks before and during sprite, icon and tile import |
| `2d-level-pacing-prototype` | difficulty pacing, quick prototypes and scope |
| `2d-asset-licences` | picks AI models whose code and weights allow your use, and flags the traps |
| `2d-asset-ledger` | logs where each asset came from and checks the ledger before a release |
| `2d-store-disclosure` | drafts the Steam and itch.io AI disclosure and a credits file from the ledger |
| `2d-store-launch` | Steam and itch.io image sizes and text limits with their sources, page copy from a one-page brief with a text check, a check of capsules, logos and screenshots before upload, and a launch checklist with the AI disclosure from the ledger |
| `2d-localise` | finds hard-coded UI text in scenes, prefabs and C# and writes it as a Unity Localization CSV with stable keys, and checks translations for broken placeholders, glossary terms, text that won't fit, right-to-left needs and letters the fonts can't draw; the project's own files are never edited |
| `2d-playtest` | merges Steam reviews, Discord exports and itch.io comments into one masked list by build, has Claude label it in batches with a repeat check, and writes a counted report and bug ticket drafts |
| `2d-pack-index` | loads the optional modules your game turned on |

## Scripts

Claude runs these only when a skill tells it to, or when you ask. They use the Python standard library, read only the files named here, write nothing unless the line says so, and send nothing over the network.

| script | what it reads | what it writes |
|---|---|---|
| `scripts/licences.py` | the licence table that ships with this plugin | nothing; prints the licence of a model |
| `scripts/scan_workflow.py` | the ComfyUI workflow files you name, an existing file at `--out`, and the licence table | a report file only if you pass `--out`; it never replaces a workflow file it recognises |
| `scripts/asset_ledger.py` | the asset files or folders you name, the ledger CSV and the licence table | `asset-ledger.csv` (or the `--ledger` file), only for `add` |
| `scripts/sprite_check.py` | the PNG files you name | nothing; prints findings and suggested Unity import settings |
| `scripts/disclosure.py` | the ledger CSV and the licence table | `CREDITS.md`, `steam-ai-disclosure.md` and `itch-ai-disclosure.md` in the folder you name; it won't replace them without `--replace` |
| `scripts/wav_check.py` | the WAV files you name | nothing; prints levels, clipping, silence and loop clicks |
| `scripts/store_table.py` | the store size table that ships with this plugin | nothing; prints the table or one store's sizes |
| `scripts/capsule_check.py` | the store images and folders you name, and the store size table | nothing; prints the slot each image fills, size, format and transparency findings, and empty slots |
| `scripts/image_info.py` | the header of the images the store scripts name; shared code | nothing |
| `scripts/store_text.py` | the page copy file you name, and the store size table | nothing; prints short description length, time-based text, links and tag count |
| `scripts/launch_checklist.py` | the store art folder, page copy file and ledger you name, and the store, launch timeline and licence tables | `store/launch-checklist.md` (or the `--out` file); it won't replace it without `--replace` |
| `scripts/loc_check.py` | the string table CSV, glossary, box widths and fonts you name, and the language table | nothing, or a Markdown report with `--report`, never inside the Unity project's own folders |
| `scripts/loc_common.py` | nothing; shared code for the localisation scripts | the files those scripts write, never inside the Unity project's `Assets`, `Packages`, `ProjectSettings`, `Library` or `UserSettings` folders |
| `scripts/loc_scan.py` | the scene, prefab and C# files under the folders you name, and an earlier CSV with `--existing` | a Unity Localization CSV only with `--csv`, never inside the Unity project's own folders; otherwise nothing |
| `scripts/cs_strings.py` | the C# files `loc_scan.py` names; shared code | nothing |
| `scripts/unity_yaml.py` | the scene and prefab files `loc_scan.py` names; shared code | nothing |
| `scripts/font_cmap.py` | the fonts and TextMeshPro font assets `loc_check.py fonts` names; shared code | nothing |
| `scripts/playtest.py` | the feedback files, builds file, batches, labels and earlier output you name | for `import` and `merge`, the `--out` file (and a random `.mask-salt` key next to it on the first import); for `batch`, the batch files, `labels.csv` and `map.json` in `--out-dir`; for `report`, the report and optional bug ticket file; nothing for `read` |
| `scripts/feedback_mask.py` | the `.mask-salt` key; shared code | the key, once |
| `scripts/feedback_read.py` | the Steam, Discord, itch.io and CSV files `playtest.py` names; shared code | nothing |
| `scripts/playtest_common.py` | the feedback files the playtest scripts name; shared code | the files those scripts write, in the folder you name |
| `scripts/png_read.py` | the PNG files the scripts above name; shared code | nothing |
| `scripts/safe_write.py` | nothing; shared code the other scripts use | the files those scripts write, atomically, and never to a file that is itself a link or through a linked folder that leads out of the folder it runs in |

## Optional modules

List the ones you want in `gamekit.json` at the root of your repository:

```json
{ "modules": ["2d-camera", "genre-puzzle"] }
```

- **Systems:** `2d-camera`, `2d-audio`, `2d-shaders`, `2d-physics-tuning`, `2d-ai-pathing`, `2d-procedural`
- **Asset making:** `2d-comfyui-local` (local ComfyUI recipes that use only permissive models) and `2d-audio-assets` (sound effects, music loops and voices from permissive tools, with a WAV check). When you turn it on and ask for art, Claude sends the recipe to the ComfyUI address you give, usually `http://127.0.0.1:8188` on your own machine, and to no other host.
- **Genres, one per game:** `genre-puzzle`, `genre-platformer`, `genre-tower-defense`, `genre-roguelike`, `genre-card`

If the file is missing, Claude suggests modules and asks before creating it.

## Limits

- The notes are written for Unity and C#. They guide Claude; they do not build, test or sign your game.
- game-craft-2d doesn't generate art itself. The `2d-comfyui-local` module runs recipes on your own ComfyUI.
- The licence table gives each licence as stated on the linked page on the date shown. For 24 of the 41 entries that page is a third-party summary, so check the model card before you ship. It is not legal advice, and licences change.
- The ledger check reads only the licence text you recorded. Licences it knows and plain permissions pass, words such as non-commercial or personal use only are red for commercial use, and any other text is amber. It does not open the licence itself, so read each licence before you sell.
- The Steam and itch.io texts are drafts. You fill in the marked gaps and submit the forms yourself.
- Store sizes, text limits and launch dates were read from Steamworks and itch.io pages on 2026-12-31. itch.io publishes no image sizes, and Steam gives the short description limit only as "a few hundred characters", so those figures are marked community in the table. Check each store's form before you upload.
- Timings and sizes are starting points. Test them on a real device.
- The Google Play target API figure is dated 2026-11-04, and the 16 KB and 64-bit lines were checked 2026-12-09. Check the current rules before you release.
- The localisation scans read text-saved scenes and match C# patterns, so text built other ways, text in ScriptableObjects and text in images can be missed. Length checks count characters, not pixels.
- The playtest masks names and contact details by pattern; a name typed without an @ stays, so read quotes before sharing them. The counts are only as good as the labels, and the report says how often repeated items got the same label.
- Tests use made-up files. The checks that need a real Unity project, ComfyUI and the store forms are in [docs/live-tests.md](docs/live-tests.md).
- Privacy: see [PRIVACY.md](PRIVACY.md).

## Support

Ask a question or report a problem on the [issues page](https://github.com/Byterive/game-craft-2d/issues). Don't put private data in a public issue.

## Licence

License: MIT. Copyright (c) 2026 Junaid Iqbal (Byterive).

Unity, Android, Google Play, Steam, itch.io, ComfyUI and NetSuite are trademarks of their owners; this project is not affiliated with them.

*Independent project by Byterive. Not affiliated with or endorsed by Anthropic.* · [byterive.com](https://byterive.com)
