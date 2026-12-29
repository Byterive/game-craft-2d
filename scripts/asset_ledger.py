#!/usr/bin/env python3
"""Keep a ledger of where every game asset came from and under what licence.

Standard library only. Reads the asset files you name or the folders you
check, the ledger CSV and the licence table that ships with game-craft-2d.
Writes only the ledger, and only for `add`. Sends nothing anywhere.

    python3 scripts/asset_ledger.py add FILE [FILE ...] --source generated
        --model flux1-schnell [--prompt TEXT] [--seed N] [--workflow FILE]
        [--licence TEXT] [--licence-url URL] [--author NAME] [--note TEXT]
        [--ledger asset-ledger.csv] [--replace]
    python3 scripts/asset_ledger.py check [FOLDER ...] [--ext png,wav,...]
        [--use commercial|personal] [--ledger asset-ledger.csv] [--json]

Sources: generated (needs --model), bought, free, handmade, placeholder.
Paths are stored relative to the ledger's folder with forward slashes.

Exit codes: 0 nothing to fix, 1 something to look at (no row, stale hash,
licence missing, capped, unclear or not known), 2 a red licence for the use checked:
its text or its model limits commercial use, 3 bad
input or a refused write.
"""
import csv
import datetime
import hashlib
import io
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import licences  # noqa: E402
import safe_write  # noqa: E402

COLUMNS = ["path", "sha256", "source", "status", "model", "licence", "licence_url", "author",
           "prompt", "seed", "workflow", "added", "note"]
SOURCES = ("generated", "bought", "free", "handmade", "placeholder")
IMAGE_EXT = ("png", "jpg", "jpeg", "webp", "gif", "bmp", "tga", "tif", "tiff", "exr", "hdr", "svg", "psd", "psb", "aseprite", "ase", "kra", "xcf")
AUDIO_EXT = ("wav", "ogg", "mp3", "flac", "aif", "aiff", "m4a", "opus")
VIDEO_EXT = ("mp4", "m4v", "mov", "webm")
FONT_EXT = ("ttf", "otf", "ttc")
DEFAULT_EXT = IMAGE_EXT + AUDIO_EXT + VIDEO_EXT + FONT_EXT
DEFAULT_LEDGER = "asset-ledger.csv"
MODEL_LIMIT = "its licence limits commercial use, so read its terms on outputs before a sale"


class LedgerError(Exception):
    pass


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def read_ledger(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames != COLUMNS:
            raise LedgerError("%s has columns %s; expected %s" % (path, reader.fieldnames, ",".join(COLUMNS)))
        return list(reader)


def write_ledger(path, rows):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=COLUMNS, lineterminator="\n")
    writer.writeheader()
    for row in sorted(rows, key=lambda r: r["path"]):
        writer.writerow({c: row.get(c, "") for c in COLUMNS})
    safe_write.write_text(path, buf.getvalue(), replace_ok=True)


def rel_to(base, path):
    base = os.path.realpath(base)
    full = os.path.realpath(path)
    rel = os.path.relpath(full, base)
    if rel == ".." or rel.startswith(".." + os.sep) or os.path.isabs(rel):
        raise LedgerError("%s is outside the ledger's folder %s" % (path, base))
    return rel.replace(os.sep, "/")


def text_status(row, use, doc):
    """(status, reason) from the licence text in the row. Text that came from the licence table is judged there."""
    if row["source"] not in ("bought", "free", "generated") or not row.get("licence"):
        return "green", ""
    if row["source"] == "generated":
        entry, _ = licences.match(doc, row["model"])
        if entry and row["licence"] == entry["weights_licence"]:
            return "green", ""
    status, reason = licences.text_limits(row["licence"], row.get("licence_url"))
    return licences.for_use(status, use), reason


def status_for(row, use, doc):
    """green, amber or red for one ledger row."""
    if row["source"] in ("handmade",):
        return "green"
    if row["source"] == "placeholder":
        return "amber"
    if row["source"] == "generated":
        entry, _ = licences.match(doc, row["model"])
        return max(licences.verdict(entry, use), text_status(row, use, doc)[0], key=licences.EXIT.get)
    return text_status(row, use, doc)[0] if row.get("licence") else "amber"


def cmd_add(opts, doc):
    ledger = opts["ledger"]
    base = os.path.dirname(os.path.abspath(ledger))
    source = opts.get("source")
    if source not in SOURCES:
        raise LedgerError("--source must be one of %s" % ", ".join(SOURCES))
    if source == "generated" and not opts.get("model"):
        raise LedgerError("--model is needed for generated assets")
    if not opts["files"]:
        raise LedgerError("name at least one asset file")
    rows = read_ledger(ledger)
    by_path = {r["path"]: r for r in rows}
    entry = None
    if opts.get("model"):
        entry, _ = licences.match(doc, opts["model"])
    licence = opts.get("licence") or (entry["weights_licence"] if entry else "")
    licence_url = opts.get("licence_url") or (entry["source"] if entry else "")
    today = opts.get("today") or datetime.date.today().isoformat()
    added = []
    for f in opts["files"]:
        if not os.path.isfile(f):
            raise LedgerError("%s is not a file" % f)
        rel = rel_to(base, f)
        if os.path.realpath(f) == os.path.realpath(ledger):
            raise LedgerError("the ledger can't list itself")
        if rel in by_path and not opts.get("replace"):
            raise LedgerError("%s is already in the ledger; pass --replace to update it" % rel)
        row = {
            "path": rel, "sha256": sha256(f), "source": source, "model": opts.get("model", ""),
            "licence": licence, "licence_url": licence_url, "author": opts.get("author", ""),
            "prompt": opts.get("prompt", ""), "seed": opts.get("seed", ""),
            "workflow": opts.get("workflow", ""), "added": today, "note": opts.get("note", ""),
        }
        row["status"] = status_for(row, "commercial", doc)
        by_path[rel] = row
        added.append(row)
    write_ledger(ledger, list(by_path.values()))
    return added


