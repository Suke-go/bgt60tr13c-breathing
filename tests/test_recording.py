import csv
import json
import tempfile
import unittest
from itertools import islice
from pathlib import Path
from unittest.mock import patch

import numpy as np

from csk_radar import Parser, decode, demo_frames, open_radar
from csk_radar.app import record
from csk_radar.export import export


class TestRecording(unittest.TestCase):
    def test_demo_recording_and_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "test"
            record(demo_frames(), root, demo=True, seconds=30, plot=False)
            self.assertEqual(json.loads((root / "meta.json").read_text())["source"], "demo")
            parsed = list(Parser().feed((root / "frames.bin").read_bytes()))
            self.assertEqual(len(parsed), 375)
            np.testing.assert_array_equal(decode(parsed[0])[2], next(demo_frames()).adc)
            with (root / "estimates.csv").open() as f:
                self.assertAlmostEqual(float(list(csv.DictReader(f))[-1]["bpm"]), 15, delta=0.5)
            i, t, _, _, _ = export(root, 0.61)
            self.assertEqual(i, 22)
            self.assertEqual(len(t), len(parsed))
            with (root / "waves_bin22.csv").open() as f:
                self.assertTrue(all(row["rx_ms"] for row in csv.DictReader(f)))
            (root / "times.csv").write_text("seq,ticks,rx_ms\n")
            with self.assertRaisesRegex(ValueError, "times.csv"):
                export(root, 0.61)

    @patch("csk_radar.stream.devices")
    @patch("csk_radar.stream.serial.Serial")
    def test_stop_when_consumer_exits(self, serial, devices):
        devices.return_value = [type("Probe", (), {"device": "COM42"})()]
        port = serial.return_value.__enter__.return_value
        port.in_waiting = 782
        port.read.side_effect = [f.packet for f in islice(demo_frames(), 3)]
        with open_radar("COM42") as stream:
            self.assertEqual(next(stream).seq, 0)
        self.assertEqual([c.args[0] for c in port.write.call_args_list], [b"+", b"q"])

    @patch("csk_radar.stream.devices", return_value=[object(), object()])
    def test_ambiguous_device(self, devices):
        with self.assertRaisesRegex(RuntimeError, "Select one"):
            with open_radar(load=True):
                self.fail("must not reset either probe")
