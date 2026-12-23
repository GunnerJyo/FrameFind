import numpy as np
import pytest
from PIL import Image

from framefind.export import exclusive, export_batch, write_one
from framefind.photos import Photo, load, read_bytes
from framefind.privacy import METHODS, Options, Review, boxes, masked
from framefind.scan import Control


@pytest.fixture
def pair(tmp_path):
    source = tmp_path / "tagged.jpg"
    exif = Image.Exif()
    exif[271] = "Camera"
    exif[270] = "hidden location"
    exif[34853] = {1: "N", 2: (1.0, 2.0, 3.0)}
    image = Image.fromarray(
        np.random.default_rng(18).integers(0, 255, (100, 200, 3), dtype=np.uint8)
    )
    image.save(source, exif=exif, comment=b"original-thumbnail")
    return Photo(
        source, read_bytes(source)[1], ((20, 20, 75, 78), (120, 20, 175, 78)), (0.77, 0.18)
    )


@pytest.mark.parametrize("method", METHODS)
def test_privacy_pixels_and_metadata(pair, tmp_path, method):
    original = pair.path.read_bytes()
    assert b"hidden location" in original
    before = load(pair)
    assert before.getexif().get_ifd(34853)
    write_one(pair, tmp_path, Review(0), Options(method), 0.45)
    result = tmp_path / "tagged-private.png"
    with Image.open(result) as after:
        assert not after.getexif() and not after.info
        assert before.crop(pair.boxes[0]).tobytes() == after.crop(pair.boxes[0]).tobytes()
        assert before.crop(pair.boxes[1]).tobytes() != after.crop(pair.boxes[1]).tobytes()
        if method == "Solid colour":
            assert after.getpixel((150, 55)) == (21, 21, 24)
    assert not any(
        t in result.read_bytes() for t in [b"eXIf", b"hidden location", b"original-thumbnail"]
    )
    assert original == pair.path.read_bytes()


def test_camera_opt_in(pair, tmp_path):
    write_one(pair, tmp_path, Review(0), Options(strip=False), 0.45)
    with Image.open(tmp_path / "tagged-private.png") as image:
        assert dict(image.getexif()) == {271: "Camera"}


def test_mask_bounds_and_manual(pair):
    review = Review(0, extra=[(1, 1, 12, 10)], edits={1: (125, 0, 155, 60)})
    assert boxes(pair, review, 50, (200, 100)) == [(120, 0, 175, 78), (1, 1, 12, 10)]
    regions = boxes(pair, Review(0), 100, (200, 100))
    assert regions == [(65, 0, 200, 100)]
    assert (
        masked(load(pair), regions, Options(strength=10)).tobytes()
        != masked(load(pair), regions, Options(strength=95)).tobytes()
    )


def test_ambiguous_requires_review(pair, tmp_path):
    p = Photo(pair.path, pair.digest, pair.boxes, (0.68, 0.65))
    decision = Review(1)
    with pytest.raises(ValueError):
        write_one(p, tmp_path, decision, Options(), 0.45)
    decision.confirmed = True
    write_one(p, tmp_path, decision, Options("Solid colour"), 0.45)
    with Image.open(tmp_path / "tagged-private.png") as after:
        assert after.getpixel((40, 35)) == (21, 21, 24)
        assert after.getpixel((140, 35)) == load(pair).getpixel((140, 35))
    with pytest.raises(ValueError):
        write_one(Photo(p.path, p.digest, (), ()), tmp_path, Review(0, True), Options(), 0.45)


def test_changed_source_and_collisions(pair, tmp_path):
    write_one(pair, tmp_path, None, None, 0.45)
    write_one(pair, tmp_path, None, None, 0.45)
    for n in (2, 3):
        assert (tmp_path / f"tagged ({n}).jpg").read_bytes() == pair.path.read_bytes()
    pair.path.write_bytes(b"changed")
    for options in (None, Options()):
        with pytest.raises(ValueError, match="changed"):
            write_one(pair, tmp_path, Review(0), options, 0.45)
    assert not (tmp_path / "tagged-private.png").exists()


def test_export_cancel_and_rollback(pair, tmp_path):
    ctrl = Control()
    ctrl.cancel()
    result = export_batch([pair], tmp_path, {}, None, 0.45, ctrl, lambda _: None)
    assert not result.written and not result.failures
    with pytest.raises(OSError):
        with exclusive(tmp_path, "out", ".jpg") as stream:
            stream.write(b"incomplete")
            raise OSError("disk full")
    assert not (tmp_path / "out.jpg").exists()


def test_batch(pair, tmp_path):
    folder = tmp_path / "out"
    result = export_batch(
        [pair, pair], folder, {pair.path: Review(0)}, Options(), 0.45, Control(), lambda _: None
    )
    assert result.written == 2 and len(list(folder.glob("*.png"))) == 2
