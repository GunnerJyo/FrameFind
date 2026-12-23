"""Cooperative directory discovery and bounded, incremental face indexing."""

import logging
import os
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from threading import Condition
from time import monotonic

import numpy as np

from .index import Index, stamp
from .photos import FORMATS, Photo, decode, read_bytes
from .recognition import Engine

LOG = logging.getLogger(__name__)


class Control:
    def __init__(self):
        self._condition = Condition()
        self.paused = self.cancelled = False
        self._since = self._paused_time = 0.0

    def pause(self, value: bool):
        with self._condition:
            if self.paused != value:
                if value:
                    self._since = monotonic()
                else:
                    self._paused_time += monotonic() - self._since
                self.paused = value
            self._condition.notify_all()

    def cancel(self):
        with self._condition:
            self.cancelled = True
            self._condition.notify_all()

    def proceed(self) -> bool:
        with self._condition:
            self._condition.wait_for(lambda: self.cancelled or not self.paused)
            return not self.cancelled

    def clock(self) -> float:
        with self._condition:
            return (self._since if self.paused else monotonic()) - self._paused_time


@dataclass(slots=True)
class Progress:
    batch: list[Photo]
    done: int
    total: int
    cached: int
    elapsed: float
    inaccessible: int
    backend: str
    discovering: bool = False


def analyze(path: Path, index: Index, engine: Engine, refs: np.ndarray) -> tuple[Photo, bool]:
    key = stamp(path)
    hit = index.lookup(path, key)
    if hit is None:
        data, digest = read_bytes(path)
        faces = engine.detect(decode(data))
        if key != stamp(path):
            raise ValueError("Changed during scan")
        index.save(path, key, digest, faces)
    else:
        digest, faces = hit
    return Photo(path, digest, faces.boxes, faces.compare(refs)), hit is not None


def scan(
    root: Path,
    database: Path | None,
    engine: Engine,
    refs: np.ndarray,
    control: Control,
    report: Callable[[Progress], None],
) -> Progress:
    root = root.resolve(strict=True)
    if not root.is_dir():
        raise NotADirectoryError("Select a photo folder")
    paths = []
    inaccessible = 0
    last = monotonic()

    def on_error(_: OSError):
        nonlocal inaccessible
        inaccessible += 1

    for parent, folders, files in os.walk(root, onerror=on_error, followlinks=False):
        if not control.proceed():
            break
        base = Path(parent)
        folders[:] = sorted(
            d for d in folders if not (base / d).is_junction() and not (base / d).is_symlink()
        )
        for name in sorted(files):
            if not control.proceed():
                break
            path = base / name
            if path.suffix.lower() in FORMATS and not path.is_symlink():
                paths.append(path)
            if monotonic() - last > 0.18:
                report(Progress([], 0, len(paths), 0, 0, inaccessible, engine.backend, True))
                last = monotonic()

    db = Index(database, root)
    started = control.clock()
    last = monotonic()
    done = cached = 0
    batch = []

    def progress() -> Progress:
        return Progress(
            batch, done, len(paths), cached, control.clock() - started, inaccessible, engine.backend
        )

    try:
        for path in paths:
            if not control.proceed():
                break
            try:
                photo, reused = analyze(path, db, engine, refs)
                cached += reused
            except (sqlite3.Error, MemoryError):
                raise
            except Exception as error:
                # Decoder plugins and OpenCV raise several unrelated exception types.
                LOG.warning("scan_file_skipped error=%s", type(error).__name__)
                photo = Photo(path, "", (), (), type(error).__name__)
            batch.append(photo)
            done += 1
            if len(batch) >= 128 or monotonic() - last >= 0.14:
                db.db.commit()
                report(progress())
                batch = []
                last = monotonic()
        if not control.cancelled and not inaccessible:
            db.prune()
        report(progress())
        batch = []
        return progress()
    finally:
        db.close()
