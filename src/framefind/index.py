"""A single scan owns the connection. No image or reference pixels are persisted."""

import json
import sqlite3
from pathlib import Path
from uuid import uuid4

import numpy as np

from .recognition import DIMENSION, VERSION, Faces

type Stamp = tuple[int, int, int]


def stamp(path: Path) -> Stamp:
    info = path.stat()
    return info.st_size, info.st_mtime_ns, info.st_ctime_ns


def clear_index(path: Path) -> None:
    for suffix in ("", "-wal", "-shm", "-journal"):
        Path(str(path) + suffix).unlink(missing_ok=True)


class Index:
    def __init__(self, path: Path | None, root: Path):
        if path:
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.db = sqlite3.connect(path or ":memory:")
        self.root = str(root)
        self.run = uuid4().hex
        self.db.execute("PRAGMA secure_delete=ON")
        self.db.execute("PRAGMA trusted_schema=OFF")
        self.db.execute("""CREATE TABLE IF NOT EXISTS photos (
            root TEXT, path TEXT, size INTEGER, modified INTEGER, changed INTEGER,
            version TEXT, sha TEXT, boxes TEXT, embeddings BLOB, seen TEXT,
            PRIMARY KEY(root,path)) WITHOUT ROWID""")

    def lookup(self, path: Path, key: Stamp) -> tuple[str, Faces] | None:
        row = self.db.execute(
            """SELECT sha, boxes, embeddings FROM photos WHERE root=? AND path=?
            AND size=? AND modified=? AND changed=? AND version=?""",
            (self.root, str(path), *key, VERSION),
        ).fetchone()
        if row is None:
            return None
        digest, raw, blob = row
        try:
            boxes = tuple(tuple(box) for box in json.loads(raw))
            if not all(
                len(b) == 4
                and all(isinstance(x, int) for x in b)
                and 0 <= b[0] < b[2]
                and 0 <= b[1] < b[3]
                for b in boxes
            ):
                return None
            vectors = np.frombuffer(blob, dtype="<f4").reshape(len(boxes), DIMENSION)
            if not np.isfinite(vectors).all():
                return None
        except (TypeError, ValueError, OverflowError):
            return None
        self.db.execute(
            "UPDATE photos SET seen=? WHERE root=? AND path=?", (self.run, self.root, str(path))
        )
        return digest, Faces(boxes, vectors)

    def save(self, path: Path, key: Stamp, digest: str, faces: Faces) -> None:
        self.db.execute(
            "INSERT OR REPLACE INTO photos VALUES(?,?,?,?,?,?,?,?,?,?)",
            (
                self.root,
                str(path),
                *key,
                VERSION,
                digest,
                json.dumps(faces.boxes),
                faces.vectors.astype("<f4", copy=False).tobytes(),
                self.run,
            ),
        )

    def prune(self) -> None:
        self.db.execute("DELETE FROM photos WHERE root=? AND seen<>?", (self.root, self.run))

    def close(self) -> None:
        try:
            self.db.commit()
        finally:
            self.db.close()
