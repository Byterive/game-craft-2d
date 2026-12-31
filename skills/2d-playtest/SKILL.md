---
name: "2d-playtest"
description: "Use when sorting playtest, demo or early access feedback: Steam reviews, Discord exports and itch.io comments merged into one counted list by build, with player names masked, labelled bug, request, balance, praise or other, and bug ticket drafts."
---

# Playtest feedback sorter

Feedback arrives in three places at once. This kit merges it into one list, masks who wrote it, and counts what players report, so a solo developer sees the top issues of each build.

## Rules

- The scripts never call the network. To read public Steam reviews, the person downloads them or Claude fetches them with its own web tool when the person asks; the scripts only read the saved file.
- Claude does the labelling and the scripts do the parsing, merging and counting, so counts come from data, not from a summary.
- Player names, handles, mentions and email addresses are masked before anything is written. Keep them masked in labels, reports and tickets, and don't look players up.
- The scripts write only into the folder you name, normally `playtest/`, never over an input, never to a link, and need `--replace` to replace a file.
- Labels and their meaning are in `references/labels.md` next to this file.
