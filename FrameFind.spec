# -*- mode: python ; coding: utf-8 -*-
from importlib.metadata import distribution
from pathlib import Path
import sys

root = Path(SPECPATH)
sys.path.insert(0, str(root / "src"))
from framefind.resources import verify_models, DIGESTS

verify_models()
data = [("assets","assets"),("licenses","licenses"),("LICENSE","."),
        ("THIRD_PARTY_NOTICES.md","."),("models/*-LICENSE.txt","models")]
data.extend((f"models/{name}", "models") for name in DIGESTS)
for name in ("numpy", "pillow", "opencv-python-headless", "pyinstaller"):
    package = distribution(name)
    for file in package.files:
        if ".dist-info" in str(file) and "license" in str(file).lower():
            dest = Path("licenses", name, *file.parts[1:-1])
            data.append((str(package.locate_file(file)),dest.as_posix()))

a = Analysis(["src/framefind/main.py"], pathex=["src"], binaries=[], datas=data,
             hiddenimports=["PIL.ImageQt","PySide6.QtSvg"], hookspath=[],
             excludes=["onnxruntime","nvidia","pillow_heif","pytest","tkinter","PySide6.QtTest"],
             noarchive=False)
# Still images only. Do not ship OpenCV's optional video backend.
a.binaries = [entry for entry in a.binaries if "opencv_videoio_ffmpeg" not in entry[0].lower()]
a.datas = [entry for entry in a.datas if "opencv_videoio_ffmpeg" not in entry[0].lower()]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="FrameFind", debug=False,
          strip=False, upx=False, console=False, icon="assets/framefind.ico")
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="FrameFind")
