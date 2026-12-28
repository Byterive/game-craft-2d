---
name: "2d-art-pipeline"
description: Use when planning, validating or importing 2D game art (sprites, icons, UI, tiles) into Unity.
---

# 2D art pipeline

This skill is a checklist for art from any source. It does not generate art. Keep the style and palette in one file in the project, and read it before judging an asset.

- Style bible first: palette, outline weight, lighting, silhouette rules, reference images. Reuse the same references for every asset so the set stays cohesive.
- Without generated art, use licensed assets or greybox placeholders. Log every asset in the ledger as the `2d-asset-ledger` skill describes: source, licence, and the model, prompt and seed if it was generated. Check models with `2d-asset-licences` before generating.
- Before import: exact dimensions and frame counts; real alpha (no baked backgrounds, labels or mockup chrome); no clipped content; stable pivots; consistent scale between characters.
- Pixel art: enforce the grid and palette; point filtering; no compression artifacts.
- Tilesets: repair seams; test a repeated 3x3 tiling.
- Icons: view at the smallest in-game size; the silhouette must still read.
- Check each PNG before import, with no install needed:
  `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/sprite_check.py <file.png> --frames 6 --pixel-art` (or `--grid 4x2`, `--cell 32x32`, `--tile` for tilesets, `--ppu 16`).
  It reports a sheet that can't be cut evenly (exit 2), and baked backgrounds, clipped or empty frames, a character that drifts between frames, soft edges or too many colours in pixel art, and tile seams (exit 1). It also prints suggested Unity import settings, including a custom pivot at the average centre and the lowest feet position. Read the findings to the person in one line each; fix the art rather than the numbers.
- Unity import: Sprite Mode and Pixels Per Unit consistent; Sprite Atlas per screen; per-platform compression; Read/Write off.
- Keep sources (PSD, generation recipes) outside Assets; commit only final imports; do not commit huge generated batches.
