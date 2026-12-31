"""Read saved feedback files into one shape. Standard library only; reads only.

Readers for Steam reviews saved from the store's review API (JSON) or as
CSV, Discord channel exports in the JSON or CSV layout DiscordChatExporter
writes, itch.io comments pasted as text, and any CSV with a column map.
None of them calls the network. Each returns plain dicts with id, source,
author (as written; playtest.py masks it), date, text and, where the file
has them, rating, language and playtime_hours.
"""
import csv
import datetime
import io
import json
import re


class ReadError(Exception):
    pass


def _date_from_epoch(value):
    try:
        return datetime.datetime.fromtimestamp(int(value), datetime.timezone.utc).date().isoformat()
    except (TypeError, ValueError, OverflowError, OSError):
        return ""


def _date_from_text(value):
    value = (value or "").strip()
    if not value:
        return ""
    if re.fullmatch(r"\d{9,11}", value):
        return _date_from_epoch(value)
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", value)
    if m:
        return "%s-%s-%s" % m.groups()
    for fmt in ("%d/%m/%Y", "%m/%d/%Y", "%d-%b-%y %I:%M %p", "%d %B %Y", "%B %d, %Y", "%b %d, %Y"):
        try:
            return datetime.datetime.strptime(value.split(" @")[0], fmt).date().isoformat()
        except ValueError:
            continue
    return ""


def _open_text(path):
    with open(path, encoding="utf-8-sig", errors="replace") as fh:
        return fh.read()


def steam_json(path):
    try:
        doc = json.loads(_open_text(path))
    except ValueError as exc:
        raise ReadError("%s is not JSON: %s" % (path, exc))
    pages = doc if isinstance(doc, list) else [doc]
    out = []
    for page in pages:
        if isinstance(page, dict) and "response" in page and isinstance(page["response"], dict):
            page = page["response"]
        reviews = page.get("reviews") if isinstance(page, dict) else None
        if reviews is None:
            raise ReadError("%s has no reviews list; save the JSON the Steam review API returns" % path)
        for r in reviews:
            author = r.get("author") or {}
            minutes = author.get("playtime_at_review")
            out.append({"id": "steam:%s" % r.get("recommendationid", ""), "source": "steam",
                        "author": str(author.get("steamid", "")) or "unknown",
                        "date": _date_from_epoch(r.get("timestamp_created")),
                        "text": (r.get("review") or "").strip(),
                        "rating": "positive" if r.get("voted_up") is True else ("negative" if r.get("voted_up") is False else None),
                        "language": r.get("language") or "",
                        "playtime_hours": round(minutes / 60.0, 1) if isinstance(minutes, (int, float)) else None})
    return out


def _rows(path):
    text = _open_text(path)
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ReadError("%s is empty" % path)
    return [{(k or "").strip(): (v or "") for k, v in row.items()} for row in reader], [f.strip() for f in reader.fieldnames]


def _pick(row, names):
    for n in names:
        if n in row and row[n].strip():
            return row[n]
    return ""


def steam_csv(path):
    rows, header = _rows(path)
    if not any(h in header for h in ("review", "text", "Review")):
        raise ReadError("%s needs a review column" % path)
    out = []
    for i, r in enumerate(rows, 1):
        voted = _pick(r, ("voted_up", "recommended", "Recommended")).strip().lower()
        minutes = _pick(r, ("playtime_at_review", "author.playtime_at_review"))
        try:
            hours = round(float(minutes) / 60.0, 1) if minutes else None
        except ValueError:
            hours = None
        out.append({"id": "steam:%s" % (_pick(r, ("recommendationid", "id")) or "row%d" % i), "source": "steam",
                    "author": _pick(r, ("author.steamid", "steamid", "author")) or "unknown",
                    "date": _date_from_text(_pick(r, ("timestamp_created", "date", "Date"))),
                    "text": _pick(r, ("review", "text", "Review")).strip(),
                    "rating": "positive" if voted in ("true", "1", "yes") else ("negative" if voted in ("false", "0", "no") else None),
                    "language": _pick(r, ("language",)), "playtime_hours": hours})
    return out


def discord_json(path):
    try:
        doc = json.loads(_open_text(path))
    except ValueError as exc:
        raise ReadError("%s is not JSON: %s" % (path, exc))
    msgs = doc.get("messages") if isinstance(doc, dict) else None
    if msgs is None:
        raise ReadError("%s has no messages list; export the channel as JSON with DiscordChatExporter" % path)
    out = []
    for m in msgs:
        author = m.get("author") or {}
        if author.get("isBot"):
            continue
        text = (m.get("content") or "").strip()
        names = [a.get("fileName", "") for a in m.get("attachments") or [] if isinstance(a, dict)]
        if names:
            text = (text + " " + " ".join("[attachment: %s]" % n for n in names)).strip()
        if m.get("type") not in (None, "Default", "Reply"):
            continue
        out.append({"id": "discord:%s" % m.get("id", ""), "source": "discord",
                    "author": author.get("nickname") or author.get("name") or str(author.get("id", "")) or "unknown",
                    "author_id": str(author.get("id", "")),
                    "date": _date_from_text(m.get("timestamp", "")), "text": text, "rating": None,
                    "language": "", "playtime_hours": None})
    return out


