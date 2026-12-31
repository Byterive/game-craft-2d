"""Shared code for the game-craft-2d localisation scripts. Standard library only.

It reads the language table that ships with the plugin, reads and writes
Unity Localization CSV files, and keeps every output out of the Unity
project's own folders: the localisation scripts read a project and never
edit it.
"""
import csv
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import safe_write  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TABLE = os.path.join(HERE, "..", "skills", "2d-localise", "references", "locales.json")
PROJECT_FOLDERS = ("Assets", "Packages", "ProjectSettings", "Library", "UserSettings")
HEADER_RE = re.compile(r"^(?P<name>.+?)\s*\((?P<code>[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*)\)$")
KEY, ID, SHARED = "Key", "Id", "Shared Comments"


class LocError(Exception):
    pass


def load_locales(path=TABLE):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def validate_locales(doc):
    problems = []
    seen = set()
    for i, loc in enumerate(doc.get("locales", [])):
        where = "locales[%d]" % i
        for key in ("code", "name", "header", "script", "rtl", "wide", "joins"):
            if key not in loc:
                problems.append("%s has no %s" % (where, key))
        code = loc.get("code", "")
        if code in seen:
            problems.append("%s code %s is repeated" % (where, code))
        seen.add(code)
        m = HEADER_RE.match(loc.get("header", ""))
        if not m or m.group("code") != code:
            problems.append("%s header %r must end with (%s)" % (where, loc.get("header"), code))
        for key in ("rtl", "wide", "joins"):
            if not isinstance(loc.get(key), bool):
                problems.append("%s %s must be true or false" % (where, key))
        if loc.get("joins") and not loc.get("rtl") and loc.get("script") == "Arabic":
            problems.append("%s Arabic script is right to left" % where)
    if not doc.get("locales"):
        problems.append("locales must be a non-empty list")
    bands = doc.get("expansion", {}).get("bands", [])
    last = 0
    for i, b in enumerate(bands):
        if b.get("up_to") is None:
            if i != len(bands) - 1:
                problems.append("expansion band %d has no upper end but is not last" % i)
        elif b["up_to"] <= last:
            problems.append("expansion bands must rise")
        else:
            last = b["up_to"]
        if not isinstance(b.get("factor"), (int, float)) or b["factor"] < 1:
            problems.append("expansion band %d factor must be 1 or more" % i)
    if not bands or bands[-1].get("up_to") is not None:
        problems.append("expansion needs a last band with up_to null")
    for key in ("source",):
        if not str(doc.get(key, "")).startswith("https://"):
            problems.append("%s must be an https:// address" % key)
    return problems


def locale(doc, code):
    for loc in doc["locales"]:
        if loc["code"].lower() == code.lower():
            return loc
    return None


def code_of(header):
    m = HEADER_RE.match(header.strip())
    return m.group("code") if m else None


def header_for(doc, code_or_header):
    """Return the CSV column name for a code (de) or a column name given as is (German(de))."""
    if code_of(code_or_header):
        return code_or_header.strip()
    loc = locale(doc, code_or_header)
    if loc is None:
        raise LocError("no language %s in the table; give the column name instead, for example \"Klingon(tlh)\"" % code_or_header)
    return loc["header"]


def expansion(doc, length):
    for band in doc["expansion"]["bands"]:
        if band["up_to"] is None or length <= band["up_to"]:
            return band["factor"]
    return 1.0


def unity_root(path):
    """Return the Unity project folder that path lies in, or None."""
    here = os.path.abspath(path)
    while True:
        if os.path.isfile(os.path.join(here, "ProjectSettings", "ProjectVersion.txt")):
            return here
        parent = os.path.dirname(here)
        if parent == here:
            return None
        here = parent


def check_out_path(path):
    """Raise LocError if path is inside a Unity project's own folders."""
    full = os.path.abspath(path)
    root = unity_root(os.path.dirname(full))
    if root is None:
        return
    rel = os.path.relpath(full, root).split(os.sep)
    if rel and rel[0] in PROJECT_FOLDERS:
        raise LocError("%s is inside the Unity project's %s folder; the localisation scripts never write there. "
                       "Write it next to the project, for example localisation/%s" % (path, rel[0], os.path.basename(path)))


def read_csv(path):
    """Return (header list, rows as dicts) for a CSV file; the BOM Excel adds is dropped."""
    with open(path, encoding="utf-8-sig", newline="") as fh:
        reader = csv.reader(fh)
        rows = list(reader)
    if not rows:
        raise LocError("%s is empty" % path)
    header = [h.strip() for h in rows[0]]
    if KEY not in header and ID not in header:
        raise LocError("%s has no Key or Id column; Unity needs one of them" % path)
    if len(set(header)) != len(header):
        raise LocError("%s has a column name twice" % path)
    out = []
    for n, r in enumerate(rows[1:], 2):
        if not any(c.strip() for c in r):
            continue
        if len(r) > len(header):
            raise LocError("%s line %d has more cells than the header" % (path, n))
        out.append({h: (r[i] if i < len(r) else "") for i, h in enumerate(header)})
    return header, out


def write_csv(path, header, rows, inputs=(), replace_ok=False):
    check_out_path(path)
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(header)
    for r in rows:
        writer.writerow([r.get(h, "") for h in header])
    folder = os.path.dirname(os.path.abspath(path))
    safe_write.check_folder(folder)
    os.makedirs(folder, exist_ok=True)
    safe_write.write_text(path, buf.getvalue(), inputs=inputs, replace_ok=replace_ok)


def write_report(path, text, inputs=(), replace_ok=False):
    check_out_path(path)
    folder = os.path.dirname(os.path.abspath(path))
    safe_write.check_folder(folder)
    os.makedirs(folder, exist_ok=True)
    safe_write.write_text(path, text, inputs=inputs, replace_ok=replace_ok)


def render_markdown(doc):
    lines = ["# Languages the localisation kit knows", "",
             "Generated from `locales.json` by `scripts/loc_check.py table`. Do not edit by hand.", "",
             doc.get("about", ""), "",
             "| code | language | CSV column | script | right to left | wide | letters join |",
             "|---|---|---|---|---|---|---|"]
    yes = {True: "yes", False: ""}
    for loc in doc["locales"]:
        lines.append("| %s | %s | `%s` | %s | %s | %s | %s |" % (loc["code"], loc["name"], loc["header"], loc["script"],
                                                               yes[loc["rtl"]], yes[loc["wide"]], yes[loc["joins"]]))
    ex = doc["expansion"]
    lines += ["", "## Text growth in translation", "", ex["about"], "",
              "| English length | growth | factor used |", "|---|---|---|"]
    low = 1
    for b in ex["bands"]:
        span = "up to %d characters" % b["up_to"] if low == 1 else ("%d to %d characters" % (low, b["up_to"]) if b["up_to"] else "over %d characters" % (low - 1))
        lines.append("| %s | %s | %.1f |" % (span, b["range"], b["factor"]))
        low = (b["up_to"] or 0) + 1
    lines += ["", "Source: [W3C, Text size in translation](%s), checked %s." % (ex["source"], ex["checked"]), ""]
    return "\n".join(lines)
