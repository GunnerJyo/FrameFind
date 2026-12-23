"""One engine per search worker. OpenCV objects have mutable input state."""

import logging
import os
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from .photos import Box, decode, read_bytes
from .resources import MODELS, SFACE, YUNET, verify_models

LOG = logging.getLogger(__name__)
VERSION = "yunet23-1280-070-sface21-v2"
DIMENSION = 128


@dataclass(slots=True)
class Faces:
    boxes: tuple[Box, ...]
    vectors: np.ndarray

    def compare(self, references: np.ndarray) -> tuple[float, ...]:
        if references.ndim != 2 or not len(references) or references.shape[1] != DIMENSION:
            raise ValueError("Select at least one face")
        scores = (self.vectors @ references.T).max(axis=1)
        return tuple(map(float, np.clip(scores, -1, 1)))


@dataclass(slots=True)
class Reference:
    crop: Image.Image
    vector: np.ndarray
    name: str


def unit(raw: np.ndarray) -> np.ndarray:
    vector = np.asarray(raw, dtype=np.float32).reshape(DIMENSION)
    norm = np.linalg.norm(vector)
    if not np.isfinite(norm) or norm < 1e-8:
        raise ValueError("Invalid face embedding")
    return vector / norm


def cuda_session():
    try:
        import onnxruntime as ort
    except (ImportError, OSError):
        return None
    if "CUDAExecutionProvider" not in ort.get_available_providers():
        return None
    if hasattr(ort, "preload_dlls"):
        ort.preload_dlls()
    options = ort.SessionOptions()
    options.log_severity_level = 3
    session = ort.InferenceSession(
        str(MODELS / SFACE),
        sess_options=options,
        providers=["CUDAExecutionProvider", "CPUExecutionProvider"],
    )
    return session if "CUDAExecutionProvider" in session.get_providers() else None


class Engine:
    def __init__(self, auto: bool = True):
        verify_models()
        cv2.setNumThreads(min(6, max(1, (os.cpu_count() or 2) // 2)))
        self.detector = cv2.FaceDetectorYN.create(str(MODELS / YUNET), "", (320, 320), 0.70, 0.3)
        self.encoder = cv2.FaceRecognizerSF.create(str(MODELS / SFACE), "")
        self.session = None
        if auto:
            try:
                self.session = cuda_session()
                if self.session is not None:
                    # Check preprocessing parity before accepting an optional provider.
                    probe = np.random.default_rng(42).integers(
                        0, 256, (112, 112, 3), dtype=np.uint8
                    )
                    if self.embed(probe) @ unit(self.encoder.feature(probe)) < 0.995:
                        raise ValueError("Provider mismatch")
            except Exception:
                LOG.warning("cuda_initialization_failed")
                self.session = None

    @property
    def backend(self) -> str:
        return "CUDA · SFace" if self.session is not None else "CPU · OpenCV"

    def embed(self, aligned: np.ndarray) -> np.ndarray:
        if self.session is not None:
            try:
                tensor = cv2.dnn.blobFromImage(aligned, swapRB=True)
                name = self.session.get_inputs()[0].name
                return unit(self.session.run(None, {name: tensor})[0])
            except Exception:
                LOG.warning("cuda_inference_failed")
                self.session = None
        return unit(self.encoder.feature(aligned))

    def detect(self, image: Image.Image) -> Faces:
        w, h = image.size
        scale = min(1.0, 1280 / max(w, h))
        small = (
            image.resize((max(1, round(w * scale)), max(1, round(h * scale))))
            if scale < 1
            else image
        )
        bgr = cv2.cvtColor(np.asarray(small), cv2.COLOR_RGB2BGR)
        self.detector.setInputSize(small.size)
        _, detections = self.detector.detect(bgr)
        boxes, vectors = [], []
        if detections is not None:
            for face in detections:
                x, y, width, height = map(float, face[:4])
                x1, y1 = max(0, int(x / scale)), max(0, int(y / scale))
                x2 = min(w, int(np.ceil((x + width) / scale)))
                y2 = min(h, int(np.ceil((y + height) / scale)))
                if x2 <= x1 or y2 <= y1:
                    raise ValueError("Invalid detection")
                aligned = self.encoder.alignCrop(bgr, face)
                vectors.append(self.embed(aligned))
                boxes.append((x1, y1, x2, y2))
        return Faces(tuple(boxes), np.asarray(vectors, dtype=np.float32).reshape(-1, DIMENSION))

    def references(self, path: Path) -> list[Reference]:
        image = decode(read_bytes(path)[0])
        faces = self.detect(image)
        choices = []
        for (x, y, r, b), vector in zip(faces.boxes, faces.vectors, strict=True):
            cx, cy = (x + r) // 2, (y + b) // 2
            d = int(max(r - x, b - y) * 0.70)
            crop = image.crop(
                (
                    max(0, cx - d),
                    max(0, cy - d),
                    min(image.width, cx + d),
                    min(image.height, cy + d),
                )
            )
            crop.thumbnail((192, 192), Image.Resampling.LANCZOS)
            choices.append(Reference(crop, vector.copy(), path.name))
        return choices
