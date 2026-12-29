#!/usr/bin/env python3
"""Draft store AI disclosures and a credits file from the asset ledger.

Standard library only. Reads the asset ledger CSV and the licence table that
ships with game-craft-2d. Writes three new files in the folder you choose,
never replaces the ledger, and sends nothing anywhere.

    python3 scripts/disclosure.py [--ledger asset-ledger.csv] [--out-dir store]
        [--title "Game name"] [--replace]

Files written:
  CREDITS.md              AI tools, third-party assets and original work
  steam-ai-disclosure.md  a draft for Steam's pre-generated AI content box
  itch-ai-disclosure.md   a draft for itch.io's AI disclosure

The drafts hold only facts from the ledger, plus marked gaps for the person
to fill in. They are drafts to edit, not legal advice.

Exit codes: 0 written, 1 written but the ledger has placeholders, missing
licences, licences that limit commercial use, are unclear or are not known, or
red models, 3 bad input or a refused write.
"""
import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import asset_ledger  # noqa: E402
import licences  # noqa: E402
import safe_write  # noqa: E402

KIND_LABEL = {"image": "art", "edit": "art", "cutout": "art", "upscale": "art", "video": "animation",
              "music": "music", "voice": "voice", "sfx-tool": "sound effects"}
ITCH_TYPE = {"art": "graphics", "animation": "graphics", "music": "sound", "voice": "sound",
             "sound effects": "sound", "other": "other"}


def kind_of(row, entry):
    if entry and entry["kind"] in KIND_LABEL:
        return KIND_LABEL[entry["kind"]]
    ext = row["path"].rsplit(".", 1)[-1].lower()
    if ext in asset_ledger.IMAGE_EXT:
        return "art"
    if ext in asset_ledger.AUDIO_EXT:
        return "sound effects"
    if ext in asset_ledger.VIDEO_EXT:
        return "animation"
    return "other"


def plural(n, word):
    return "%d %s%s" % (n, word, "" if n == 1 else "s")


