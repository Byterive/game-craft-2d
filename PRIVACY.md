---
title: game-craft-2d privacy policy
summary: What game-craft-2d reads, writes and sends, how long data is kept, and how to contact us.
keywords: [game-craft-2d, privacy, data, policy]
status: confirmed
updated: 2026-12-29
---

# game-craft-2d privacy

This page says what game-craft-2d does with your data. It applies to game-craft-2d version 0.2.1 and later, until a newer version of this file replaces it. Date: 2026-12-29.

## What it reads
The skills tell Claude to read your Unity version from `ProjectSettings/ProjectVersion.txt`, the module list in `gamekit.json`, and the project files your task needs.

## What it writes and where
`gamekit.json` in your project holds the list of modules you turned on. The skills tell Claude to ask before creating it or adding a module. For art tasks, the skills also tell Claude to keep the style and palette in one file in your project, and to record each asset in `asset-ledger.csv` in your project: its path and file hash, where it came from, its licence, and for generated assets the model, prompt, seed and workflow. That file stays in your project. When you ask for store drafts, Claude writes `CREDITS.md` and two disclosure drafts in a folder you choose in your project; you submit store forms yourself. Other changes to your project are the ones you ask Claude to make.

## What it sends and to whom
game-craft-2d has no hooks and no server. Its scripts in the `scripts` folder use the Python standard library, run only when a skill tells Claude to run them or when you ask, read only the files the README lists for each one, and make no network connections. The `tests` folder holds checks for maintainers that read only this plugin's own files. game-craft-2d sends nothing to us. If you turn on the `2d-comfyui-local` module and ask for art, Claude sends workflow JSON to the ComfyUI address you give, usually your own machine at `http://127.0.0.1:8188`, and nowhere else. Some notes tell Claude to check current Unity or Google Play documentation, so Claude may look up public pages with its own web tools.

## How long data is kept
`gamekit.json` and any other file Claude writes in your project stay there until you delete them. game-craft-2d keeps nothing outside your project.

## Who it is for
We do not design game-craft-2d for people under 18, and we do not knowingly collect data from them.

## Other software
game-craft-2d runs inside Claude Code, claude.ai or Cowork. Those apps, and the other tools they work with, handle your data under their own terms. This page covers only game-craft-2d.

## Contact
Use the contact details on [byterive.com](https://byterive.com), or open an issue at [github.com/Byterive/game-craft-2d/issues](https://github.com/Byterive/game-craft-2d/issues) for questions and problem reports. Don't put private data in a public issue.

Unity, Android, Google Play and ComfyUI are trademarks of their owners; this project is not affiliated with them.

*Independent project by Byterive. Not affiliated with or endorsed by Anthropic.* · [byterive.com](https://byterive.com)
