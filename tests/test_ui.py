import time

import pytest
from PySide6.QtCore import QSettings, QTimer
from PySide6.QtWidgets import QApplication, QListWidget, QMessageBox

from framefind.main import Window
from framefind.ui import style
from framefind.ui.editor import Export
from framefind.ui.home import choose_face
from framefind.ui.viewer import Preview


@pytest.fixture(scope="module")
def app():
    instance = QApplication.instance() or QApplication([])
    style.initialize(instance)
    return instance


def until(app, predicate):
    deadline = time.monotonic() + 15
    while not predicate():
        app.processEvents()
        time.sleep(0.01)
        assert time.monotonic() < deadline
    app.processEvents()


def test_pick_second_face(app, group, engine):
    refs = engine.references(group)

    def choose_second():
        dialog = app.activeModalWidget()
        dialog.findChild(QListWidget).setCurrentRow(1)
        dialog.accept()

    QTimer.singleShot(40, choose_second)
    assert choose_face(None, refs) is refs[1]


def test_desktop_flow(app, tmp_path, portrait, group, monkeypatch):
    QSettings(str(tmp_path / "settings.ini"), QSettings.IniFormat).setValue("cpu", True)
    win = Window(tmp_path)
    win.show()
    until(app, lambda: win.jobs.worker is None)
    win.home.set_folder(tmp_path)
    win.add([portrait, portrait])
    until(app, lambda: win.jobs.worker is None)
    assert len(win.home.refs) == 2
    assert win.home.start.isEnabled()
    win.home.start.click()
    until(app, lambda: win.jobs.worker is None)
    result = win.results
    assert len(result.items) == 1
    result.group.setCurrentIndex(1)
    assert result.gallery.photos.items
    until(app, lambda: bool(result.gallery.tile.thumbs.cache))
    assert not next(iter(result.gallery.tile.thumbs.cache.values())).isNull()
    result.select.click()
    assert result.private.isEnabled()
    photo = result.items[0]
    viewer = Preview(win, photo)
    viewer.show()
    until(app, lambda: viewer.jobs.worker is None)
    assert len(viewer.canvas.scene().items()) == 2
    viewer.close()
    dialog = Export(win, [photo], 0.45, True, str(tmp_path / "out"))
    dialog.show()
    until(app, lambda: dialog.jobs.worker is None)
    assert not dialog.save.isEnabled()
    dialog.draw((100, 30, 150, 56))
    assert dialog.review.extra
    dialog.undo.click()
    dialog.select_target(1)
    dialog.confirm.click()
    assert dialog.save.isEnabled()
    dialog.after.click()
    until(app, lambda: dialog.jobs.worker is None)
    assert dialog.after.isChecked()
    reports = []
    monkeypatch.setattr(QMessageBox, "exec", lambda message: reports.append(message.text()))
    dialog.save.click()
    until(app, lambda: not dialog.writing)
    assert reports == ["Saved 1 of 1 photos."]
    assert (tmp_path / "out" / "group-private.png").exists()
    assert dialog.result() == 1
    copies = Export(win, [photo], 0.45, False, str(tmp_path / "copies"))
    copies.show()
    copies.save.click()
    until(app, lambda: not copies.writing)
    assert (tmp_path / "copies" / "group.png").read_bytes() == group.read_bytes()
    result.home.click()
    assert win.stack.currentWidget() == win.home
    style.theme(True)
    win.resize(840, 650)
    app.processEvents()
    assert win.home.drop.width() > 200
    win.close()
