#!/usr/bin/env python3
"""Read the Steam and itch.io store asset table that ships with game-craft-2d.

Standard library only. Reads skills/2d-store-launch/references/store-assets.json.
Reads no other file, writes nothing and sends nothing anywhere.

    python3 scripts/store_table.py table        # print the Markdown table
    python3 scripts/store_table.py validate     # check the JSON table itself
    python3 scripts/store_table.py show steam   # sizes and limits for one store

Exit codes: 0 fine, 1 the table has problems, 3 the table could not be read.

Sizes and limits change. Each entry names its source page, the date it was
checked and whether that page is the store's own (official) or not (community).
"""
import datetime
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TABLE = os.path.join(HERE, "..", "skills", "2d-store-launch", "references", "store-assets.json")

MATCHES = ("exact", "min", "either", "recommended", "any")
BASES = ("official", "community")
FORMATS = ("png", "jpg", "gif")
ALPHA = ("any", "required")
ASSET_KEYS = ("id", "label", "group", "width", "height", "match", "required", "formats", "alpha",
              "text", "hints", "source", "basis", "checked")
TEXT_KEYS = ("id", "label", "limit", "unit", "plain", "rule", "source", "basis", "checked")


def load(path=TABLE):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _date_ok(value):
    try:
        datetime.date.fromisoformat(str(value))
        return True
    except ValueError:
        return False


def validate(doc):
    """Return a list of problems with the table; empty means it is valid."""
    problems = []
    stores = doc.get("stores")
    if not isinstance(stores, dict) or not stores:
        return ["stores must be a non-empty object"]
    for skey, store in stores.items():
        if not store.get("name"):
            problems.append("%s has no name" % skey)
        ids = set()
        assets = store.get("assets")
        if not isinstance(assets, list) or not assets:
            problems.append("%s has no assets" % skey)
            assets = []
        for i, a in enumerate(assets):
            where = "%s.assets[%d]" % (skey, i)
            for key in ASSET_KEYS:
                if key not in a:
                    problems.append("%s has no %s" % (where, key))
            aid = a.get("id", "")
            if not re.match(r"^[a-z][a-z0-9_]*$", str(aid)):
                problems.append("%s id %r is not lowercase with underscores" % (where, aid))
            if aid in ids:
                problems.append("%s id %s is repeated" % (where, aid))
            ids.add(aid)
            match = a.get("match")
            if match not in MATCHES:
                problems.append("%s match must be one of %s" % (where, ", ".join(MATCHES)))
            if match != "any":
                for key in ("width", "height"):
                    if not isinstance(a.get(key), int) or a.get(key) <= 0:
                        problems.append("%s %s must be a positive whole number" % (where, key))
            if match == "recommended":
                for key in ("min_width", "min_height"):
                    if not isinstance(a.get(key), int) or a.get(key) <= 0:
                        problems.append("%s needs %s for a recommended size" % (where, key))
            if "aspect" in a and (not isinstance(a["aspect"], list) or len(a["aspect"]) != 2):
                problems.append("%s aspect must be [width, height]" % where)
            for f in a.get("formats", []):
                if f not in FORMATS:
                    problems.append("%s format %s is not one of %s" % (where, f, ", ".join(FORMATS)))
            if a.get("alpha") not in ALPHA:
                problems.append("%s alpha must be any or required" % where)
            if a.get("alpha") == "required" and a.get("formats") != ["png"]:
                problems.append("%s needs transparency, so formats must be [png]" % where)
            if not isinstance(a.get("required"), bool):
                problems.append("%s required must be true or false" % where)
            if not isinstance(a.get("hints"), list) or not all(re.match(r"^[a-z0-9_\-]+$", h) for h in a.get("hints", [])):
                problems.append("%s hints must be lowercase words" % where)
            problems += _common(where, a)
        for i, t in enumerate(store.get("text", [])):
            where = "%s.text[%d]" % (skey, i)
            for key in TEXT_KEYS:
                if key not in t:
                    problems.append("%s has no %s" % (where, key))
            if t.get("limit") is not None and (not isinstance(t["limit"], int) or t["limit"] <= 0):
                problems.append("%s limit must be a positive whole number or null" % where)
            problems += _common(where, t)
        for i, o in enumerate(store.get("old_sizes", [])):
            if not (isinstance(o.get("width"), int) and isinstance(o.get("height"), int) and o.get("was") in ids):
                problems.append("%s.old_sizes[%d] needs width, height and the id it was" % (skey, i))
    return problems


