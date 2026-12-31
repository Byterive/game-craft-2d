"""Shared code for the game-craft-2d playtest scripts. Standard library only.

Feedback is kept as JSON Lines: one JSON object per line, one line per
piece of feedback. The scripts parse, merge and count; Claude does the
labelling. Nothing here calls the network.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import safe_write  # noqa: E402

LABELS = ("bug", "request", "balance", "praise", "other")
SOURCES = ("steam", "discord", "itch", "csv")
FIELDS = ("id", "source", "author", "date", "build", "text", "rating", "language", "playtime_hours", "seen_in")
REQUIRED = ("id", "source", "author", "text")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class FeedbackError(Exception):
    pass


def validate_item(item, where="item"):
    problems = []
    for key in REQUIRED:
        if not item.get(key):
            problems.append("%s has no %s" % (where, key))
    for key in item:
        if key not in FIELDS and key not in ("label", "issue", "note"):
            problems.append("%s has an unknown field %s" % (where, key))
    if item.get("source") not in SOURCES:
        problems.append("%s source must be one of %s" % (where, ", ".join(SOURCES)))
    if item.get("date") and not DATE_RE.match(str(item["date"])):
        problems.append("%s date must look like 2026-12-31" % where)
    if item.get("rating") not in (None, "positive", "negative"):
        problems.append("%s rating must be positive, negative or empty" % where)
    if item.get("label") is not None and item["label"] not in LABELS:
        problems.append("%s label must be one of %s" % (where, ", ".join(LABELS)))
    return problems


def read_items(path):
    items = []
    with open(path, encoding="utf-8") as fh:
        for n, line in enumerate(fh, 1):
            if not line.strip():
                continue
            try:
                item = json.loads(line)
            except ValueError as exc:
                raise FeedbackError("%s line %d is not JSON: %s" % (path, n, exc))
            problems = validate_item(item, "%s line %d" % (path, n))
            if problems:
                raise FeedbackError(problems[0])
            items.append(item)
    return items


def dumps(items):
    return "".join(json.dumps({k: it[k] for k in FIELDS + ("label", "issue", "note") if k in it},
                              ensure_ascii=False, sort_keys=False) + "\n" for it in items)


def ensure_folder(path):
    folder = os.path.dirname(os.path.abspath(path))
    safe_write.check_folder(folder)
    os.makedirs(folder, exist_ok=True)


def write_items(path, items, inputs=(), replace_ok=False):
    ensure_folder(path)
    safe_write.write_text(path, dumps(items), inputs=inputs, replace_ok=replace_ok)


def write_text(path, text, inputs=(), replace_ok=False):
    ensure_folder(path)
    safe_write.write_text(path, text, inputs=inputs, replace_ok=replace_ok)
