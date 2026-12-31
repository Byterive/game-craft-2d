---
name: "2d-localise"
description: "Use when adding languages to a Unity 2D game: finding hard-coded UI text, writing a Unity Localization CSV, glossary and consistency checks, text that will overflow, right-to-left languages and fonts that lack letters."
---

# Localisation kit

Unity's free Localization package keeps the string tables and imports and exports them as CSV. This kit does the work around it: find the text, write the CSV, and catch problems before a translator or a player does.

Order of work: find the text, write the string table, agree a glossary, check translations, check lengths and directions, check fonts. Each step below names its command. Translation itself is done by the person's translator or service; Claude may draft translations only when the person asks, and says they need a native speaker's review.

## Rules

- The scripts read the Unity project and never edit it. Every file they write goes outside the project's `Assets`, `Packages`, `ProjectSettings`, `Library` and `UserSettings` folders, normally into a `localisation/` folder next to them, and they refuse to write anywhere else in the project.
- They never replace one of their own inputs, never write to a link, and won't replace an existing file without `--replace`.
- Language names, right-to-left scripts and the text growth table are in `references/locales.md` next to this file, with their source.
- The column names Unity reads come from each Locale's Field Name in the CSV extension. The kit writes `English(en)`, `German(de)` and so on; if the project uses other names, pass them as they are, for example `--locales "Deutsch(de)"`.

## Find the text

1. Scan the project: `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/loc_scan.py Assets`
   It lists TextMeshPro and legacy UI Text, Dropdown options and prefab overrides in scenes and prefabs, with the object path (`Canvas/PlayButton`) and the line. Numbers and blank fields are left out.
2. Files saved in binary are skipped and named. Ask the person before changing Edit > Project Settings > Editor > Asset Serialization to Force Text; the kit itself changes nothing in the project.
3. The same scan reads C# scripts. It keeps string literals that go on screen: assigned to `.text`, passed first to `SetText`, given to `GUI`/`GUILayout` calls or to UI Toolkit constructors such as `new Label("...")`. It skips comments, log calls, exceptions and other method arguments, which are usually keys or paths, and scripts in `Editor` and `Tests` folders unless you pass `--include-editor`. It matches patterns, so text built other ways can be missed; say so when you report.
4. Notes on code text matter for translators. Text joined with `+`, `string.Format` or `$"..."` needs to become one Smart String with arguments, so a translator sees the whole sentence and can move the number.
5. A note "Unity's default text" usually means code sets the real text; a note about an unknown component means a custom script holds the text, so check that players see it.

## Write the string table

1. Write the CSV next to the project, never inside it:
   `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/loc_scan.py Assets --csv localisation/strings.csv --locales de,fr,ar`
   It has the columns the Localization package reads: Key, Id, one column per language and Shared Comments, which holds where each text was found and the notes for translators.
2. Keys come from the file, the object or class, the text and a short hash of the place, so a second scan gives the same keys. Ids stay empty for new rows; Unity gives them Ids on import.
3. After the first import, scan again into a new file with the old one as `--existing`: rows whose place matches keep their key, Id and translations, a changed English text is marked for the translator, and rows the scan no longer finds are kept and marked, so nothing typed into the old file is lost.
4. In Unity, the person imports the CSV with the CSV extension on the String Table Collection (Import, or Import (Merge) to update only the rows in the file). Include Shared Comments has to be on for the comments to survive. The column names must match each Locale's Field Name; pass the project's own names in `--locales` if they differ.

## Glossary and consistency

1. Before translation starts, make a glossary with the person: copy `templates/glossary.csv` from this skill's folder to `localisation/glossary.csv`. One row per game term: `keep` yes for names that never change (the studio, the hero), and the agreed translation per language for the rest, with a note on what the term means.
2. When translations come back, check them:
   `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/loc_check.py terms localisation/strings.csv --glossary localisation/glossary.csv --report localisation/terms-report.md`
   Red: a placeholder such as `{0}` or `%d` is missing or added, which breaks or shows the wrong value on screen. Amber: rich text tags or line breaks differ, a glossary term is not used, the same English is translated two ways, or a cell is the same as the English.
3. Send the report to the translator; don't change translations yourself unless the person asks.

## Text that won't fit, and right-to-left languages

1. Ask the person for box sizes of the tight spots (buttons, tabs, HUD labels) and write them to `localisation/widths.csv` with the columns `Key` and `max`, in characters.
2. Run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/loc_check.py length localisation/strings.csv --widths localisation/widths.csv`
   A translation longer than its box is red. An untranslated row whose English could grow past the box is amber, using the W3C growth table in `references/locales.md` (up to 3 times for 10 characters or fewer). Japanese, Korean and Chinese count two widths per character. Without a widths file it flags translations longer than even the expected growth and counts the short strings at risk.
3. Fixes are the person's choice: a wider box, auto-size with a minimum, a shorter translation, or a line break. Don't shrink fonts below the touch and readability sizes in `2d-ui-touch-mobile`.
4. For Arabic, Persian, Urdu and Hebrew the check adds a note: turn on right-to-left text on TextMeshPro components, mirror layouts that point a direction, and, for Arabic script, add a shaping step, because TextMeshPro does not join the letters by itself. Check these on a real screen.

## Fonts that lack letters

1. Ask which font each language uses, then run:
   `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/loc_check.py fonts localisation/strings.csv --font Assets/Fonts/Main.ttf --font ar=Assets/Fonts/NotoNaskhArabic.ttf`
   A `--font` without a language covers all of them; `code=` covers one. Several fonts for one language count together, like fallback fonts.
2. Each red line names the language, the missing letters and the rows that use them. A German `ß` or a Polish `ł` missing from a Latin font is common.
3. It reads `.ttf`, `.otf` and `.ttc` files and TextMeshPro font assets saved as text. A static TextMeshPro asset only draws the letters baked into its atlas, so a missing letter there means regenerating the atlas with that character set. A dynamic asset adds letters from its source font, so check the source font file too.
4. Suggest a font only after checking its licence allows shipping it in a game, as the `2d-asset-licences` skill says for any asset, and log it in the asset ledger.

## Limits to say out loud

- The scans read text YAML and match C# patterns. Text built at run time in other ways, text in ScriptableObjects and text inside images are not found.
- Lengths are in characters, not pixels. Check the longest language on real screens.
- The component guids, the `m_isRightToLeft` field and the CSV column names come from Unity's defaults; the live tests in `docs/live-tests.md` confirm them on a real project.
