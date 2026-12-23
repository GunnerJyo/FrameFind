"""Immutable release inputs. No network access in the application."""

import hashlib
import sys
from pathlib import Path

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
MODELS = ROOT / "models"
REVISION = "48b10fa505aeb51fbd127fc60a5c660040e823b7"
YUNET = "face_detection_yunet_2023mar.onnx"
SFACE = "face_recognition_sface_2021dec.onnx"
DIGESTS = {
    YUNET: "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
    SFACE: "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79",
}


def verified(path: Path, expected: str) -> bool:
    if not path.is_file():
        return False
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == expected


def verify_models() -> None:
    for name, expected in DIGESTS.items():
        if not verified(MODELS / name, expected):
            raise RuntimeError(
                f"{name} is missing or damaged. Reinstall FrameFind or run scripts/fetch_models.py."
            )
