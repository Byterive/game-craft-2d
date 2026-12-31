# Feedback labels

Every piece of feedback gets exactly one label. Pick the one that says what the player needs from the developer.

| label | use it when the player | example |
|---|---|---|
| `bug` | reports something that doesn't work as the game intends: a crash, a soft lock, a wrong value, a missing sound, text off screen | "Game froze when I paused during the boss intro" |
| `request` | asks for something the game doesn't have yet: a feature, an option, a platform, a language | "Please add controller rebinding" |
| `balance` | says something works but is too hard, too easy, too slow, too strong or not worth it | "The second boss takes forever, way too much health" |
| `praise` | likes something and asks for nothing | "Love the music in the forest level" |
| `other` | none of the above: questions, off-topic chat, spam, feedback you can't read | "When is the release?" |

Rules:

- One label each. When a message holds two things, label the one the player cares about most and note the other in `note`.
- `issue` is a short name for the thing, in a few plain words, the same each time it comes up: "boss 2 health", "pause freeze", "controller rebinding". The report counts by issue, so reuse the exact words.
- Label what the player wrote, not what you guess they meant. If you can't tell, use `other` and say why in `note`.
- Never copy a player's name, handle or contact details into `issue` or `note`; the scripts mask them in the text and the labels should stay masked too.
