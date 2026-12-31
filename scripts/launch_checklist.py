#!/usr/bin/env python3
"""Write a store launch checklist from the art, the page copy and the asset ledger.

Standard library only. Reads the asset ledger CSV, the page copy file, the
store art folder you name, the store table and the licence table that ship
with game-craft-2d. Writes one new Markdown file and sends nothing anywhere.

    python3 scripts/launch_checklist.py [--store steam|itch|both] [--title "Game"]
        [--ledger asset-ledger.csv] [--copy store/page-copy.md] [--art store-art]
        [--release-date YYYY-MM-DD] [--out store/launch-checklist.md] [--replace]
    python3 scripts/launch_checklist.py timeline   # print the dated steps it uses
    python3 scripts/launch_checklist.py validate   # check the timeline table

With --release-date, a Timeline section gives the day each step is due
(Coming Soon page, store review, build review, tags) and the Steam Next
Fest editions the release date leaves open. The steps and their sources are
in skills/2d-store-launch/references/launch-timeline.json.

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
import json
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

HERE = os.path.dirname(os.path.abspath(__file__))
TIMELINE = os.path.join(HERE, "..", "skills", "2d-store-launch", "references", "launch-timeline.json")
DEFAULT_OUT = os.path.join("store", "launch-checklist.md")
DEFAULT_COPY = os.path.join("store", "page-copy.md")
DEFAULT_ART = "store-art"
STORES = {"steam": ("steam",), "itch": ("itch",), "both": ("steam", "itch")}


def load_timeline(path=TIMELINE):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _date(value):
    return datetime.date.fromisoformat(str(value))


def validate_timeline(doc):
    problems = []
    steps = doc.get("steps") or []
    if not steps:
        return ["steps must be a non-empty list"]
    ids = {s.get("id") for s in steps}
    for i, st in enumerate(steps):
        where = "steps[%d]" % i
        for key in ("id", "store", "text", "anchor", "why", "source", "basis", "checked"):
            if key not in st:
                problems.append("%s has no %s" % (where, key))
        if st.get("store") not in ("steam", "itch"):
            problems.append("%s store must be steam or itch" % where)
        if st.get("anchor") != "release" and st.get("anchor") not in ids:
            problems.append("%s anchor %s is not release or a step id" % (where, st.get("anchor")))
        if ("days_before" in st) == ("business_days_before" in st):
            problems.append("%s needs days_before or business_days_before, not both" % where)
        if st.get("basis") not in ("official", "community"):
            problems.append("%s basis must be official or community" % where)
        if not str(st.get("source", "")).startswith("https://"):
            problems.append("%s source must be an https:// address" % where)
        try:
            _date(st.get("checked"))
        except ValueError:
            problems.append("%s checked must be a date" % where)
    nf = doc.get("next_fest") or {}
    for i, e in enumerate(nf.get("editions", [])):
        try:
            order = [_date(e[k]) for k in ("register_by", "press_preview_demo_by", "final_by", "starts", "ends", "checked")]
        except (KeyError, ValueError):
            problems.append("next_fest.editions[%d] needs register_by, press_preview_demo_by, final_by, starts, ends and checked dates" % i)
            continue
        if order[:5] != sorted(order[:5]):
            problems.append("next_fest.editions[%d] dates are out of order" % i)
        if not str(e.get("source", "")).startswith("https://"):
            problems.append("next_fest.editions[%d] source must be an https:// address" % i)
    return problems


def minus_business_days(day, n):
    while n > 0:
        day -= datetime.timedelta(days=1)
        if day.weekday() < 5:
            n -= 1
    return day


def due_dates(tl, release, stores):
    by_id = {st["id"]: st for st in tl["steps"]}
    dates = {}

    def when(sid):
        if sid in dates:
            return dates[sid]
        st = by_id[sid]
        base = release if st["anchor"] == "release" else when(st["anchor"])
        if "days_before" in st:
            d = base - datetime.timedelta(days=st["days_before"])
        else:
            d = minus_business_days(base, st["business_days_before"])
        dates[sid] = d
        return d

    out = []
    for st in tl["steps"]:
        if st["store"] in stores:
            out.append((when(st["id"]), st))
    return sorted(out, key=lambda x: (x[0], x[1]["id"]))


def timeline_section(tl, release, today, stores):
    lines = ["## Timeline", ""]
    open_items = 0
    if release is None:
        lines.append("Pass `--release-date` to get a date for each step. The steps:")
        lines.append("")
        for st in tl["steps"]:
            if st["store"] in stores:
                lines.append(box(False, "%s. %s [source](%s), checked %s" % (st["text"], st["why"], st["source"], st["checked"])))
        return lines + [""], 0
    lines += ["Release date: %s. Dates are worked out from the steps in `launch-timeline.json`; a date that has passed is marked." % release.isoformat(), ""]
    for day, st in due_dates(tl, release, stores):
        late = " (this date has passed)" if day < today else ""
        if late:
            open_items += 1
        lines.append(box(False, "By %s: %s%s. %s [source](%s)" % (day.isoformat(), st["text"], late, st["why"], st["source"])))
    if "steam" in stores:
        nf = tl.get("next_fest") or {}
        future = [e for e in nf.get("editions", []) if _date(e["register_by"]) >= today]
        lines += ["", "### Steam Next Fest", ""]
        lines += ["- %s" % r for r in nf.get("rules", [])]
        lines.append("")
        if not future:
            lines.append("No upcoming edition in the table has registration open; check [Steam's events page](%s)." % nf.get("source", ""))
        for e in future:
            if release > _date(e["ends"]):
                lines.append(box(False, "Optional: %s runs %s to %s. Register by %s, submit the demo and store page by %s for Press Preview, everything by %s. [source](%s)" % (
                    e["name"], e["starts"], e["ends"], e["register_by"], e["press_preview_demo_by"], e["final_by"], e["source"])))
            else:
                lines.append("- %s ends %s, after your release date, so this title can't take part in it." % (e["name"], e["ends"]))
    return lines + [""], open_items


def render_timeline(tl):
    lines = ["# Launch timeline", "",
             "Generated from `launch-timeline.json` by `scripts/launch_checklist.py timeline`. Do not edit by hand.", "",
             tl.get("about", ""), "",
             "| store | step | when | why | source | checked |", "|---|---|---|---|---|---|"]
    for st in tl["steps"]:
        if "days_before" in st:
            when = "on release day" if st["days_before"] == 0 else "%d days before release" % st["days_before"]
        else:
            when = "%d business days before %s" % (st["business_days_before"], st["anchor"].replace("_", " "))
        lines.append("| %s | %s | %s | %s | [%s](%s) | %s |" % (st["store"], st["text"], when, st["why"], st["basis"], st["source"], st["checked"]))
    nf = tl.get("next_fest") or {}
    lines += ["", "## Steam Next Fest", ""] + ["- %s" % r for r in nf.get("rules", [])]
    lines += ["", "| edition | register by | Press Preview demo by | everything by | runs | checked |", "|---|---|---|---|---|---|"]
    for e in nf.get("editions", []):
        lines.append("| [%s](%s) | %s | %s | %s | %s to %s | %s |" % (e["name"], e["source"], e["register_by"], e["press_preview_demo_by"],
                                                                     e["final_by"], e["starts"], e["ends"], e["checked"]))
    lines.append("")
    return "\n".join(lines)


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


def build(stores, title, ledger, copy, art, today=None, release=None):
    doc = store_table.load()
    ldoc = licences.load()
    today_day = today or datetime.date.today()
    today = today_day.isoformat()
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
    t_lines, n = timeline_section(load_timeline(), release, today_day, stores)
    lines += t_lines
    total += n
    lines += ["## Yours to do", "",
              box(False, "Fill in and submit the store page yourself; this kit drafts and checks only"), ""]
    return "\n".join(lines), total, art_files


def main(argv):
    if argv and argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if argv and argv[0] in ("timeline", "validate"):
        try:
            tl = load_timeline()
        except (OSError, ValueError) as exc:
            print("error: %s" % exc, file=sys.stderr)
            return 3
        if argv[0] == "timeline":
            sys.stdout.write(render_timeline(tl))
            return 0
        problems = validate_timeline(tl)
        for p in problems:
            print(p)
        if not problems:
            print("Timeline is valid.")
        return 1 if problems else 0
    opts = {"--store": "steam", "--title": "", "--ledger": asset_ledger.DEFAULT_LEDGER, "--copy": DEFAULT_COPY,
            "--art": DEFAULT_ART, "--out": DEFAULT_OUT, "--release-date": "", "--today": ""}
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
        release = _date(opts["--release-date"]) if opts["--release-date"] else None
        today = _date(opts["--today"]) if opts["--today"] else None
    except ValueError:
        print("error: dates must look like 2027-03-15", file=sys.stderr)
        return 3
    try:
        text, open_items, art_files = build(stores, opts["--title"], opts["--ledger"], opts["--copy"], opts["--art"],
                                            today=today, release=release)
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
