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
