#!/usr/bin/env python3
"""Find hard-coded UI text in a Unity project and write a Localization CSV.

Standard library only. Reads the scene (.unity), prefab (.prefab) and C#
(.cs) files under the folders you name, and an earlier CSV if you pass
--existing. Writes only the --csv file, never inside the Unity project's
own folders, and sends nothing anywhere; it never edits the project.

    python3 scripts/loc_scan.py Assets [MORE ...] [--include-editor] [--json]
    python3 scripts/loc_scan.py Assets --csv localisation/strings.csv
        [--locales de,fr,ar] [--source en] [--existing localisation/strings.csv]
        [--replace]

The CSV has the columns Unity's Localization package reads: Key, Id, one
column per language (English(en), German(de) ...) and Shared Comments,
which holds where the text was found and any note for translators. Turn on
Include Shared Comments in the CSV extension so Unity keeps it.

Keys are made from the file, the object or class, the text and a short hash
of where the text was found, so a second scan gives the same keys. With
--existing, rows whose place matches keep their key, Id and translations
(and say so when the English changed), and rows the scan no longer finds
are kept and marked, so nothing typed into the old file is lost. Write the
new file next to the old one, or pass --replace to replace a file that is
not one of the inputs.

In scenes and prefabs saved as text it finds TextMeshPro and legacy UI
Text, Dropdown options and prefab overrides of text. Files saved in binary
are skipped with a warning; set Edit > Project Settings > Editor > Asset
Serialization to Force Text to scan them.

In C# it finds string literals put on screen: assigned to .text, passed to
SetText, IMGUI calls and UI Toolkit constructors. Comments, log calls,
exceptions and other method arguments are skipped. Scripts in Editor and
Tests folders are skipped unless you pass --include-editor, since players
don't see them.

Exit codes: 0 found nothing to look at, 1 found text or skipped files,
3 a path could not be read.
"""
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import loc_common  # noqa: E402
import safe_write  # noqa: E402
import cs_strings  # noqa: E402
import unity_yaml  # noqa: E402

SCENE_EXT = (".unity", ".prefab")
CODE_EXT = (".cs",)
NOT_PLAYER_DIRS = {"Editor", "Tests", "Test"}
SKIP_DIRS = {"Library", "Temp", "Logs", "obj", "Build", "Builds", "UserSettings", ".git"}
DEFAULT_TEXTS = {"new text", "button", "text", "option a", "option b", "option c"}


def walk(paths, exts):
    for p in paths:
        if os.path.isfile(p):
            yield p
            continue
        if not os.path.isdir(p):
            raise FileNotFoundError("%s does not exist" % p)
        for root, dirs, files in os.walk(p):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
            for f in sorted(files):
                if f.endswith(exts):
                    yield os.path.join(root, f)


def where(path):
    """The path as Unity shows it: relative to the project folder, with forward slashes."""
    root = loc_common.unity_root(os.path.dirname(os.path.abspath(path)))
    rel = os.path.relpath(os.path.abspath(path), root) if root else os.path.normpath(path)
    return rel.replace(os.sep, "/")


def worth_translating(text):
    t = text.strip()
    if not t:
        return False
    return bool(re.search(r"[^\W\d_]", t))   # at least one letter in any script


def scan_scene(path):
    with open(path, "rb") as fh:
        data = fh.read()
    if not unity_yaml.is_text_yaml(data):
        kind = "binary" if b"\0" in data[:8192] else "not Unity YAML"
        return [], ["%s is %s; set Asset Serialization to Force Text to scan it" % (where(path), kind)]
    text = data.decode("utf-8-sig", errors="replace")
    found, warnings = [], []
    for t in unity_yaml.Scene(text).texts():
        if not worth_translating(t["text"]):
            continue
        item = {"file": where(path), "line": t["line"], "source": "scene", "object": t["object"],
                "component": t["component"], "location": "%s#%s/%s" % (where(path), t["file_id"], t["field"]),
                "text": t["text"], "notes": []}
        if t["text"].strip().lower() in DEFAULT_TEXTS:
            item["notes"].append("Unity's default text; it may be set from code")
        if not t["known"]:
            item["notes"].append("text field of a component the kit doesn't know; check it is shown to players")
        found.append(item)
    return found, warnings


def scan_code(path):
    with open(path, encoding="utf-8-sig", errors="replace") as fh:
        src = fh.read()
    found = []
    seen = {}
    for hit in cs_strings.find_ui_text(src):
        if not worth_translating(hit["text"]):
            continue
        key = (hit["class"], hit["text"])
        seen[key] = seen.get(key, 0) + 1
        found.append({"file": where(path), "line": hit["line"], "source": "code", "object": hit["class"],
                      "component": hit["context"],
                      "location": "%s:%s:%s#%d" % (where(path), hit["class"], hit["text"], seen[key]),
                      "text": hit["text"], "notes": hit["notes"]})
    return found


def scan(paths, include_editor=False):
    found, warnings = [], []
    skipped_editor = 0
    for f in walk(paths, SCENE_EXT + CODE_EXT):
        if f.endswith(CODE_EXT):
            parts = set(os.path.normpath(f).split(os.sep)[:-1])
            if not include_editor and parts & NOT_PLAYER_DIRS:
                skipped_editor += 1
                continue
            found += scan_code(f)
            continue
        items, warns = scan_scene(f)
        found += items
        warnings += warns
    if skipped_editor:
        warnings.append("%d script%s in Editor or Tests folders, since players don't see them; pass --include-editor to scan them" % (
            skipped_editor, "" if skipped_editor == 1 else "s"))
    return found, warnings


