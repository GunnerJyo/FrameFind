import sqlite3
import time
from threading import Thread

import numpy as np
from PIL import Image

from framefind.index import clear_index
from framefind.recognition import Faces
from framefind.scan import Control, scan


class FastDetector:
    backend = "test"

    def detect(self, _):
        return Faces(((0, 0, 2, 2),), np.eye(1, 128, dtype=np.float32))


def run(root, db, detector=None):
    photos = []
    stats = scan(
        root,
        db,
        detector or FastDetector(),
        np.eye(1, 128, dtype=np.float32),
        Control(),
        lambda p: photos.extend(p.batch),
    )
    return photos, stats


def test_recursive_duplicates_cache_and_corruption(tmp_path, portrait, engine):
    db = tmp_path / "cache.db"
    nested = tmp_path / "子目录"
    nested.mkdir()
    first = tmp_path / "p.PNG"
    second = nested / "2.png"
    for path in (first, second):
        path.write_bytes(portrait.read_bytes())
    (nested / "text.txt").write_text("ignored")
    bad = nested / "bad.jpg"
    bad.write_bytes(b"wrong")
    photos, stats = run(tmp_path, db, engine)
    assert stats.done == 3 and stats.cached == 0
    assert photos[0].digest == photos[1].digest and photos[2].error
    photos, stats = run(tmp_path, db, engine)
    assert stats.cached == 2
    first.unlink()
    Image.new("RGB", (200, 200)).save(second)
    bad.write_bytes(portrait.read_bytes())
    photos, stats = run(tmp_path, db, engine)
    assert stats.done == 2 and stats.cached == 0
    assert not photos[0].scores and photos[1].scores
    with sqlite3.connect(db) as con:
        assert con.execute("SELECT count(*) FROM photos").fetchone() == (2,)
    con.close()
    clear_index(db)
    assert not db.exists()


def test_pause_cancel_resume():
    control = Control()
    control.pause(True)
    answers = []
    t = Thread(target=lambda: answers.append(control.proceed()))
    t.start()
    time.sleep(0.025)
    assert not answers
    control.pause(False)
    t.join(2)
    assert answers == [True]
    control.pause(True)
    control.cancel()
    assert not control.proceed()


def test_large_folder_cancellation_recovery(tmp_path):
    db = tmp_path / "cache.db"
    original = tmp_path / "0.png"
    Image.new("RGB", (3, 3)).save(original)
    data = original.read_bytes()
    for n in range(1, 10001):
        sub = tmp_path / str(n // 500)
        sub.mkdir(exist_ok=True)
        (sub / f"{n}.png").write_bytes(data)
    control = Control()

    def stop(p):
        if p.done >= 128:
            control.cancel()

    stats = scan(tmp_path, db, FastDetector(), np.eye(1, 128, dtype=np.float32), control, stop)
    assert 128 <= stats.done < 10001
    _, recovered = run(tmp_path, db)
    assert recovered.done == 10001 and recovered.cached == stats.done
    _, warm = run(tmp_path, db)
    assert warm.cached == 10001
    print(f"10,001 tiny files: resumed {recovered.elapsed:.3f}s, cached {warm.elapsed:.3f}s")


def test_session(tmp_path):
    Image.new("RGB", (16, 16)).save(tmp_path / "img.jpg")
    for _ in range(2):
        assert run(tmp_path, None)[1].cached == 0
    assert len(list(tmp_path.iterdir())) == 1
