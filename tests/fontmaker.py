"""Write tiny fonts that hold only a character map, for tests. No binaries are committed."""
import struct


def _runs(codes):
    codes = sorted(codes)
    runs = []
    for c in codes:
        if runs and c == runs[-1][1] + 1:
            runs[-1][1] = c
        else:
            runs.append([c, c])
    return runs


def _format4(codes):
    runs = [r for r in _runs(c for c in codes if c < 0xFFFF)] + [[0xFFFF, 0xFFFF]]
    seg = len(runs)
    ends = b"".join(struct.pack(">H", r[1]) for r in runs)
    starts = b"".join(struct.pack(">H", r[0]) for r in runs)
    # glyph ids 1, 2, 3 ... in order; the last segment maps to 0 (.notdef)
    deltas, gid = b"", 1
    for r in runs[:-1]:
        deltas += struct.pack(">H", (gid - r[0]) & 0xFFFF)
        gid += r[1] - r[0] + 1
    deltas += struct.pack(">H", 1)
    offsets = b"\0\0" * seg
    body = struct.pack(">HHHH", seg * 2, 0, 0, 0) + ends + b"\0\0" + starts + deltas + offsets
    return struct.pack(">HHH", 4, 6 + len(body), 0) + body


def _format12(codes):
    runs = _runs(codes)
    groups, gid = b"", 1
    for r in runs:
        groups += struct.pack(">III", r[0], r[1], gid)
        gid += r[1] - r[0] + 1
    return struct.pack(">HHIII", 12, 0, 16 + len(groups), 0, len(runs)) + groups


def write(path, text, fmt=4, collection=False):
    codes = {ord(c) for c in text}
    sub = _format4(codes) if fmt == 4 else _format12(codes)
    cmap = struct.pack(">HH", 0, 1) + struct.pack(">HHI", 3, 1 if fmt == 4 else 10, 12) + sub
    head = struct.pack(">IHHHH", 0x00010000, 1, 16, 0, 0)
    offset = 12 + 16
    font = head + b"cmap" + struct.pack(">III", 0, offset, len(cmap)) + cmap
    if collection:
        font_at = 16
        font = b"ttcf" + struct.pack(">HHII", 1, 0, 1, font_at) + _shift(font, font_at)
    with open(path, "wb") as fh:
        fh.write(font)


def _shift(font, by):
    """Move the table offsets in a one-table font by `by` bytes."""
    head, rec, rest = font[:12], bytearray(font[12:28]), font[28:]
    tag, check, offset, length = struct.unpack(">4sIII", bytes(rec))
    return head + struct.pack(">4sIII", tag, check, offset + by, length) + rest


def write_tmp_asset(path, text, dynamic=False, fallback=False):
    lines = ["%YAML 1.1", "%TAG !u! tag:unity3d.com,2011:", "--- !u!114 &11400000", "MonoBehaviour:",
             "  m_Name: Main SDF", "  m_AtlasPopulationMode: %d" % (1 if dynamic else 0), "  m_CharacterTable:"]
    for i, c in enumerate(text):
        lines += ["  - m_ElementType: 1", "    m_Unicode: %d" % ord(c), "    m_GlyphIndex: %d" % (i + 1), "    m_Scale: 1"]
    lines.append("  m_FallbackFontAssetTable:")
    if fallback:
        lines.append("  - {fileID: 11400000, guid: 0123456789abcdef0123456789abcdef, type: 2}")
    lines.append("  m_CreationSettings: {}")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
