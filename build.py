"""Prepare the local Windows tools and compile the RAM-only capture program."""
import hashlib
import shutil
import subprocess
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
WORK = HERE / ".work"
REV = "116652ddad8aee1f2e5e890ccaa216dde7065583"
SAMPLE = "mtb-example-ce241721-xensiv-60ghz-static-distance"


def prepare(name, url, sha, prefixes):
    archive = WORK / name
    if not archive.exists():
        subprocess.run(["curl.exe", "-fsSL", "--retry", "2", "-o", name + ".part", url], cwd=WORK, check=True)
        archive.with_suffix(".zip.part").replace(archive)
    with archive.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != sha:
            raise RuntimeError(f"{archive}: unexpected SHA256, check the release before building")
    with ZipFile(archive) as z:
        for item in z.infolist():
            if item.filename.startswith(prefixes) and not (WORK / item.filename).exists():
                z.extract(item, WORK)


if __name__ == "__main__":
    WORK.mkdir(exist_ok=True)
    prepare("gcc.zip", "https://developer.arm.com/-/media/Files/downloads/gnu/14.3.rel1/binrel/"
            "arm-gnu-toolchain-14.3.rel1-mingw-w64-i686-arm-none-eabi.zip",
            "836ebe51fd71b6542dd7884c8fb2011192464b16c28e4b38fddc9350daba5ee8",
            ("bin/", "libexec/", "lib/gcc/arm-none-eabi/14.3.1/include/", "arm-none-eabi/bin/", "arm-none-eabi/include/"))
    prepare("ocd.zip", "https://github.com/Infineon/openocd/releases/download/release-v5.20.0/"
            "openocd-5.20.0.5177-windows.zip",
            "a06cec6a859faccceb133a947ae3aacde6427d758ab3168a37fb61da912fbc94", "openocd/")
    prepare("pinned-example.zip", f"https://codeload.github.com/Infineon/{SAMPLE}/zip/{REV}",
            "99ad90e2c33f20ffb36e6e2d26e9ba2535233ab1558edba945085f7e312ed904", SAMPLE + "-" + REV + "/")
    subprocess.run([WORK / "bin/arm-none-eabi-gcc.exe", "-mthumb", "-mcpu=cortex-m4", "-ffreestanding",
                    "-nostdlib", "-Os", "-Wall", "-Wextra", "-I", SAMPLE + "-" + REV + "/source", "-T", "../firmware/sram.ld",
                    "../firmware/capture.c", "-o", "capture.elf"], cwd=WORK, check=True)
    subprocess.run([WORK / "bin/arm-none-eabi-objcopy.exe", "-O", "binary", "capture.elf", "capture.bin"],
                   cwd=WORK, check=True)
    shutil.copy2(HERE / "firmware/load.tcl", WORK)
    print(WORK / "capture.bin")
