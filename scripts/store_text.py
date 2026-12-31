#!/usr/bin/env python3
"""Check store page copy against Steam and itch.io text rules.

Standard library only. Reads the page copy file you name (Markdown, laid out
like skills/2d-store-launch/templates/page-copy.md) and the store table that
ships with game-craft-2d. Writes nothing and sends nothing anywhere.

    python3 scripts/store_text.py check page-copy.md [--store steam|itch|both] [--json]

Sections it reads: "## Short description", "## About this game",
"## Features" and "## Tags" (comma or line separated).

It checks the short description length and that it is plain and free of
time-based text, that About has no links or web addresses and no very long
paragraphs, and the tag count. It does not judge whether the copy is good;
that is Claude's and your job.

Exit codes: 0 nothing found, 1 something to look at, 2 something Steam
refuses or a limit is passed, 3 the file could not be read or bad input.
"""
import json
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import store_table  # noqa: E402

LEVEL = {"note": 0, "green": 0, "amber": 1, "red": 2}
SECTIONS = {"short description": "short", "about this game": "about", "about": "about",
            "features": "features", "tags": "tags"}
TIME_WORDS = re.compile(
    r"\b(now available|available now|out now|available (on|from|in) (\w+ )?\d|coming soon|pre-?purchase|pre-?order|"
    r"launch(es|ing)? (on|in|this)|release[sd]? (on|in|this)|early access (now|today)|out (on|in) \w+|today only|"
    r"on sale)\b", re.I)
LINK = re.compile(r"(https?://[^\s)\]]+|www\.[\w.-]*\w|\b[\w-]+(\.[\w-]+)*\.(com|net|org|io|gg|co|dev|app|games?)\b|\bdot\s+(com|net|org|io|gg)\b|"
                  r"\[[^\]]*\]\([^)]*\)|\[url)", re.I)
MARKUP = re.compile(r"(^\s*[-*•]\s|\*\*|__|\[b\]|\[h\d\]|<[a-z/][^>]*>|^#)", re.M)
LONG_PARAGRAPH_WORDS = 80


def parse(text):
    """Return {section: text} from the copy file's level-2 headings."""
    out, current, buf = {}, None, []
    for line in text.splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m:
            if current:
                out[current] = "\n".join(buf).strip()
            current = SECTIONS.get(m.group(1).strip().lower())
            buf = []
            continue
        if current:
            buf.append(line)
    if current:
        out[current] = "\n".join(buf).strip()
    return out


def is_placeholder(text):
    return bool(re.fullmatch(r"\s*\[[^\]]*\]\s*", text or ""))


def tags_of(text):
    parts = re.split(r"[,\n]", text)
    return [re.sub(r"^\s*[-*]\s*", "", p).strip() for p in parts if p.strip(" -*\t")]


def text_rule(doc, store, tid):
    for t in doc["stores"][store].get("text", []):
        if t["id"] == tid:
            return t
    return None


def check(sections, stores=("steam",), doc=None):
    doc = doc or store_table.load()
    found = []

    def add(level, field, text):
        found.append({"level": level, "field": field, "text": text})

    short = sections.get("short")
    about = sections.get("about")
    tags = tags_of(sections.get("tags", "")) if sections.get("tags") and not is_placeholder(sections.get("tags")) else []
    if "steam" in stores:
        rule = text_rule(doc, "steam", "short_description")
        if not short or is_placeholder(short):
            add("red", "short description", "no short description yet; Steam needs one")
        else:
            flat = unicodedata.normalize("NFC", " ".join(short.split()))
            n = len(flat)
            limit = rule["limit"]
            if n > limit:
                add("red", "short description", "%d characters; the limit developers report is %d (%s figure: %s)" % (
                    n, limit, rule["basis"], rule.get("note") or rule["rule"]))
            else:
                add("green", "short description", "%d of %d characters" % (n, limit))
            if "\n" in short.strip() or MARKUP.search(short):
                add("amber", "short description", "Steam shows it as plain text, so line breaks, bullets and bold won't show")
            for m in TIME_WORDS.finditer(short):
                add("red", "short description", "\"%s\" is time-based text, which Steam doesn't allow here" % m.group(0))
            if LINK.search(short):
                add("red", "short description", "it holds a link or web address; Steam doesn't allow links in copy")
        if not about or is_placeholder(about):
            add("amber", "about this game", "no About text yet")
        else:
            for m in LINK.finditer(about):
                add("red", "about this game", "\"%s\" looks like a link or web address; Steam allows links only in the store editor's link fields" % m.group(0).strip())
            for para in re.split(r"\n\s*\n", about):
                wc = len(para.split())
                if wc > LONG_PARAGRAPH_WORDS:
                    add("amber", "about this game", "a paragraph of %d words starting \"%s...\"; Steam asks for short paragraphs" % (
                        wc, " ".join(para.split()[:6])))
        rule = text_rule(doc, "steam", "tags")
        if len(tags) < rule["min"]:
            add("red", "tags", "%d tags; Steam needs at least %d before launch" % (len(tags), rule["min"]))
        elif len(tags) > rule["limit"]:
            add("amber", "tags", "%d tags; only the top %d show and count on Steam" % (len(tags), rule["limit"]))
        else:
            add("green", "tags", "%d tags" % len(tags))
    if "itch" in stores:
        if not tags:
            add("amber", "tags", "no tags yet; itch.io browse pages use them")
        if not short or is_placeholder(short):
            add("amber", "short description", "no short description; itch.io shows a short line under the title on browse pages")
    seen = {}
    for t in tags:
        key = t.lower()
        if key in seen:
            add("amber", "tags", "\"%s\" is listed twice" % t)
        seen[key] = t
    if not sections.get("features") or is_placeholder(sections.get("features")):
        add("note", "features", "no feature list; most store pages carry one")
    worst = max([LEVEL[f["level"]] for f in found] or [0])
    return {"findings": found, "tags": tags, "worst": {0: "green", 1: "amber", 2: "red"}[worst]}


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if argv[0] != "check" or len(argv) < 2:
        print("error: use: store_text.py check FILE [--store steam|itch|both] [--json]", file=sys.stderr)
        return 3
    path, store, as_json = argv[1], "steam", False
    rest = argv[2:]
    i = 0
    while i < len(rest):
        if rest[i] == "--store" and i + 1 < len(rest):
            store = rest[i + 1]
            i += 2
            continue
        if rest[i] == "--json":
            as_json = True
        else:
            print("error: unknown option %s" % rest[i], file=sys.stderr)
            return 3
        i += 1
    stores = {"steam": ("steam",), "itch": ("itch",), "both": ("steam", "itch")}.get(store)
    if stores is None:
        print("error: --store must be steam, itch or both", file=sys.stderr)
        return 3
    try:
        with open(path, encoding="utf-8") as fh:
            sections = parse(fh.read())
    except (OSError, UnicodeDecodeError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 3
    if not sections:
        print("error: %s has none of the headings Short description, About this game, Features, Tags" % path, file=sys.stderr)
        return 3
    res = check(sections, stores)
    if as_json:
        print(json.dumps(res, indent=2))
    else:
        for f in res["findings"]:
            print("%-5s %-18s %s" % (f["level"], f["field"], f["text"]))
        print("Result: %s" % res["worst"])
    return LEVEL[res["worst"]]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
