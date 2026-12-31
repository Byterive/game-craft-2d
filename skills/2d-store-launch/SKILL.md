---
name: "2d-store-launch"
description: "Use when getting a game ready for a Steam or itch.io store page: capsule and screenshot sizes, page copy, tags, an art brief, a trailer shot list, the AI disclosure and a launch checklist."
---

# Store launch kit

Steam and itch.io each want a set of images in fixed sizes and a page of text within limits. The sizes and limits this kit uses are in `references/store-assets.md` next to this file, and the dated launch steps are in `references/launch-timeline.md`, each with its source page, the date it was checked and whether that page is the store's own (official) or a third-party guide (community).

## Sizes and limits

- Read `references/store-assets.md` before you suggest a size or a limit, and say the checked date when it matters. For a community figure, say that the store publishes no number and the person should check the form.
- To print one store's list: `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/store_table.py show steam` (or `itch`).
- Stores change these. If the person says the form shows something else, believe the form.

## Page copy

1. Start from a one-page brief. Copy `templates/game-brief.md` from this skill's folder into the game's repository (for example `store/game-brief.md`) and fill it in with the person. Ask about gaps; don't invent features, numbers or comparisons.
2. Draft the copy into `store/page-copy.md`, laid out like `templates/page-copy.md`: Short description, About this game, Features, Tags. Write from the brief only.
   - Short description: one or two plain sentences with the hook. No dates or "now available".
   - About: short paragraphs, the hook first. No links or web addresses; those go in the store editor's link fields.
   - Tags: at least 5 for Steam, and put the five that describe the game best first, since Steam weighs the top ones most.
3. Check it: `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/store_text.py check store/page-copy.md --store steam` (`itch` or `both`). It prints the short description length against the limit, time-based text, links, long paragraphs and the tag count. It writes nothing. The 300-character limit is what developers report; Steam's page says only "a few hundred characters".
4. Rewrite until it has no red lines, then read it with the person. The check says nothing about whether the copy is good.

## Images

To check the images before upload, put them in one folder and run:
`python3 ${CLAUDE_PLUGIN_ROOT}/scripts/capsule_check.py store-art --store steam` (`itch` or `both`).
It matches each file to a slot by a word in its name (header, small, main, vertical, screenshot, hero, logo, cover), then by size, and prints what a store will refuse (red), what to look at (amber) and the text rules it can't see, such as no text on the library hero. Use `--slot library_header=art.png` when a name doesn't say. It writes nothing.

## Art brief and trailer plan

- For the artist: copy `templates/capsule-art-brief.md` into the game's repository and fill the top three lines from the game brief. It lists every file, size and text rule, with the file names `capsule_check.py` matches.
- For the trailer: copy `templates/trailer-shot-list.md` and fill one row per shot with the person. Lead with gameplay in the first seconds, as the template says.
- Check the art that comes back with `capsule_check.py` before anything is uploaded.

## Launch checklist and AI disclosure

1. Run the ledger check from the `2d-store-disclosure` skill first and settle what it finds.
2. Write the checklist: `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/launch_checklist.py --store steam --title "<game name>"` (`--art`, `--copy`, `--ledger` and `--out` if the files are not at `store-art`, `store/page-copy.md`, `asset-ledger.csv` and `store/launch-checklist.md`).
3. It runs the image check and the copy check and ticks what passed, and it embeds the Steam AI content answer and the itch.io AI tags that `disclosure.py` drafts from the ledger, so the store form and the credits say the same thing. It never touches its inputs and won't replace an existing checklist without `--replace`. Exit code 1 means a check found something open.
4. Ask for the planned release date and add `--release-date YYYY-MM-DD`. The checklist then gives the day each step is due (store page review, Coming Soon page, build review, tags) and which Steam Next Fest editions that date leaves open, from `references/launch-timeline.md`. A date that has already passed is marked. The Next Fest rules matter: one festival per title, and the game must not release before it ends.
5. Go through the open items with the person. The bracketed gaps in the AI answer are theirs to fill, as the `2d-store-disclosure` skill says.

The person writes, uploads and submits the store page. Draft and check; don't submit.
