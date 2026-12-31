#!/usr/bin/env python3
"""Checks for a Unity Localization CSV, and the language table they use.

Standard library only. Reads the files you name and the language table that
ships with game-craft-2d (skills/2d-localise/references/locales.json).
Sends nothing anywhere.

    python3 scripts/loc_check.py table       # print the language table as Markdown
    python3 scripts/loc_check.py validate    # check the language table itself
    python3 scripts/loc_check.py terms strings.csv [--glossary glossary.csv]
        [--source en] [--report localisation/terms-report.md] [--replace] [--json]

terms checks every translated cell against the English:
  - placeholders ({0}, {name}, %d) that are missing or added: red, they
    break or show the wrong value on screen
  - rich text tags (<b>, <color=#f00>) and line breaks that differ: amber
  - glossary terms: a keep term must stay as it is, and a term with a
    translation for that language should use it: amber
  - the same English translated two ways in one language: amber
  - a translation that is the same as the English: amber
  - empty cells are counted per language

    python3 scripts/loc_check.py length strings.csv [--widths widths.csv]
        [--source en] [--report localisation/length-report.md] [--replace] [--json]

length looks for text that won't fit:
  - with a widths file (columns Key and max, in characters): a translation
    longer than its box is red, and an empty cell whose English could grow
    past the box (by the W3C text growth table) is amber
  - without one: a translation longer than even the expected growth is
    amber, and a note counts the short strings that may grow up to 3 times
  - Japanese, Korean and Chinese count two widths per character
  - right-to-left languages get a note on what TextMeshPro needs, and a
    cell with no letters of that language's script is amber

    python3 scripts/loc_check.py fonts strings.csv --font Fonts/Main.ttf
        [--font ar=Fonts/NotoNaskhArabic.ttf ...] [--source en]
        [--report localisation/font-report.md] [--replace] [--json]

fonts lists, per language, the letters in the table that the fonts can't
draw (red). A --font without a language covers every language; with
code= it covers that language only, and several fonts for one language
count together, the way fallback fonts do. It reads .ttf, .otf and .ttc
files and TextMeshPro font assets saved as text (.asset); a dynamic font
asset gets a note to check its source font too.

The glossary is a CSV with the columns term, keep (yes or no), note, and
one column per language named as in the string table (German(de)) or by
code (de). See skills/2d-localise/templates/glossary.csv.

--report writes the findings as Markdown for a translator, never inside the
Unity project's own folders and never over an input.

Exit codes: 0 fine, 1 something to look at, 2 something that will break on
screen, 3 a file could not be read or bad input.
"""
import collections
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import font_cmap  # noqa: E402
import loc_common  # noqa: E402
import safe_write  # noqa: E402

LEVEL = {"note": 0, "green": 0, "amber": 1, "red": 2}
PLACEHOLDER = re.compile(r"\{[^{}\s][^{}]*\}|%(?:\d+\$)?[-+0#]*\d*(?:\.\d+)?[sdifxXeEgGc@]")
TAG = re.compile(r"</?[a-zA-Z][^<>]*>")


class Findings:
    def __init__(self):
        self.items = []

    def add(self, level, key, column, text):
        self.items.append({"level": level, "key": key, "column": column, "text": text})

    def worst(self):
        return max([LEVEL[i["level"]] for i in self.items] or [0])


def target_columns(header, source_col):
    return [h for h in header if loc_common.code_of(h) and h != source_col]


def load_table(path, source):
    doc = loc_common.load_locales()
    header, rows = loc_common.read_csv(path)
    source_col = loc_common.header_for(doc, source)
    if source_col not in header:
        raise loc_common.LocError("%s has no %s column; pass --source with the column name" % (path, source_col))
    return doc, header, rows, source_col


def load_glossary(path, doc, targets):
    with open(path, encoding="utf-8-sig", newline="") as fh:
        import csv
        reader = csv.DictReader(fh)
        if not reader.fieldnames or "term" not in reader.fieldnames:
            raise loc_common.LocError("%s needs a term column" % path)
        cols = {}
        for name in reader.fieldnames:
            if name in ("term", "keep", "note"):
                continue
            try:
                col = loc_common.header_for(doc, name)
            except loc_common.LocError:
                continue
            code = loc_common.code_of(col)
            for t in targets:
                if loc_common.code_of(t) == code:
                    cols[name] = t
        terms = []
        for row in reader:
            term = (row.get("term") or "").strip()
            if not term:
                continue
            keep = (row.get("keep") or "").strip().lower() in ("yes", "y", "true", "1")
            translations = {cols[c]: (row.get(c) or "").strip() for c in cols if (row.get(c) or "").strip()}
            terms.append({"term": term, "keep": keep, "translations": translations,
                          "pattern": re.compile(r"(?<!\w)%s(?!\w)" % re.escape(term), re.I)})
        return terms


