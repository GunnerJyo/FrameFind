"""Explicit build/setup step. The desktop app never imports this script."""

import shutil
import sys
import tempfile
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from framefind.resources import DIGESTS, MODELS, REVISION, verified


def main() -> None:
    MODELS.mkdir(exist_ok=True)
    for name, digest in DIGESTS.items():
        dest = MODELS / name
        if not verified(dest, digest):
            group = name.rsplit("_", 1)[0]
            url = f"https://media.githubusercontent.com/media/opencv/opencv_zoo/{REVISION}/models/{group}/{name}"
            print(f"Fetching {name} from OpenCV Zoo")
            with tempfile.NamedTemporaryFile(dir=MODELS, suffix=".part", delete=False) as stream:
                part = Path(stream.name)
            try:
                with urllib.request.urlopen(url, timeout=90) as response, part.open("wb") as out:
                    shutil.copyfileobj(response, out)
                if not verified(part, digest):
                    raise RuntimeError(f"Checksum mismatch for {name}")
                part.replace(dest)
            finally:
                part.unlink(missing_ok=True)
        print(f"Verified {name}  {digest}")


if __name__ == "__main__":
    main()
