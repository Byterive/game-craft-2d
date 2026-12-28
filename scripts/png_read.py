"""A small PNG reader for game-craft-2d scripts. Standard library only.

Decodes non-interlaced PNGs of every colour type and bit depth into rows of
(r, g, b, a) tuples with 8-bit channels. Interlaced files are reported, not
decoded.
"""
import struct
import zlib

SIGNATURE = b"\x89PNG\r\n\x1a\n"


class PngError(Exception):
    pass


class Image:
    def __init__(self, width, height, color_type, bit_depth, interlaced, has_alpha, pixels):
        self.width = width
        self.height = height
        self.color_type = color_type
        self.bit_depth = bit_depth
        self.interlaced = interlaced
        self.has_alpha = has_alpha
        self.pixels = pixels  # list of rows of (r, g, b, a), or None when interlaced

    def pixel(self, x, y):
        return self.pixels[y][x]


CHANNELS = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}


def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def _unfilter(raw, width, height, bpp_bits, channels, bit_depth):
    stride = (width * bpp_bits + 7) // 8
    step = max(1, bpp_bits // 8)
    rows = []
    prev = bytearray(stride)
    pos = 0
    for _ in range(height):
        if pos + 1 + stride > len(raw):
            raise PngError("image data is shorter than the header says")
        ftype = raw[pos]
        line = bytearray(raw[pos + 1:pos + 1 + stride])
        pos += 1 + stride
        if ftype == 1:
            for i in range(step, stride):
                line[i] = (line[i] + line[i - step]) & 255
        elif ftype == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif ftype == 3:
            for i in range(stride):
                left = line[i - step] if i >= step else 0
                line[i] = (line[i] + ((left + prev[i]) >> 1)) & 255
        elif ftype == 4:
            for i in range(stride):
                left = line[i - step] if i >= step else 0
                upleft = prev[i - step] if i >= step else 0
                line[i] = (line[i] + _paeth(left, prev[i], upleft)) & 255
        elif ftype != 0:
            raise PngError("unknown row filter %d" % ftype)
        rows.append(bytes(line))
        prev = line
    return rows


def _samples(line, width, channels, bit_depth):
    count = width * channels
    if bit_depth == 8:
        return list(line[:count])
    if bit_depth == 16:
        return [line[i * 2] for i in range(count)]  # keep the high byte
    out = []
    per_byte = 8 // bit_depth
    mask = (1 << bit_depth) - 1
    for i in range(count):
        byte = line[i // per_byte]
        shift = 8 - bit_depth * (i % per_byte + 1)
        out.append((byte >> shift) & mask)
    return out


def read(path):
    with open(path, "rb") as fh:
        data = fh.read()
    if not data.startswith(SIGNATURE):
        raise PngError("%s is not a PNG file" % path)
    pos = len(SIGNATURE)
    ihdr = None
    palette = []
    trns = None
    idat = []
    while pos + 8 <= len(data):
        length, ctype = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + length]
        if len(body) < length:
            raise PngError("%s is cut short" % path)
        pos += 12 + length
        if ctype == b"IHDR":
            ihdr = struct.unpack(">IIBBBBB", body)
        elif ctype == b"PLTE":
            palette = [tuple(body[i:i + 3]) for i in range(0, len(body) - 2, 3)]
        elif ctype == b"tRNS":
            trns = body
        elif ctype == b"IDAT":
            idat.append(body)
        elif ctype == b"IEND":
            break
    if ihdr is None:
        raise PngError("%s has no IHDR chunk" % path)
    width, height, bit_depth, color_type, _, _, interlace = ihdr
    if color_type not in CHANNELS:
        raise PngError("%s has unknown colour type %d" % (path, color_type))
    has_alpha = color_type in (4, 6) or trns is not None
    if interlace:
        return Image(width, height, color_type, bit_depth, True, has_alpha, None)
    try:
        raw = zlib.decompress(b"".join(idat))
    except zlib.error as exc:
        raise PngError("%s has broken image data: %s" % (path, exc))
    channels = CHANNELS[color_type]
    lines = _unfilter(raw, width, height, channels * bit_depth, channels, bit_depth)
    maxv = (1 << bit_depth) - 1 if bit_depth < 8 else 255
    scale = 255 // maxv if bit_depth < 8 else 1
    key = None
    if trns is not None and color_type == 0 and len(trns) >= 2:
        key = struct.unpack(">H", trns[:2])[0]
        key = key >> 8 if bit_depth == 16 else key
    if trns is not None and color_type == 2 and len(trns) >= 6:
        k = struct.unpack(">HHH", trns[:6])
        key = tuple(v >> 8 for v in k) if bit_depth == 16 else k
    pixels = []
    for line in lines:
        s = _samples(line, width, channels, bit_depth)
        row = []
        for x in range(width):
            if color_type == 0:
                v = s[x]
                a = 0 if key is not None and v == key else 255
                g = v * scale
                row.append((g, g, g, a))
            elif color_type == 2:
                r, g, b = s[x * 3:x * 3 + 3]
                a = 0 if key is not None and (r, g, b) == key else 255
                row.append((r, g, b, a))
            elif color_type == 3:
                idx = s[x]
                if idx >= len(palette):
                    raise PngError("%s uses a palette index past the palette" % path)
                r, g, b = palette[idx]
                a = trns[idx] if trns is not None and idx < len(trns) else 255
                row.append((r, g, b, a))
            elif color_type == 4:
                g, a = s[x * 2:x * 2 + 2]
                row.append((g, g, g, a))
            else:
                row.append(tuple(s[x * 4:x * 4 + 4]))
        pixels.append(row)
    return Image(width, height, color_type, bit_depth, False, has_alpha, pixels)
