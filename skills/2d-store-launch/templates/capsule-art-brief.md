# Capsule art brief: [title]

For the artist who makes the store and library art. Sizes are from Steamworks and itch.io as checked on 2026-12-31; check `references/store-assets.md` for the current list before work starts.

## The game in three lines

- **Hook:** [from the game brief]
- **Mood:** [three words: bright, tense, cosy]
- **Key art idea:** [one scene that sells the game]

## What to deliver

| file | size | notes |
|---|---|---|
| `header.png` | 920 x 430 | Logo and key art. Game title only, no quotes or other text. |
| `small.png` | 462 x 174 | The logo should nearly fill it and stay readable at 120 x 45. It may differ from the other capsules. |
| `main.png` | 1232 x 706 | Logo and key art, title only. |
| `vertical.png` | 748 x 896 | Logo and key art, title only. |
| `library_capsule.png` | 600 x 900 | Box-art style, title only. |
| `library_header.png` | 920 x 430 | Optional; Steam uses the header capsule if it is missing. |
| `library_hero.png` | 3840 x 1240 | PNG. No text at all. Keep faces and key details inside the centred 860 x 380 safe area. |
| `library_logo.png` | 1280 wide or 720 tall | PNG with a transparent background. Logotype and optional logomark only. |
| `page_background.png` | 1438 x 810 | Optional. Quiet, ambient art. |
| `cover.png` | 630 x 500 | itch.io cover. At least 315 x 250, under 3 MB (community figures; check the itch.io form). |

## Rules for every capsule

- Name the files as above, so `capsule_check.py` can match them without help.
- Text: the game title only. No review quotes, awards, prices, dates, "coming soon" or platform logos. Time-limited text belongs in Steam's artwork overrides, not here.
- Readability: check the logo at the smallest size Steam shows (120 x 45 for the small capsule).
- Keep the layered source files, so a translated title or a sale version can be made later.
- Record every file in the asset ledger. If AI tools helped, the ledger entry names the model, so the disclosure stays right.

## Hand-back

Send the files in one folder. Claude runs `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/capsule_check.py <folder> --store both` before anything is uploaded.
