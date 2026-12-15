"""Serial and synthetic CSK1 frame sources. No GUI dependencies."""
import binascii
import re
import struct
import subprocess
import sys
import time
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from pathlib import Path
from queue import Full, Queue
from threading import Event, Thread

import numpy as np
import serial
from serial.tools.list_ports import comports

from .core import FS, MAGIC, MM_PER_RAD, SIZE, Parser, decode
from . import tools as runtime


@dataclass(frozen=True)
class Frame:
    seq: int
    ticks: int
    rx_ms: float
    adc: np.ndarray
    packet: bytes
    crc_errors: int = 0


def devices():
    """Return KitProg3 ports. VID/PID alone cannot identify the attached wing."""
    return [p for p in comports() if p.vid == 0x04b4 and p.pid is not None and
            (p.pid & 0xffff) == 0xf155 and not p.device.startswith("/dev/tty.")]


def _load(probe, tools):
    if not probe or not re.fullmatch("[0-9A-Fa-f]{8,64}", probe):
        raise RuntimeError("Cannot identify the KitProg3 serial number.")
    work = Path(tools).resolve() if tools else runtime.prepare()
    if not (work / "capture.bin").is_file() or not (work / "load.tcl").is_file():
        raise RuntimeError(f"Run python build.py first or set CSK_WORK. Missing tools in {work}")
    cmd = [*runtime.command(work), "-c", "adapter serial " + probe, "-f", "load.tcl"]
    result = subprocess.run(cmd, cwd=work, capture_output=True, timeout=15, creationflags=runtime.HIDDEN)
    if result.returncode:
        raise RuntimeError((result.stdout + result.stderr).decode(errors="replace"))


@contextmanager
def open_radar(port=None, *, load=False, tools=None):
    """Yield an iterator of Frame. load=True resets the selected board and runs code in RAM."""
    candidates = [p for p in devices() if not port or p.device.upper() == port.upper()]
    if len(candidates) != 1:
        raise RuntimeError("Select one KitProg3 with --port. Use python -m csk_radar --list.")
    device = candidates[0]
    # Claim the UART before any reset. An existing recording must not be interrupted.
    options = {"exclusive": True} if sys.platform == "darwin" else {}
    with serial.Serial(device.device, 115200, timeout=0.15, write_timeout=0.5, **options) as uart:
        if load:
            _load(device.serial_number, tools)
        uart.reset_input_buffer()
        parser = Parser()
        # Read and timestamp continuously, even while the GUI creates a
        # window or renders a frame. Never silently discard a full queue.
        pending = Queue(maxsize=256)
        stop = Event()
        errors = []

        def read_uart():
            last = time.monotonic()
            contact = None
            try:
                while not stop.is_set():
                    data = uart.read(max(1, min(uart.in_waiting, SIZE)))
                    for packet in parser.feed(data):
                        rx = time.time_ns() / 1e6
                        last = time.monotonic()
                        if contact is None or last - contact >= 1:
                            uart.write(b"+")
                            contact = last
                        seq, ticks, x = decode(packet)
                        pending.put_nowait(Frame(seq, ticks, rx, x, packet, parser.bad))
                    if time.monotonic() - last > 3:
                        raise RuntimeError("No CSK1 frames for 3 s. Check the wing and restart with --load.")
            except Full:
                errors.append(RuntimeError("Frame consumer fell more than 256 frames behind"))
            except Exception as error:
                errors.append(error)
            finally:
                if contact is not None and time.monotonic() - last < 2:
                    with suppress(OSError, serial.SerialException):
                        uart.write(b"q")
                        uart.flush()

        def frames():
            from queue import Empty
            while True:
                try:
                    yield pending.get(timeout=0.2)
                except Empty:
                    if not worker.is_alive() and pending.empty():
                        if errors:
                            raise errors[0]
                        return

        worker = Thread(target=read_uart, name="CSK-UART")
        worker.start()
        stream = frames()
        try:
            yield stream
        finally:
            stop.set()
            stream.close()
            worker.join()


def demo_frames(*, realtime=False):
    """Infinite deterministic 15 cycles/min, ~61 cm. No USB access."""
    rng = np.random.default_rng(17)
    start, epoch = time.monotonic(), time.time_ns() / 1e6
    k = np.arange(512)
    seq = 0
    while True:
        t = seq / FS
        if realtime:
            time.sleep(max(0, start + t - time.monotonic()))
        phase = 1.5 * np.sin(2 * np.pi * 0.25 * t) / MM_PER_RAD
        x = 2048 + 75 * np.cos(2 * np.pi * 22 * k / 512 + phase) + rng.normal(0, 4, len(k))
        adc = np.round(x).astype(np.uint16)
        a, b = adc.reshape(-1, 2).T
        ticks = round(t * 1e8) & 0xffffffff
        body = MAGIC + struct.pack("<II", seq, ticks) + np.column_stack(
            (a >> 4, (a << 4) | (b >> 8), b)).astype(np.uint8).tobytes()
        packet = body + struct.pack("<H", binascii.crc_hqx(body, 0xffff))
        yield Frame(seq, ticks, epoch + t * 1000, adc, packet)
        seq = (seq + 1) & 0xffffffff
