from PySide6.QtCore import QRectF, Qt, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QPainter, QPen
from PySide6.QtWidgets import QDialog, QGraphicsScene, QGraphicsView, QMessageBox

from ..jobs import Jobs
from ..photos import load
from .style import box, button, label, pixmap, row


class Canvas(QGraphicsView):
    drawn = Signal(tuple)

    def __init__(self, editable=False):
        super().__init__()
        self.setScene(QGraphicsScene(self))
        self.setRenderHints(QPainter.SmoothPixmapTransform | QPainter.Antialiasing)
        self.editable = editable
        self.setDragMode(QGraphicsView.NoDrag if editable else QGraphicsView.ScrollHandDrag)
        self.setAlignment(Qt.AlignCenter)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setAccessibleName("Image preview")
        self.origin = self.rubber = None
        self.fitting = True

    def photo(self, image):
        self.scene().clear()
        self.origin = self.rubber = None
        self.scene().setSceneRect(0, 0, image.width, image.height)
        self.scene().addPixmap(pixmap(image))
        self.fit()

    def mark(self, rect, color, number=None):
        x, y, r, b = rect
        pen = QPen(QColor(color), 2)
        pen.setCosmetic(True)
        self.scene().addRect(x, y, r - x, b - y, pen)
        if number is not None:
            text = self.scene().addSimpleText(f" {number} ")
            text.setBrush(QColor("#FFFFFF"))
            scale = max(1, self.sceneRect().width() / 900)
            text.setScale(scale)
            text.setPos(x, y)
            bounds = text.sceneBoundingRect()
            bg = self.scene().addRect(bounds, QPen(Qt.NoPen), QColor("#183058"))
            bg.setZValue(1)
            text.setZValue(2)

    def fit(self):
        self.fitting = True
        if not self.sceneRect().isEmpty():
            self.fitInView(self.sceneRect(), Qt.KeepAspectRatio)

    def actual(self):
        self.fitting = False
        self.resetTransform()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.fitting:
            self.fit()

    def wheelEvent(self, event):
        factor = 1.2 if event.angleDelta().y() > 0 else 1 / 1.2
        if 0.01 < self.transform().m11() * factor < 12:
            self.fitting = False
            self.scale(factor, factor)
        event.accept()

    def mousePressEvent(self, event):
        point = self.mapToScene(event.position().toPoint())
        if self.editable and event.button() == Qt.LeftButton and self.sceneRect().contains(point):
            self.origin = point
            pen = QPen(QColor("#F0B665"), 2, Qt.DashLine)
            pen.setCosmetic(True)
            self.rubber = self.scene().addRect(QRectF(point, point), pen)
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.origin is not None:
            point = self.mapToScene(event.position().toPoint())
            self.rubber.setRect(
                QRectF(self.origin, point).normalized().intersected(self.sceneRect())
            )
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self.origin is not None:
            r = self.rubber.rect().toAlignedRect()
            self.scene().removeItem(self.rubber)
            self.origin = self.rubber = None
            if min(r.width(), r.height()) >= 3:
                self.drawn.emit((r.x(), r.y(), r.x() + r.width(), r.y() + r.height()))
            return
        super().mouseReleaseEvent(event)


class Preview(QDialog):
    def __init__(self, parent, photo):
        super().__init__(parent)
        self.setWindowTitle("Photo preview")
        self.resize(1000, 710)
        self.item = photo
        self.jobs = Jobs(self)
        form = box(self, 20)
        self.canvas = Canvas()
        self.message = label("Loading original…", "muted", True)
        form.addLayout(
            row(
                button("Fit", self.canvas.fit),
                button("1:1", self.canvas.actual),
                None,
                button("Open location", self.locate, "", "folder"),
                button("Close", self.accept),
            )
        )
        form.addWidget(self.canvas, 1)
        form.addWidget(label(photo.path.name, "strong", True))
        form.addWidget(self.message)
        if photo.error:
            self.message.setText(
                f"Unable to process photo ({photo.error}). Inspect the original manually."
            )
        else:
            self.jobs.start(lambda *_: load(photo), self.loaded)

    def loaded(self, image, error, _):
        if error:
            self.message.setText(error)
            return
        self.canvas.photo(image)
        if self.item.scores:
            self.canvas.mark(self.item.boxes[self.item.target], "#3985FF")
            self.message.setText(
                f"Best cosine similarity  {self.item.score:.3f}    ·    Scroll to zoom   /   Drag to pan"
            )
        else:
            self.message.setText("No faces detected. This image cannot be exported.")

    def locate(self):
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.item.path.parent))):
            QMessageBox.warning(self, "Open folder", "Could not open the original folder.")

    def done(self, result):
        self.jobs.stop()
        super().done(result)
