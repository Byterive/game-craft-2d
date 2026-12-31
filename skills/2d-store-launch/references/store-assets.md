# Store asset table

Generated from `store-assets.json` by `scripts/store_table.py table`. Do not edit by hand.

Image sizes and text limits for Steam and itch.io store pages. Each entry gives what its source page said on the checked date. basis says how firm it is: official is the store's own documentation, community is a forum post or third-party guide, so check the store's own form before you rely on it. Stores change these, so check before a launch.

## Steam images

| asset | size | needed | format | rule | basis | checked |
|---|---|---|---|---|---|---|
| Header capsule | 920 x 430 | yes | not stated | Game title only; no quotes or other text. | [official](https://partner.steamgames.com/doc/store/assets/standard) | 2026-12-31 |
| Small capsule | 462 x 174 | yes | not stated | The logo should nearly fill the capsule and stay readable at 120 by 45. | [official](https://partner.steamgames.com/doc/store/assets/standard) | 2026-12-31 |
| Main capsule | 1232 x 706 | yes | not stated | Game title only; no quotes or other text. | [official](https://partner.steamgames.com/doc/store/assets/standard) | 2026-12-31 |
| Vertical capsule | 748 x 896 | yes | not stated | Game title only; no quotes or other text. | [official](https://partner.steamgames.com/doc/store/assets/standard) | 2026-12-31 |
| Screenshot | at least 1920 x 1080 at 16:9 | yes, at least 5 | not stated | Gameplay only: no concept art, awards, marketing copy or written descriptions. | [official](https://partner.steamgames.com/doc/store/assets/standard) | 2026-12-31 |
| Page background | 1438 x 810 | optional | not stated | Ambient art that does not compete with the page. | [official](https://partner.steamgames.com/doc/store/assets/standard) | 2026-12-31 |
| Library capsule | 600 x 900 | yes | not stated | Game title only; no quotes or other text. | [official](https://partner.steamgames.com/doc/store/assets/libraryassets) | 2026-12-31 |
| Library header | 920 x 430 | optional | not stated | Game title only. If it is missing, Steam uses the header capsule. | [official](https://partner.steamgames.com/doc/store/assets/libraryassets) | 2026-12-31 |
| Library hero | 3840 x 1240 | yes | PNG | No text at all. Keep faces and key art inside the centred 860 by 380 safe area. | [official](https://partner.steamgames.com/doc/store/assets/libraryassets) | 2026-12-31 |
| Library logo | 1280 wide or 720 tall | yes | PNG, transparent | Only the logotype and an optional logomark, on a transparent background. | [official](https://partner.steamgames.com/doc/store/assets/libraryassets) | 2026-12-31 |

Old sizes refused: 460 x 215 (header), 231 x 87 (small), 616 x 353 (main), 374 x 448 (vertical). Steam began taking larger capsules in August 2024 and no longer accepts the old sizes.

## Steam text

| field | limit | rule | basis | checked |
|---|---|---|---|---|
| Short description | 300 characters | Plain text: line breaks and bullets don't show. No time-based text such as Now Available or Prepurchase now. Steam's page says only a few hundred characters; 300 is the save limit that developers report. | [community](https://partner.steamgames.com/doc/store/page/description) | 2026-12-31 |
| About this game | none stated | No links or implied web addresses, no fake Steam buttons, no ads for other products. Each image under 5 MB, all media under 15 MB. | [official](https://partner.steamgames.com/doc/store/page/description) | 2026-12-31 |
| Tags | 5 to 20 tags | At least 5 before launch. Only the top 20 show and count; some filters use the first 15. | [official](https://partner.steamgames.com/doc/store/tags) | 2026-12-31 |

## itch.io images

| asset | size | needed | format | rule | basis | checked |
|---|---|---|---|---|---|---|
| Cover image | 630 x 500 suggested, at least 315 x 250 | yes | PNG, JPG, GIF | The first thing people see on browse pages. A GIF works; avoid flashing effects. | [community](https://hedgiespresso.itch.io/itch-page-image-templates) | 2026-12-31 |
| Screenshot | no size given | optional, at least 3 | PNG, JPG, GIF | Recommended even for browser games. itch.io gives no size; the 3-screenshot count is a suggestion. | [community](https://itch.io/docs/creators/quality-guidelines) | 2026-12-31 |

## itch.io text

| field | limit | rule | basis | checked |
|---|---|---|---|---|
| Tags | 1 to none stated | Prefer suggested tags over new ones and avoid synonyms. Pages with generative AI material must say so in the AI disclosure section, or may be delisted. itch.io states no tag count. | [official](https://itch.io/docs/creators/quality-guidelines) | 2026-12-31 |
