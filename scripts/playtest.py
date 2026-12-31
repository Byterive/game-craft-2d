#!/usr/bin/env python3
"""Sort playtest, demo and early access feedback. Standard library only.

Reads saved feedback files and the files this script wrote before. Writes
only the files you name with --out (or --out-dir), never over an input,
and sends nothing anywhere: it never calls the network.

    python3 scripts/playtest.py read FILE --from steam|discord|itch|csv
        [--map text=Comment,author=Name,date=Date,id=Row,rating=Liked]

read prints how many items a file holds and the first few, so you can see
the file was understood before importing it. Player names are not printed.

Steam: the JSON the store's review API returns (one page, a list of pages,
or the "response" wrapper of IUserReviewsService/GetAppReviews), or a CSV
with a review column. Discord: a channel export from DiscordChatExporter,
JSON or CSV. itch.io: comments pasted into a text file, one per block,
blocks split by a blank line, with "name - date" on the first line if you
have it. csv: any CSV, with --map naming the columns.

Exit codes: 0 fine, 1 something to look at, 3 a file could not be read or
bad input.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import feedback_read  # noqa: E402
import playtest_common as pc  # noqa: E402
import safe_write  # noqa: E402


def parse_map(text):
    out = {}
    for part in (text or "").split(","):
        if not part.strip():
            continue
        if "=" not in part:
            raise pc.FeedbackError("--map takes field=column pairs, for example text=Comment")
        field, col = part.split("=", 1)
        field = field.strip()
        if field not in ("text", "author", "date", "id", "rating"):
            raise pc.FeedbackError("--map field %s is not one of text, author, date, id, rating" % field)
        out[field] = col.strip()
    return out


def parse(argv, valued, flags):
    opts, files = {}, []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in valued and i + 1 < len(argv):
            if a in ("--from",) and a in opts:
                opts[a].append(argv[i + 1])
            else:
                opts[a] = [argv[i + 1]] if a == "--from" else argv[i + 1]
            i += 2
            continue
        if a in flags:
            opts[a] = True
        elif a.startswith("--"):
            raise pc.FeedbackError("unknown option %s" % a)
        else:
            files.append(a)
        i += 1
    return opts, files


def cmd_read(argv):
    opts, files = parse(argv, ("--from", "--map"), ())
    if len(files) != 1 or not opts.get("--from"):
        raise pc.FeedbackError("use: playtest.py read FILE --from steam|discord|itch|csv")
    items = feedback_read.read(files[0], opts["--from"][0], parse_map(opts.get("--map")))
    dated = sum(1 for i in items if i["date"])
    print("%s: %d item%s, %d with a date" % (files[0], len(items), "" if len(items) == 1 else "s", dated))
    for it in items[:5]:
        text = " ".join(it["text"].split())
        print("  %s  %s  %s" % (it["id"], it["date"] or "no date", text[:90] + ("..." if len(text) > 90 else "")))
    if not items:
        print("No feedback found; check --from matches the file.")
        return 1
    return 0 if dated == len(items) else 1


COMMANDS = {"read": cmd_read}


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if argv[0] not in COMMANDS:
        print("error: unknown command %s; use %s" % (argv[0], ", ".join(COMMANDS)), file=sys.stderr)
        return 3
    try:
        return COMMANDS[argv[0]](argv[1:])
    except (pc.FeedbackError, feedback_read.ReadError, safe_write.RefusedWrite, OSError, ValueError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
