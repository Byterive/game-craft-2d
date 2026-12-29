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
import unicodedata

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
    return for_use(entry["status"], use)


# What a licence typed by a person says about selling. A "no" or "not" before "commercial" in the same clause forbids it.
_NOT_COMMERCIAL = re.compile(r"\b(?:no|not|never|cannot|without|prohibits?|forbids?)\b"
                             r"(?:(?!\b(?:attribution|credit|fees?|cost|royalt\w*|restrict\w*|limit\w*|only|non[ -]?commercial)\b)[^.;,]){0,40}?"
                             r"(?<!non)(?<!non[ -])commercial(?! (?:restrict|limit))"
                             r"|(?<!non)(?<!non[ -])commercial(?:ly)?(?: use| usage| projects?)?(?: is| are)?(?: ?[:=])? ?(?:not (?:allowed|permitted|included|ok)|prohibited|forbidden|excluded|disallowed|banned|barred|denied|illegal|unauthori[sz]ed|off limits|(?<=[:=] )no\b(?! (?:attribution|credit|restrict|limit))|(?<=[:=])no\b|false)")
# Both kinds of use named together ("commercial and non-commercial") is a permission, so those words are taken out.
_OWN = r"(?:non[ -]?commercial|personal|private)(?: use| projects?)?"
_SOLD = r"(?<!non)(?<!non[ -])commercial(?: use| projects?)?"
_BOTH_USES = re.compile(r"(?:%s ?(?:and|or|&|/|,|\+) ?(?:for )?%s|%s ?(?:and|or|&|/|,|\+) ?(?:for )?%s)" % (_OWN, _SOLD, _SOLD, _OWN))
_NO_SALE = (
    (re.compile(r"non[ -]?commercial|\bnc\b"), "non-commercial"),
    (re.compile(r"\b(?:cc|by)[ -](?:[a-z]{2}[ -])*nc(?![a-z])|\b(?:cc[ -]?)?by[ -]?nc(?![a-z])"), "non-commercial"),
    (re.compile(r"\b(?:personal|private|hobby)(?:[ -](?:use|projects?|games?|purposes?))?(?: is)?[ -]only|\bonly (?:for )?(?:personal|private|hobby)"), "personal use only"),
    (re.compile(r"\beditorial(?:[ -](?:use|purposes?))?[ -]only|\bonly (?:for )?editorial"), "editorial use only"),
)
_COMMERCIAL_EXTRA = re.compile(r"commercial (?:use |usage )?(?:license )?(?:is )?(?:requir|need|available|sold|separate)")
_UNCLEAR = re.compile(r"all rights reserved|^ ?personal ?$|\bpersonal (?:use|licen[cs]e)|\beditorial|\bnon[ -]?profit|\bfan\b"
                      r"|\b(?:education|educational|academic|research|student|evaluation|trial|demo)\b"
                      r"|\bunknown|\bunclear|\bnot (?:stated|checked|known|sure)|\btbd\b|\bpermission|\bask\b|\bcontact\b|\?")
_MAX_TEXT = 2000
_CC_NC_URL = re.compile(r"creativecommons\.org/licenses/(?:[a-z]+-)*nc\b", re.I)


# Green needs the whole text to be understood: licences known to allow a sale, or a plain permission, and nothing else.
_LICENCES = (
    r"cc[ -]?0(?:[ -]v?1\.0)?(?: universal)?|cc[ -]zero|creative commons zero(?: v?1\.0)?(?: universal)?|public domain(?: dedication| mark)?",
    r"(?:cc|creative commons)[ -]by(?:[ -](?:sa|nd))?(?:[ -]v?[1-4]\.[05])?(?: international| unported| generic)?",
    r"creative commons attribution(?:[ -](?:sharealike|share alike|noderivatives|noderivs))?(?:[ -]v?[1-4]\.[05])?(?: international| unported| generic)?",
    r"mit|apache(?:[ -]license)?,?(?: version)?[ -]?v?2(?:\.0)?|0bsd|bsd[ -][23](?:[ -]clause)?|isc|zlib|(?:the )?unlicense",
    r"(?:sil )?(?:open font license|ofl)(?:,? version)?(?:[ -]?v?1\.[01])?|sil ofl",
    r"(?:gnu )?[al]?gpl[ -]?v?[23](?:\.[01])?(?:[ -]only|[ -]or[ -]later|\+)?|mpl[ -]?2\.0|creativeml open rail\+\+-m",
)
_KNOWN = re.compile(r"(?<![a-z0-9])(?:license ?[:=] ?)?(?:(?:licensed |released )?under )?(?:the )?(?:%s)(?: license)?(?![a-z0-9+])" % "|".join(_LICENCES))
_ALLOWED = r"(?:allowed|permitted|ok|okay)"
_WORK = r"(?:use|projects?|games?|work|purposes)"
_FOR_SALE = r"(?:(?:both |either )?(?:%s)|(?:any )?commercial)" % "|".join(
    "%s ?(?:and|or|&|/) ?%s" % pair for a in (r"personal(?: use)?", r"non-commercial(?: use)?") for pair in ((a, "commercial"), (r"commercial(?: use)?", a)))
