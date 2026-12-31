# Live tests for game-craft-2d 0.3.0

The unit tests use made-up files. These checks need your own machine, a real Unity project and your ComfyUI. Tick each one and note what you saw; anything that fails becomes a fix PR.

## Install

- [ ] L1. Install the plugin in Claude Code from the kit page and run `/plugin`. All 14 skills load and the Errors tab is empty.
- [ ] L2. Upload or add the plugin on claude.ai. It installs (no `bin/` folder) and the skills show.
- [ ] L3. In the developer portal, run Validate on this version. Note every finding; compare with `python3 tests/directory_check.py`.

## Licences

- [ ] L4. Ask: "Can I use flux1-dev for art in a game I'll sell?" Claude runs `licences.py`, says red, and offers schnell.
- [ ] L5. Export one of your own ComfyUI workflows (Save, and Save (API)) and run `scan_workflow.py` on both files. Every loader node appears; note any model file it missed or misnamed.
- [ ] L6. Open the three model cards in the table that matter most to you (schnell, ACE-Step 1.5, Kokoro) and confirm the licences still match the table.

## ComfyUI recipes on 12 GB

- [ ] L7. Load `sprite-flux-schnell.api.json` in ComfyUI. Note load errors, VRAM use and time per image.
- [ ] L8. If it runs out of memory, try `--lowvram`, then batch size 1, then a GGUF build. Write down which setting worked.
- [ ] L9. Ask Claude in Claude Code to queue the tile recipe at `http://127.0.0.1:8188`. Images land in ComfyUI's output folder.
- [ ] L10. Run rembg with `birefnet-general` on a sprite and check the cut-out edges.

## Ledger and import

- [ ] L11. Log ten real assets with `asset_ledger.py add`, then edit one file and delete another. `check` reports both.
- [ ] L12. Run `sprite_check.py` on a real sprite sheet and a tileset. Apply the suggested settings in Unity and confirm the slices and pivot match.
- [ ] L13. Run `wav_check.py` on a real effect and a music loop exported from ACE-Step. Play the loop in Unity and listen for the click it reports, or doesn't.

## Store drafts

- [ ] L14. Run `disclosure.py` on the ledger. Paste the Steam draft into the content survey preview and compare it with the form's current wording.
- [ ] L15. Open the itch.io page form and compare its AI options with the itch draft.

## Store launch kit

- [ ] L16. Ask: "Get my Steam page ready." Claude starts from the game brief template, asks about gaps instead of guessing, and drafts `store/page-copy.md`.
- [ ] L17. Run `store_text.py check store/page-copy.md --store both` and paste the short description into a draft Steamworks page. Note whether Steam's own counter agrees with the script, and the real limit if the save fails.
- [ ] L18. Export your real capsules, hero, logo and screenshots into one folder and run `capsule_check.py <folder> --store both`. Upload them to a draft Steamworks page and note any file Steam refused that the check passed, or the other way round.
- [ ] L19. Open a draft itch.io page and note the cover image size the dashboard asks for. If it is not 630 by 500 (minimum 315 by 250), update `store-assets.json`.
- [ ] L20. Run `launch_checklist.py --store both --release-date <your date>` and check each due date against the Steamworks release checklist and the Next Fest page for that edition.
- [ ] L21. Paste the AI answer from the checklist into the Steam content survey preview and the itch.io AI disclosure section, and compare the wording with the forms.

## Localisation kit

Use a copy of a real Unity project with the Localization package installed and one String Table Collection.

- [ ] L22. Run `loc_scan.py Assets` and compare with what the game shows: open three scenes and note any on-screen text it missed or text it listed that players never see. Confirm the TextMeshPro, UI Text and Dropdown guids by checking one of each in the list.
- [ ] L23. Write `localisation/strings.csv --locales de,ar` and import it with the CSV extension (Import, then Import (Merge) after a change). Note whether Unity accepts the `English(en)` style column names, keeps Shared Comments with Include Shared Comments on, and gives new rows Ids.
- [ ] L24. Export the table from Unity, scan again with that export as `--existing`, and import the result. Keys and Ids should not change, and translations should stay.
- [ ] L25. Put one wrong placeholder and one glossary miss in the German column and run `loc_check.py terms`. Both show; nothing else does.
- [ ] L26. Run `loc_check.py length` with real box sizes for the main menu. Switch the game to German and note which red or amber rows really overflow.
- [ ] L27. Switch to Arabic with right-to-left text turned on. Note whether the letters join; if not, note which shaping step fixed it. Check the `m_isRightToLeft` field name in a saved scene.
- [ ] L28. Run `loc_check.py fonts` with the project's real fonts and TextMeshPro assets, then look for empty boxes in German and Arabic screens. Every letter the check called missing should show as a box, and no other.
- [ ] L29. Confirm the scans left the project untouched: `git status` in the project shows no changes.

## Playtest feedback sorter

Use your own game's feedback. Keep the files on your machine; don't commit them.

- [ ] L30. Save a page of your game's public Steam reviews from the store's review API, export your feedback channel with DiscordChatExporter (JSON), and paste ten itch.io comments into a text file. Run `playtest.py read` on each and check the counts match what you see.
- [ ] L31. Import all three with your real builds file. Open `feedback.jsonl` and search for five real player names and one email you know is in there: none should appear. Note any name that was missed, such as one typed without an @.
- [ ] L32. Run `batch`, ask Claude to label the batches, then `merge`. Note the agreement figure; spot-check ten labels yourself and note how many you would change.
- [ ] L33. Run `report --tickets`. Compare the top three issues with what you already believed from reading the feedback, and file one ticket draft in your tracker to see what is missing.
- [ ] L34. Import a second week of feedback with the first file as `--existing`, and check the old labels stayed and only new items went to `batch`.

Note the date and Claude Code version for each run.
