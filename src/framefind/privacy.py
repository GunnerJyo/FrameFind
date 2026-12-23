"""Review policy and full-resolution, orientation-correct redaction."""

from dataclasses import dataclass, field
from typing import Literal

from PIL import Image, ImageFilter

from .photos import Box, Photo

METHODS = ("Gaussian blur", "Pixelation", "Solid colour")


@dataclass(frozen=True)
class Options:
    method: Literal["Gaussian blur", "Pixelation", "Solid colour"] = "Gaussian blur"
    strength: int = 75
    padding: int = 24
    strip: bool = True
    color: str = "#151518"

    def __post_init__(self):
        if (
            self.method not in METHODS
            or not 1 <= self.strength <= 100
            or not 0 <= self.padding <= 100
        ):
            raise ValueError("Invalid mask settings")


@dataclass
class Review:
    keep: int
    confirmed: bool = False
    extra: list[Box] = field(default_factory=list)
    edits: dict[int, Box] = field(default_factory=dict)

    def requires_confirmation(self, photo: Photo, threshold: float) -> bool:
        return not self.confirmed and (photo.ambiguous(threshold) or self.keep != photo.target)

    def validate(self, photo: Photo, threshold: float):
        if (
            photo.error
            or len(photo.boxes) != len(photo.scores)
            or not 0 <= self.keep < len(photo.boxes)
            or self.requires_confirmation(photo, threshold)
        ):
            raise ValueError("Check the target face before exporting")


def boxes(photo: Photo, review: Review, padding: int, size: tuple[int, int]) -> list[Box]:
    result = []
    for i, original in enumerate(photo.boxes):
        if i == review.keep:
            continue
        x, y, r, b = original
        dx, dy = round((r - x) * padding / 100), round((b - y) * padding / 100)
        # A manual adjustment can extend an automatic mask, never expose its core.
        a, c, d, e = review.edits.get(i, (x - dx, y - dy, r + dx, b + dy))
        result.append((min(a, x), min(c, y), max(d, r), max(e, b)))
    result.extend(review.extra)
    clipped = [(max(0, x), max(0, y), min(size[0], r), min(size[1], b)) for x, y, r, b in result]
    if any(x >= r or y >= b for x, y, r, b in clipped):
        raise ValueError("Invalid mask. Search again.")
    return clipped


def masked(image: Image.Image, regions: list[Box], options: Options) -> Image.Image:
    # Never carry EXIF thumbnails, XMP, comments, profiles or secondary frames forward.
    out = Image.new("RGB", image.size)
    out.paste(image)
    for box in regions:
        x, y, r, b = box
        w, h = r - x, b - y
        if options.method == "Solid colour":
            out.paste(options.color, box)
            continue
        crop = out.crop(box)
        strength = options.strength / 100
        if options.method == "Gaussian blur":
            crop = crop.filter(
                ImageFilter.GaussianBlur(max(2, min(w, h) * (0.045 + 0.24 * strength)))
            )
        else:
            block = max(2, round(min(w, h) * (0.05 + 0.29 * strength)))
            crop = crop.resize((max(1, w // block), max(1, h // block)), Image.Resampling.BOX)
            crop = crop.resize((w, h), Image.Resampling.NEAREST)
        out.paste(crop, box)
    return out


def safe_exif(image: Image.Image) -> bytes:
    source = image.getexif()
    clean = Image.Exif()
    # Optical device make/model and image timestamp only. No offsets or nested IFDs.
    for tag in (271, 272, 306):
        value = source.get(tag)
        if isinstance(value, str) and len(value) <= 128:
            clean[tag] = value
    return clean.tobytes() if clean else b""
