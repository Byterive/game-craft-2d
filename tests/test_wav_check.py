import io
import math
import os
import shutil
import struct
import sys
import tempfile
import unittest
import wave
from contextlib import redirect_stderr, redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import wav_check as wc  # noqa: E402


def write_wav(path, values, rate=48000, channels=1, width=2):
    """values: floats in -1..1, interleaved when channels > 1."""
    with wave.open(path, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(width)
        w.setframerate(rate)
        if width == 2:
            data = struct.pack("<%dh" % len(values), *[max(-32768, min(32767, int(v * 32767))) for v in values])
        elif width == 1:
            data = bytes(max(0, min(255, int(v * 127 + 128))) for v in values)
        elif width == 3:
            data = bytearray()
            for v in values:
                iv = max(-8388608, min(8388607, int(v * 8388607))) & 0xFFFFFF
                data += bytes((iv & 255, (iv >> 8) & 255, iv >> 16))
            data = bytes(data)
        else:
            data = struct.pack("<%di" % len(values), *[int(v * 2147483647) for v in values])
        w.writeframes(data)


def tone(seconds=0.2, freq=480.0, amp=0.5, rate=48000):
    n = int(seconds * rate)
    return [amp * math.sin(2 * math.pi * freq * i / rate) for i in range(n)]


class WavCheckTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def p(self, name):
        return os.path.join(self.tmp, name)

    def test_clean_effect(self):
        write_wav(self.p("ok.wav"), tone())
        r = wc.check(self.p("ok.wav"))
        self.assertEqual(r["status"], "green", r["findings"])
        self.assertAlmostEqual(r["peak_dbfs"], -6.0, delta=0.2)
        self.assertAlmostEqual(r["rms_dbfs"], -9.0, delta=0.3)
        self.assertEqual(r["seconds"], 0.2)

    def test_clipping_and_hot_peak(self):
        write_wav(self.p("clip.wav"), [max(-1, min(1, v)) for v in tone(amp=1.4)])
        self.assertIn("clipped", " ".join(wc.check(self.p("clip.wav"))["findings"]))
        write_wav(self.p("hot.wav"), tone(amp=0.95))
        self.assertIn("headroom", " ".join(wc.check(self.p("hot.wav"))["findings"]))

    def test_silence_at_edges(self):
        quiet = [0.0] * 4800
        write_wav(self.p("pad.wav"), quiet + tone() + quiet * 6)
        text = " ".join(wc.check(self.p("pad.wav"))["findings"])
        self.assertIn("100 ms of silence at the start", text)
        self.assertIn("silence at the end", text)
        write_wav(self.p("mute.wav"), [0.0] * 4800)
        self.assertIn("silent", " ".join(wc.check(self.p("mute.wav"))["findings"]))

    def test_dc_offset(self):
        write_wav(self.p("dc.wav"), [v + 0.1 for v in tone(amp=0.3)])
        self.assertIn("DC offset", " ".join(wc.check(self.p("dc.wav"))["findings"]))

    def test_loop_seam(self):
        # 480 Hz at 48 kHz: 0.2 s is a whole number of cycles, so it loops cleanly.
        write_wav(self.p("loop.wav"), tone())
        self.assertEqual(wc.check(self.p("loop.wav"), loop=True)["status"], "green")
        write_wav(self.p("click.wav"), tone(seconds=0.2013))
        self.assertIn("click", " ".join(wc.check(self.p("click.wav"), loop=True)["findings"]))

    def test_sample_rate_stereo_and_widths(self):
        write_wav(self.p("22k.wav"), tone(rate=22050), rate=22050)
        self.assertIn("sample rate", " ".join(wc.check(self.p("22k.wav"))["findings"]))
        st = [v for s in tone() for v in (s, s)]
        write_wav(self.p("st.wav"), st, channels=2)
        self.assertEqual(wc.check(self.p("st.wav"))["channels"], 2)
        for width in (1, 3, 4):
            write_wav(self.p("w%d.wav" % width), tone(), width=width)
            r = wc.check(self.p("w%d.wav" % width))
            self.assertAlmostEqual(r["peak_dbfs"], -6.0, delta=0.3, msg=width)

    def test_empty_and_bad_files(self):
        write_wav(self.p("empty.wav"), [])
        self.assertIn("no audio", " ".join(wc.check(self.p("empty.wav"))["findings"]))
        with open(self.p("bad.wav"), "wb") as fh:
            fh.write(b"RIFF....nope")
        with redirect_stderr(io.StringIO()):
            self.assertEqual(wc.main([self.p("bad.wav")]), 3)

    def test_cli(self):
        write_wav(self.p("ok.wav"), tone())
        write_wav(self.p("hot.wav"), tone(amp=0.95))
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
            self.assertEqual(wc.main([self.p("ok.wav")]), 0)
            self.assertEqual(wc.main([self.p("ok.wav"), self.p("hot.wav")]), 1)
            self.assertEqual(wc.main([self.p("ok.wav"), "--json", "--loop"]), 0)
            self.assertEqual(wc.main([]), 3)
            self.assertEqual(wc.main([self.p("ok.wav"), "--fast"]), 3)
            self.assertEqual(wc.main([self.p("none.wav")]), 3)
        self.assertIn("peak -6.0 dBFS", out.getvalue())


if __name__ == "__main__":
    unittest.main()
