"""Create a deterministic file list and verify the Windows portable archive."""

import sys
from hashlib import file_digest
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from framefind import __version__
from framefind.resources import DIGESTS, ROOT, verified


def main():
    dist = ROOT / "dist"
    folder = dist / "FrameFind"
    if not (folder / "FrameFind.exe").is_file():
        raise FileNotFoundError("Build FrameFind.spec first")
    for name, expected in DIGESTS.items():
        if not verified(folder / "_internal" / "models" / name, expected):
            raise RuntimeError(f"Bad packaged model {name}")
    out = dist / f"FrameFind-v{__version__}-windows-x64.zip"
    inputs = sorted(p for p in folder.rglob("*") if p.is_file())
    for path in inputs:
        if any(
            term in path.name.lower()
            for term in ("x265", "onnxruntime", "nvidia", "pillow_heif", "opencv_videoio_ffmpeg")
        ):
            raise RuntimeError(f"Unexpected dependency {path.name}")
    with ZipFile(out, "w", ZIP_DEFLATED, compresslevel=6) as archive:
        for path in inputs:
            archive.write(path, path.relative_to(dist))
        archive.write(ROOT / "docs" / "quickstart.txt", "FrameFind/Start here.txt")
    with ZipFile(out) as archive:
        if archive.testzip():
            raise RuntimeError("Corrupt archive")
    with out.open("rb") as stream:
        digest = file_digest(stream, "sha256").hexdigest()
    Path(str(out) + ".sha256").write_text(f"{digest}  {out.name}\n", encoding="ascii")
    print(out.name, digest)


if __name__ == "__main__":
    main()
