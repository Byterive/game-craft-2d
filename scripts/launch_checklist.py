#!/usr/bin/env python3
"""Write a store launch checklist from the art, the page copy and the asset ledger.

Standard library only. Reads the asset ledger CSV, the page copy file, the
store art folder you name, the store table and the licence table that ship
with game-craft-2d. Writes one new Markdown file and sends nothing anywhere.

    python3 scripts/launch_checklist.py [--store steam|itch|both] [--title "Game"]
        [--ledger asset-ledger.csv] [--copy store/page-copy.md] [--art store-art]
        [--out store/launch-checklist.md] [--replace]

The checklist ticks what the checks can prove (image sizes, copy limits, a
clean ledger) and leaves the rest open for the person. Its AI disclosure
section holds the Steam AI content answer and the itch.io AI tags drafted
from the ledger by disclosure.py, so the store forms and the credits agree.

It never replaces the ledger, the copy or the art, refuses to write to a
link or through a linked folder that leads out of the folder it runs in, and
won't replace an existing checklist without --replace.

Exit codes: 0 written and no check found anything open (the items only you
can do stay open), 1 written and a check found something open, 3 bad input
or a refused write.
"""
import datetime
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import asset_ledger  # noqa: E402
import capsule_check  # noqa: E402
import disclosure  # noqa: E402
import licences  # noqa: E402
import safe_write  # noqa: E402
import store_table  # noqa: E402
import store_text  # noqa: E402

DEFAULT_OUT = os.path.join("store", "launch-checklist.md")
DEFAULT_COPY = os.path.join("store", "page-copy.md")
DEFAULT_ART = "store-art"
STORES = {"steam": ("steam",), "itch": ("itch",), "both": ("steam", "itch")}


def box(done, text):
    return "- [%s] %s" % ("x" if done else " ", text)


def shift_headings(text, levels=2):
    out = []
    for line in text.splitlines():
        if line.startswith("#"):
            line = "#" * levels + line
        out.append(line)
    return "\n".join(out)


def art_section(art, stores, doc):
    lines = ["## Store images", ""]
    open_items = 0
    if not art or not os.path.isdir(art):
        lines.append(box(False, "Put the store art in one folder and run `capsule_check.py` on it (no folder at `%s`)" % (art or DEFAULT_ART)))
        return lines + [""], 1, []
    res = capsule_check.check([art], stores, doc=doc)
    files = [r["file"] for r in res["files"]]
    for r in res["files"]:
        bad = [x for x in r["findings"] if x["level"] in ("red", "amber")]
        label = r["slot"] or "no slot"
        if bad:
            open_items += 1
            lines.append(box(False, "`%s` (%s): %s" % (os.path.basename(r["file"]), label, "; ".join(x["text"] for x in bad))))
        else:
            lines.append(box(True, "`%s` fits %s" % (os.path.basename(r["file"]), label)))
    for x in res["slots"]:
        if x["level"] in ("red", "amber"):
            open_items += 1
            lines.append(box(False, x["text"][0].upper() + x["text"][1:]))
    eye = [x["text"] for x in res["slots"] if x["level"] == "note"]
    if eye:
        lines += ["", "Check by eye, since no script can see it:", ""]
        lines += [box(False, t) for t in eye]
    return lines + [""], open_items, files


def copy_section(copy, stores, doc):
    lines = ["## Page copy", ""]
    if not copy or not os.path.isfile(copy):
        lines.append(box(False, "Draft the page copy from the game brief into `%s`" % (copy or DEFAULT_COPY)))
        return lines + [""], 1
    with open(copy, encoding="utf-8") as fh:
        res = store_text.check(store_text.parse(fh.read()), stores, doc)
    open_items = 0
    for f in res["findings"]:
        if f["level"] in ("red", "amber"):
            open_items += 1
            lines.append(box(False, "%s: %s" % (f["field"].capitalize(), f["text"])))
        elif f["level"] == "green":
            lines.append(box(True, "%s: %s" % (f["field"].capitalize(), f["text"])))
    lines.append(box(False, "Read the copy with someone who hasn't played the game"))
    return lines + [""], open_items


def disclosure_section(ledger, stores, title, ldoc):
    lines = ["## AI disclosure and credits", ""]
    if not ledger or not os.path.isfile(ledger):
        lines.append(box(False, "Log every asset in the asset ledger first (no ledger at `%s`)" % ledger))
        return lines + [""], 1
    rows = asset_ledger.read_ledger(ledger)
    credits, steam, itch, problems = disclosure.build(rows, ldoc, title)
    open_items = 0
    if problems:
        for p in problems:
            lines.append(box(False, p[0].upper() + p[1:]))
        open_items += len(problems)
    else:
        lines.append(box(True, "The ledger has no placeholders, missing licences or licences that limit selling"))
    lines.append(box(False, "Run `disclosure.py` to write `CREDITS.md`, and ship it with the game"))
    if "steam" in stores:
        lines += ["", box(False, "Paste the Steam answer below into the AI generated content section of the content survey, after filling the bracketed gaps"),
                  "", shift_headings(steam)]
    if "itch" in stores:
        lines += ["", box(False, "Pick the matching AI options in the itch.io page form"), "", shift_headings(itch)]
    return lines + [""], open_items


def build(stores, title, ledger, copy, art, today=None):
    doc = store_table.load()
    ldoc = licences.load()
    today = today or datetime.date.today().isoformat()
    names = " and ".join(doc["stores"][s]["name"] for s in stores)
    lines = ["# Launch checklist%s" % ((": " + title) if title else ""), "",
             "Written by `launch_checklist.py` on %s for %s. Ticked items passed a check that day; run it again after a change. "
             "It is a checklist, not a guarantee that a store will accept the page." % (today, names), ""]
    total = 0
    a_lines, n, art_files = art_section(art, stores, doc)
    lines += a_lines
    total += n
    c_lines, n = copy_section(copy, stores, doc)
    lines += c_lines
    total += n
    d_lines, n = disclosure_section(ledger, stores, title, ldoc)
    lines += d_lines
    total += n
    lines += ["## Yours to do", "",
              box(False, "Fill in and submit the store page yourself; this kit drafts and checks only"), ""]
    return "\n".join(lines), total, art_files


def main(argv):
    if argv and argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    opts = {"--store": "steam", "--title": "", "--ledger": asset_ledger.DEFAULT_LEDGER, "--copy": DEFAULT_COPY,
            "--art": DEFAULT_ART, "--out": DEFAULT_OUT}
    replace_ok = False
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in opts and i + 1 < len(argv):
            opts[a] = argv[i + 1]
            i += 2
            continue
        if a == "--replace":
            replace_ok = True
        else:
            print("error: unknown option %s" % a, file=sys.stderr)
            return 3
        i += 1
    stores = STORES.get(opts["--store"])
    if stores is None:
        print("error: --store must be steam, itch or both", file=sys.stderr)
        return 3
    out = os.path.normpath(opts["--out"])
    try:
        text, open_items, art_files = build(stores, opts["--title"], opts["--ledger"], opts["--copy"], opts["--art"])
        inputs = [opts["--ledger"], opts["--copy"]] + art_files
        safe_write.check_folder(os.path.dirname(os.path.abspath(out)))
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        safe_write.write_text(out, text, inputs=inputs, replace_ok=replace_ok)
    except (asset_ledger.LedgerError, safe_write.RefusedWrite, OSError, ValueError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 3
    print("Wrote %s; checks found %d open item%s" % (out, open_items, "" if open_items == 1 else "s"))
    return 1 if open_items else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
