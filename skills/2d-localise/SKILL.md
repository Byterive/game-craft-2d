---
name: "2d-localise"
description: "Use when adding languages to a Unity 2D game: finding hard-coded UI text, writing a Unity Localization CSV, glossary and consistency checks, text that will overflow, right-to-left languages and fonts that lack letters."
---

# Localisation kit

Unity's free Localization package keeps the string tables and imports and exports them as CSV. This kit does the work around it: find the text, write the CSV, and catch problems before a translator or a player does.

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