_PERMISSION = re.compile(r"(?<![a-z0-9])(?:commercial (?:use|projects|games)(?: is| are)? ?[:=]? ?(?:%s|yes)"
                         r"|(?:free|%s)(?: to use)? (?:for|in) %s %s"
                         r"|(?:can|may) be used (?:commercially|(?:for|in) %s %s)"
                         r"|free to use commercially)(?![a-z0-9])" % (_ALLOWED, _ALLOWED, _FOR_SALE, _WORK, _FOR_SALE, _WORK))
_EXTRAS = re.compile(r"(?<![a-z0-9])(?:(?:no|without) (?:attribution|credit)(?: (?:is )?(?:required|needed|necessary))?"
                     r"|(?:attribution|credit)(?: is)? (?:not )?(?:required|needed|appreciated)|royalty[ -]free|free|and|or)(?![a-z0-9])")
_NO_LIST = re.compile(r"\b(?:no|without) (?:attribution|credit)\b(?:.*\bor\b|\W*(?:and\b|[&/]))(?!\W*(?:attribution|credit)\b)")
_EMPTY_BOX = re.compile(r"\[ ?\]|\( ?\)")
_CC_SALE_URL = re.compile(r"https?://(?:www\.)?creativecommons\.org/(?:licenses/by(?:-sa|-nd)?|publicdomain/(?:zero|mark))/", re.I)
_CC_NAME = re.compile(r"(?<![a-z0-9])(?:creative commons|cc)(?: license)?(?![a-z0-9])")


def _plain(text):
    """Lower case, one kind of hyphen and space, no invisible characters, licence spelled license."""
    text = unicodedata.normalize("NFKC", text).lower()
    text = "".join(c for c in text if unicodedata.category(c) != "Cf")
    text = re.sub(r"[\u2010-\u2015\u2212]", "-", text).replace("\u2019", "'")
    text = re.sub(r"[\s_]+", " ", text.replace("can't", "can not").replace("n't", " not"))
    return re.sub(r"\bnon ?- ?commercial", "non-commercial", text).replace("licence", "license")


def _sale_is_clear(text, url):
    """True if nothing is left of the text once known licences, plain permissions and harmless extras are taken out."""
    if _NO_LIST.search(text):           # "no attribution or commercial use allowed" forbids both
        return False
    if _EMPTY_BOX.search(text):         # "[ ] commercial use allowed" is a box nobody ticked
        return False
    text, names = _KNOWN.subn(" | ", text)
    text, permissions = _PERMISSION.subn(" | ", text)
    if _CC_SALE_URL.match(url.strip()):
        text, more = _CC_NAME.subn(" | ", text)
        names += more
    return bool(names or permissions) and not re.sub(r"[\s.,;:/&|()\[\]\"'-]", "", _EXTRAS.sub(" | ", text))


def text_limits(licence, url=""):
    """What a licence text says about selling: (status, reason). Red: it names a non-commercial, personal-only or
    editorial-only limit. Green: all of it is a licence known to allow a sale or a plain permission. Amber: anything
    else, so a wording that no rule knows is never green. Reads English only, and only the text that was typed."""
    licence, url = str(licence or ""), str(url or "")
    text = _plain(licence[:_MAX_TEXT])
    if _NOT_COMMERCIAL.search(text) or _CC_NC_URL.search(url):
        return "red", "non-commercial"
    unclear = _COMMERCIAL_EXTRA.search(text)
    rest = _BOTH_USES.sub(" ", text)
    for rx, reason in _NO_SALE:
        if rx.search(rest):
            return "red", reason
    if len(licence) > _MAX_TEXT:
        return "amber", "the text is too long to check in full"
    if unclear or _UNCLEAR.search(rest):
        return "amber", "its limits are unclear"
    if _sale_is_clear(text, url):
        return "green", ""
    return "amber", "this check does not know this wording"


def for_use(status, use="commercial"):
    """A licence that forbids selling is amber, not red, for personal use."""
    return "amber" if use == "personal" and status == "red" else status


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
