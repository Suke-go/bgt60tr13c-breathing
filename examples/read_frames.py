"""Use the installed acquisition package without opening the GUI."""
import argparse
from contextlib import nullcontext
from itertools import islice

from csk_radar import Monitor, demo_frames, open_radar

parser = argparse.ArgumentParser()
parser.add_argument("--port", help="Load the selected kit, e.g. COM12. Omit for synthetic frames.")
args = parser.parse_args()

monitor = Monitor()
source = open_radar(args.port, load=True) if args.port else nullcontext(demo_frames())
print("Live radar" if args.port else "Synthetic demo")
with source as frames:
    for frame in islice(frames, 375):
        # frame.adc contains 512 values. frame.rx_ms is the PC arrival time.
        state = monitor.update(frame.seq, frame.ticks, frame.adc)
        if state == "periodic":
            print(f"{frame.seq}: {monitor.result['br_bpm']:.1f} cycles/min")
        elif state:
            print(frame.seq, state)
