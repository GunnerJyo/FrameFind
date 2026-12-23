"""Batch export dialog with per-photo target confirmation and manual redaction."""

from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Slot
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QFileDialog,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QScrollArea,
    QWidget,
)

from ..export import export_batch
from ..jobs import Jobs
from ..photos import load
from ..privacy import METHODS, Options, Review, boxes, masked
from .style import box, button, label, row, slider
from .viewer import Canvas


class Export(QDialog):
    def __init__(self, parent, photos, threshold, private, destination):
        super().__init__(parent)
        self.photos = photos
        self.private = private
        self.threshold = threshold
        self.i = 0
        self.reviews = {p.path: Review(p.target) for p in photos} if private else {}
        self.jobs = Jobs(self)
        self.writing = False
        self.image = None
        self.color = "#151518"
        self.setWindowTitle("Privacy Export" if private else "Export original copies")
        layout = box(self, 20, 14)
        self.content = QWidget()
        layout.addWidget(self.content, 1)
        body = box(self.content, gap=18, horizontal=True)
        if private:
            available = self.screen().availableGeometry()
            self.resize(min(1160, available.width() - 40), min(790, available.height() - 60))
            self.setMinimumSize(840, 620)
            self.make_viewer(body)
        else:
            self.setMinimumWidth(480)
        self.panel = QWidget()
        form = box(self.panel, gap=10)
        if private:
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(self.panel)
            scroll.setFixedWidth(325)
            body.addWidget(scroll)
            self.make_controls(form)
        else:
            body.addWidget(self.panel)
            form.addWidget(label(f"Copy {len(photos):,} original files", "heading"))
            form.addWidget(
                label(
                    "These copies include all faces and original metadata, including any GPS location. Use Privacy Export for masked copies.",
                    "warning",
                    True,
                )
            )
        form.addWidget(label("Destination", "strong"))
        self.destination = QLineEdit(destination)
        self.destination.setPlaceholderText("Choose a folder")
        self.destination.setAccessibleName("Destination folder")
        form.addLayout(
            row(self.destination, button("", self.browse, "", "folder", "Choose export folder"))
        )
        form.addStretch()
        self.progress = QProgressBar()
        self.progress.setRange(0, len(photos))
        self.progress.setTextVisible(False)
        self.progress.setAccessibleName("Export progress")
        self.progress.hide()
        layout.addWidget(self.progress)
        self.status = label("", "muted", True)
        self.cancel = button("Cancel", self.reject)
        self.save = button(
            f"Export {len(photos):,} " + ("as PNG" if private else "originals"),
            self.write,
            "primary",
            "export",
        )
        actions = row(self.status, self.cancel, self.save)
        actions.setStretch(0, 1)
        layout.addLayout(actions)
        if private:
            self.show_photo(0)

    @property
    def photo(self):
        return self.photos[self.i]

    @property
    def review(self):
        return self.reviews[self.photo.path]

    def make_viewer(self, body):
        view = box()
        body.addLayout(view, 1)
        self.prev = button("", lambda: self.show_photo(self.i - 1), "", "left", "Previous photo")
        self.next = button("", lambda: self.show_photo(self.i + 1), "", "right", "Next photo")
        self.counter = label()
        self.before = button("Before", lambda: self.compare(False))
        self.after = button("After", lambda: self.compare(True))
        for b in (self.before, self.after):
            b.setCheckable(True)
        self.before.setChecked(True)
        self.canvas = Canvas(True)
        self.canvas.drawn.connect(self.draw)
        view.addLayout(row(self.prev, self.counter, self.next, None, self.before, self.after))
        view.addWidget(self.canvas, 1)
        self.file = label("", "muted", True)
        view.addWidget(self.file)
        self.mask = QComboBox()
        self.mask.setAccessibleName("Mask to draw or adjust")
        self.undo = button("Undo", self.undo_last, tip="Remove the last added mask")
        self.reset = button("Reset", self.reset_masks, tip="Reset masks on this photo")
        mask_controls = row(self.mask, self.undo, self.reset, button("Fit", self.canvas.fit))
        mask_controls.setStretch(0, 1)
        view.addLayout(mask_controls)
        self.instructions = label("", "muted", True)
        view.addWidget(self.instructions)

    def make_controls(self, form):
        form.addWidget(label("Privacy Export", "heading"))
        form.addWidget(
            label(
                "Detection can miss faces. Check every photo before sharing. Solid colour offers the most coverage.",
                "warning",
                True,
            )
        )
        form.addWidget(label("Face to keep", "strong"))
        self.target = QComboBox()
        self.target.setAccessibleName("One face to keep visible")
        self.target.activated.connect(self.select_target)
        form.addWidget(self.target)
        self.confirm = QCheckBox("I checked this face and its masks")
        self.confirm.toggled.connect(self.confirm_target)
        form.addWidget(self.confirm)
        self.next_review = button("Go to next review", self.jump)
        form.addWidget(self.next_review)
        form.addWidget(label("", "rule"))
        form.addWidget(label("Mask style", "strong"))
        self.method = QComboBox()
        self.method.setAccessibleName("Mask style")
        self.method.addItems(METHODS)
        form.addWidget(self.method)
        self.color_button = button("Choose colour", self.pick_color)
        form.addWidget(self.color_button)
        self.strength = slider("Mask strength", 1, 100, 75)
        self.padding = slider("Mask padding", 0, 100, 24)
        for name, s in (("Strength", self.strength), ("Padding", self.padding)):
            value = label(f"{s.value()}%", "value")
            s.valueChanged.connect(lambda v, w=value: w.setText(f"{v}%"))
            s.valueChanged.connect(self.delay_preview)
            form.addLayout(row(label(name), None, value))
            form.addWidget(s)
        self.method.currentIndexChanged.connect(self.method_changed)
        self.method_changed()
        self.strip = QCheckBox("Remove metadata")
        self.strip.setChecked(True)
        form.addWidget(self.strip)
        form.addWidget(
            label(
                "GPS and embedded previews are always removed. Uncheck to keep camera and date fields.",
                "muted",
                True,
            )
        )
        form.addWidget(label("", "rule"))
        self.timer = QTimer(self, interval=140, singleShot=True)
        self.timer.timeout.connect(self.render)

    def method_changed(self):
        solid = self.method.currentText() == "Solid colour"
        self.strength.setDisabled(solid)
        self.color_button.setVisible(solid)
        if self.image:
            self.render()

    def pick_color(self):
        color = QColorDialog.getColor(parent=self)
        if color.isValid():
            self.color = color.name()
            self.color_button.setText(self.color)
            self.render()

    def options(self):
        return Options(
            self.method.currentText(),
            self.strength.value(),
            self.padding.value(),
            self.strip.isChecked(),
            self.color,
        )

    def delay_preview(self):
        self.timer.start()
        self.save.setEnabled(False)

    def show_photo(self, i):
        if self.jobs.worker or not 0 <= i < len(self.photos):
            return
        self.timer.stop()
        self.i = i
        self.image = None
        self.canvas.scene().clear()
        self.counter.setText(f"{i + 1} / {len(self.photos)}")
        self.file.setText(self.photo.path.name)
        self.target.clear()
        for n, score in enumerate(self.photo.scores, 1):
            self.target.addItem(f"Face {n}    ·    {score:.3f}")
        self.target.setCurrentIndex(self.review.keep)
        self.status.setText("Loading original…")
        self.content.setEnabled(False)
        self.save.setEnabled(False)
        photo = self.photo
        self.jobs.start(lambda *_: load(photo), self.loaded)

    def loaded(self, image, error, _):
        self.content.setEnabled(True)
        self.canvas.setEnabled(not error)
        self.before.setEnabled(not error)
        self.after.setEnabled(not error)
        self.mask.setEnabled(not error)
        self.prev.setEnabled(self.i > 0)
        self.next.setEnabled(self.i < len(self.photos) - 1)
        if error:
            self.status.setText("Cannot verify photo. Deselect it or rescan. " + error)
            self.panel.setDisabled(True)
            return
        self.panel.setEnabled(True)
        self.image = image
        self.sync_masks()
        self.compare(False)

    def sync_masks(self):
        self.mask.clear()
        self.mask.addItem("Add mask", None)
        for i in range(len(self.photo.boxes)):
            if i != self.review.keep:
                self.mask.addItem(f"Adjust face {i + 1}", i)
        for i in range(len(self.review.extra)):
            self.mask.addItem(f"Adjust added {i + 1}", -i - 1)
        self.undo.setEnabled(bool(self.review.extra))
        self.reset.setEnabled(bool(self.review.extra or self.review.edits))
        self.confirm.blockSignals(True)
        self.confirm.setChecked(self.review.confirmed)
        self.confirm.blockSignals(False)
        self.review_status()

    def pending(self):
        return [
            i
            for i, p in enumerate(self.photos)
            if self.reviews[p.path].requires_confirmation(p, self.threshold)
        ]

    def review_status(self):
        count = len(self.pending())
        self.next_review.setVisible(bool(count))
        self.save.setEnabled(not count and self.image is not None and not self.jobs.worker)
        self.status.setText(
            f"{count} to review. Confirm the visible face on each flagged photo."
            if count
            else "One face kept per photo. Check the After view for missed faces."
        )

    def jump(self):
        indices = self.pending()
        if indices:
            self.show_photo(next((i for i in indices if i > self.i), indices[0]))

    def confirm_target(self, checked):
        self.review.confirmed = checked
        self.review_status()

    def select_target(self, i):
        self.review.keep = i
        self.review.confirmed = False
        self.sync_masks()
        self.compare(False)

    def compare(self, after):
        self.before.setChecked(not after)
        self.after.setChecked(after)
        self.canvas.editable = not after
        self.mask.setEnabled(not after)
        self.instructions.setText(
            "Preview of exported pixels. Return to Before to edit masks."
            if after
            else "Blue stays visible. Drag to add a mask, or choose a mask and redraw it. Detected faces stay covered."
        )
        self.render()

    def draw(self, rect):
        if not self.image or self.after.isChecked():
            return
        key = self.mask.currentData()
        if key is None:
            self.review.extra.append(rect)
        elif key < 0:
            self.review.extra[-key - 1] = rect
        else:
            self.review.edits[key] = rect
        self.edited()

    def undo_last(self):
        self.review.extra.pop()
        self.edited()

    def reset_masks(self):
        self.review.extra.clear()
        self.review.edits.clear()
        self.edited()

    def edited(self):
        self.review.confirmed = False
        self.sync_masks()
        self.render()

    def render(self):
        if self.jobs.worker or not self.image:
            return
        self.timer.stop()
        options = self.options()
        regions = boxes(self.photo, self.review, options.padding, self.image.size)
        if self.after.isChecked():
            self.content.setDisabled(True)
            self.save.setDisabled(True)
            self.status.setText("Applying masks…")
            source = self.image
            self.jobs.start(lambda *_: masked(source, regions, options), self.rendered)
        else:
            self.canvas.photo(self.image)
            for i, rect in enumerate(self.photo.boxes):
                self.canvas.mark(rect, "#338BFF" if i == self.review.keep else "#FFB447", i + 1)
            for rect in regions:
                self.canvas.mark(rect, "#FFB447")
            self.review_status()

    def rendered(self, image, error, _):
        self.content.setEnabled(True)
        if error:
            self.status.setText(error)
            return
        self.canvas.photo(image)
        self.review_status()

    def browse(self):
        d = QFileDialog.getExistingDirectory(self, "Choose destination", self.destination.text())
        if d:
            self.destination.setText(d)

    def write(self):
        if self.jobs.worker or (self.private and self.pending()):
            return
        if not self.destination.text().strip():
            self.browse()
        dest = Path(self.destination.text().strip())
        if not dest.is_absolute():
            self.status.setText("Choose a destination folder with an absolute path.")
            return
        options = self.options() if self.private else None
        if self.private:
            self.timer.stop()
        self.writing = True
        self.content.setDisabled(True)
        self.save.setDisabled(True)
        self.status.setText("Exporting photos…")
        self.progress.show()
        self.jobs.start(
            lambda stop, notify: export_batch(
                self.photos, dest, self.reviews, options, self.threshold, stop, notify
            ),
            self.finished,
            self.progressed,
        )

    @Slot(object)
    def progressed(self, n):
        self.progress.setValue(n)
        self.status.setText(f"Exporting {n:,} / {len(self.photos):,}")

    def finished(self, result, error, cancelled):
        self.writing = False
        self.cancel.setEnabled(True)
        if error:
            self.status.setText(error)
            self.content.setEnabled(True)
            self.save.setEnabled(True)
            self.progress.hide()
            return
        message = (
            "Cancelled. " if cancelled else ""
        ) + f"Saved {result.written:,} of {len(self.photos):,} photos."
        if result.failures:
            message += "\n" + "\n".join(result.failures[:5])
        report = QMessageBox(self)
        report.setWindowTitle("Export")
        report.setTextFormat(Qt.PlainText)
        report.setText(message)
        report.exec()
        self.accept()

    def reject(self):
        if self.writing:
            if self.jobs.worker:
                self.jobs.worker.control.cancel()
            self.cancel.setEnabled(False)
            self.status.setText("Stopping after this photo…")
            return
        self.jobs.stop()
        super().reject()
