"""List the characters a font can draw. Standard library only; reads only.

Reads the character map (cmap) of TrueType and OpenType fonts (.ttf, .otf,
the first font of a .ttc) and the character table of TextMeshPro font
assets saved as text (.asset). WOFF and WOFF2 files are compressed; give
the .ttf or .otf they came from.
"""
import re
import struct


class FontError(Exception):
    pass


class Coverage:
    def __init__(self, path, chars, kind, notes=()):
        self.path = path
        self.chars = chars          # set of code points
        self.kind = kind            # "font" or "tmp"
        self.notes = list(notes)


def _u16(b, o):
    return struct.unpack_from(">H", b, o)[0]


def _u32(b, o):
    return struct.unpack_from(">I", b, o)[0]


def _tables(data, base):
    try:
        num = _u16(data, base + 4)
        out = {}
        for i in range(num):
            rec = base + 12 + 16 * i
            tag = data[rec:rec + 4].decode("latin-1")
            out[tag] = (_u32(data, rec + 8), _u32(data, rec + 12))
        return out
    except struct.error:
        raise FontError("the table list is cut short")


def _format4(d, o, chars):
    seg2 = _u16(d, o + 6)
    ends = o + 14
    starts = ends + seg2 + 2
    deltas = starts + seg2
    ranges = deltas + seg2
    for s in range(seg2 // 2):
        end = _u16(d, ends + 2 * s)
        start = _u16(d, starts + 2 * s)
        delta = _u16(d, deltas + 2 * s)
        roff = _u16(d, ranges + 2 * s)
        if start > end:
            continue
        for c in range(start, min(end, 0xFFFE) + 1):
            if roff == 0:
                g = (c + delta) & 0xFFFF
            else:
                at = ranges + 2 * s + roff + 2 * (c - start)
                if at + 2 > len(d):
                    continue
                g = _u16(d, at)
                if g:
                    g = (g + delta) & 0xFFFF
            if g:
                chars.add(c)


def _format12(d, o, chars, many_to_one=False):
    n = _u32(d, o + 12)
    for i in range(n):
        g = o + 16 + 12 * i
        start, end, glyph = _u32(d, g), _u32(d, g + 4), _u32(d, g + 8)
        if end < start or end - start > 0x110000:
            raise FontError("a character group is broken")
        for c in range(start, end + 1):
            gid = glyph if many_to_one else glyph + (c - start)
            if gid:
                chars.add(c)


def _cmap(data, offset):
    chars = set()
    n = _u16(data, offset + 2)
    seen = set()
    for i in range(n):
        rec = offset + 4 + 8 * i
        platform, encoding, sub = _u16(data, rec), _u16(data, rec + 2), _u32(data, rec + 4)
        unicode = platform == 0 or (platform == 3 and encoding in (1, 10))
        if not unicode or sub in seen:
            continue
        seen.add(sub)
        o = offset + sub
        fmt = _u16(data, o)
        if fmt == 4:
            _format4(data, o, chars)
        elif fmt == 12:
            _format12(data, o, chars)
        elif fmt == 13:
            _format12(data, o, chars, many_to_one=True)
        elif fmt == 0:
            for c in range(256):
                if data[o + 6 + c]:
                    chars.add(c)
        elif fmt == 6:
            first, count = _u16(data, o + 6), _u16(data, o + 8)
            for k in range(count):
                if _u16(data, o + 10 + 2 * k):
                    chars.add(first + k)
    return chars


def read_font(path):
    with open(path, "rb") as fh:
        data = fh.read()
    tag = data[:4]
    if tag in (b"wOFF", b"wOF2"):
        raise FontError("%s is a WOFF file; give the .ttf or .otf it was made from" % path)
    base = 0
    if tag == b"ttcf":
        base = _u32(data, 12)
        tag = data[base:base + 4]
    if tag not in (b"\x00\x01\x00\x00", b"OTTO", b"true"):
        raise FontError("%s is not a TrueType or OpenType font" % path)
    tables = _tables(data, base)
    if "cmap" not in tables:
        raise FontError("%s has no character map" % path)
    try:
        chars = _cmap(data, tables["cmap"][0])
    except (struct.error, IndexError):
        raise FontError("%s has a broken character map" % path)
    return Coverage(path, chars, "font")


def read_tmp_asset(path):
    with open(path, encoding="utf-8-sig", errors="replace") as fh:
        text = fh.read()
    if "m_CharacterTable" not in text and "m_glyphInfoList" not in text:
        raise FontError("%s is not a TextMeshPro font asset saved as text" % path)
    chars = {int(m) for m in re.findall(r"^\s*m_Unicode: (\d+)\s*$", text, re.M)}
    glyph_list = text.split("m_glyphInfoList:", 1)[1] if "m_glyphInfoList:" in text else ""
    chars |= {int(m) for m in re.findall(r"^\s*- id: (\d+)\s*$", glyph_list.split("\n  m_", 1)[0], re.M)}
    notes = []
    mode = re.search(r"^\s*m_AtlasPopulationMode: (\d+)", text, re.M)
    if mode and mode.group(1) != "0":
        notes.append("dynamic font asset: it adds letters from its source font at run time, so check the source font file too")
    fallback = re.search(r"m_FallbackFontAssetTable:\s*\n(\s*- \{fileID: [1-9])", text)
    if fallback:
        notes.append("it has fallback font assets; pass them too, since TextMeshPro looks there for missing letters")
    return Coverage(path, chars, "tmp", notes)


def read(path):
    if path.lower().endswith(".asset"):
        return read_tmp_asset(path)
    return read_font(path)
