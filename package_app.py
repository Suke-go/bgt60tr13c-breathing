"""Build the native desktop ZIP, then verify the packaged binary on this OS."""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from csk_radar.tools import target

name = "BGT60-Breathing"
arch = target()
mac = sys.platform == "darwin"
out = Path("dist")
subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed",
                "--onedir", "--name", name, "--osx-bundle-identifier", "io.github.suke-go.bgt60breathing",
                "--collect-data", "csk_radar", "--exclude-module", "matplotlib", "--exclude-module", "scipy",
                "--hidden-import", "serial.tools.list_ports_osx" if mac else "serial.tools.list_ports_windows",
                "launcher.py"], check=True)
asset = out / f"{name}-{arch}.zip"
if mac:
    bundle = out / (name + ".app")
    subprocess.run(["codesign", "--verify", "--deep", "--strict", bundle], check=True)
    subprocess.run(["ditto", "-c", "-k", "--keepParent", bundle, asset], check=True)
else:
    shutil.make_archive(str(asset.with_suffix("")), "zip", root_dir=out, base_dir=name)

with tempfile.TemporaryDirectory() as d:
    root = Path(d)
    if mac:
        subprocess.run(["ditto", "-x", "-k", asset, root], check=True)
        exe = root / (name + ".app") / "Contents/MacOS" / name
    else:
        shutil.unpack_archive(asset, root)
        exe = root / name / (name + ".exe")
    env = {**os.environ, "CSK_WORK": str(root / "tools")}
    result = subprocess.run([exe, "--smoke", "--tools"], cwd=root, env=env, timeout=320)
    if result.returncode and (root / "smoke-error.log").is_file():
        print((root / "smoke-error.log").read_text(encoding="utf8"))
    result.check_returncode()
    if not (root / "tools/capture.bin").exists():
        raise RuntimeError("Hardware tool check skipped")
print(asset, "passed")
