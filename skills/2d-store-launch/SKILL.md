---
name: "2d-store-launch"
description: "Use when getting a game ready for a Steam or itch.io store page: capsule and screenshot sizes, page copy, tags, an art brief, a trailer shot list, the AI disclosure and a launch checklist."
---

# Store launch kit

Steam and itch.io each want a set of images in fixed sizes and a page of text within limits. The sizes and limits this kit uses are in `references/store-assets.md` next to this file, each with its source page, the date it was checked and whether that page is the store's own (official) or a third-party guide (community).

1. Read `references/store-assets.md` before you suggest a size or a limit, and say the checked date when it matters. For a community figure, say that the store publishes no number and the person should check the form.
2. To print one store's list: `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/store_table.py show steam` (or `itch`).
3. To check the images before upload, put them in one folder and run:
   `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/capsule_check.py store-art --store steam` (`itch` or `both`).
   It matches each file to a slot by a word in its name (header, small, main, vertical, screenshot, hero, logo, cover), then by size, and prints what a store will refuse (red), what to look at (amber) and the text rules it can't see, such as no text on the library hero. Use `--slot library_header=art.png` when a name doesn't say. It writes nothing.
4. Stores change these. If the person says the form shows something else, believe the form.
