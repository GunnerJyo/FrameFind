from collections import Counter

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import QCheckBox, QComboBox, QProgressBar, QWidget

from ..scan import Progress
from .gallery import Gallery
from .style import box, button, label, pixmap, row, slider


class Results(QWidget):
    back = Signal()
    pause = Signal()
    cancel = Signal()
    export = Signal(list, bool)

    def __init__(self):
        super().__init__()
        self.items = []
        self.timer = QTimer(self, interval=240, singleShot=True)
        self.timer.timeout.connect(self.refresh)
        layout = box(self, gap=0, horizontal=True)
        rail = QWidget()
        rail.setObjectName("rail")
        rail.setFixedWidth(236)
        left = self.sidebar = box(rail, 20, 14)
        self.reference = None
        layout.addWidget(rail)
        self.home = button("New search", self.back.emit, "flat", "left")
        left.addWidget(self.home)
        self.face = label()
        self.face.setAlignment(Qt.AlignCenter)
        self.refcount = label("", "muted")
        self.refcount.setAlignment(Qt.AlignCenter)
        left.addWidget(self.face)
        left.addWidget(self.refcount)
        left.addSpacing(5)
        left.addWidget(label("", "rule"))
        self.threshold = slider("Match threshold", 20, 90, 45)
        self.value = label("0.45", "value")
        left.addLayout(row(label("Threshold", "strong"), None, self.value))
        left.addWidget(self.threshold)
        self.threshold.valueChanged.connect(self.set_threshold)
        left.addWidget(
            label(
                "Cosine similarity measures resemblance. It cannot confirm identity.", "muted", True
            )
        )
        self.unique = QCheckBox("Hide duplicates")
        self.unique.toggled.connect(self.refresh)
        left.addWidget(self.unique)
        left.addStretch()
        self.chosen = label(wrap=True)
        self.clear = button("Clear", self.clear_selection, "flat")
        actions = row(self.chosen, self.clear)
        actions.setStretch(0, 1)
        left.addLayout(actions)
        self.standard = button("Export copies", lambda: self.send(False), "", "export")
        self.private = button("Privacy Export", lambda: self.send(True), "primary", "shield")
        left.addWidget(self.standard)
        left.addWidget(self.private)
        main = box(margin=22, gap=12)
        layout.addLayout(main, 1)
        self.title = label("Searching…", "heading")
        self.pause_button = button("Pause", self.pause.emit)
        self.stop = button("Cancel", self.cancel.emit)
        main.addLayout(row(self.title, None, self.pause_button, self.stop))
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setAccessibleName("Scan progress")
        main.addWidget(self.progress)
        self.info = label("", "muted", True)
        main.addWidget(self.info)
        self.group = QComboBox()
        self.group.setAccessibleName("Result group")
        self.categories = ["Matches", "Review", "Skipped"]
        self.group.addItems(self.categories)
        self.group.setMinimumWidth(150)
        self.group.currentIndexChanged.connect(self.refresh)
        self.order = QComboBox()
        self.order.setAccessibleName("Sort results")
        self.order.addItems(["Similarity", "File name", "Folder"])
        self.order.currentIndexChanged.connect(self.refresh)
        self.select = button("Select all", self.select_visible)
        main.addLayout(row(self.group, self.order, None, self.select))
        self.gallery = Gallery()
        self.gallery.changed.connect(self.selection)
        self.empty = label("", "sub", True)
        self.empty.setAlignment(Qt.AlignCenter)
        main.addWidget(self.empty, 1)
        main.addWidget(self.gallery, 1)
        self.hint = label("", "muted", True)
        main.addWidget(self.hint)
        self.busy = False

    @property
    def cutoff(self):
        return self.threshold.value() / 100

    def set_threshold(self, n):
        self.value.setText(f"{n / 100:.2f}")
        self.timer.start()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.layout_reference()

    def layout_reference(self):
        compact = self.height() < 610
        self.sidebar.setSpacing(9 if compact else 14)
        if self.reference is not None:
            edge = 106 if compact else 140
            self.face.setPixmap(
                self.reference.scaled(edge, edge, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            )

    def begin(self, refs, threshold):
        self.items.clear()
        self.gallery.photos.selected.clear()
        self.reference = pixmap(refs[0].crop)
        self.layout_reference()
        self.refcount.setText(f"{len(refs)} reference " + ("face" if len(refs) == 1 else "faces"))
        self.group.setCurrentIndex(0)
        self.threshold.setValue(threshold)
        self.busy = True
        self.title.setText("Searching…")
        self.home.setDisabled(True)
        self.stop.show()
        self.stop.setEnabled(True)
        self.pause_button.show()
        self.pause_button.setEnabled(True)
        self.pause_button.setText("Pause")
        self.info.setText("Finding photos in subfolders…")
        self.progress.show()
        self.progress.setRange(0, 0)
        self.refresh()

    def update_scan(self, p: Progress):
        if p.discovering:
            self.info.setText(f"Found {p.total:,} photos…")
            return
        self.progress.setRange(0, max(1, p.total))
        self.progress.setValue(p.done)
        self.items.extend(p.batch)
        rate = p.done / max(0.001, p.elapsed)
        eta = int((p.total - p.done) / rate) if rate else 0
        parts = [f"{p.done:,} / {p.total:,} photos", f"{rate:.1f} / sec", f"{p.cached:,} cached"]
        if eta:
            parts.append(f"~{eta // 60}m {eta % 60}s left")
        if p.inaccessible:
            parts.append(f"{p.inaccessible} inaccessible folders")
        self.info.setText("    ·    ".join(parts))
        if not self.timer.isActive():
            self.timer.start()

    def finish(self, cancelled, error):
        self.busy = False
        self.title.setText("Search stopped" if error or cancelled else "Search results")
        self.home.setEnabled(True)
        self.pause_button.hide()
        self.stop.hide()
        self.progress.hide()
        self.refresh()

    def refresh(self):
        self.timer.stop()
        cutoff = self.cutoff
        group = self.categories[self.group.currentIndex()]
        seen = set()
        dupes = set()
        counts = Counter()
        visible = []
        for p in self.items:
            category = p.category(cutoff)
            if p.digest in seen:
                dupes.add(p.digest)
                if self.unique.isChecked():
                    continue
            if p.digest:
                seen.add(p.digest)
            counts[category] += 1
            if category == group:
                visible.append(p)
        for i, k in enumerate(self.categories):
            self.group.setItemText(i, f"{k}  ({counts[k]:,})")
        key = [
            lambda p: -p.score,
            lambda p: p.path.name.casefold(),
            lambda p: str(p.path).casefold(),
        ][self.order.currentIndex()]
        bar = self.gallery.verticalScrollBar()
        position = bar.value()
        visible.sort(key=key)
        self.gallery.photos.replace(visible, dupes)
        bar.setValue(position)
        self.gallery.setVisible(bool(visible))
        self.empty.setVisible(not visible)
        self.empty.setText(
            "Searching for faces…"
            if self.busy
            else "No matches here. Try a lower threshold or check Review."
            if group == "Matches"
            else f"No photos in {group}."
        )
        self.hint.setText(
            {
                "Matches": "Click to select   ·   Double-click to preview and locate a photo",
                "Review": "Close scores or weak matches. Confirm each target before Privacy Export.",
                "Skipped": "No face detected or file unreadable. Check manually. These files cannot be exported.",
            }[group]
        )
        self.select.setEnabled(bool(visible) and group != "Skipped")
        self.selection()

    def select_visible(self):
        self.gallery.photos.selected.update(p.path for p in self.gallery.photos.items if p.scores)
        self.selection()

    def clear_selection(self):
        self.gallery.photos.selected.clear()
        self.selection()

    def selection(self):
        n = len(self.gallery.photos.selected)
        hidden = n - sum(p.path in self.gallery.photos.selected for p in self.gallery.photos.items)
        self.chosen.setText(f"{n:,} selected" + (f"\n{hidden:,} hidden" if hidden else ""))
        self.clear.setEnabled(bool(n))
        self.standard.setEnabled(bool(n) and not self.busy)
        self.private.setEnabled(bool(n) and not self.busy)
        self.gallery.viewport().update()

    def send(self, private):
        selected = [p for p in self.items if p.path in self.gallery.photos.selected]
        self.export.emit(sorted(selected, key=lambda p: -p.score), private)
