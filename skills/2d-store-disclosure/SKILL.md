---
name: "2d-store-disclosure"
description: "Use when preparing a game or asset pack for Steam or itch.io and the person needs the AI content disclosure, a credits file, or a check of the licences recorded in the ledger."
---

# Store disclosure and credits

Steam asks every game to describe content made with AI tools, and shows the answer on the store page. itch.io asks asset pages to declare generative AI, and assets made with it that are not marked can lose their place in its browse listings. Both answers, and the credits, come from the asset ledger kept by the `2d-asset-ledger` skill.

1. Run the ledger check first and settle what it finds:
   `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/asset_ledger.py check Assets --use commercial`
   For red assets, the licence terms need reading before a sale, or replace them or remake them with a green model. Placeholders are release blockers. Say so before drafting.
2. Draft the files:
   `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/disclosure.py --out-dir store --title "<game name>"`
   It writes `CREDITS.md`, `steam-ai-disclosure.md` and `itch-ai-disclosure.md` in the folder you name, refuses to replace files that already exist unless `--replace` is given, and never touches the ledger. Exit code 1 means it wrote the drafts but the ledger still has problems; it prints each one.
3. Read the drafts with the person. Every bracketed line is a gap only they can fill: how they reviewed or edited AI assets, whether code or text was made with AI, and whether the game generates anything with AI while it runs. Don't fill these in from guesses.
4. Steam's form has a box for pre-generated content and a separate one for live-generated content. Live generation needs a description of the guardrails that stop illegal content. Check Steam's current form before pasting, because Valve rewrites it from time to time (the last rewrite this skill knows of is January 2026).
5. On itch.io, pick the matching options in the page form itself; the draft only lists what the ledger shows.
6. Store pages and forms are submitted by the person. Draft and check; don't submit.

The drafts state facts from the ledger. They are not legal advice, and a licence that is amber in the ledger should be settled before release, as the `2d-asset-licences` skill describes.
