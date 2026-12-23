"""Render the project's own SVG at Windows icon sizes."""

from io import BytesIO
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

root = Path(__file__).resolve().parents[1]
image = QImage(256, 256, QImage.Format_ARGB32)
image.fill(0)
painter = QPainter(image)
QSvgRenderer(str(root / "assets" / "framefind.svg")).render(painter)
painter.end()
buffer = QBuffer()
buffer.open(QIODevice.WriteOnly)
image.save(buffer, "PNG")
Image.open(BytesIO(bytes(buffer.data()))).save(
    root / "assets" / "framefind.ico", sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)]
)
