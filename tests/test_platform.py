import unittest
from types import SimpleNamespace
from unittest.mock import patch

from csk_radar import stream, tools


class Platforms(unittest.TestCase):
    def test_probe_packages(self):
        for os, cpu, tag in (("darwin", "arm64", "macos-arm64"),
                             ("darwin", "x86_64", "macos-x64"),
                             ("win32", "AMD64", "windows-x64")):
            with self.subTest(tag=tag), patch.object(tools.sys, "platform", os), \
                    patch.object(tools.platform, "machine", return_value=cpu):
                self.assertEqual(tools.target(), tag)
                self.assertIn(tag, tools.OCD)

    def test_kitprog_ports(self):
        ports = [SimpleNamespace(device=device, vid=0x04b4, pid=pid) for device, pid in (
            ("/dev/tty.usbmodem01", 0xf155), ("/dev/cu.usbmodem01", 0xf155 - 65536),
            ("COM9", 0xf155), ("/dev/cu.other", None), ("COM8", 0x0001))]
        with patch.object(stream, "comports", return_value=ports):
            self.assertEqual(stream.devices(), ports[1:3])

    def test_load_files(self):
        self.assertTrue(0 < (tools.DATA / "capture.img").stat().st_size <= 4096)
        self.assertIn("verify_image capture.bin", (tools.DATA / "load.tcl").read_text())
