"""Local throughput on one repeated fixture, including hashing, decode and alignment."""

import statistics
import sys
from pathlib import Path
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from framefind.recognition import Engine
from framefind.resources import ROOT

photo = ROOT / "tests" / "fixtures" / "astronaut.png"
for auto in (False, True):
    engine = Engine(auto)
    if auto and engine.session is None:
        print("No optional CUDA session")
        break
    engine.references(photo)
    times = []
    for _ in range(30):
        started = perf_counter()
        assert len(engine.references(photo)) == 1
        times.append(perf_counter() - started)
    print(
        f"{engine.backend}: {30 / sum(times):.2f} photos/s, median {statistics.median(times) * 1000:.1f} ms, 30 warmed passes"
    )
