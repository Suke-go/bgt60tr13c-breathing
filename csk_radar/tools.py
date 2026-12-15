"""Install vendor tools on first use, without changing the system PATH."""
import hashlib
import os
import platform
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

DATA = Path(__file__).resolve().parent / "data"
REV = "116652ddad8aee1f2e5e890ccaa216dde7065583"
SAMPLE = "mtb-example-ce241721-xensiv-60ghz-static-distance"
PROFILE_SHA = "99ad90e2c33f20ffb36e6e2d26e9ba2535233ab1558edba945085f7e312ed904"
OCD = {
    "windows-x64": ("5.20.0.5177-windows", "a06cec6a859faccceb133a947ae3aacde6427d758ab3168a37fb61da912fbc94"),
    "macos-arm64": ("5.20.0.5177-macos-arm64", "f23ca4ee28594265fd69d5dbf24462b0b2fbb79d792c6798b49979727e3bd655"),
    "macos-x64": ("5.12.0.4170-macos", "aae60036757c251dba1993d3ae1ec361e109800f62aeaccaa627a9bee85b421f"),
}
HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def target():
    cpu = platform.machine().lower()
    if sys.platform == "win32" and cpu in ("x86_64", "amd64"):
        return "windows-x64"
    if sys.platform == "darwin" and cpu in ("arm64", "x86_64"):
        return "macos-" + ("arm64" if cpu == "arm64" else "x64")
    raise RuntimeError(f"Unsupported probe platform: {sys.platform} {cpu}")


def cache_dir():
    if "CSK_WORK" in os.environ:
        return Path(os.environ["CSK_WORK"]).expanduser().resolve()
    base = (Path.home() / "Library/Application Support" if sys.platform == "darwin"
            else Path(os.environ.get("LOCALAPPDATA", Path.home())))
    return base / "BGT60 Breathing" / target() / "0.2"


def download(path, url, sha):
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != sha:
        curl = (Path(os.environ["SystemRoot"]) / "System32/curl.exe"
                if sys.platform == "win32" else Path("/usr/bin/curl"))
        with tempfile.TemporaryDirectory(dir=path.parent) as d:
            temp = Path(d) / "archive.zip"
            result = subprocess.run([curl, "-q", "-fsSL", "--retry", "2", "--max-time", "60",
                                     "--proto", "=https", "-o", temp, url],
                                    capture_output=True, creationflags=HIDDEN, timeout=200)
            if result.returncode:
                raise RuntimeError(result.stderr.decode(errors="replace") or "Download failed")
            if hashlib.sha256(temp.read_bytes()).hexdigest() != sha:
                raise RuntimeError(f"SHA256 mismatch: {path.name}")
            temp.replace(path)
    return path


def executable(work):
    return work / "openocd/bin" / ("openocd.exe" if sys.platform == "win32" else "openocd")


def prepare(work=None):
    """Fetch only pinned, hash-checked archives. Does not touch the device."""
    work = Path(work).resolve() if work else cache_dir()
    work.mkdir(parents=True, exist_ok=True)
    version, digest = OCD[target()]
    release = version.rsplit(".", 1)[0]
    archive = download(work / "ocd.zip",
                       f"https://github.com/Infineon/openocd/releases/download/release-v{release}/openocd-{version}.zip",
                       digest)
    marker = work / ".openocd"
    if not (marker.exists() and marker.read_text() == digest and executable(work).is_file()):
        with ZipFile(archive) as z:
            for item in z.infolist():
                if item.filename.startswith(("openocd/bin/", "openocd/scripts/", "openocd/flm/",
                                             "openocd/props.json", "openocd/version.xml")):
                    z.extract(item, work)
        if sys.platform == "darwin":
            executable(work).chmod(0o755)
        marker.write_text(digest)

    sample = download(work / "pinned-example.zip",
                      f"https://codeload.github.com/Infineon/{SAMPLE}/zip/{REV}", PROFILE_SHA)
    with ZipFile(sample) as z:
        header = z.read(f"{SAMPLE}-{REV}/source/BGT60TR13C_RegisterList.h")
    table = header.split(b"register_list[] = {", 1)[1].split(b"};", 1)[0]
    words = [int(v, 16) for v in re.findall(rb"(0x[0-9a-fA-F]+)UL", table)]
    template = (DATA / "capture.img").read_bytes()
    if len(words) != 38 or not 0 < len(template) <= 4096:
        raise RuntimeError("Unexpected CSK firmware layout")
    # Only our executable code is shipped. Place the downloaded configuration
    # at 0x080e1000 in the local load image (see firmware/capture.c).
    image = template.ljust(4096, b"\0") + struct.pack("<38I", *words)
    with tempfile.TemporaryDirectory(dir=work) as d:
        tmp = Path(d) / "capture.bin"
        tmp.write_bytes(image)
        tmp.replace(work / "capture.bin")
    shutil.copyfile(DATA / "load.tcl", work / "load.tcl")
    return work


def command(work):
    return [executable(work), "-s", "openocd/scripts", "-f", "interface/kitprog3.cfg",
            "-f", "target/infineon/cy8cxxa.cfg"]


def check():
    work = prepare()
    # Parse both Tcl configurations without initializing or resetting a probe.
    subprocess.run([*command(work), "-c", "shutdown"], cwd=work, check=True, timeout=15,
                   creationflags=HIDDEN)
    print(target(), work)


if __name__ == "__main__":
    check()
