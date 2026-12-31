#!/usr/bin/env python3
"""Checks for a Unity Localization CSV, and the language table they use.

Standard library only. Reads the files you name and the language table that
ships with game-craft-2d (skills/2d-localise/references/locales.json).
Sends nothing anywhere.

    python3 scripts/loc_check.py table       # print the language table as Markdown
    python3 scripts/loc_check.py validate    # check the language table itself

Exit codes: 0 fine, 1 something to look at, 2 something that will break on
screen, 3 a file could not be read or bad input.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import loc_common  # noqa: E402


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    try:
        doc = loc_common.load_locales()
    except (OSError, ValueError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 3
    if argv[0] == "table":
        sys.stdout.write(loc_common.render_markdown(doc))
        return 0
    if argv[0] == "validate":
        problems = loc_common.validate_locales(doc)
        for p in problems:
            print(p)
        if not problems:
            print("Language table is valid.")
        return 1 if problems else 0
    print("error: unknown command %s" % argv[0], file=sys.stderr)
    return 3


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
