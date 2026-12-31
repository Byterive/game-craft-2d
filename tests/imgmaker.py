"""Write image headers for tests, so no binary files are committed.

The store scripts read only the header, so these files hold a valid header
and no picture.
"""
import struct
import zlib


def _chunk(kind, body):
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)


def png_header(path, width, height, color_type=2, bit_depth=8, pad=0):
    data = b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, bit_depth, color_type, 0, 0, 0))
    data += _chunk(b"IEND", b"") + b"\0" * pad
    with open(path, "wb") as fh:
        fh.write(data)


def jpeg_header(path, width, height, components=3, progressive=False, pad=0):
    app0 = b"\xff\xe0" + struct.pack(">H", 16) + b"JFIF\0\x01\x01\0\0\x01\0\x01\0\0"
    sof = b"\xff" + (b"\xc2" if progressive else b"\xc0")
    body = struct.pack(">BHHB", 8, height, width, components) + b"\x01\x11\x00" * components
    sof += struct.pack(">H", len(body) + 2) + body
    with open(path, "wb") as fh:
        fh.write(b"\xff\xd8" + app0 + sof + b"\0" * pad + b"\xff\xd9")


def gif_header(path, width, height):
    with open(path, "wb") as fh:
        fh.write(b"GIF89a" + struct.pack("<HH", width, height) + b"\0\0\0;")
