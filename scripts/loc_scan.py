#!/usr/bin/env python3
"""Find hard-coded UI text in a Unity project, ready for localisation.

Standard library only. Reads the scene (.unity), prefab (.prefab) and C#
(.cs) files under the folders you name. Writes nothing in this version and
sends nothing anywhere; it never edits the project.

    python3 scripts/loc_scan.py Assets [MORE ...] [--include-editor] [--json]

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
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import loc_common  # noqa: E402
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
    paths = [a for a in argv if not a.startswith("--")]
    flags = [a for a in argv if a.startswith("--")]
    for f in flags:
        if f not in ("--json", "--include-editor"):
            print("error: unknown option %s" % f, file=sys.stderr)
            return 3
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
    return 1 if (found or warnings) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
