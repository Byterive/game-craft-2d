#!/usr/bin/env python3
"""Check WAV sound effects, music loops and voice lines before import.

Standard library only (the wave module). Reads the WAV files you name.
Writes nothing and sends nothing anywhere. PCM WAV only; convert OGG or MP3
to WAV first if you want them checked.

    python3 scripts/wav_check.py FILE.wav [MORE.wav ...] [--loop] [--json]

It reports length, sample rate, channels, peak and RMS level in dBFS,
clipped samples, DC offset, silence at the start and end, and with --loop
the jump between the last and first sample. RMS is not LUFS: measure
integrated loudness of the final mix with a LUFS meter.

Exit codes: 0 nothing found, 1 something to look at, 3 a file could not be
read.
"""
import json
import math
import struct
import sys
import wave

SILENCE_DB = -60.0
CLIP_LEVEL = 0.999
PEAK_LIMIT_DB = -1.0
LOOP_JUMP = 0.05
EDGE_SILENCE_MS = 50


def db(x):
    return -math.inf if x <= 0 else 20 * math.log10(x)


def samples(path):
    with wave.open(path, "rb") as w:
        ch, width, rate, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        raw = w.readframes(n)
    if width == 1:
        vals = [(b - 128) / 128.0 for b in raw]
    elif width == 2:
        vals = [v / 32768.0 for v in struct.unpack("<%dh" % (len(raw) // 2), raw)]
    elif width == 3:
        vals = []
        for i in range(0, len(raw) - 2, 3):
            v = raw[i] | (raw[i + 1] << 8) | (raw[i + 2] << 16)
            if v & 0x800000:
                v -= 1 << 24
            vals.append(v / 8388608.0)
    elif width == 4:
        vals = [v / 2147483648.0 for v in struct.unpack("<%di" % (len(raw) // 4), raw)]
    else:
        raise wave.Error("unsupported sample width %d" % width)
    frames = [vals[i:i + ch] for i in range(0, len(vals) - ch + 1, ch)]
    return ch, width * 8, rate, frames


def check(path, loop=False):
    ch, bits, rate, frames = samples(path)
    res = {"file": path, "channels": ch, "bits": bits, "rate": rate, "seconds": round(len(frames) / float(rate), 3),
           "findings": [], "status": "green"}

    def add(text):
        res["findings"].append(text)
        res["status"] = "amber"

    if not frames:
        add("the file has no audio")
        return res
    mono = [sum(f) / ch for f in frames]
    flat = [abs(v) for f in frames for v in f]
    peak = max(flat)
    rms = math.sqrt(sum(v * v for v in mono) / len(mono))
    res["peak_dbfs"] = round(db(peak), 1)
    res["rms_dbfs"] = round(db(rms), 1)
    clipped = sum(1 for v in flat if v >= CLIP_LEVEL)
    if clipped:
        add("%d samples at full scale: it is probably clipped" % clipped)
    elif db(peak) > PEAK_LIMIT_DB:
        add("peak %.1f dBFS is above %.0f dBFS: leave headroom" % (db(peak), PEAK_LIMIT_DB))
    dc = sum(mono) / len(mono)
    if abs(dc) > 0.01:
        add("DC offset of %.3f: apply a high-pass or DC filter" % dc)
    threshold = 10 ** (SILENCE_DB / 20.0)
    lead = next((i for i, v in enumerate(mono) if abs(v) > threshold), len(mono))
    tail = next((i for i, v in enumerate(reversed(mono)) if abs(v) > threshold), len(mono))
    lead_ms, tail_ms = 1000.0 * lead / rate, 1000.0 * tail / rate
    res["lead_silence_ms"], res["tail_silence_ms"] = round(lead_ms), round(tail_ms)
    if lead == len(mono):
        add("the file is silent")
    elif not loop:
        if lead_ms > EDGE_SILENCE_MS:
            add("%d ms of silence at the start: trim it so the sound starts on time" % lead_ms)
        if tail_ms > 500:
            add("%d ms of silence at the end: trim it to save memory" % tail_ms)
    if loop:
        jump = max(abs(a - b) for a, b in zip(frames[-1], frames[0]))
        res["loop_jump"] = round(jump, 3)
        if jump > LOOP_JUMP:
            add("the loop jumps by %.3f between the last and first sample: it will click" % jump)
        if lead_ms > 5 or tail_ms > 5:
            add("silence at a loop edge (%d ms start, %d ms end) makes a gap" % (lead_ms, tail_ms))
    if rate not in (44100, 48000):
        add("sample rate %d Hz: Unity and most engines expect 44100 or 48000" % rate)
    return res


def main(argv):
    if argv and argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    loop = "--loop" in argv
    as_json = "--json" in argv
    unknown = [a for a in argv if a.startswith("--") and a not in ("--loop", "--json")]
    files = [a for a in argv if not a.startswith("--")]
    if unknown or not files:
        print("error: %s" % ("unknown option %s" % unknown[0] if unknown else "name at least one WAV file"), file=sys.stderr)
        return 3
    results = []
    for f in files:
        try:
            results.append(check(f, loop))
        except (OSError, EOFError, wave.Error, struct.error) as exc:
            print("error: %s: %s" % (f, exc), file=sys.stderr)
            return 3
    if as_json:
        print(json.dumps(results, indent=2, default=str))
    else:
        for r in results:
            print("%s: %s, %.2f s, %d Hz, %d-bit, %d channel%s, peak %s dBFS, RMS %s dBFS" % (
                r["file"], r["status"], r["seconds"], r["rate"], r["bits"], r["channels"],
                "" if r["channels"] == 1 else "s", r.get("peak_dbfs"), r.get("rms_dbfs")))
            for f in r["findings"]:
                print("  amber %s" % f)
    return 1 if any(r["status"] != "green" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
