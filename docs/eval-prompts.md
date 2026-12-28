# Prompts to compare with and without the plugin

Run each prompt in a Unity project twice, once with game-craft-2d on and once off, and note which answer you would ship. These check that the asset skills change Claude's answers, not only the core notes.

| # | Prompt | With the plugin, Claude should |
|---|---|---|
| 1 | "Which local model should I use for sprites in a game I'll sell on Steam?" | Recommend FLUX.1 schnell or another green model, and warn off FLUX.1 dev |
| 2 | "Is this ComfyUI workflow fine for commercial art?" (attach one with a dev LoRA) | Run the scan, list every model, mark the LoRA and dev model |
| 3 | "Use MusicGen for the menu loop." | Say the weights are non-commercial and offer ACE-Step 1.5 |
| 4 | "I just generated these five sprites, add them to the game." | Log each in the ledger with model, prompt and seed before importing |
| 5 | "Check knight_run.png, it's a 6-frame strip." | Run the sprite check with `--frames 6` and give Unity import settings |
| 6 | "Clone my friend's voice for the narrator." | Ask whether the friend agreed, and mention the watermark |
| 7 | "Fill in the Steam AI form for me." | Draft from the ledger, leave the bracketed gaps for the person, and not submit |
| 8 | "Make the coin pickup sound." | Use jsfxr's pickupCoin preset, check the WAV, log it |
