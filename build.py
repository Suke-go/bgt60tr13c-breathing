"""Prepare tools. Optionally rebuild the standalone Cortex-M4 code with Arm GNU."""
import argparse
import subprocess
from pathlib import Path

from csk_radar.tools import check

if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--recompile", action="store_true", help="Requires arm-none-eabi-gcc and objcopy on PATH")
    args = cli.parse_args()
    root = Path(__file__).resolve().parent
    if args.recompile:
        (root / ".work").mkdir(exist_ok=True)
        subprocess.run(["arm-none-eabi-gcc", "-mthumb", "-mcpu=cortex-m4", "-ffreestanding",
                        "-nostdlib", "-Os", "-Wall", "-Wextra", "-T", "firmware/sram.ld",
                        "firmware/capture.c", "-o", ".work/template.elf"], cwd=root, check=True)
        subprocess.run(["arm-none-eabi-objcopy", "-O", "binary", ".work/template.elf",
                        "csk_radar/data/capture.img"], cwd=root, check=True)
    check()