def walk_assets(folders, exts):
    found = []
    for folder in folders:
        if not os.path.isdir(folder):
            raise LedgerError("%s is not a folder" % folder)
        for dirpath, dirnames, filenames in os.walk(folder):
            dirnames[:] = sorted(d for d in dirnames if not d.startswith(".") and d not in ("Library", "Temp", "obj"))
            for name in sorted(filenames):
                if name.rsplit(".", 1)[-1].lower() in exts and not name.endswith(".meta"):
                    found.append(os.path.join(dirpath, name))
    return found


def cmd_check(opts, doc):
    ledger = opts["ledger"]
    base = os.path.dirname(os.path.abspath(ledger))
    rows = read_ledger(ledger)
    folders = opts["files"] or [os.path.join(base, "Assets") if os.path.isdir(os.path.join(base, "Assets")) else base]
    exts = set(opts.get("ext") or DEFAULT_EXT)
    use = opts.get("use", "commercial")
    by_path = {r["path"]: r for r in rows}
    findings = []
    seen = set()
    for f in walk_assets(folders, exts):
        rel = rel_to(base, f)
        seen.add(rel)
        row = by_path.get(rel)
        if row is None:
            findings.append({"status": "amber", "path": rel, "problem": "no ledger row; say where it came from"})
            continue
        if sha256(f) != row["sha256"]:
            findings.append({"status": "amber", "path": rel, "problem": "file changed since it was logged; log it again"})
        status = status_for(row, use, doc)
        text, reason = text_status(row, use, doc)
        if text != "green":
            findings.append({"status": text, "path": rel, "problem": "licence \"%s\": %s; read its terms before a sale" % (row["licence"][:80], reason)})
            if row["source"] != "generated":
                continue
            status = licences.verdict(licences.match(doc, row["model"])[0], use)      # the model's own finding is listed too
        if status == "red":
            findings.append({"status": "red", "path": rel, "problem": "made with %s; %s" % (row["model"], MODEL_LIMIT)})
        elif status == "amber":
            if row["source"] == "placeholder":
                why = "placeholder; replace before release"
            elif row["source"] == "generated":
                entry, _ = licences.match(doc, row["model"])
                why = ("model %s: %s" % (row["model"], entry["terms"])) if entry else \
                      ("model %s is not in the licence table" % row["model"])
            else:
                why = "no licence recorded"
            findings.append({"status": "amber", "path": rel, "problem": why})
    scanned = [rel_to(base, os.path.abspath(x)) for x in folders]
    for rel, row in sorted(by_path.items()):
        inside = any(rel == s or rel.startswith(s.rstrip("/") + "/") or s == "." for s in scanned)
        if inside and rel not in seen and not os.path.exists(os.path.join(base, rel)):
            findings.append({"status": "amber", "path": rel, "problem": "in the ledger but the file is gone"})
    return findings


def parse(argv):
    if not argv:
        raise LedgerError("give a command: add or check")
    opts = {"cmd": argv[0], "files": [], "ledger": DEFAULT_LEDGER}
    flags = {"--source": "source", "--model": "model", "--prompt": "prompt", "--seed": "seed",
             "--workflow": "workflow", "--licence": "licence", "--licence-url": "licence_url",
             "--author": "author", "--note": "note", "--ledger": "ledger", "--use": "use",
             "--ext": "ext", "--today": "today"}
    i = 1
    while i < len(argv):
        a = argv[i]
        if a in flags:
            if i + 1 >= len(argv):
                raise LedgerError("%s needs a value" % a)
            opts[flags[a]] = argv[i + 1]
            i += 2
            continue
        if a == "--replace":
            opts["replace"] = True
        elif a == "--json":
            opts["json"] = True
        elif a.startswith("--"):
            raise LedgerError("unknown option %s" % a)
        else:
            opts["files"].append(a)
        i += 1
    if "ext" in opts:
        opts["ext"] = [e.strip().lstrip(".").lower() for e in opts["ext"].split(",") if e.strip()]
    opts["ledger"] = os.path.normpath(opts["ledger"])
    if opts.get("use", "commercial") not in ("commercial", "personal"):
        raise LedgerError("--use must be commercial or personal")
    return opts


def main(argv):
    if argv and argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    try:
        opts = parse(argv)
        doc = licences.load()
        if opts["cmd"] == "add":
            added = cmd_add(opts, doc)
            for r in added:
                print("Logged %s (%s, %s)" % (r["path"], r["source"], r["status"]))
            return 0
        if opts["cmd"] == "check":
            findings = cmd_check(opts, doc)
            if opts.get("json"):
                print(json.dumps(findings, indent=2, ensure_ascii=False))
            elif not findings:
                print("Every asset checked has a ledger row and nothing was flagged.")
            else:
                for f in findings:
                    print("%-5s %s: %s" % (f["status"], f["path"], f["problem"]))
            if any(f["status"] == "red" for f in findings):
                return 2
            return 1 if findings else 0
        raise LedgerError("unknown command %r; use add or check" % opts["cmd"])
    except (LedgerError, safe_write.RefusedWrite, OSError, ValueError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
