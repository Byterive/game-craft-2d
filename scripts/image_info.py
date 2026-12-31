"""Read the size and kind of a PNG, JPEG or GIF from its header. Standard library only.

Only the header is read, so this is fast on large files. Shared by the store
launch scripts; it writes nothing.
"""
import os
import struct

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
SOF_MARKERS = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}


class ImageError(Exception):
    pass


class Info:
    def __init__(self, path, fmt, width, height, **extra):
        self.path = path
        self.format = fmt          # png, jpg or gif
        self.width = width
        self.height = height
        self.bytes = os.path.getsize(path)
        self.has_alpha = extra.get("has_alpha", False)
        self.bit_depth = extra.get("bit_depth", 8)
        self.color = extra.get("color", "rgb")   # rgb, gray, palette, cmyk
        self.progressive = extra.get("progressive", False)
        self.interlaced = extra.get("interlaced", False)


def _png(path, data):
    if len(data) < 33 or data[12:16] != b"IHDR":
        raise ImageError("%s has no PNG header" % path)
    width, height, depth, ctype, _, _, interlace = struct.unpack(">IIBBBBB", data[16:29])
    color = {0: "gray", 2: "rgb", 3: "palette", 4: "gray", 6: "rgb"}.get(ctype)
    if color is None:
        raise ImageError("%s has unknown PNG colour type %d" % (path, ctype))
    has_alpha = ctype in (4, 6) or b"tRNS" in data[:65536]
    return Info(path, "png", width, height, has_alpha=has_alpha, bit_depth=depth, color=color,
                interlaced=bool(interlace))


def _jpeg(path, fh):
    fh.seek(2)
    while True:
        b = fh.read(1)
        while b and b != b"\xff":
            b = fh.read(1)
        while b == b"\xff":
            b = fh.read(1)
        if not b:
            raise ImageError("%s ends before the JPEG size" % path)
        marker = b[0]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            continue
        if marker == 0xD9:
            raise ImageError("%s ends before the JPEG size" % path)
        seg = fh.read(2)
        if len(seg) < 2:
            raise ImageError("%s is cut short" % path)
        length = struct.unpack(">H", seg)[0]
        if marker in SOF_MARKERS:
            body = fh.read(6)
            if len(body) < 6:
                raise ImageError("%s is cut short" % path)
            depth, height, width, comps = struct.unpack(">BHHB", body)
            color = {1: "gray", 3: "rgb", 4: "cmyk"}.get(comps, "rgb")
            return Info(path, "jpg", width, height, bit_depth=depth, color=color,
                        progressive=marker in (0xC2, 0xC6, 0xCA, 0xCE))
        fh.seek(length - 2, 1)


def read(path):
    with open(path, "rb") as fh:
        head = fh.read(64)
        if head.startswith(PNG_SIGNATURE):
            return _png(path, head + fh.read(65536))
        if head[:2] == b"\xff\xd8":
            return _jpeg(path, fh)
        if head[:6] in (b"GIF87a", b"GIF89a"):
            width, height = struct.unpack("<HH", head[6:10])
            return Info(path, "gif", width, height, color="palette")
    raise ImageError("%s is not a PNG, JPEG or GIF file" % path)
