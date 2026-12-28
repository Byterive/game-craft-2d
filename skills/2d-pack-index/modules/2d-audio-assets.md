# Making game audio with permissive tools

Pairs with `2d-audio`, which covers playing sound in Unity. This module covers making the files. Look up every model with `licences.py` before use, and log every kept file in the asset ledger.

## Sound effects: jsfxr (Unlicense, no GPU)

- Start from a preset (`pickupCoin`, `laserShoot`, `explosion`, `powerUp`, `hitHurt`, `jump`, `blipSelect`), then adjust in the sfxr.me editor and keep the exported parameter JSON next to the sound, so it can be remade.
- To make WAVs from the parameters in Node, ask before installing and pin the version: `npm install jsfxr@1.4.1`, then `sfxr.toWave(sound)`.
- jsfxr is a synthesizer, not an AI model, so log each file with `--source handmade --author <name> --note "jsfxr"` and the parameter file as `--workflow`. Logged as generated, it would show up in the AI disclosure drafts.

## Music: ACE-Step 1.5 (MIT code and weights)

- Its model card says the output can be used commercially. The card also says it runs in under 4 GB of VRAM; 12 GB leaves room for longer pieces.
- For game loops, ask for instrumental music in one key and tempo, a little longer than the loop, then cut the loop on a bar line in an editor and check it with `--loop` below.
- Don't use MusicGen, AudioGen or MAGNeT for a sold game: their weights are CC BY-NC. Stable Audio Open is capped at USD 1M revenue.

## Voice: Kokoro-82M (Apache-2.0) or Chatterbox (MIT)

- Kokoro runs on a CPU, with 54 voices in 8 languages in v1.0. Good for placeholder and final narration.
- Chatterbox can clone a voice from a short clip. Clone only a voice whose owner agreed in writing, and say in the ledger note who agreed. Every Chatterbox file carries an inaudible watermark.
- Don't use F5-TTS, Fish Speech, Spark-TTS or Coqui XTTS-v2 for a sold game: their weights are non-commercial.

## Check every file before import

`python3 ${CLAUDE_PLUGIN_ROOT}/scripts/wav_check.py <file.wav>` (add `--loop` for music and ambience loops). It reports clipping, a peak above -1 dBFS, DC offset, silence at the start or end, a click at the loop point, and a sample rate other than 44.1 or 48 kHz.

## Loudness

PlayStation's published recommendation, as Audiokinetic describes it (February 2024), is about -24 LUFS integrated for console and -18 LUFS for portable devices, each plus or minus 2 LU, with peaks at most -1 dBTP. There is no single PC figure; match reference games in the same genre. Measure the final mix in the game with a LUFS meter; `wav_check.py` prints RMS, which is not LUFS.
