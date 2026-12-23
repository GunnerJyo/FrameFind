"""FrameFind desktop entry point."""

import logging
import sys
from pathlib import Path

import numpy as np
from PySide6.QtCore import QSettings, QStandardPaths
from PySide6.QtWidgets import QApplication, QMainWindow, QMessageBox, QStackedWidget, QWidget

from framefind.jobs import Jobs
from framefind.recognition import Engine
from framefind.scan import scan
from framefind.ui import style
from framefind.ui.home import Home, Settings, choose_face
from framefind.ui.results import Results
from framefind.ui.style import box, button, fade, label, row


class Window(QMainWindow):
    def __init__(self, storage=None):
        super().__init__()
        base = storage or Path(QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation))
        self.prefs = QSettings(str(base / "settings.ini"), QSettings.IniFormat)
        self.db = base / "index.sqlite3"
        style.theme(self.pref("light"))
        self.jobs = Jobs(self)
        self.engine = None
        self.setWindowTitle("FrameFind")
        self.setMinimumSize(840, 650)
        available = self.screen().availableGeometry()
        self.resize(min(1100, available.width() - 40), min(750, available.height() - 60))
        root = QWidget()
        self.setCentralWidget(root)
        layout = box(root, gap=0)
        header = QWidget()
        header.setObjectName("bar")
        header.setFixedHeight(73)
        logo = label()
        logo.setPixmap(self.windowIcon().pixmap(33))
        self.hardware = label("Checking hardware…", "muted")
        self.chip = label()
        self.settings = button("Settings", self.configure, "flat", "settings")
        head = row(
            logo,
            label("FrameFind", "brand"),
            None,
            self.chip,
            self.hardware,
            label("  ", "muted"),
            self.settings,
        )
        head.setContentsMargins(30, 0, 22, 0)
        header.setLayout(head)
        layout.addWidget(header)
        self.stack = QStackedWidget()
        self.home = Home()
        self.results = Results()
        self.stack.addWidget(self.home)
        self.stack.addWidget(self.results)
        layout.addWidget(self.stack, 1)
        footer = QWidget()
        footer.setObjectName("footer")
        self.mode = label("", "muted")
        self.lock = label()
        line = row(self.lock, label("On-device processing", "muted"), None, self.mode)
        line.setContentsMargins(30, 12, 30, 12)
        footer.setLayout(line)
        layout.addWidget(footer)
        self.home.add.connect(self.add)
        self.home.search.connect(self.search)
        self.results.pause.connect(self.pause)
        self.results.cancel.connect(self.cancel)
        self.results.back.connect(self.back)
        self.results.export.connect(self.export)
        self.results.gallery.preview.connect(self.preview)
        self.apply_preferences()

    def pref(self, key):
        return self.prefs.value(key, False, type=bool)

    def apply_preferences(self):
        self.chip.setPixmap(style.icon("cpu", style.colors[5]).pixmap(18))
        self.lock.setPixmap(style.icon("shield", style.colors[6]).pixmap(17))
        self.home.shield.setPixmap(style.icon("shield", style.colors[6]).pixmap(20))
        self.mode.setText("Session only" if self.pref("session") else "Local index enabled")
        if self.engine is None:
            auto = not self.pref("cpu")
            self.hardware.setText("Checking hardware…")
            self.busy(True)
            self.jobs.start(lambda *_: Engine(auto), self.initialized)

    def busy(self, value):
        self.settings.setDisabled(value)
        self.home.setDisabled(value)

    def initialized(self, engine, error, _cancelled):
        self.engine = engine
        self.busy(False)
        self.hardware.setText(engine.backend if engine else "Models unavailable")
        if error:
            self.home.setEnabled(False)
            QMessageBox.critical(self, "Setup required", error)

    def configure(self):
        old = self.pref("cpu")
        dialog = Settings(self, self.prefs, self.db)
        dialog.finished.connect(dialog.deleteLater)
        if dialog.exec():
            style.theme(self.pref("light"))
            if old != self.pref("cpu"):
                self.engine = None
            self.apply_preferences()

    def add(self, paths):
        if self.jobs.worker or not paths:
            return
        self.remaining = iter(paths)
        self.busy(True)
        self.next_reference()

    def next_reference(self):
        path = next(self.remaining, None)
        if path is None:
            self.home.refresh()
            self.busy(False)
            return
        self.home.status.setText("Detecting faces…")
        self.jobs.start(lambda *_: self.engine.references(path), self.found_faces)

    def found_faces(self, choices, error, cancelled):
        if cancelled:
            return
        self.hardware.setText(self.engine.backend)
        if error or not choices:
            QMessageBox.warning(
                self,
                "Reference photo",
                error or "No face detected. Try a clearer, front-facing photo.",
            )
        else:
            ref = choose_face(self, choices)
            if ref:
                self.home.refs.append(ref)
        self.next_reference()

    def search(self):
        refs = np.stack([ref.vector for ref in self.home.refs])
        folder = self.home.folder
        db = None if self.pref("session") else self.db
        self.busy(True)
        self.results.begin(self.home.refs, self.home.threshold.value())
        self.stack.setCurrentWidget(self.results)
        fade(self.results)
        self.jobs.start(
            lambda control, notify: scan(folder, db, self.engine, refs, control, notify),
            self.finished,
            self.results.update_scan,
        )

    def finished(self, result, error, cancelled):
        self.busy(False)
        self.results.finish(cancelled, error)
        self.hardware.setText(self.engine.backend)
        if error:
            QMessageBox.warning(
                self,
                "Scan interrupted",
                error + "\nCheck folder access or use session-only mode in Settings.",
            )

    def pause(self):
        if self.jobs.worker:
            control = self.jobs.worker.control
            control.pause(not control.paused)
            self.results.pause_button.setText("Resume" if control.paused else "Pause")
            self.results.title.setText("Paused" if control.paused else "Searching…")

    def cancel(self):
        if self.jobs.worker:
            self.jobs.worker.control.cancel()
            self.results.pause_button.setDisabled(True)
            self.results.stop.setDisabled(True)
            self.results.title.setText("Stopping…")

    def back(self):
        self.home.threshold.setValue(self.results.threshold.value())
        self.stack.setCurrentWidget(self.home)
        self.results.items.clear()
        self.results.reference = None
        self.results.face.clear()
        self.results.gallery.photos.replace([], set())
        self.results.gallery.photos.selected.clear()
        self.results.gallery.tile.thumbs.cache.clear()
        fade(self.home)

    def preview(self, photo):
        from framefind.ui.viewer import Preview

        dialog = Preview(self, photo)
        dialog.finished.connect(dialog.deleteLater)
        dialog.exec()

    def export(self, photos, private):
        from framefind.ui.editor import Export

        dialog = Export(
            self, photos, self.results.cutoff, private, self.prefs.value("destination", "")
        )
        dialog.finished.connect(dialog.deleteLater)
        dialog.exec()

    def closeEvent(self, event):
        self.jobs.stop()
        self.results.gallery.tile.thumbs.pool.waitForDone()
        event.accept()


def main():
    logging.basicConfig(
        level=logging.WARNING, format="level=%(levelname)s module=%(name)s event=%(message)s"
    )
    app = QApplication(sys.argv)
    app.setApplicationName("FrameFind")
    style.initialize(app)
    if "--self-test" in sys.argv:
        from PIL import Image

        engine = Engine(False)
        engine.detect(Image.new("RGB", (128, 128)))
        if engine.embed(np.zeros((112, 112, 3), dtype=np.uint8)).shape != (128,):
            return 1
        if len(sys.argv) == 3 and len(engine.references(Path(sys.argv[2]))) != 1:
            return 1
        style.theme()
        return 0 if Home().sizeHint().width() > 0 and Results().sizeHint().width() > 0 else 1
    window = Window()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
