#!/usr/bin/env python3
"""Look up the licence of an image, audio or video model used for game assets.

Standard library only. Reads skills/2d-asset-licences/references/models.json,
which ships with game-craft-2d. Reads no other file and sends nothing anywhere.

    python3 scripts/licences.py lookup NAME [--use commercial|personal] [--json]
    python3 scripts/licences.py table        # print the Markdown table
    python3 scripts/licences.py validate     # check the JSON table itself

NAME can be an id from the table (flux1-schnell), a model name, or a model
file name as ComfyUI shows it (flux1-schnell-fp8.safetensors).

Exit codes for lookup: 0 green, 1 amber or not in the table, 2 red,
3 the table could not be read.

This is a lookup of what each licence says, not legal advice.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TABLE = os.path.join(HERE, "..", "skills", "2d-asset-licences", "references", "models.json")

STATUSES = ("green", "amber", "red")
COMMERCIAL = ("yes", "capped", "no", "check")
REQUIRED = ("id", "name", "kind", "code_licence", "weights_licence", "commercial", "status",
            "terms", "match", "source", "checked")
EXIT = {"green": 0, "amber": 1, "red": 2}


def normalize(text):
    """Lowercase and drop everything but letters and digits."""
    return re.sub(r"[^a-z0-9]", "", str(text).lower())


def load(path=TABLE):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def validate(doc):
    """Return a list of problems with the table; empty means it is valid."""
    problems = []
    models = doc.get("models")
    if not isinstance(models, list) or not models:
        return ["models must be a non-empty list"]
    ids = set()
    patterns = {}
    for i, m in enumerate(models):
        where = "models[%d]" % i
        for key in REQUIRED:
            if key not in m:
                problems.append("%s has no %s" % (where, key))
        mid = m.get("id", "")
        if not re.match(r"^[a-z0-9][a-z0-9.\-]*$", str(mid)):
            problems.append("%s id %r is not lowercase kebab-case" % (where, mid))
        if mid in ids:
            problems.append("%s id %r is repeated" % (where, mid))
        ids.add(mid)
        if m.get("status") not in STATUSES:
            problems.append("%s status must be one of %s" % (where, ", ".join(STATUSES)))
        if m.get("commercial") not in COMMERCIAL:
            problems.append("%s commercial must be one of %s" % (where, ", ".join(COMMERCIAL)))
        if m.get("commercial") == "yes" and m.get("status") != "green":
            problems.append("%s commercial yes must be green" % where)
        if m.get("commercial") == "no" and m.get("status") != "red":
            problems.append("%s commercial no must be red" % where)
        if m.get("commercial") in ("capped", "check") and m.get("status") != "amber":
            problems.append("%s commercial %s must be amber" % (where, m.get("commercial")))
        if not str(m.get("source", "")).startswith("https://"):
            problems.append("%s source must be an https:// address" % where)
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", str(m.get("checked", ""))):
            problems.append("%s checked must be a YYYY-MM-DD date" % where)
        match = m.get("match", [])
        if not isinstance(match, list) or not (match or m.get("exact")):
            problems.append("%s needs match patterns or exact names" % where)
            match = []
        for p in match:
            if p != normalize(p) or len(p) < 3:
                problems.append("%s pattern %r must be normalized and 3+ characters" % (where, p))
            if p in patterns and patterns[p] != mid:
                problems.append("%s pattern %r is also used by %s" % (where, p, patterns[p]))
            patterns[p] = mid
    return problems


def match(doc, name):
    """Find the entry for an id, a name or a file name.

    The exact list is compared with the lower-case file name. Otherwise the
    longest pattern found inside the normalized name wins, so a file called
    flux1-kontext-dev matches the dev entry and never a shorter one.
    Returns (entry, pattern) or (None, None).
    """
    raw = str(name).strip()
    base = re.split(r"[\\/]", raw)[-1].lower()
    for m in doc["models"]:
        if raw.lower() == m["id"] or base in [e.lower() for e in m.get("exact", [])]:
            return m, m["id"]
    norm = normalize(re.sub(r"\.(safetensors|ckpt|pt|pth|bin|gguf|onnx|sft)$", "", base))
    best, best_pat = None, None
    for m in doc["models"]:
        for pat in m.get("match", []):
            if pat in norm and (best_pat is None or len(pat) > len(best_pat)):
                best, best_pat = m, pat
    return best, best_pat


def verdict(entry, use="commercial"):
    """Status for a given use. Non-commercial weights are amber for personal use."""
    if entry is None:
        return "amber"
    if use == "personal" and entry["status"] == "red":
        return "amber"
    return entry["status"]


def render_markdown(doc):
    lines = [
        "# Model and tool licences",
        "",
        "Generated from models.json by `scripts/licences.py table`. " + doc.get("about", ""),
        "",
        "| Status | Model | Kind | Code licence | Weights licence | Terms | Checked |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    order = {s: i for i, s in enumerate(STATUSES)}
    for m in sorted(doc["models"], key=lambda m: (order[m["status"]], m["kind"], m["name"].lower())):
        cells = [m["status"], "[%s](%s)" % (m["name"], m["source"]), m["kind"], m["code_licence"],
                 m["weights_licence"], m["terms"], m["checked"]]
        lines.append("| " + " | ".join(c.replace("|", "/") for c in cells) + " |")
    lines.append("")
    return "\n".join(lines)


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    try:
        doc = load()
    except (OSError, ValueError) as exc:
        print("error: can't read the licence table: %s" % exc, file=sys.stderr)
        return 3
    cmd, rest = argv[0], argv[1:]
    if cmd == "validate":
        problems = validate(doc)
        for p in problems:
            print(p)
        print("%d models, %d problems" % (len(doc.get("models", [])), len(problems)))
        return 1 if problems else 0
    if cmd == "table":
        sys.stdout.write(render_markdown(doc))
        return 0
    if cmd == "lookup":
        use = "commercial"
        if "--use" in rest:
            i = rest.index("--use")
            use = rest[i + 1] if i + 1 < len(rest) else ""
            rest = rest[:i] + rest[i + 2:]
        if use not in ("commercial", "personal"):
            print("error: --use must be commercial or personal", file=sys.stderr)
            return 3
        as_json = "--json" in rest
        names = [r for r in rest if r != "--json"]
        if not names:
            print("error: give a model name or file name", file=sys.stderr)
            return 3
        worst = 0
        results = []
        for name in names:
            entry, pat = match(doc, name)
            status = verdict(entry, use)
            worst = max(worst, EXIT[status])
            results.append({"query": name, "status": status, "use": use, "entry": entry})
            if not as_json:
                if entry is None:
                    print("%s: amber, not in the licence table. Read its model card before you use it." % name)
                else:
                    print("%s: %s, %s. Weights: %s. Code: %s. %s Source: %s (checked %s)" % (
                        name, status, entry["name"], entry["weights_licence"], entry["code_licence"],
                        entry["terms"], entry["source"], entry["checked"]))
        if as_json:
            print(json.dumps(results, indent=2, ensure_ascii=False))
        return worst
    print("error: unknown command %r" % cmd, file=sys.stderr)
    return 3


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