def counts(pattern, text):
    return collections.Counter(pattern.findall(text))


def check_terms(header, rows, source_col, glossary=()):
    f = Findings()
    targets = target_columns(header, source_col)
    if not targets:
        f.add("amber", "", "", "no language columns besides %s; add them with loc_scan.py --locales" % source_col)
    empty = collections.Counter()
    seen = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in rows:
        key = r.get(loc_common.KEY) or r.get(loc_common.ID, "")
        src = r.get(source_col, "")
        src_ph, src_tags = counts(PLACEHOLDER, src), counts(TAG, src)
        for col in targets:
            tr = r.get(col, "")
            if not tr.strip():
                empty[col] += 1
                continue
            seen[col][" ".join(src.split()).lower()].append((key, tr))
            ph = counts(PLACEHOLDER, tr)
            missing, extra = src_ph - ph, ph - src_ph
            if missing:
                f.add("red", key, col, "missing %s, which the English has" % ", ".join(sorted(missing)))
            if extra:
                f.add("red", key, col, "has %s, which the English doesn't" % ", ".join(sorted(extra)))
            if counts(TAG, tr) != src_tags:
                f.add("amber", key, col, "rich text tags differ from the English")
            if src.count("\n") != tr.count("\n"):
                f.add("amber", key, col, "%d line breaks, the English has %d" % (tr.count("\n"), src.count("\n")))
            kept_terms = [g for g in glossary if g["keep"] and g["pattern"].search(src)]
            if tr.strip() == src.strip() and len(re.findall(r"[^\W\d_]", src)) >= 4 and \
                    not (kept_terms and all(g["pattern"].fullmatch(src.strip()) for g in kept_terms)):
                f.add("amber", key, col, "same as the English; is it translated?")
            for g in glossary:
                if not g["pattern"].search(src):
                    continue
                if g["keep"] and not re.search(re.escape(g["term"]), tr):
                    f.add("amber", key, col, "the glossary says keep \"%s\" as it is" % g["term"])
                elif not g["keep"] and col in g["translations"] and \
                        g["translations"][col].lower() not in tr.lower():
                    f.add("amber", key, col, "the glossary says \"%s\" is \"%s\"" % (g["term"], g["translations"][col]))
    for col, groups in seen.items():
        for src, items in groups.items():
            variants = sorted({t for _, t in items})
            if len(variants) > 1:
                f.add("amber", ", ".join(k for k, _ in items), col, "the same English is translated %d ways: %s" % (
                    len(variants), " / ".join(repr(v) for v in variants)))
    for col in targets:
        if empty[col]:
            f.add("note", "", col, "%d of %d rows have no translation yet" % (empty[col], len(rows)))
    return f


SCRIPT_RANGES = {"Arabic": r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]",
                 "Hebrew": r"[\u0590-\u05FF\uFB1D-\uFB4F]"}


def load_widths(path):
    header, rows = loc_common.read_csv(path)
    if "max" not in header or loc_common.KEY not in header:
        raise loc_common.LocError("%s needs the columns Key and max" % path)
    out = {}
    for r in rows:
        try:
            out[r[loc_common.KEY]] = int(r["max"])
        except ValueError:
            raise loc_common.LocError("%s: max for %s must be a whole number" % (path, r[loc_common.KEY]))
    return out


def width_of(text, wide):
    flat = " ".join(text.split())
    return len(flat) * (2 if wide else 1)


