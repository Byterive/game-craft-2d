"""Mask who wrote feedback, and contact details in what they wrote. Standard library only.

Names are replaced by "player-" and six letters from a keyed hash, so the
same player gets the same mask in every run, but the mask can't be turned
back into the name without the key. The key is a random value kept in a
.mask-salt file next to the output; keep it out of anything you share.
"""
import hashlib
import hmac
import os
import re
import secrets
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import safe_write  # noqa: E402

SALT_FILE = ".mask-salt"
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
DISCORD_ID_MENTION = re.compile(r"<@!?(\d+)>")
NAME_MENTION = re.compile(r"(?<![\w@])@(?!player-[0-9a-f]{6}\b|player-unknown\b)([A-Za-z0-9_.]{2,32})")
STEAM_ID = re.compile(r"\b7656119\d{10}\b")
PROFILE = re.compile(r"https?://(?:www\.)?steamcommunity\.com/(?:id|profiles)/[^\s)]+", re.I)
PHONE = re.compile(r"(?<![\w.])\+?\d[\d \-]{7,}\d(?!\w|\.\d)")
EVERYONE = {"everyone", "here"}


def load_salt(folder, create=True):
    path = os.path.join(folder, SALT_FILE)
    if os.path.isfile(path) and not os.path.islink(path):
        with open(path, encoding="utf-8") as fh:
            value = fh.read().strip()
        if re.fullmatch(r"[0-9a-f]{64}", value):
            return value
        raise ValueError("%s is not a mask key this script wrote" % path)
    if not create:
        raise ValueError("no mask key at %s" % path)
    value = secrets.token_hex(32)
    safe_write.check_folder(folder)
    os.makedirs(folder, exist_ok=True)
    safe_write.write_text(path, value + "\n")
    return value


class Masker:
    def __init__(self, salt):
        self.key = salt.encode("ascii")

    def mask(self, source, who):
        who = (who or "").strip().lower()
        if not who or who == "unknown":
            return "player-unknown"
        digest = hmac.new(self.key, ("%s:%s" % (source, who)).encode("utf-8"), hashlib.sha256).hexdigest()
        return "player-" + digest[:6]

    def text(self, source, text, names_to_ids=None):
        names_to_ids = names_to_ids or {}
        text = PROFILE.sub("[profile link]", text)
        text = EMAIL.sub("[email]", text)
        text = DISCORD_ID_MENTION.sub(lambda m: "@" + self.mask(source, "id:" + m.group(1)), text)

        def name(m):
            n = m.group(1).rstrip(".")
            if n.lower() in EVERYONE:
                return m.group(0)
            ident = names_to_ids.get(n.lower())
            return "@" + self.mask(source, ("id:" + ident) if ident else n) + m.group(1)[len(n):]

        text = NAME_MENTION.sub(name, text)
        text = STEAM_ID.sub("[steam id]", text)
        text = PHONE.sub(lambda m: "[number]" if sum(c.isdigit() for c in m.group(0)) >= 9 else m.group(0), text)
        return text
