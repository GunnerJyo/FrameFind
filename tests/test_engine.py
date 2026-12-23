import numpy as np
import pytest
from PIL import Image

from framefind import recognition
from framefind.photos import Photo, decode, read_bytes
from framefind.recognition import Engine, Faces
from framefind.resources import verified, verify_models


def test_model_integrity(tmp_path):
    verify_models()
    file = tmp_path / "other.onnx"
    file.write_bytes(b"not a model")
    assert not verified(file, "0" * 64)


def test_real_face_and_group(engine, portrait, group):
    refs = engine.references(portrait)
    assert len(refs) == 1
    assert len(engine.references(group)) == 2
    faces = engine.detect(decode(group.read_bytes()))
    assert faces.vectors.shape == (2, 128)
    assert all(s > 0.9 for s in faces.compare(np.stack([refs[0].vector])))
    assert len(engine.detect(Image.new("RGB", (128, 128))).boxes) == 0


def test_similarity_and_threshold(portrait):
    v = np.eye(3, 128, dtype=np.float32)
    f = Faces(((0, 0, 1, 1),), v[:1])
    assert f.compare(v[1:]) == (0.0,)
    assert f.compare(v) == (1.0,)
    with pytest.raises(ValueError):
        f.compare(v[:0])
    for scores, category in [
        ((0.45,), "Matches"),
        ((0.36,), "Review"),
        ((0.3,), "Other"),
        ((0.53, 0.48), "Review"),
        ((0.48, 0.44), "Review"),
        ((), "Skipped"),
    ]:
        photo = Photo(portrait, "", (), scores)
        assert photo.category(0.45) == category
    assert Photo(portrait, "", (), (0.35,)).ambiguous(0.2)


def test_cpu_fallback(monkeypatch, portrait):
    def bad():
        raise RuntimeError("bad driver")

    monkeypatch.setattr(recognition, "cuda_session", bad)
    e = Engine()
    assert e.session is None
    e.session = object()
    assert e.references(portrait) and e.session is None


def test_accelerator_parity_when_available(engine, portrait):
    e = Engine()
    if e.session is None:
        pytest.skip("CUDA unavailable")
    assert e.references(portrait)[0].vector @ engine.references(portrait)[0].vector > 0.995
    assert e.session is not None


def test_exif_orientation(tmp_path):
    exif = Image.Exif()
    exif[274] = 6
    path = tmp_path / "rotated.jpg"
    Image.new("RGB", (20, 10)).save(path, exif=exif)
    assert decode(read_bytes(path)[0]).size == (10, 20)


@pytest.mark.parametrize("ext", ["jpg", "jpeg", "png", "webp", "bmp", "tif", "tiff", "heif"])
def test_formats(tmp_path, ext):
    if ext == "heif":
        pytest.importorskip("pillow_heif")
    path = tmp_path / ("фото." + ext)
    Image.new("RGB", (128, 128)).save(path)
    assert decode(read_bytes(path)[0]).size == (128, 128)