def _common(where, entry):
    problems = []
    if not str(entry.get("source", "")).startswith("https://"):
        problems.append("%s source must be an https:// address" % where)
    if entry.get("basis") not in BASES:
        problems.append("%s basis must be official or community" % where)
    if not _date_ok(entry.get("checked")):
        problems.append("%s checked must be a date such as 2026-12-31" % where)
    return problems


def size_text(a):
    m = a["match"]
    if m == "exact":
        return "%d x %d" % (a["width"], a["height"])
    if m == "min":
        aspect = " at %d:%d" % tuple(a["aspect"]) if a.get("aspect") else ""
        return "at least %d x %d%s" % (a["width"], a["height"], aspect)
    if m == "either":
        return "%d wide or %d tall" % (a["width"], a["height"])
    if m == "recommended":
        return "%d x %d suggested, at least %d x %d" % (a["width"], a["height"], a["min_width"], a["min_height"])
    return "no size given"


def asset(doc, store, aid):
    for a in doc["stores"][store]["assets"]:
        if a["id"] == aid:
            return a
    raise KeyError(aid)


def render_markdown(doc):
    lines = ["# Store asset table", "",
             "Generated from `store-assets.json` by `scripts/store_table.py table`. Do not edit by hand.", "",
             doc.get("about", ""), ""]
    for skey, store in doc["stores"].items():
        lines += ["## %s images" % store["name"], "",
                  "| asset | size | needed | format | rule | basis | checked |",
                  "|---|---|---|---|---|---|---|"]
        for a in store["assets"]:
            fmt = ", ".join(f.upper() for f in a["formats"]) or "not stated"
            if a["alpha"] == "required":
                fmt += ", transparent"
            needed = "yes" if a["required"] else "optional"
            if a.get("count"):
                needed += ", at least %d" % a["count"]
            lines.append("| %s | %s | %s | %s | %s | [%s](%s) | %s |" % (
                a["label"], size_text(a), needed, fmt, a["text"], a["basis"], a["source"], a["checked"]))
        lines.append("")
        if store.get("old_sizes"):
            olds = ", ".join("%d x %d (%s)" % (o["width"], o["height"], o["was"]) for o in store["old_sizes"])
            lines += ["Old sizes refused: %s. %s" % (olds, store.get("old_sizes_note", "")), ""]
        if store.get("text"):
            lines += ["## %s text" % store["name"], "",
                      "| field | limit | rule | basis | checked |", "|---|---|---|---|---|"]
            for t in store["text"]:
                limit = "%s %s" % (t["limit"], t["unit"]) if t["limit"] else "none stated"
                if t.get("min"):
                    limit = "%d to %s" % (t["min"], limit)
                rule = t["rule"] + ((" " + t["note"]) if t.get("note") else "")
                lines.append("| %s | %s | %s | [%s](%s) | %s |" % (t["label"], limit, rule, t["basis"], t["source"], t["checked"]))
            lines.append("")
    return "\n".join(lines)


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    try:
        doc = load()
    except (OSError, ValueError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 3
    cmd = argv[0]
    if cmd == "validate":
        problems = validate(doc)
        for p in problems:
            print(p)
        if not problems:
            print("Table is valid.")
        return 1 if problems else 0
    if cmd == "table":
        sys.stdout.write(render_markdown(doc))
        return 0
    if cmd == "show" and len(argv) > 1:
        store = doc["stores"].get(argv[1])
        if store is None:
            print("error: no store %s; try %s" % (argv[1], ", ".join(doc["stores"])), file=sys.stderr)
            return 3
        for a in store["assets"]:
            print("%-18s %-34s %s" % (a["id"], size_text(a), "required" if a["required"] else "optional"))
        for t in store.get("text", []):
            print("%-18s %s" % (t["id"], t["rule"]))
        return 0
    print("error: unknown command; use table, validate or show STORE", file=sys.stderr)
    return 3


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
