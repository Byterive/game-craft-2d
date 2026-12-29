# Contributing to game-craft-2d

game-craft-2d must stay installable on claude.ai, Cowork and Claude Code, and must pass the Claude plugin directory checks. Before you open a pull request, run both commands below from the repository root. They use the Python standard library only, so there is nothing to install.

```bash
python3 tests/directory_check.py
python3 -m unittest discover -s tests
```

`directory_check.py` is a local copy of the directory rules, read from the plugin pre-submission checklist on 2026-12-28. It is not the portal's own Validate step, so still run Validate in the developer portal before you submit. It exits with 0 when nothing blocks or holds the plugin, 1 when a reviewer hold is likely, 2 when something blocks it, and 3 when the folder can't be read.

## Rules this repository keeps

- No top-level `bin/` folder. claude.ai and Cowork don't install a plugin that has one.
- No command hooks and no local MCP servers. The directory accepts these only from Verified organizations.
- Scripts live in `scripts/`, use only the Python standard library, and run only when a skill tells Claude to run them. The README names each one with what it reads and writes.
- Text files stay under 256 KiB, the plugin stays under 512 files, and test images are made at test time instead of being committed.
- Scripts never overwrite the assets or workflows they read, refuse to write to a file that is itself a link or through a linked folder that leads out of the folder they run in, and write files atomically.
- Raise `version` in `.claude-plugin/plugin.json` with every release.