def check_length(doc, header, rows, source_col, widths=None):
    import math
    f = Findings()
    targets = target_columns(header, source_col)
    short = 0
    for col in targets:
        loc = loc_common.locale(doc, loc_common.code_of(col) or "") or {}
        if loc.get("rtl"):
            text = "right to left: turn on Right To Left Text (m_isRightToLeft) on TextMeshPro components, mirror layouts that point a direction, and check every screen"
            if loc.get("joins"):
                text += ". %s letters join and change shape, and TextMeshPro does not shape them by itself, so add a shaping step or plugin and check it on screen" % loc.get("script")
            f.add("note", "", col, text)
    for r in rows:
        key = r.get(loc_common.KEY) or r.get(loc_common.ID, "")
        src = " ".join(r.get(source_col, "").split())
        n = len(src)
        if not n:
            continue
        factor = loc_common.expansion(doc, n)
        predicted = int(math.ceil(n * factor))
        if n <= 10:
            short += 1
        box = (widths or {}).get(key)
        for col in targets:
            loc = loc_common.locale(doc, loc_common.code_of(col) or "") or {}
            tr = r.get(col, "")
            wide = bool(loc.get("wide"))
            if tr.strip():
                w = width_of(tr, wide)
                if box is not None and w > box:
                    f.add("red", key, col, "%d characters%s; the box holds %d" % (w, " wide" if wide else "", box))
                elif box is None and not wide and w > predicted:
                    f.add("amber", key, col, "%d characters, longer than the %d expected from %d English characters; check it fits" % (w, predicted, n))
                script = loc.get("script")
                if loc.get("rtl") and script in SCRIPT_RANGES and not re.search(SCRIPT_RANGES[script], tr):
                    f.add("amber", key, col, "no %s letters; is it translated?" % script)
            elif box is not None and not wide and predicted > box:
                f.add("amber", key, col, "not translated yet; %d English characters may grow to %d, past the box of %d" % (n, predicted, box))
    if widths is None and short:
        f.add("note", "", "", "%d short strings (10 characters or fewer) may grow up to 3 times in European languages; pass --widths with box sizes, or check those screens in the longest language" % short)
    if widths:
        known = {r.get(loc_common.KEY) for r in rows}
        for k in sorted(set(widths) - known):
            f.add("amber", k, "", "is in the widths file but not in the string table")
    return f


SKIP_IN_TEXT = re.compile(r"\{[^{}]*\}|</?[a-zA-Z][^<>]*>|%(?:\d+\$)?[-+0#]*\d*(?:\.\d+)?[sdifxXeEgGc@]")


def needed_chars(text):
    text = SKIP_IN_TEXT.sub("", text)
    return {c for c in text if not c.isspace() and unicodedata_category(c)[0] != "C"}


def unicodedata_category(c):
    import unicodedata
    return unicodedata.category(c)


def show(c):
    import unicodedata
    name = unicodedata.name(c, "U+%04X" % ord(c))
    return "%s (%s)" % (c, name.lower()) if c.isprintable() else "U+%04X" % ord(c)


def check_fonts(doc, header, rows, source_col, fonts):
    """fonts: list of (code or None, Coverage)."""
    f = Findings()
    columns = [source_col] + target_columns(header, source_col)
    for code, cov in fonts:
        for n in cov.notes:
            f.add("note", "", code or "all", "%s: %s" % (os.path.basename(cov.path), n))
    for col in columns:
        code = loc_common.code_of(col)
        own = [cov for c, cov in fonts if c and c.lower() == (code or "").lower()]
        used = own or [cov for c, cov in fonts if c is None]
        if not used:
            f.add("amber", "", col, "no font given for this language")
            continue
        have = set()
        for cov in used:
            have |= cov.chars
        where = collections.defaultdict(list)
        for r in rows:
            for ch in needed_chars(r.get(col, "")):
                if ord(ch) not in have:
                    where[ch].append(r.get(loc_common.KEY) or r.get(loc_common.ID, ""))
        names = ", ".join(os.path.basename(c.path) for c in used)
        if where:
            letters = sorted(where)
            shown = ", ".join(show(c) for c in letters[:12]) + (" and %d more" % (len(letters) - 12) if len(letters) > 12 else "")
            rows_hit = sorted({k for c in letters for k in where[c]})
            f.add("red", ", ".join(rows_hit[:5]) + (" and %d more" % (len(rows_hit) - 5) if len(rows_hit) > 5 else ""), col,
                  "%d letter%s missing from %s: %s" % (len(letters), "" if len(letters) == 1 else "s", names, shown))
        else:
            f.add("green", "", col, "%s cover every letter used" % names)
    return f