def build(rows, doc, title):
    generated = collections.OrderedDict()
    third = []
    original = collections.Counter()
    placeholders = []
    problems = []
    for row in sorted(rows, key=lambda r: r["path"]):
        src = row["source"]
        limit, reason = asset_ledger.text_status(row, "commercial", doc)
        if limit != "green":
            problems.append("%s has the licence \"%s\": %s; read its terms before a sale" % (row["path"], row["licence"][:80], reason))
        if src == "generated":
            entry, _ = licences.match(doc, row["model"])
            kind = kind_of(row, entry)
            name = entry["name"] if entry else row["model"]
            key = (kind, name)
            g = generated.setdefault(key, {"count": 0, "licence": row["licence"] or (entry["weights_licence"] if entry else ""),
                                           "url": row["licence_url"] or (entry["source"] if entry else ""), "status": licences.verdict(entry)})
            g["count"] += 1
            if g["status"] == "red":
                problems.append("%s was made with %s; %s" % (row["path"], name, asset_ledger.MODEL_LIMIT))
            elif entry is None:
                problems.append("%s was made with %s, which is not in the licence table" % (row["path"], row["model"]))
        elif src in ("bought", "free"):
            third.append(row)
            if not row["licence"]:
                problems.append("%s has no licence recorded" % row["path"])
        elif src == "handmade":
            original[row["author"] or "[author]"] += 1
        elif src == "placeholder":
            placeholders.append(row["path"])
            problems.append("%s is a placeholder" % row["path"])

    credits = ["# Credits%s" % ((" for " + title) if title else ""), ""]
    if original:
        credits += ["## Original work", ""]
        credits += ["- %s: %s" % (who, plural(n, "asset")) for who, n in sorted(original.items())]
        credits.append("")
    if third:
        credits += ["## Third-party assets", ""]
        for r in third:
            lic = r["licence"] or "[licence missing]"
            if r["licence_url"]:
                lic = "[%s](%s)" % (lic, r["licence_url"])
            credits.append("- `%s` by %s, %s" % (r["path"], r["author"] or "[author missing]", lic))
        credits.append("")
    if generated:
        credits += ["## Made with AI tools", ""]
        for (kind, name), g in generated.items():
            lic = g["licence"] or "[licence missing]"
            if g["url"]:
                lic = "[%s](%s)" % (lic, g["url"])
            credits.append("- %s: %s, made with %s (%s)" % (kind.capitalize(), plural(g["count"], "file"), name, lic))
        credits.append("")
    if placeholders:
        credits += ["## Placeholders to replace before release", ""] + ["- `%s`" % p for p in placeholders] + [""]

    by_kind = collections.OrderedDict()
    for (kind, name), g in generated.items():
        by_kind.setdefault(kind, []).append((name, g["count"]))
    steam = ["# Steam AI content disclosure (draft)", "",
             "Paste the edited text into the AI generated content section of the Steam content survey. "
             "Steam shows it on the store page. Text in square brackets is for you to fill in or remove.", "",
             "## Pre-generated content", ""]
    if by_kind:
        steam.append("This game includes content made with the help of AI tools during development:")
        steam.append("")
        for kind, items in by_kind.items():
            tools = ", ".join("%s (%s)" % (n, plural(c, "file")) for n, c in items)
            steam.append("- %s: %s. [Say how you reviewed or edited these.]" % (kind.capitalize(), tools))
        steam += ["", "[Say whether code or text in the game was made with AI tools; the ledger only covers assets.]"]
    else:
        steam.append("The asset ledger lists no AI-generated assets. [Say whether code or text was made with AI tools.]")
    steam += ["", "## Live-generated content", "",
              "[If the game generates anything with AI while it runs, describe it and the guardrails that stop it "
              "producing illegal content. Otherwise write that the game generates no content with AI while running.]", ""]

    itch = ["# itch.io AI disclosure (draft)", "",
            "Use this to answer the generative AI question on the itch.io page form. Pick the matching options in the form itself; "
            "text in square brackets is for you to fill in.", ""]
    types = collections.Counter()
    for (kind, name), g in generated.items():
        types[ITCH_TYPE.get(kind, "other")] += g["count"]
    if types:
        itch.append("- Uses generative AI: yes")
        for t, n in sorted(types.items()):
            itch.append("- %s: %s" % (t.capitalize(), plural(n, "file")))
        itch.append("- Tools: %s" % ", ".join(sorted({name for (_, name) in generated})))
    else:
        itch.append("- Uses generative AI: no, according to the asset ledger. [Check code and text too.]")
    itch.append("")
    return "\n".join(credits), "\n".join(steam), "\n".join(itch), problems


def main(argv):
    if argv and argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    ledger, out_dir, title, replace_ok = asset_ledger.DEFAULT_LEDGER, "store", "", False
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("--ledger", "--out-dir", "--title") and i + 1 < len(argv):
            if a == "--ledger":
                ledger = argv[i + 1]
            elif a == "--out-dir":
                out_dir = argv[i + 1]
            else:
                title = argv[i + 1]
            i += 2
            continue
        if a == "--replace":
            replace_ok = True
        else:
            print("error: unknown option %s" % a, file=sys.stderr)
            return 3
        i += 1
    out_dir = os.path.normpath(out_dir)
    try:
        if not os.path.isfile(ledger):
            raise asset_ledger.LedgerError("no ledger at %s; log assets with asset_ledger.py add first" % ledger)
        rows = asset_ledger.read_ledger(ledger)
        doc = licences.load()
        credits, steam, itch, problems = build(rows, doc, title)
        safe_write.check_folder(out_dir)
        os.makedirs(out_dir, exist_ok=True)
        targets = [("CREDITS.md", credits), ("steam-ai-disclosure.md", steam), ("itch-ai-disclosure.md", itch)]
        for name, _ in targets:
            safe_write.check_target(os.path.join(out_dir, name), inputs=[ledger], replace_ok=replace_ok)
        for name, text in targets:
            safe_write.write_text(os.path.join(out_dir, name), text, inputs=[ledger], replace_ok=replace_ok)
            print("Wrote %s" % os.path.join(out_dir, name))
    except (asset_ledger.LedgerError, safe_write.RefusedWrite, OSError, ValueError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 3
    for p in problems:
        print("check: %s" % p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
