"""Virtual gallery. Decode visible thumbnails only, with bounded concurrency and LRU."""

from collections import OrderedDict
from pathlib import Path

from PIL.ImageQt import ImageQt
from PySide6.QtCore import (
    QAbstractListModel,
    QObject,
    QRect,
    QSize,
    Qt,
    QThreadPool,
    Signal,
    Slot,
)
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QListView, QStyle, QStyledItemDelegate

from ..photos import Photo, load
from . import style


class Thumbnails(QObject):
    ready = Signal(str, object)

    def __init__(self, view):
        super().__init__(view)
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(2)
        self.view = view
        self.cache = OrderedDict()
        self.pending = set()
        self.ready.connect(self.receive)

    @Slot(str, object)
    def receive(self, key, image):
        self.pending.discard(key)
        self.cache[key] = QPixmap.fromImage(image) if image else QPixmap()
        if len(self.cache) > 96:
            self.cache.popitem(last=False)
        self.view.viewport().update()

    def get(self, photo):
        key = photo.digest
        if not key:
            return None
        if key in self.cache:
            self.cache.move_to_end(key)
            return self.cache[key]
        if key not in self.pending and len(self.pending) < 12:
            self.pending.add(key)

            def task():
                try:
                    image = ImageQt(load(photo, 420).convert("RGBA")).copy()
                except Exception:
                    image = None
                self.ready.emit(key, image)

            self.pool.start(task)
        return None


class Photos(QAbstractListModel):
    def __init__(self, parent):
        super().__init__(parent)
        self.items: list[Photo] = []
        self.selected: set[Path] = set()
        self.duplicates = set()

    def rowCount(self, parent=None):
        return 0 if parent is not None and parent.isValid() else len(self.items)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid() or index.row() >= len(self.items):
            return None
        p = self.items[index.row()]
        if role == Qt.ToolTipRole:
            return str(p.path)
        if role in (Qt.DisplayRole, Qt.AccessibleTextRole):
            return f"{p.path.name}  {p.score:.3f}" if p.scores else p.path.name
        if role == Qt.CheckStateRole:
            return Qt.Checked if p.path in self.selected else Qt.Unchecked
        if role == Qt.UserRole:
            return p

    def replace(self, items, duplicates):
        self.beginResetModel()
        self.items = items
        self.duplicates = duplicates
        self.endResetModel()


class Tile(QStyledItemDelegate):
    def __init__(self, view):
        super().__init__(view)
        self.view = view
        self.thumbs = Thumbnails(view)

    def sizeHint(self, option, index):
        return self.view.gridSize()

    def paint(self, painter, option, index):
        p = index.data(Qt.UserRole)
        if not p:
            return
        model = index.model()
        checked = p.path in model.selected
        _, surface, _, line, fg, muted, blue, _ = style.colors
        painter.save()
        painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        bounds = option.rect.adjusted(5, 5, -5, -5)
        rect = bounds.adjusted(1, 1, -1, -36)
        painter.setBrush(QColor(surface))
        focused = option.state & (QStyle.State_HasFocus | QStyle.State_MouseOver)
        painter.setPen(QPen(QColor(blue if checked or focused else line), 2 if checked else 1))
        painter.drawRoundedRect(bounds, 8, 8)
        thumb = self.thumbs.get(p)
        if thumb and not thumb.isNull():
            fit = thumb.size().scaled(rect.size(), Qt.KeepAspectRatio)
            target = QRect(0, 0, fit.width(), fit.height())
            target.moveCenter(rect.center())
            painter.drawPixmap(target, thumb)
        else:
            painter.setPen(QColor(muted))
            painter.drawText(
                rect, Qt.AlignCenter, "Unavailable" if not p.digest or thumb is not None else "…"
            )
        if p.scores:
            marker = QRect(rect.x() + 9, rect.y() + 9, 20, 20)
            painter.setBrush(QColor("#3068FA") if checked else QColor(0, 0, 0, 125))
            painter.setPen(QPen(QColor("#FFFFFF"), 1.4))
            painter.drawRoundedRect(marker, 5, 5)
            if checked:
                x, y = marker.x(), marker.y()
                painter.setPen(QPen(Qt.white, 2))
                painter.drawLine(x + 5, y + 10, x + 9, y + 14)
                painter.drawLine(x + 9, y + 14, x + 15, y + 6)
        if p.digest and p.digest in model.duplicates:
            tag = QRect(rect.right() - 85, rect.y() + 9, 78, 22)
            painter.setBrush(QColor("#18191D"))
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(tag, 4, 4)
            painter.setPen(Qt.white)
            painter.drawText(tag, Qt.AlignCenter, "Duplicate")
        text = bounds.adjusted(10, bounds.height() - 35, -10, 0)
        painter.setPen(QColor(fg))
        right = f"{p.score:.3f}" if p.scores else ("Error" if p.error else "No faces")
        name = painter.fontMetrics().elidedText(
            p.path.name,
            Qt.ElideMiddle,
            text.width() - painter.fontMetrics().horizontalAdvance(right) - 10,
        )
        painter.drawText(text, Qt.AlignVCenter | Qt.AlignLeft, name)
        painter.setPen(QColor(blue if p.scores else muted))
        painter.drawText(text, Qt.AlignVCenter | Qt.AlignRight, right)
        painter.restore()


class Gallery(QListView):
    changed = Signal()
    preview = Signal(object)

    def __init__(self):
        super().__init__()
        self.photos = Photos(self)
        self.setModel(self.photos)
        self.setAccessibleName("Search results. Space to select, Enter to preview.")
        self.setViewMode(QListView.IconMode)
        self.setResizeMode(QListView.Adjust)
        self.setMovement(QListView.Static)
        self.setUniformItemSizes(True)
        self.setMouseTracking(True)
        self.setSelectionMode(QListView.NoSelection)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollMode(QListView.ScrollPerPixel)
        self.setGridSize(QSize(209, 192))
        self.tile = Tile(self)
        self.setItemDelegate(self.tile)
        self.clicked.connect(self.toggle)
        self.doubleClicked.connect(lambda i: self.preview.emit(i.data(Qt.UserRole)))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        w = max(180, self.viewport().width() - 2)
        width = w // max(1, w // 205)
        self.setGridSize(QSize(width, int(width * 0.70) + 46))

    def toggle(self, index):
        photo = index.data(Qt.UserRole)
        if photo and photo.scores:
            self.photos.selected.symmetric_difference_update([photo.path])
            self.viewport().update()
            self.changed.emit()

    def keyPressEvent(self, event):
        i = self.currentIndex()
        if event.key() == Qt.Key_Space:
            self.toggle(i)
        elif i.isValid() and event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.preview.emit(i.data(Qt.UserRole))
        else:
            super().keyPressEvent(event)
