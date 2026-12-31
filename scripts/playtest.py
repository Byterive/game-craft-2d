#!/usr/bin/env python3
"""Sort playtest, demo and early access feedback. Standard library only.

Reads saved feedback files and the files this script wrote before. Writes
only the files you name with --out (or --out-dir), never over an input,
and sends nothing anywhere: it never calls the network.

    python3 scripts/playtest.py read FILE --from steam|discord|itch|csv
        [--map text=Comment,author=Name,date=Date,id=Row,rating=Liked]

    python3 scripts/playtest.py import [--steam FILE] [--discord FILE]
        [--itch FILE] [--csv FILE --map ...] [--builds builds.csv]
        [--build 0.3.0] [--existing playtest/feedback.jsonl]
        --out playtest/feedback-2.jsonl [--replace]

read prints how many items a file holds and the first few, so you can see
the file was understood before importing it. Player names are not printed.

import merges every file into one JSON Lines file:
  - player names are masked (player-3fa2c1), and so are emails, mentions,
    Steam ids and profile links, and long numbers in the text. The mask key
    is a random .mask-salt file in the output folder, so masks stay the
    same from run to run; keep that file to yourself
  - each item gets a build: a version the player names in the text that is
    in builds.csv, else the last build released on or before its date
    (builds.csv has the columns version and date), else --build
  - the same text from the same player is kept once, with the other
    copies listed in seen_in
  - with --existing, items already there keep their labels and new ones
    are added
Each option can be given more than once.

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
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import feedback_mask  # noqa: E402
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


REPEAT = ("--from", "--steam", "--discord", "--itch", "--csv")


def parse(argv, valued, flags):
    opts, files = {}, []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in valued and i + 1 < len(argv):
            if a in REPEAT:
                opts.setdefault(a, []).append(argv[i + 1])
            else:
                opts[a] = argv[i + 1]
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


def load_builds(path):
    import csv
    with open(path, encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames or "version" not in reader.fieldnames or "date" not in reader.fieldnames:
            raise pc.FeedbackError("%s needs the columns version and date" % path)
        builds = []
        for row in reader:
            v, d = (row.get("version") or "").strip(), (row.get("date") or "").strip()
            if not v:
                continue
            if not pc.DATE_RE.match(d):
                raise pc.FeedbackError("%s: the date of %s must look like 2026-12-31" % (path, v))
            builds.append((d, v))
    return sorted(builds)


def build_for(item, builds, default):
    versions = {v for _, v in builds}
    for m in re.finditer(r"(?<![\w.])v?(\d+(?:\.\d+){1,3})(?!\w|\.\d)", item["text"]):
        if m.group(1) in versions:
            return m.group(1)
    if item.get("date"):
        last = ""
        for d, v in builds:
            if d <= item["date"]:
                last = v
        if last:
            return last
    return default or ""


def norm(text):
    text = re.sub(r"\[attachment[^\]]*\]", " ", text.lower())
    return " ".join(re.findall(r"\w+", text))


def import_items(raw, masker, builds, default_build, existing=()):
    """raw: list of reader items. Return (items, stats)."""
    out, by_id, by_text = [], {}, {}
    stats = {"read": len(raw), "repeats": 0, "kept": 0, "new": 0}
    for it in existing:
        it = dict(it)
        out.append(it)
        by_id[it["id"]] = it
        for sid in it.get("seen_in", []):
            by_id[sid] = it
        by_text[(it["author"], norm(it["text"]))] = it
        stats["kept"] += 1
    names = {}
    for r in raw:
        if r.get("author_id"):
            names[r["author"].lower()] = r["author_id"]
    for r in raw:
        ident = ("id:" + r["author_id"]) if r.get("author_id") else r["author"]
        author = masker.mask(r["source"], ident)
        text = masker.text(r["source"], r["text"], names)
        if r["id"] in by_id:
            stats["repeats"] += 1
            continue
        key = (author, norm(text))
        if key in by_text and author != "player-unknown":
            first = by_text[key]
            first.setdefault("seen_in", []).append(r["id"])
            by_id[r["id"]] = first
            stats["repeats"] += 1
            continue
        item = {"id": r["id"], "source": r["source"], "author": author, "date": r.get("date") or "",
                "text": text, "rating": r.get("rating"), "language": r.get("language") or "",
                "playtime_hours": r.get("playtime_hours")}
        item["build"] = build_for(item, builds, default_build)
        item["seen_in"] = []
        out.append(item)
        by_id[item["id"]] = item
        by_text[key] = item
        stats["new"] += 1
    return out, stats


def cmd_import(argv):
    opts, files = parse(argv, ("--steam", "--discord", "--itch", "--csv", "--map", "--builds", "--build", "--existing", "--out"),
                        ("--replace",))
    if files:
        raise pc.FeedbackError("name each file with --steam, --discord, --itch or --csv")
    if not opts.get("--out"):
        raise pc.FeedbackError("name the output with --out, for example playtest/feedback.jsonl")
    sources = [(kind[2:], f) for kind in ("--steam", "--discord", "--itch", "--csv") for f in opts.get(kind, [])]
    if not sources:
        raise pc.FeedbackError("name at least one file with --steam, --discord, --itch or --csv")
    mapping = parse_map(opts.get("--map"))
    raw = []
    for kind, f in sources:
        raw += feedback_read.read(f, kind, mapping)
    builds = load_builds(opts["--builds"]) if opts.get("--builds") else []
    existing = pc.read_items(opts["--existing"]) if opts.get("--existing") else []
    out = os.path.normpath(opts["--out"])
    folder = os.path.dirname(os.path.abspath(out))
    pc.ensure_folder(out)
    masker = feedback_mask.Masker(feedback_mask.load_salt(folder))
    items, stats = import_items(raw, masker, builds, opts.get("--build"), existing)
    inputs = [f for _, f in sources] + [x for x in (opts.get("--builds"), opts.get("--existing")) if x]
    pc.write_items(out, items, inputs=inputs, replace_ok=bool(opts.get("--replace")))
    no_build = sum(1 for i in items if not i.get("build"))
    print("Wrote %s: %d items (%d new, %d kept, %d repeats merged) from %d read." % (
        out, len(items), stats["new"], stats["kept"], stats["repeats"], stats["read"]))
    if no_build:
        print("%d item%s have no build; pass --builds or --build" % (no_build, " has" if no_build == 1 else "s"))
    return 1 if no_build else 0


COMMANDS = {"read": cmd_read, "import": cmd_import}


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
