"""Packet decoding and streaming signal analysis, independent of serial I/O."""
import binascii
import struct
from collections import deque

import numpy as np

from .breathing import Breathing, SELECT_S

MAGIC = b"CSK1"
SIZE = 782
FS = 1 / 0.0800838  # Infineon static distance profile, mean of 8 chirps per frame
RANGES = np.arange(257) * 299792458 / (2 * (63499997000 - 58099999000))
MM_PER_RAD = 1000 * 299792458 / (4 * np.pi * 60799998000)
WINDOW = np.hanning(512)
MIN_M, MAX_M = 0.30, 1.25


class Parser:
    def __init__(self):
        self.buf = bytearray()
        self.bad = 0

    def feed(self, block):
        self.buf.extend(block)
        while True:
            start = self.buf.find(MAGIC)
            if start < 0:
                del self.buf[:-3]
                return
            del self.buf[:start]
            if len(self.buf) < SIZE:
                return
            data = bytes(self.buf[:SIZE])
            if binascii.crc_hqx(data[:-2], 0xffff) != int.from_bytes(data[-2:], "little"):
                self.bad += 1
                del self.buf[0]
                continue
            del self.buf[:SIZE]
            yield data


def decode(data):
    seq, ticks = struct.unpack_from("<II", data, 4)
    a, b, c = np.frombuffer(data[12:-2], np.uint8).reshape(-1, 3).astype(np.uint16).T
    x = np.column_stack((a * 16 + (b >> 4), (b & 15) * 256 + c)).ravel()
    return seq, ticks, x


def spectrum(x):
    return np.fft.rfft((x - x.mean()) * WINDOW)


def quality(result):
    if result is None:
        return "collecting"
    if result["br_range_m"] is None:
        return "no target"
    if result["br_moving_now"] > 0.1:
        return "motion"
    if result["br_span_mm"] < 0.3:
        return "weak motion"
    if (len(result["breaths"]) < 2 or result["breaths"][-1][0] > 12 or
            result["br_q"] < 0.45):
        return "uncertain"
    return "periodic"


class Monitor:
    def __init__(self):
        self.tracker = Breathing(FS, MM_PER_RAD, RANGES, MIN_M, MAX_M)
        self.frames = deque(maxlen=int(SELECT_S * FS))
        self.last = self.ticks = None
        self.new = self.lost = self.gaps = 0
        self.result = None

    def update(self, seq, ticks, x):
        clipped = np.mean((x == 0) | (x == 4095)) > 0.01
        if self.last is not None:
            step = (seq - self.last) & 0xffffffff
            dt = ((ticks - self.ticks) & 0xffffffff) / 100e6
            if 1 < step < 0x80000000:
                self.lost += step - 1
            if step != 1 or not 0.75 < dt * FS < 1.25:
                self.gaps += 1
                self.reset()
        self.last, self.ticks = seq, ticks
        if clipped:
            self.reset()
            return "clipped"
        self.frames.append(spectrum(x))
        self.new += 1
        if len(self.frames) >= round(10 * FS) and self.new >= round(FS):
            self.result = self.tracker.update(np.array(self.frames)[:, :, None], self.new)
            self.new = 0
            return quality(self.result)
        return "collecting" if self.result is None and self.new % round(FS) == 0 else None

    def reset(self):
        self.frames.clear()
        self.tracker.reset()
        self.result = None
        self.new = 0
