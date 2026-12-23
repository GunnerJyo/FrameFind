import os
from pathlib import Path

import pytest
from PIL import Image

from framefind.recognition import Engine

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
FIXTURE = Path(__file__).parent / "fixtures" / "astronaut.png"


@pytest.fixture(scope="session")
def portrait():
    return FIXTURE


@pytest.fixture(scope="session")
def engine():
    return Engine(False)


@pytest.fixture
def group(tmp_path, portrait):
    path = tmp_path / "group.png"
    im = Image.new("RGB", (1024, 512))
    with Image.open(portrait) as p:
        im.paste(p)
        im.paste(p, (512, 0))
    im.save(path)
    return path
