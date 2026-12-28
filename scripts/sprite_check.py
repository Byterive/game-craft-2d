#!/usr/bin/env python3
"""Check sprite, sprite sheet and tile PNGs before they go into Unity.

Standard library only. Reads the PNG files you name. Writes nothing and
sends nothing anywhere. Prints findings and suggested Unity import settings.

    python3 scripts/sprite_check.py FILE.png [MORE.png ...]
        [--frames N | --grid COLSxROWS | --cell WIDTHxHEIGHT]
        [--tile] [--pixel-art] [--max-colours N] [--ppu N] [--json]

--frames N        a strip of N frames side by side
--grid 4x2        4 columns and 2 rows of frames
--cell 32x32      frames of 32 by 32 pixels
--tile            a tile or tileset meant to repeat: checks the seams
--pixel-art       expects hard edges and a small palette (default 32 colours)

Exit codes: 0 nothing found, 1 something to look at, 2 the sheet can't be
cut as described, 3 a file could not be read.

Pure Python: a 1024x1024 sheet takes about a second.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import png_read  # noqa: E402

SEAM_LIMIT = 24.0      # mean channel difference, 0-255
PIVOT_LIMIT_X = 2      # pixels
PIVOT_LIMIT_Y = 1
LEVEL = {"green": 0, "amber": 1, "red": 2}


def frame_list(numbers, limit=10):
    shown = ", ".join(map(str, numbers[:limit]))
    if len(numbers) > limit:
        shown += " and %d more" % (len(numbers) - limit)
    return shown


def power_of_two(n):
    return n > 0 and (n & (n - 1)) == 0


def frame_boxes(img, cols, rows):
    fw, fh = img.width // cols, img.height // rows
    for r in range(rows):
        for c in range(cols):
            yield (r * cols + c, c * fw, r * fh, fw, fh)


def bbox(img, x0, y0, w, h):
    xs, ys = [], []
    for y in range(y0, y0 + h):
        row = img.pixels[y]
        for x in range(x0, x0 + w):
            if row[x][3] > 0:
                xs.append(x)
                ys.append(y)
    if not xs:
        return None
    return min(xs) - x0, min(ys) - y0, max(xs) - x0, max(ys) - y0


def edge_diff(a, b):
    total = 0
    for p, q in zip(a, b):
        total += abs(p[0] - q[0]) + abs(p[1] - q[1]) + abs(p[2] - q[2]) + abs(p[3] - q[3])
    return total / (4.0 * max(1, len(a)))


def check(path, opts):
    res = {"file": path, "findings": [], "unity": [], "status": "green"}

    def add(level, text):
        res["findings"].append({"status": level, "problem": text})
        if LEVEL[level] > LEVEL[res["status"]]:
            res["status"] = level

    img = png_read.read(path)
    res.update({"width": img.width, "height": img.height, "alpha": img.has_alpha})
    cols, rows = opts.get("cols", 1), opts.get("rows", 1)
    if opts.get("cell"):
        cw, ch = opts["cell"]
        if img.width % cw or img.height % ch:
            add("red", "%dx%d is not a whole number of %dx%d cells" % (img.width, img.height, cw, ch))
            return res
        cols, rows = img.width // cw, img.height // ch
    if img.width % cols or img.height % rows:
        add("red", "%dx%d can't be cut into %d columns and %d rows evenly" % (img.width, img.height, cols, rows))
        return res
    fw, fh = img.width // cols, img.height // rows
    res.update({"frames": cols * rows, "frame_size": [fw, fh]})
    if img.interlaced:
        add("amber", "interlaced PNG: pixels were not checked; save it without interlacing")
        return res
    tile = opts.get("tile")
    pixel_art = opts.get("pixel_art")
    alphas = set()
    colours = set()
    for row in img.pixels:
        for p in row:
            alphas.add(p[3])
            if p[3] > 0:
                colours.add(p[:3])
    if not tile:
        if not img.has_alpha:
            corners = {img.pixels[0][0], img.pixels[0][-1], img.pixels[-1][0], img.pixels[-1][-1]}
            if len(corners) == 1:
                add("amber", "no alpha channel and all four corners are the same colour: the background may be baked in")
            else:
                add("amber", "no alpha channel: a sprite usually needs real transparency")
        elif 0 not in alphas:
            add("amber", "has an alpha channel but no transparent pixels: the background may be baked in")
    if pixel_art:
        soft = sorted(a for a in alphas if 0 < a < 255)
        if soft:
            add("amber", "%d partly transparent alpha levels: pixel art usually has hard edges" % len(soft))
        limit = opts.get("max_colours") or 32
        if len(colours) > limit:
            add("amber", "%d colours, more than the %d expected for pixel art: check for blur or compression" % (len(colours), limit))
    elif opts.get("max_colours") and len(colours) > opts["max_colours"]:
        add("amber", "%d colours, more than the %d asked for" % (len(colours), opts["max_colours"]))
    if not tile and img.has_alpha and 0 in alphas:
        pivots = []
        empty = []
        touching = []
        for idx, x0, y0, w, h in frame_boxes(img, cols, rows):
            box = bbox(img, x0, y0, w, h)
            if box is None:
                empty.append(idx + 1)
                continue
            left, top, right, bottom = box
            if left == 0 or top == 0 or right == w - 1 or bottom == h - 1:
                touching.append(idx + 1)
            pivots.append((idx + 1, (left + right + 1) / 2.0, bottom))
        if empty:
            add("amber", "empty frames: %s" % frame_list(empty))
        if touching:
            add("amber", "content touches the frame edge, so it may be clipped: frames %s" % frame_list(touching))
        if len(pivots) > 1:
            xs = [p[1] for p in pivots]
            ys = [p[2] for p in pivots]
            if max(xs) - min(xs) > PIVOT_LIMIT_X or max(ys) - min(ys) > PIVOT_LIMIT_Y:
                add("amber", "the character drifts between frames: centre x %.1f to %.1f, feet y %d to %d" % (
                    min(xs), max(xs), min(ys), max(ys)))
            res["pivot"] = {"x": round(sum(xs) / len(xs) / fw, 3), "y": round(1 - (max(ys) + 1) / float(fh), 3)}
    if tile:
        worst_seam = 0.0
        for idx, x0, y0, w, h in frame_boxes(img, cols, rows):
            left = [img.pixels[y][x0] for y in range(y0, y0 + h)]
            right = [img.pixels[y][x0 + w - 1] for y in range(y0, y0 + h)]
            top = img.pixels[y0][x0:x0 + w]
            bottom = img.pixels[y0 + h - 1][x0:x0 + w]
            seam = max(edge_diff(left, right), edge_diff(top, bottom))
            worst_seam = max(worst_seam, seam)
        res["seam"] = round(worst_seam, 1)
        if worst_seam > SEAM_LIMIT:
            add("amber", "edges don't match when repeated (difference %.1f of 255): test a 3x3 tiling" % worst_seam)
        if fw != fh:
            add("amber", "tiles are %dx%d, not square" % (fw, fh))
    if not (power_of_two(img.width) and power_of_two(img.height)):
        res["unity"].append("Size %dx%d is not a power of two; pack it into a Sprite Atlas rather than importing it alone for mobile." % (img.width, img.height))
    res["unity"].insert(0, "Texture Type: Sprite (2D and UI). Sprite Mode: %s." % (
        "Multiple, slice by cell size %dx%d" % (fw, fh) if cols * rows > 1 else "Single"))
    if pixel_art:
        res["unity"].append("Filter Mode: Point (no filter). Compression: None. Generate Mip Maps: off.")
    else:
        res["unity"].append("Filter Mode: Bilinear. Compression: per platform (ASTC on Android).")
    ppu = opts.get("ppu") or (fw if tile else None)
    if ppu:
        res["unity"].append("Pixels Per Unit: %d, the same for every sprite in this set." % ppu)
    if tile:
        res["unity"].append("Mesh Type: Full Rect. Use the Tile Palette; check Pixels Per Unit matches the grid.")
    if "pivot" in res:
        res["unity"].append("Pivot: Custom (%.3f, %.3f), the average feet position across frames." % (res["pivot"]["x"], res["pivot"]["y"]))
    res["unity"].append("Read/Write: off. Alpha Is Transparency: on." if img.has_alpha else "Read/Write: off.")
    return res


def parse(argv):
    opts, files = {}, []
    i = 0
    while i < len(argv):
        a = argv[i]
        val = argv[i + 1] if i + 1 < len(argv) else None
        if a in ("--frames", "--grid", "--cell", "--max-colours", "--ppu"):
            if val is None:
                raise ValueError("%s needs a value" % a)
            if a == "--frames":
                opts["cols"], opts["rows"] = int(val), 1
            elif a in ("--grid", "--cell"):
                m = re.match(r"^(\d+)x(\d+)$", val)
                if not m:
                    raise ValueError("%s takes WIDTHxHEIGHT, such as 4x2" % a)
                pair = (int(m.group(1)), int(m.group(2)))
                if a == "--grid":
                    opts["cols"], opts["rows"] = pair
                else:
                    opts["cell"] = pair
            elif a == "--max-colours":
                opts["max_colours"] = int(val)
            else:
                opts["ppu"] = int(val)
            i += 2
            continue
        if a == "--tile":
            opts["tile"] = True
        elif a == "--pixel-art":
            opts["pixel_art"] = True
        elif a == "--json":
            opts["json"] = True
        elif a.startswith("--"):
            raise ValueError("unknown option %s" % a)
        else:
            files.append(a)
        i += 1
    for key in ("cols", "rows", "max_colours", "ppu"):
        if key in opts and opts[key] < 1:
            raise ValueError("--%s must be 1 or more" % key.replace("_", "-"))
    if "cell" in opts and min(opts["cell"]) < 1:
        raise ValueError("--cell sizes must be 1 or more")
    if not files:
        raise ValueError("name at least one PNG file")
    return opts, files


def main(argv):
    if argv and argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    try:
        opts, files = parse(argv)
    except ValueError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 3
    results, code = [], 0
    for f in files:
        try:
            r = check(f, opts)
        except (OSError, png_read.PngError) as exc:
            print("error: %s" % exc, file=sys.stderr)
            return 3
        results.append(r)
        code = max(code, LEVEL[r["status"]])
    if opts.get("json"):
        print(json.dumps(results, indent=2))
        return code
    for r in results:
        print("%s: %s, %dx%d%s" % (r["file"], r["status"], r["width"], r["height"],
                                   ", %d frames of %dx%d" % (r["frames"], r["frame_size"][0], r["frame_size"][1]) if r.get("frames", 1) > 1 else ""))
        for f in r["findings"]:
            print("  %-5s %s" % (f["status"], f["problem"]))
        if r["unity"]:
            print("  Suggested Unity import settings:")
            for u in r["unity"]:
                print("    - %s" % u)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
