"""Copy immutable snapshots into exclusively created output files."""

import logging
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from time import monotonic

from .photos import Photo, decode, read_bytes
from .privacy import Options, Review, boxes, masked, safe_exif
from .scan import Control

LOG = logging.getLogger(__name__)


@contextmanager
def exclusive(folder: Path, stem: str, suffix: str):
    number = 1
    while True:
        name = stem if number == 1 else f"{stem} ({number})"
        candidate = folder / (name + suffix)
        try:
            stream = candidate.open("xb")
        except FileExistsError:
            number += 1
            continue
        break
    try:
        with stream:
            yield stream
    except BaseException:
        candidate.unlink(missing_ok=True)
        raise


@dataclass
class Summary:
    written: int = 0
    failures: list[str] = field(default_factory=list)


def write_one(
    photo: Photo, folder: Path, review: Review | None, options: Options | None, threshold: float
) -> None:
    if not photo.scores or not photo.digest or photo.error:
        raise ValueError("Face analysis incomplete")
    data, _ = read_bytes(photo.path, photo.digest)
    if options is None:
        with exclusive(folder, photo.path.stem, photo.path.suffix) as f:
            f.write(data)
        return
    if review is None:
        raise ValueError("Missing review decision")
    review.validate(photo, threshold)
    image = decode(data)
    regions = boxes(photo, review, options.padding, image.size)
    result = masked(image, regions, options)
    with exclusive(folder, photo.path.stem + "-private", ".png") as f:
        result.save(
            f, format="PNG", compress_level=3, exif=b"" if options.strip else safe_exif(image)
        )


def export_batch(
    photos: list[Photo],
    folder: Path,
    reviews: dict[Path, Review],
    options: Options | None,
    threshold: float,
    control: Control,
    report: Callable[[int], None],
) -> Summary:
    if options is not None:
        for p in photos:
            reviews[p.path].validate(p, threshold)
    folder.mkdir(parents=True, exist_ok=True)
    summary = Summary()
    last = monotonic()
    for i, photo in enumerate(photos, 1):
        if not control.proceed():
            break
        try:
            write_one(photo, folder, reviews.get(photo.path), options, threshold)
            summary.written += 1
        except Exception as exc:
            LOG.warning("export_failed type=%s", type(exc).__name__)
            summary.failures.append(f"{photo.path.name} — {exc}")
        if monotonic() - last > 0.1 or i == len(photos):
            report(i)
            last = monotonic()
    return summary
