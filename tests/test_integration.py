"""Exercise the complete recognition-to-redaction path with two distinct people."""

import numpy as np
from PIL import Image

from framefind.export import export_batch
from framefind.photos import decode, load
from framefind.privacy import Options, Review
from framefind.scan import Control, scan


def test_group_search_and_privacy_export(engine, portrait, tmp_path):
    refs = np.stack([engine.references(portrait)[0].vector])
    other = portrait.with_name("official_portrait.jpg")
    with Image.open(other) as image:
        image.thumbnail((512, 512))
        combined = Image.new("RGB", (1024, 512))
        combined.paste(image, (520, 0))
    with Image.open(portrait) as image:
        combined.paste(image)
    combined.save(tmp_path / "group.png")
    (tmp_path / "other.jpg").write_bytes(other.read_bytes())
    results = []
    scan(tmp_path, None, engine, refs, Control(), lambda p: results.extend(p.batch))
    photo, negative = results
    assert negative.category(0.45) == "Other"
    assert photo.category(0.45) == "Matches" and len(photo.boxes) == 2
    assert photo.boxes[photo.target][0] < 512
    destination = tmp_path / "private"
    reviews = {photo.path: Review(photo.target)}
    report = export_batch(
        [photo], destination, reviews, Options("Solid colour"), 0.45, Control(), lambda _: None
    )
    assert report.written == 1
    result = decode((destination / "group-private.png").read_bytes())
    original = load(photo)
    for i, rect in enumerate(photo.boxes):
        if i == photo.target:
            assert result.crop(rect).tobytes() == original.crop(rect).tobytes()
        else:
            assert len(result.crop(rect).getcolors()) == 1


def test_transparency_does_not_reveal_hidden_pixels(tmp_path):
    p = tmp_path / "hidden.png"
    Image.new("RGBA", (64, 64), (150, 30, 44, 0)).save(p)
    assert decode(p.read_bytes()).getpixel((0, 0)) == (255, 255, 255)
