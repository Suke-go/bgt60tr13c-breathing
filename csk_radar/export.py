"""Export one continuous CSK recording at a fixed range (offline, requires scipy)."""
import argparse
import csv
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfiltfilt

from .core import FS, MM_PER_RAD, RANGES, SIZE, Parser, decode, spectrum


def export(folder, distance):
    data = (folder / "frames.bin").read_bytes()
    parser = Parser()
    frames = [decode(f) for f in parser.feed(data)]
    if parser.bad or len(frames) * SIZE != len(data) or len(frames) < 10 * FS:
        raise ValueError("Use a complete recording of at least ten seconds")
    seq, ticks, adc = map(np.asarray, zip(*frames))
    # Desktop recordings carry a separate receive timestamp on the same
    # clock as the primary radar and typing session. Preserve it verbatim.
    times = folder / "times.csv"
    rx = [""] * len(seq)
    if times.exists():
        with times.open(newline="") as stream:
            rows = list(csv.DictReader(stream))
        if len(rows) != len(seq) or any(
                (int(row["seq"]), int(row["ticks"])) != (n, tick)
                for row, n, tick in zip(rows, seq, ticks)):
            raise ValueError("times.csv does not match frames.bin")
        rx = [row["rx_ms"] for row in rows]
    if np.any(np.diff(seq.astype("uint32")) != 1) or np.any(
            np.abs(np.diff(ticks.astype("uint32")).astype(float) * FS / 1e8 - 1) > 0.25):
        raise ValueError("Missing frames or time discontinuity. Split the recording first.")
    if not 0 < distance < RANGES[-1]:
        raise ValueError("Distance outside range")
    i = int(np.argmin(abs(RANGES - distance)))
    z = np.array([spectrum(x)[i] for x in adc])
    phase = np.unwrap(np.angle(z))
    mm = (phase - phase[0]) * MM_PER_RAD
    t = np.arange(len(seq)) / FS

    def band(low, high):
        sos = butter(3, [low, high], btype="bandpass", fs=FS, output="sos")
        return sosfiltfilt(sos, mm)

    slow, fast = band(0.1, 0.55), band(0.8, 2.5)
    with (folder / "adc_mean8.csv").open("w", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(["seq", "ticks", "time_s", *[f"adc_{j}" for j in range(adc.shape[1])]])
        for n, tick, ts, x in zip(seq, ticks, t, adc):
            writer.writerow([n, tick, f"{ts:.7f}", *x])
    with (folder / f"waves_bin{i}.csv").open("w", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(["seq", "ticks", "time_s", "range_m", "fft_real", "fft_imag", "phase_unwrapped_rad",
                         "relative_mm", "resp_band_0.1_0.55Hz_mm", "unverified_0.8_2.5Hz_mm", "rx_ms"])
        writer.writerows(zip(seq, ticks, t, np.full(len(t), RANGES[i]), z.real, z.imag, phase, mm, slow, fast, rx))
    return i, t, mm, slow, fast


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("--distance", type=float, required=True, help="Fixed distance, metres")
    args = cli.parse_args()
    i, t, *_ = export(args.folder, args.distance)
    print(f"{len(t)} frames, bin {i} at {RANGES[i]:.3f} m")


if __name__ == "__main__":
    main()
