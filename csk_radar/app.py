"""Record live motion locally, or run an explicitly labelled synthetic demo."""
import argparse
import csv
import json
import math
from contextlib import nullcontext
from datetime import datetime
from pathlib import Path

import numpy as np

from .core import FS, MIN_M, MAX_M, RANGES, Monitor
from .stream import demo_frames, devices, open_radar


def draw(axes, m, title):
    ax, distance = axes
    distance.clear()
    distance.set(xlim=(0.2, 1.6), ylim=(-5, 55), xlabel="Distance (m)", ylabel="Echo (dB)")
    distance.axvspan(MIN_M, MAX_M, color="#14766c", alpha=0.08)
    distance.axhline(16, color="#718096", lw=1, ls="--")
    if m.frames:
        amp = np.abs(np.array(list(m.frames)[-12:])).mean(axis=0)
        floor = max(np.percentile(amp[RANGES >= MIN_M], 20), 1e-9)
        distance.plot(RANGES, 20 * np.log10(np.maximum(amp, 1e-9) / floor), color="#324f79")
    if m.result and m.result["br_range_m"] is not None:
        distance.axvline(m.result["br_range_m"], color="#14766c")
    ax.clear()
    ax.set(xlim=(-30, 0), xlabel="Time (s)", ylabel="Displacement (mm)", title=title)
    ax.grid(alpha=0.2)
    if m.result and m.result["br_range_m"] is not None:
        y = m.result["wave"][-round(FS * 30):]
        t = (np.arange(len(y)) - len(y) + 1) / FS
        bound = max(0.5, float(np.max(np.abs(y))) * 1.1)
        ax.set_ylim(-bound, bound)
        ax.plot(t, y, color="#14766c", lw=2)
        ax.fill_between(t, 0, 1, where=m.result["shifting"][-len(y):],
                        transform=ax.get_xaxis_transform(), color="#e58535", alpha=0.2)
    else:
        ax.text(0.5, 0.5, "Aim the sensor at your chest from 40-70 cm away.\nKeep still for 30 seconds.",
                transform=ax.transAxes, ha="center", va="center", color="#324f79")

def record(stream, output, *, demo, seconds, plot, update=None, stop=None):
    m = Monitor()
    if plot:
        import matplotlib.pyplot as plt
        plt.ion()
        fig, axes = plt.subplots(2, 1, figsize=(10, 6), height_ratios=(2, 1), layout="constrained")
        fig.canvas.manager.set_window_title("BGT60TR13C | " + ("DEMO" if demo else "Live"))
        plt.show(block=False)
    output.mkdir(parents=True)
    print(output.resolve(), flush=True)
    total = bad = 0
    source = "demo" if demo else "BGT60TR13C"
    metadata = {"source": source, "frameHz": FS, "frame": "CSK1, 512 ADC values averaged over 8 chirps",
                "clock": "synthetic timeline" if demo else "host receive time, unix milliseconds"}
    (output / "meta.json").write_text(json.dumps(metadata, indent=2), encoding="utf8")
    with (output / "frames.bin").open("wb") as raw, \
            (output / "times.csv").open("w", newline="") as times, \
            (output / "estimates.csv").open("w", newline="") as out:
        rows, stamps = csv.writer(out), csv.writer(times)
        rows.writerow(["rx_ms", "seq", "ticks", "status", "range_m", "span_mm",
                       "regularity", "movement", "bpm", "period_s", "cycles_in_window"])
        stamps.writerow(["seq", "ticks", "rx_ms", "crc_errors"])
        try:
            for f in stream:
                if stop is not None and stop.is_set():
                    break
                if plot:
                    fig.canvas.flush_events()
                    if not plt.fignum_exists(fig.number):
                        break
                if not total:
                    start = f.rx_ms
                elapsed = (f.rx_ms - start) / 1000
                if seconds and elapsed >= seconds:
                    break
                bad = f.crc_errors
                total += 1
                raw.write(f.packet)
                stamps.writerow([f.seq, f.ticks, f"{f.rx_ms:.3f}", bad])
                state = m.update(f.seq, f.ticks, f.adc)
                if not state:
                    continue
                result = m.result or {}
                rate = state == "periodic"
                distance = result.get("br_range_m")
                msg = f"{source}   {elapsed:5.1f}s   {state}"
                if distance is not None:
                    msg += f"   {distance:.2f} m   {result['br_span_mm']:.2f} mm   q={result['br_q']:.2f}"
                if rate:
                    msg += f"   {result['br_bpm']:.1f} breaths/min"
                rows.writerow([f"{f.rx_ms:.3f}", f.seq, f.ticks, state, distance, result.get("br_span_mm"),
                               result.get("br_q"), result.get("br_moving_now"),
                               result.get("br_bpm") if rate else None,
                               result.get("br_period_s") if rate else None, len(result.get("breaths", []))])
                for file in (out, raw, times):
                    file.flush()
                print(msg, flush=True)
                if update is not None:
                    update(elapsed, state, result, total, m.lost, bad)
                if plot:
                    draw(axes, m, msg)
                    fig.canvas.draw_idle()
        except KeyboardInterrupt:
            pass
        finally:
            print(f"{total} frames, CRC errors={bad}, missing={m.lost}, gaps={m.gaps}")
            if plot and total and plt.fignum_exists(fig.number):
                fig.savefig(output / "signal.png", dpi=120)
                plt.close(fig)
    return total, m.lost, bad


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--list", action="store_true", help="List KitProg3 ports")
    mode.add_argument("--demo", action="store_true", help="Synthetic 15 cycles/min, no hardware access")
    mode.add_argument("--load", action="store_true", help="Reset the kit and run the capture code in SRAM")
    mode.add_argument("--attach", action="store_true", help="Connect to an existing CSK1 stream")
    cli.add_argument("--plot", action="store_true", help="Show the live displacement and range profile")
    cli.add_argument("--port", help="KitProg3 UART, e.g. COM12")
    cli.add_argument("--seconds", type=float, default=0, help="0 means until stopped")
    cli.add_argument("--output", type=Path, default=Path("recordings"))
    args = cli.parse_args()
    if args.list:
        ports = devices()
        for p in ports:
            print(p.device, p.description)
        if not ports:
            print("No KitProg3 found.")
        return
    if not math.isfinite(args.seconds) or args.seconds < 0:
        cli.error("Use non-negative --seconds")
    if args.demo and not args.plot and not args.seconds:
        args.seconds = 30
    prefix = "demo" if args.demo else "live"
    output = args.output / (prefix + "_" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    source = (nullcontext(demo_frames(realtime=args.plot)) if args.demo
              else open_radar(args.port, load=args.load))
    with source as stream:
        record(stream, output, demo=args.demo, seconds=args.seconds, plot=args.plot)
