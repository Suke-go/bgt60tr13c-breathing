"""Tests for the CSK stream and estimator. No board needed."""
import binascii
import struct
import unittest

import numpy as np

from csk_radar.core import FS, MAGIC, MM_PER_RAD, RANGES, Monitor, Parser, decode, quality


def packet(seq, adc):
    header = MAGIC + struct.pack("<II", seq, int(seq * 1e8 / FS) & 0xffffffff)
    a, b = adc.astype(np.uint16).reshape(-1, 2).T
    data = header + np.column_stack((a >> 4, (a << 4) | (b >> 8), b)).astype(np.uint8).tobytes()
    return data + struct.pack("<H", binascii.crc_hqx(data, 0xffff))


class TestMonitor(unittest.TestCase):
    def test_resync(self):
        x = np.arange(512) * 8 + 7
        frame = packet(10, x)
        corrupted = bytearray(frame)
        corrupted[210] ^= 1
        stream = b"init ok\r\n" + corrupted + frame + frame
        p = Parser()
        frames = [f for i in range(0, len(stream), 13) for f in p.feed(stream[i:i+13])]
        self.assertEqual(p.bad, 1)
        self.assertEqual(len(frames), 2)
        self.assertTrue(np.array_equal(decode(frames[0])[2], x))

    def test_motion_and_gap(self):
        rng = np.random.default_rng(2026)
        m = Monitor()
        j = round(0.6 / RANGES[1])
        for i in range(650):
            phase = 1.5 * np.sin(2 * np.pi * 0.25 * i / FS) / MM_PER_RAD
            x = 2048 + 60 * np.cos(2 * np.pi * j * np.arange(512) / 512 + phase) + rng.normal(0, 3, 512)
            m.update(*decode(packet(i, x)))
        self.assertEqual(m.gaps, 0)  # includes one tick counter rollover
        self.assertEqual(quality(m.result), "periodic")
        self.assertAlmostEqual(m.result["br_bpm"], 15, delta=0.5)
        self.assertAlmostEqual(m.result["br_range_m"], 0.6, delta=0.06)
        m.update(*decode(packet(652, x)))
        self.assertIsNone(m.result)
        self.assertEqual(m.lost, 2)
        self.assertEqual(m.update(653, m.ticks + 8000000, np.zeros(512)), "clipped")

    def test_static(self):
        m = Monitor()
        rng = np.random.default_rng(7)
        x = 2048 + 90 * np.cos(2 * np.pi * 24 * np.arange(512) / 512)
        for i in range(400):
            m.update(*decode(packet(i, x + rng.normal(0, 5, 512))))
            self.assertNotEqual(quality(m.result), "periodic")


if __name__ == "__main__":
    unittest.main()
