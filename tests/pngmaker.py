"""Write small PNGs for tests, so no binary files are committed."""
import struct
import zlib


def _chunk(kind, body):
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)


def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def _filter(lines, bpp):
    """Filter each scanline with types 0-4 in turn, to exercise the reader."""
    out = bytearray()
    prev = bytes(len(lines[0])) if lines else b""
    for n, line in enumerate(lines):
        ftype = n % 5
        f = bytearray()
        for i, x in enumerate(line):
            left = line[i - bpp] if i >= bpp else 0
            up = prev[i]
            ul = prev[i - bpp] if i >= bpp else 0
            pred = [0, left, up, (left + up) >> 1, _paeth(left, up, ul)][ftype]
            f.append((x - pred) & 255)
        out.append(ftype)
        out += f
        prev = line
    return bytes(out)


def write(path, width, height, pixel, color_type=6, bit_depth=8, palette=None, trns=None, interlace=0):
    """pixel(x, y) returns the samples for that pixel as a tuple."""
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color_type]
    lines = []
    for y in range(height):
        samples = []
        for x in range(width):
            samples.extend(pixel(x, y))
        if bit_depth == 8:
            lines.append(bytes(samples))
        elif bit_depth == 16:
            lines.append(b"".join(struct.pack(">H", s) for s in samples))
        else:
            per = 8 // bit_depth
            buf = bytearray((len(samples) + per - 1) // per)
            for i, s in enumerate(samples):
                buf[i // per] |= s << (8 - bit_depth * (i % per + 1))
            lines.append(bytes(buf))
    bpp = max(1, channels * bit_depth // 8)
    data = b"\x89PNG\r\n\x1a\n"
    data += _chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, bit_depth, color_type, 0, 0, interlace))
    if palette:
        data += _chunk(b"PLTE", b"".join(bytes(c) for c in palette))
    if trns is not None:
        data += _chunk(b"tRNS", trns)
    data += _chunk(b"IDAT", zlib.compress(_filter(lines, bpp)))
    data += _chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(data)
