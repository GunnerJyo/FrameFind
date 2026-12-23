"""Local image decoding shared by recognition, previews and export."""

from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageOps

FORMATS = {".png", ".jpg", ".jpeg", ".tiff", ".tif", ".webp", ".bmp"}
CODECS = ["JPEG", "PNG", "WEBP", "BMP", "TIFF"]
try:
    from pillow_heif import register_heif_opener
except (ImportError, OSError):
    pass
else:
    register_heif_opener(thumbnails=False)
    FORMATS.update({".heif", ".heic"})
    CODECS.append("HEIF")

MAX_FILE = 256 * 1024 * 1024
MAX_PIXELS = 64_000_000
type Box = tuple[int, int, int, int]


@dataclass(frozen=True, slots=True)
class Photo:
    path: Path
    digest: str
    boxes: tuple[Box, ...]
    scores: tuple[float, ...]
    error: str = ""

    @property
    def target(self) -> int:
        return max(range(len(self.scores)), key=self.scores.__getitem__)

    @property
    def score(self) -> float:
        return max(self.scores, default=-1.0)

    def ambiguous(self, threshold: float) -> bool:
        if self.error or not self.scores or self.score < max(0.40, threshold):
            return True
        best, target = self.score, self.target
        return any(
            i != target and (score >= threshold or best - score < 0.06)
            for i, score in enumerate(self.scores)
        )

    def category(self, threshold: float) -> str:
        if self.error or not self.scores:
            return "Skipped"
        if self.score < threshold - 0.10 - 1e-7:
            return "Other"
        return "Review" if self.ambiguous(threshold) else "Matches"


def read_bytes(path: Path, expected: str | None = None) -> tuple[bytes, str]:
    size = path.stat().st_size
    if size > MAX_FILE:
        raise ValueError("File exceeds 256 MiB")
    with path.open("rb") as f:
        data = f.read(size + 1)
    if len(data) != size:
        raise ValueError("File changed while reading")
    digest = sha256(data).hexdigest()
    if expected is not None and digest != expected:
        raise ValueError("Photo changed since the scan. Search again.")
    return data, digest


def decode(data: bytes, edge: int = 0) -> Image.Image:
    with Image.open(BytesIO(data), formats=CODECS) as image:
        if image.width * image.height > MAX_PIXELS:
            raise ValueError("Image exceeds 64 megapixels")
        if edge:
            image.draft("RGB", (edge, edge))
            image.thumbnail((edge, edge), Image.Resampling.LANCZOS)
        ImageOps.exif_transpose(image, in_place=True)
        if image.has_transparency_data:
            rgba = image.convert("RGBA")
            flat = Image.new("RGB", image.size, "white")
            flat.paste(rgba, mask=rgba.getchannel("A"))
            return flat
        return image.convert("RGB")


def load(photo: Photo, edge: int = 0) -> Image.Image:
    return decode(read_bytes(photo.path, photo.digest)[0], edge)