def render_report(title, path, f):
    lines = ["# %s" % title, "", "From `%s`. Red breaks text on screen, amber is worth a look." % os.path.basename(path), ""]
    for level in ("red", "amber", "note"):
        items = [i for i in f.items if i["level"] == level]
        if not items:
            continue
        lines += ["## %s" % {"red": "Fix", "amber": "Check", "note": "Notes"}[level], "",
                  "| key | language | finding |", "|---|---|---|"]
        for i in items:
            lines.append("| %s | %s | %s |" % (i["key"].replace("|", "\\|"), i["column"], i["text"].replace("|", "\\|")))
        lines.append("")
    if not f.items:
        lines.append("Nothing found.")
    return "\n".join(lines) + "\n"


def output(f, args, title, csv_path, inputs):
    if args.get("--json"):
        print(json.dumps({"findings": f.items}, indent=2, ensure_ascii=False))
    else:
        for i in f.items:
            print("%-5s %-22s %-14s %s" % (i["level"], i["key"][:22], i["column"], i["text"]))
        print("Result: %s" % {0: "green", 1: "amber", 2: "red"}[f.worst()])
    if args.get("--report"):
        loc_common.write_report(os.path.normpath(args["--report"]), render_report(title, csv_path, f),
                                inputs=inputs, replace_ok=bool(args.get("--replace")))
        print("Wrote %s" % args["--report"])
    return f.worst()


def parse_args(argv, valued, flags):
    args, files = {}, []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in valued and i + 1 < len(argv):
            args.setdefault(a, []).append(argv[i + 1]) if a in ("--font",) else args.__setitem__(a, argv[i + 1])
            i += 2
            continue
        if a in flags:
            args[a] = True
        elif a.startswith("--"):
            raise loc_common.LocError("unknown option %s" % a)
        else:
            files.append(a)
        i += 1
    return args, files


def cmd_terms(argv):
    args, files = parse_args(argv, ("--glossary", "--source", "--report"), ("--json", "--replace"))
    if len(files) != 1:
        raise loc_common.LocError("name one string table CSV")
    doc, header, rows, source_col = load_table(files[0], args.get("--source", "en"))
    targets = target_columns(header, source_col)
    glossary = load_glossary(args["--glossary"], doc, targets) if args.get("--glossary") else []
    f = check_terms(header, rows, source_col, glossary)
    inputs = [files[0]] + ([args["--glossary"]] if args.get("--glossary") else [])
    return output(f, args, "Terms and placeholders", files[0], inputs)


def cmd_length(argv):
    args, files = parse_args(argv, ("--widths", "--source", "--report"), ("--json", "--replace"))
    if len(files) != 1:
        raise loc_common.LocError("name one string table CSV")
    doc, header, rows, source_col = load_table(files[0], args.get("--source", "en"))
    widths = load_widths(args["--widths"]) if args.get("--widths") else None
    f = check_length(doc, header, rows, source_col, widths)
    inputs = [files[0]] + ([args["--widths"]] if args.get("--widths") else [])
    return output(f, args, "Text length and direction", files[0], inputs)


def cmd_fonts(argv):
    args, files = parse_args(argv, ("--font", "--source", "--report"), ("--json", "--replace"))
    if len(files) != 1:
        raise loc_common.LocError("name one string table CSV")
    if not args.get("--font"):
        raise loc_common.LocError("name at least one --font")
    doc, header, rows, source_col = load_table(files[0], args.get("--source", "en"))
    fonts = []
    for spec in args["--font"]:
        code, path = (spec.split("=", 1) if "=" in spec and not os.path.exists(spec) else (None, spec))
        try:
            fonts.append((code, font_cmap.read(path)))
        except font_cmap.FontError as exc:
            raise loc_common.LocError(str(exc))
    f = check_fonts(doc, header, rows, source_col, fonts)
    inputs = [files[0]] + [cov.path for _, cov in fonts]
    return output(f, args, "Font coverage", files[0], inputs)


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    try:
        doc = loc_common.load_locales()
    except (OSError, ValueError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 3
    if argv[0] == "table":
        sys.stdout.write(loc_common.render_markdown(doc))
        return 0
    if argv[0] == "validate":
        problems = loc_common.validate_locales(doc)
        for p in problems:
            print(p)
        if not problems:
            print("Language table is valid.")
        return 1 if problems else 0
    commands = {"terms": cmd_terms, "length": cmd_length, "fonts": cmd_fonts}
    if argv[0] not in commands:
        print("error: unknown command %s" % argv[0], file=sys.stderr)
        return 3
    try:
        return commands[argv[0]](argv[1:])
    except (loc_common.LocError, safe_write.RefusedWrite, OSError, ValueError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
