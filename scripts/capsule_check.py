#!/usr/bin/env python3
"""Check Steam and itch.io capsules, logos and screenshots before upload.

Standard library only. Reads the image files and folders you name and the
store table that ships with game-craft-2d. Writes nothing and sends nothing
anywhere.

    python3 scripts/capsule_check.py FOLDER_OR_FILE [...] [--store steam|itch|both]
        [--slot ID=FILE ...] [--json]

Each file is matched to a store slot (header, small, main, vertical,
screenshot, page_background, library_capsule, library_header, library_hero,
library_logo, cover, itch_screenshot): first by --slot, then by a word in its
name (header, hero, logo, cover ...), then by its size. Run
`python3 scripts/store_table.py show steam` for the list.

It checks the size, format, transparency where a store needs it, file weight
where a limit is known, old Steam sizes that are no longer taken, and that
every required slot has a file. It can't see what the picture shows, so
text rules (title only, no text on the hero) are printed for you to check.

Exit codes: 0 nothing found, 1 something to look at, 2 something a store
will refuse or a required slot is empty, 3 a file could not be read or bad
input.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import image_info  # noqa: E402
import png_read  # noqa: E402
import store_table  # noqa: E402

EXTS = (".png", ".jpg", ".jpeg", ".gif")
LEVEL = {"note": 0, "green": 0, "amber": 1, "red": 2}
MB = 1024 * 1024


def gather(paths):
    files = []
    for p in paths:
        if os.path.isdir(p):
            for root, dirs, names in os.walk(p):
                dirs[:] = sorted(d for d in dirs if not d.startswith("."))
                for n in sorted(names):
                    if n.lower().endswith(EXTS) and not n.startswith("."):
                        files.append(os.path.join(root, n))
        elif os.path.isfile(p):
            files.append(p)
        else:
            raise FileNotFoundError("%s does not exist" % p)
    return files


def words(path):
    stem = os.path.splitext(os.path.basename(path))[0].lower()
    return re.sub(r"[^a-z0-9]+", "_", stem)


def store_assets(doc, stores):
    out = []
    for s in stores:
        for a in doc["stores"][s]["assets"]:
            out.append((s, a))
    return out


def size_fits(a, w, h):
    m = a["match"]
    if m == "exact":
        return (w, h) == (a["width"], a["height"])
    if m == "min":
        ok = w >= a["width"] and h >= a["height"]
        if a.get("aspect"):
            aw, ah = a["aspect"]
            ok = ok and w * ah == h * aw
        return ok
    if m == "either":
        return (w == a["width"] and h <= a["height"]) or (h == a["height"] and w <= a["width"])
    if m == "recommended":
        return w >= a["min_width"] and h >= a["min_height"] and w * a["height"] == h * a["width"]
    return True


def by_hint(name, candidates):
    best, best_len = None, 0
    for s, a in candidates:
        for hint in a["hints"]:
            h = hint.replace("-", "_")
            if re.search(r"(^|_)%s\d*(_|$)" % re.escape(h), name) or (len(h) > 6 and h in name):
                if len(h) > best_len:
                    best, best_len = (s, a), len(h)
    return best


def by_size(info, candidates, doc):
    for s, a in candidates:
        if a["match"] in ("exact", "either", "recommended") and size_fits(a, info.width, info.height):
            return (s, a), None
    for s, a in candidates:
        if a["match"] == "min" and a.get("width") and size_fits(a, info.width, info.height):
            return (s, a), None
    for s in {s for s, _ in candidates}:
        for o in doc["stores"][s].get("old_sizes", []):
            if (info.width, info.height) == (o["width"], o["height"]):
                return (s, store_table.asset(doc, s, o["was"])), "old"
    return None, None


def transparent(path):
    try:
        img = png_read.read(path)
    except png_read.PngError:
        return None
    if img.pixels is None:
        return None
    step = max(1, img.height // 64)
    for y in range(0, img.height, step):
        for px in img.pixels[y]:
            if px[3] < 255:
                return True
    return False


def check_file(store, a, info, doc, how):
    found = []

    def add(level, text):
        found.append({"level": level, "text": text})

    if how == "old":
        olds = doc["stores"][store]
        add("red", "%d x %d is the old %s size. %s Make it %s." % (
            info.width, info.height, a["label"].lower(), olds.get("old_sizes_note", ""), store_table.size_text(a)))
    elif not size_fits(a, info.width, info.height):
        want = store_table.size_text(a)
        same_aspect = a.get("width") and info.width * a["height"] == info.height * a["width"]
        if a["match"] == "exact" and same_aspect:
            add("red", "%d x %d has the right shape, but the %s needs exactly %s; scale it" % (info.width, info.height, a["label"].lower(), want))
        elif a["match"] == "recommended" and info.width >= a["min_width"] and info.height >= a["min_height"]:
            add("amber", "%d x %d is not the %d:%d shape of %s; it will be cropped" % (
                info.width, info.height, a["width"], a["height"], want))
        else:
            add("red", "%d x %d; the %s needs %s" % (info.width, info.height, a["label"].lower(), want))
    formats = a["formats"] or ["png", "jpg"]
    if info.format not in formats:
        add("red" if a["formats"] else "amber", "%s file; %s takes %s" % (
            info.format.upper(), a["label"], " or ".join(f.upper() for f in formats)))
    if a["alpha"] == "required":
        if info.format != "png" or not info.has_alpha:
            add("red", "%s needs a transparent background, and this file has no alpha channel" % a["label"])
        else:
            t = transparent(info.path)
            if t is False:
                add("red", "%s needs a transparent background, and every pixel is solid" % a["label"])
            elif t is None:
                add("amber", "could not read the pixels to check transparency")
    if a.get("max_bytes") and info.bytes > a["max_bytes"]:
        add("red" if a["basis"] == "official" else "amber", "%.1f MB; %s should stay under %.0f MB (%s figure)" % (
            info.bytes / MB, a["label"], a["max_bytes"] / MB, a["basis"]))
    if info.color == "cmyk":
        add("amber", "CMYK JPEG; browsers and Steam can show it with wrong colours, so save it as RGB")
    if info.bit_depth == 16:
        add("note", "16-bit PNG; 8-bit is smaller and looks the same on a store page")
    if not found:
        add("green", "%d x %d %s fits %s" % (info.width, info.height, info.format.upper(), a["label"]))
    return found


def check(paths, stores=("steam",), slots=None, doc=None):
    """Return a dict with files, slots and the worst level; raise OSError on bad paths."""
    doc = doc or store_table.load()
    slots = dict(slots or {})
    candidates = store_assets(doc, stores)
    ids = {a["id"]: (s, a) for s, a in candidates}
    for sid in slots:
        if sid not in ids:
            raise ValueError("no slot %s for %s; slots: %s" % (sid, "/".join(stores), ", ".join(ids)))
    explicit = {os.path.normpath(f): sid for sid, f in slots.items()}
    files = gather(paths)
    seen = {os.path.normpath(f) for f in files}
    for f in gather(list(slots.values())):
        if os.path.normpath(f) not in seen:
            files.append(f)
            seen.add(os.path.normpath(f))
    results, filled, unreadable = [], {}, []
    for f in files:
        entry = {"file": f, "slot": None, "findings": []}
        try:
            info = image_info.read(f)
        except (image_info.ImageError, OSError) as exc:
            entry["findings"].append({"level": "red", "text": "can't read it: %s" % exc})
            unreadable.append(f)
            results.append(entry)
            continue
        entry.update(width=info.width, height=info.height, format=info.format, bytes=info.bytes)
        how = None
        if os.path.normpath(f) in explicit:
            pick = ids[explicit[os.path.normpath(f)]]
        else:
            pick = by_hint(words(f), candidates)
            if pick is None:
                pick, how = by_size(info, candidates, doc)
        if pick is None:
            entry["findings"].append({"level": "amber", "text": "%d x %d fits no %s slot; name it after its slot or pass --slot" % (
                info.width, info.height, " or ".join(doc["stores"][s]["name"] for s in stores))})
            results.append(entry)
            continue
        store, a = pick
        if how is None and not size_fits(a, info.width, info.height):
            for o in doc["stores"][store].get("old_sizes", []):
                if o["was"] == a["id"] and (info.width, info.height) == (o["width"], o["height"]):
                    how = "old"
        entry["slot"] = a["id"]
        entry["store"] = store
        entry["findings"] = check_file(store, a, info, doc, how)
        filled.setdefault(a["id"], []).append(f)
        if a["id"] == "screenshot" and "itch" in stores:
            filled.setdefault("itch_screenshot", []).append(f)   # one screenshot serves both stores
        results.append(entry)
    slot_findings = []
    for s, a in candidates:
        have = filled.get(a["id"], [])
        need = a.get("count", 1)
        level_missing = "red" if (a["required"] and a["basis"] == "official") else "amber"
        if not have and a["required"]:
            slot_findings.append({"slot": a["id"], "level": level_missing, "text": "%s %s is missing (%s)" % (
                doc["stores"][s]["name"], a["label"].lower(), store_table.size_text(a))})
        elif a.get("count") and len(have) < need:
            slot_findings.append({"slot": a["id"], "level": level_missing if a["required"] else "amber",
                                  "text": "%d %s %ss; %s at least %d" % (
                                      len(have), doc["stores"][s]["name"], a["label"].lower(),
                                      ("%s asks for" % doc["stores"][s]["name"]) if a["basis"] == "official" else "this kit suggests",
                                      need)})
        elif not a.get("count") and len(have) > 1:
            slot_findings.append({"slot": a["id"], "level": "amber", "text": "%d files for the %s: %s; keep one" % (
                len(have), a["label"].lower(), ", ".join(os.path.basename(x) for x in have))})
        if have:
            slot_findings.append({"slot": a["id"], "level": "note", "text": "%s: %s" % (a["label"], a["text"])})
    worst = 0
    for r in results:
        for x in r["findings"]:
            worst = max(worst, LEVEL[x["level"]])
    for x in slot_findings:
        worst = max(worst, LEVEL[x["level"]])
    return {"stores": list(stores), "files": results, "slots": slot_findings,
            "worst": {0: "green", 1: "amber", 2: "red"}[worst], "unreadable": unreadable}


def main(argv):
    if argv and argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    paths, slots, store, as_json = [], {}, "steam", False
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--store" and i + 1 < len(argv):
            store = argv[i + 1]
            i += 2
            continue
        if a == "--slot" and i + 1 < len(argv) and "=" in argv[i + 1]:
            sid, _, f = argv[i + 1].partition("=")
            slots[sid] = f
            i += 2
            continue
        if a == "--json":
            as_json = True
        elif a.startswith("--"):
            print("error: unknown option %s" % a, file=sys.stderr)
            return 3
        else:
            paths.append(a)
        i += 1
    stores = {"steam": ("steam",), "itch": ("itch",), "both": ("steam", "itch")}.get(store)
    if stores is None:
        print("error: --store must be steam, itch or both", file=sys.stderr)
        return 3
    if not paths and not slots:
        print("error: name a folder or image files", file=sys.stderr)
        return 3
    try:
        res = check(paths, stores, slots)
    except (OSError, ValueError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 3
    if as_json:
        print(json.dumps(res, indent=2))
    else:
        for r in res["files"]:
            print("%s -> %s" % (r["file"], r["slot"] or "no slot"))
            for x in r["findings"]:
                print("  %-5s %s" % (x["level"], x["text"]))
        for x in res["slots"]:
            if x["level"] != "note":
                print("%-5s %s" % (x["level"], x["text"]))
        notes = [x["text"] for x in res["slots"] if x["level"] == "note"]
        if notes:
            print("Check by eye:")
            for n in notes:
                print("  - %s" % n)
        print("Result: %s" % res["worst"])
    if res["unreadable"]:
        return 3
    return LEVEL[res["worst"]]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