def slug(text, words=3):
    parts = re.findall(r"[^\W_]+", text.lower())
    return "-".join(parts[:words]) or "text"


def make_key(item):
    stem = os.path.splitext(os.path.basename(item["file"]))[0]
    owner = item["object"].split("/")[-1] if item["object"] else ""
    digest = hashlib.sha1(item["location"].encode("utf-8")).hexdigest()[:6]
    bits = [slug(stem, 2)]
    if owner and owner != "prefab override":
        bits.append(slug(owner, 2))
    bits.append(slug(item["text"]) + "-" + digest)
    return ".".join(bits)


def comment(item):
    note = "; ".join(item["notes"])
    return item["location"] + ((" | " + note) if note else "")


def location_of(comment_text):
    return (comment_text or "").split(" | ", 1)[0].strip()


def build_rows(found, source_col, target_cols, existing=None):
    """Return (header, rows, counts). existing is (header, rows) from read_csv."""
    header = [loc_common.KEY, loc_common.ID, source_col] + target_cols
    old_rows, by_loc = [], {}
    if existing:
        old_header, old_rows = existing
        for col in old_header:
            if col not in header and col != loc_common.SHARED:
                header.append(col)
        for r in old_rows:
            loc = location_of(r.get(loc_common.SHARED, ""))
            if loc:
                by_loc[loc] = r
    header.append(loc_common.SHARED)
    rows, used, counts = [], set(), {"new": 0, "kept": 0, "changed": 0, "gone": 0}
    keys = set()
    for item in found:
        old = by_loc.get(item["location"])
        if old is not None:
            row = dict(old)
            used.add(id(old))
            counts["kept"] += 1
            note = comment(item)
            if old.get(source_col, "") != item["text"]:
                counts["changed"] += 1
                note += " | the English changed from %r; check the translations" % old.get(source_col, "")
            row[source_col] = item["text"]
            row[loc_common.SHARED] = note
        else:
            row = {loc_common.KEY: make_key(item), loc_common.ID: "", source_col: item["text"],
                   loc_common.SHARED: comment(item)}
            counts["new"] += 1
        if row[loc_common.KEY] in keys:
            raise loc_common.LocError("key %s would appear twice; fix the old CSV first" % row[loc_common.KEY])
        keys.add(row[loc_common.KEY])
        rows.append(row)
    for r in old_rows:
        if id(r) in used:
            continue
        r = dict(r)
        if location_of(r.get(loc_common.SHARED, "")):
            if "not found in the last scan" not in r.get(loc_common.SHARED, ""):
                r[loc_common.SHARED] = r[loc_common.SHARED] + " | not found in the last scan"
            counts["gone"] += 1
        if r.get(loc_common.KEY) in keys:
            raise loc_common.LocError("key %s would appear twice; fix the old CSV first" % r[loc_common.KEY])
        keys.add(r.get(loc_common.KEY))
        rows.append(r)
    return header, rows, counts


def print_report(found, warnings):
    for item in found:
        print("%s:%d  %s  [%s]  %r" % (item["file"], item["line"], item["object"] or "-", item["component"], item["text"]))
        for n in item["notes"]:
            print("    note: %s" % n)
    for w in warnings:
        print("skipped: %s" % w)
    print("Found %d text%s to localise%s." % (len(found), "" if len(found) == 1 else "s",
                                             "; %d file%s skipped" % (len(warnings), "" if len(warnings) == 1 else "s") if warnings else ""))


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    paths, flags, opts = [], [], {"--csv": None, "--locales": "", "--source": "en", "--existing": None}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in opts and i + 1 < len(argv):
            opts[a] = argv[i + 1]
            i += 2
            continue
        if a in ("--json", "--include-editor", "--replace"):
            flags.append(a)
        elif a.startswith("--"):
            print("error: unknown option %s" % a, file=sys.stderr)
            return 3
        else:
            paths.append(a)
        i += 1
    if not paths:
        print("error: name the Assets folder or the files to scan", file=sys.stderr)
        return 3
    try:
        found, warnings = scan(paths, include_editor="--include-editor" in flags)
    except OSError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 3
    if "--json" in flags:
        print(json.dumps({"found": found, "skipped": warnings}, indent=2, ensure_ascii=False))
    else:
        print_report(found, warnings)
    if opts["--csv"]:
        try:
            doc = loc_common.load_locales()
            source_col = loc_common.header_for(doc, opts["--source"])
            targets = [loc_common.header_for(doc, c.strip()) for c in opts["--locales"].split(",") if c.strip()]
            if source_col in targets:
                raise loc_common.LocError("the source language %s is also in --locales" % source_col)
            existing = loc_common.read_csv(opts["--existing"]) if opts["--existing"] else None
            if existing and source_col not in existing[0]:
                raise loc_common.LocError("%s has no %s column" % (opts["--existing"], source_col))
            header, rows, counts = build_rows(found, source_col, targets, existing)
            inputs = list(walk(paths, SCENE_EXT + CODE_EXT)) + ([opts["--existing"]] if opts["--existing"] else [])
            loc_common.write_csv(os.path.normpath(opts["--csv"]), header, rows, inputs=inputs,
                                 replace_ok="--replace" in flags)
        except (loc_common.LocError, safe_write.RefusedWrite, OSError, ValueError) as exc:
            print("error: %s" % exc, file=sys.stderr)
            return 3
        print("Wrote %s: %d rows, %d new, %d kept from the old file (%d with changed English), %d no longer found." % (
            opts["--csv"], len(rows), counts["new"], counts["kept"], counts["changed"], counts["gone"]))
    return 1 if (found or warnings) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