def discord_csv(path):
    rows, header = _rows(path)
    if "Content" not in header or "Author" not in header:
        raise ReadError("%s needs the Author and Content columns DiscordChatExporter writes" % path)
    out = []
    for i, r in enumerate(rows, 1):
        text = r.get("Content", "").strip()
        if r.get("Attachments", "").strip():
            text = (text + " [attachment]").strip()
        out.append({"id": "discord:%s" % (r.get("AuthorID", "") + "-" + str(i)), "source": "discord",
                    "author": r.get("Author", "") or "unknown", "author_id": r.get("AuthorID", ""),
                    "date": _date_from_text(r.get("Date", "")), "text": text, "rating": None,
                    "language": "", "playtime_hours": None})
    return out


ITCH_HEAD = re.compile(r"^(?P<name>[^\n]{1,60}?)\s*(?:[-\u2013\u2014|\u00b7]\s*(?P<when>[^\n]{1,40}))?\s*$")


WHEN_WORDS = re.compile(r"\d|\bago\b|\b(?:minute|hour|day|week|month|year)s?\b|\byesterday\b|\btoday\b", re.I)


def looks_like_header(m):
    """A first line is "name - date" when the part after the dash looks like a
    date or "2 days ago", or when it is one word with no sentence ending."""
    name, when = m.group("name").strip(), (m.group("when") or "").strip()
    if when:
        return bool(WHEN_WORDS.search(when)) and len(name.split()) <= 4
    return " " not in name and not re.search(r"[.!?,:;]$", name) and len(name) <= 32


def itch_text(path):
    """Pasted comments: blocks split by a blank line or a line of --- .
    A block of two or more lines whose first line looks like "name - date"
    (or a single user name) reads it as the author; any other block is a
    comment with no name."""
    text = _open_text(path).replace("\r\n", "\n")
    blocks = [b.strip() for b in re.split(r"\n\s*(?:-{3,}\s*)?\n", text) if b.strip() and not re.fullmatch(r"-{3,}", b.strip())]
    out = []
    for i, b in enumerate(blocks, 1):
        lines = b.split("\n")
        author, date, body = "unknown", "", b
        if len(lines) > 1 and len(lines[0]) <= 60:
            m = ITCH_HEAD.match(lines[0])
            if m and not looks_like_header(m):
                m = None
            if m:
                author = m.group("name").strip() or "unknown"
                date = _date_from_text(m.group("when") or "")
                body = "\n".join(lines[1:]).strip()
        out.append({"id": "itch:%d" % i, "source": "itch", "author": author, "date": date, "text": body,
                    "rating": None, "language": "", "playtime_hours": None})
    return out


def any_csv(path, mapping):
    rows, header = _rows(path)
    if "text" not in mapping:
        raise ReadError("--map needs text=COLUMN")
    for field, col in mapping.items():
        if col not in header:
            raise ReadError("%s has no column %s (for %s); it has %s" % (path, col, field, ", ".join(header)))
    out = []
    for i, r in enumerate(rows, 1):
        rating = r.get(mapping.get("rating", ""), "").strip().lower()
        out.append({"id": "csv:%s" % (r.get(mapping["id"]) if "id" in mapping else i), "source": "csv",
                    "author": r.get(mapping.get("author", ""), "") or "unknown",
                    "date": _date_from_text(r.get(mapping.get("date", ""), "")),
                    "text": r.get(mapping["text"], "").strip(),
                    "rating": "positive" if rating in ("positive", "yes", "true", "1", "up") else
                              ("negative" if rating in ("negative", "no", "false", "0", "down") else None),
                    "language": "", "playtime_hours": None})
    return out


def read(path, kind, mapping=None):
    if kind == "steam":
        items = steam_csv(path) if path.lower().endswith(".csv") else steam_json(path)
    elif kind == "discord":
        items = discord_csv(path) if path.lower().endswith(".csv") else discord_json(path)
    elif kind == "itch":
        items = itch_text(path)
    elif kind == "csv":
        items = any_csv(path, mapping or {})
    else:
        raise ReadError("--from must be steam, discord, itch or csv")
    return [i for i in items if i["text"]]
