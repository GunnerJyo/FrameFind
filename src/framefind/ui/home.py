from pathlib import Path

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QLineEdit,
    QListView,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QStackedWidget,
    QWidget,
)

from .. import __version__
from ..index import clear_index
from ..photos import FORMATS
from . import style
from .style import box, button, label, pixmap, render, row, slider

ART = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 176 106" fill="none">
<g stroke-linejoin="round" stroke-linecap="round">
<g transform="rotate(-14,57,55)" fill="#152954" stroke="#4166AF" stroke-width="1.6">
<rect x="22" y="22" width="68" height="66" rx="7"/>
<circle cx="39" cy="38" r="5" fill="#34599A"/>
<path d="M24 72l20-20 16 16 19-22" stroke-width="2.5"/></g>
<g transform="rotate(13,122,55)" fill="#152954" stroke="#4166AF" stroke-width="1.6">
<rect x="86" y="21" width="68" height="66" rx="7"/>
<path d="M128 36h15m-11 8h11m-14 24h14m-11 7h11"/></g>
<rect x="50" y="10" width="76" height="86" rx="9" fill="#1B3980" stroke="#6D9DFF" stroke-width="2"/>
<path d="M62 37V23h14m25 0h13v14M62 68v14h14m25 0h13V68" stroke="#BBD4FF" stroke-width="2.5"/>
<circle cx="88" cy="44" r="11" fill="#76AAFF"/>
<path d="M69 71c1-18 37-18 38 0Z" fill="#76AAFF"/>
<path d="M143 9v12m-6-6h12M21 12v6m-3-3h6" stroke="#669EFF" stroke-width="2.4"/>
</g></svg>"""


def face_list(size=88):
    view = QListWidget()
    view.setIconSize(QSize(size, size))
    view.setViewMode(QListView.IconMode)
    view.setMovement(QListView.Static)
    view.setResizeMode(QListView.Adjust)
    view.setSpacing(4)
    view.setAccessibleName("Reference faces")
    return view


def choose_face(parent, choices):
    if len(choices) == 1:
        return choices[0]
    dialog = QDialog(parent)
    dialog.setWindowTitle("Choose a reference face")
    dialog.resize(580, 390)
    layout = box(dialog, 24)
    layout.addWidget(label("Who should we look for?", "heading"))
    layout.addWidget(label(choices[0].name, "muted", True))
    faces = face_list(110)
    for i, c in enumerate(choices):
        faces.addItem(QListWidgetItem(QIcon(pixmap(c.crop)), f"Face {i + 1}"))
    layout.addWidget(faces)
    ok = button("Use face", dialog.accept, "primary")
    ok.setEnabled(False)
    faces.currentRowChanged.connect(lambda i: ok.setEnabled(i >= 0))
    faces.itemDoubleClicked.connect(dialog.accept)
    layout.addLayout(row(None, button("Skip", dialog.reject), ok))
    picked = choices[faces.currentRow()] if dialog.exec() and faces.currentRow() >= 0 else None
    dialog.deleteLater()
    return picked


class Home(QWidget):
    add = Signal(list)
    search = Signal()

    def __init__(self):
        super().__init__()
        self.refs = []
        self.folder = None
        self.setAcceptDrops(True)
        outer = box(self, 24)
        center = QWidget()
        center.setMaximumWidth(860)
        body = box(center, gap=8)
        outer.addStretch()
        outer.addWidget(center)
        outer.setAlignment(center, Qt.AlignHCenter)
        outer.addStretch()
        center.setMinimumWidth(730)
        body.addWidget(label("New search", "title"))
        body.addWidget(label("Find yourself in thousands of photos.", "sub"))
        body.addSpacing(26)
        main = box(horizontal=True, gap=42)
        body.addLayout(main)
        left = box(gap=13)
        main.addLayout(left, 11)
        left.addWidget(label("Reference photos", "strong"))
        self.stack = QStackedWidget()
        self.stack.setMinimumHeight(228)
        self.stack.setMaximumHeight(300)
        self.drop = button(
            "", self.browse, "drop", tip="Choose reference photos of the same person"
        )
        self.drop.setMinimumWidth(305)
        content = box(self.drop, 12, 8)
        art = label()
        art.setPixmap(render(ART, 158, 96))
        content.addStretch()
        for w in (art, label("Drop photos here", "strong"), label("or click to browse", "value")):
            content.addWidget(w, 0, Qt.AlignCenter)
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
        content.addSpacing(11)
        formats = label(
            "JPG, PNG, WebP, BMP, TIFF" + (", HEIC" if ".heic" in FORMATS else ""), "muted"
        )
        formats.setAttribute(Qt.WA_TransparentForMouseEvents)
        content.addWidget(formats, 0, Qt.AlignCenter)
        content.addStretch()
        self.stack.addWidget(self.drop)
        picked = QWidget()
        picked.setObjectName("panel")
        refbox = box(picked, 12)
        self.faces = face_list()
        refbox.addWidget(self.faces)
        self.remove = button("Remove", self.remove_face, "flat")
        refbox.addLayout(row(button("Add photos", self.browse, "", "plus"), None, self.remove))
        self.stack.addWidget(picked)
        left.addWidget(self.stack, 1)
        left.addWidget(label("Use one or more photos of the same person.", "muted", True))
        right = box(gap=12)
        main.addLayout(right, 10)
        right.addWidget(label("Photo folder", "strong"))
        self.location = button("Choose folder", self.browse_folder, "", "folder")
        self.location.setMinimumHeight(32)
        right.addWidget(self.location)
        right.addWidget(label("Includes photos in all subfolders.", "muted"))
        right.addSpacing(10)
        right.addWidget(label("", "rule"))
        right.addSpacing(8)
        self.threshold = slider("Minimum cosine similarity", 20, 90, 45)
        self.value = label("0.45", "value")
        self.threshold.valueChanged.connect(lambda n: self.value.setText(f"{n / 100:.2f}"))
        right.addLayout(row(label("Match threshold", "strong"), None, self.value))
        right.addWidget(self.threshold)
        right.addLayout(row(label("More results", "muted"), None, label("Closer matches", "muted")))
        right.addStretch()
        self.start = button("Start Search", self.search.emit, "primary", "search")
        self.start.setMinimumHeight(32)
        self.start.setEnabled(False)
        right.addWidget(self.start)
        self.status = label("", "muted")
        self.status.setAlignment(Qt.AlignCenter)
        right.addWidget(self.status)
        body.addSpacing(18)
        body.addWidget(label("", "rule"))
        body.addSpacing(9)
        self.shield = label()
        self.shield.setPixmap(style.icon("shield", style.colors[6], 20).pixmap(20))
        body.addLayout(
            row(
                self.shield,
                label("Privacy Export", "strong"),
                label("Keep your face visible and hide others in exported copies.", "muted"),
                None,
            )
        )

    def refresh(self):
        self.faces.clear()
        for n, ref in enumerate(self.refs, 1):
            item = QListWidgetItem(QIcon(pixmap(ref.crop)), f"Face {n}")
            item.setToolTip(ref.name)
            self.faces.addItem(item)
        self.faces.setCurrentRow(len(self.refs) - 1)
        self.stack.setCurrentIndex(bool(self.refs))
        self.start.setEnabled(bool(self.folder and self.refs))
        self.status.setText(
            "Ready to search"
            if self.folder and self.refs
            else "Choose a folder to continue"
            if self.refs
            else "Add a reference photo to continue"
            if self.folder
            else ""
        )

    def remove_face(self):
        i = self.faces.currentRow()
        if i >= 0:
            self.refs.pop(i)
            self.refresh()

    def browse(self):
        filters = " ".join("*" + ext for ext in sorted(FORMATS))
        names, _ = QFileDialog.getOpenFileNames(
            self, "Choose reference photos", "", f"Photos ({filters})"
        )
        if names:
            self.add.emit([Path(p) for p in names])

    def set_folder(self, path):
        self.folder = path
        self.location.setText(
            self.location.fontMetrics()
            .elidedText(str(path), Qt.ElideMiddle, 225)
            .replace("&", "&&")
        )
        self.location.setToolTip(str(path))
        self.refresh()

    def browse_folder(self):
        name = QFileDialog.getExistingDirectory(
            self, "Choose the photo folder", str(self.folder or "")
        )
        if name:
            self.set_folder(Path(name))

    def dragEnterEvent(self, event):
        if any(url.isLocalFile() for url in event.mimeData().urls()):
            event.acceptProposedAction()

    def dropEvent(self, event):
        files = []
        for url in event.mimeData().urls():
            if url.isLocalFile():
                path = Path(url.toLocalFile())
                if path.is_dir():
                    self.set_folder(path)
                elif path.suffix.lower() in FORMATS:
                    files.append(path)
        if files:
            self.add.emit(files)
        event.acceptProposedAction()


class Settings(QDialog):
    def __init__(self, parent, prefs, db):
        super().__init__(parent)
        self.setWindowTitle("FrameFind settings")
        self.setMinimumSize(530, 585)
        self.db = db
        form = box(self, 26, 15)
        form.addWidget(label("Settings", "heading"))
        theme = QComboBox()
        theme.addItems(["Dark", "Light"])
        theme.setCurrentIndex(int(prefs.value("light", False, type=bool)))
        hardware = QComboBox()
        hardware.addItems(["Automatic · Prefer CUDA", "CPU only"])
        hardware.setCurrentIndex(int(prefs.value("cpu", False, type=bool)))
        theme.setAccessibleName("Appearance")
        hardware.setAccessibleName("Acceleration")
        form.addLayout(row(label("Appearance"), None, theme))
        form.addLayout(row(label("Acceleration"), None, hardware))
        form.addWidget(label("Default export folder", "strong"))
        destination = QLineEdit(prefs.value("destination", ""))
        destination.setAccessibleName("Default export folder")
        destination.setPlaceholderText("Ask each time")

        def browse():
            d = QFileDialog.getExistingDirectory(self, "Default export folder", destination.text())
            if d:
                destination.setText(d)

        form.addLayout(row(destination, button("Browse", browse)))
        form.addWidget(label("", "rule"))
        form.addWidget(label("Privacy & storage", "strong"))
        session = QCheckBox("Session only · Do not read or save the index")
        session.setChecked(prefs.value("session", False, type=bool))
        form.addWidget(session)
        form.addWidget(
            label(
                "Photos stay on this device. The local index stores paths, hashes, face positions and embeddings without encryption. Session mode leaves existing data in place.",
                "muted",
                True,
            )
        )
        self.clear = button("Delete local index", self.delete)
        self.clear.setEnabled(db.exists())
        form.addWidget(self.clear)
        form.addWidget(label("", "rule"))
        form.addWidget(
            label(f"FrameFind {__version__}   /   YuNet 2023mar   ·   SFace 2021dec", "muted")
        )
        form.addLayout(
            row(None, button("Cancel", self.reject), button("Save changes", self.accept, "primary"))
        )

        def save():
            for key, val in [
                ("cpu", bool(hardware.currentIndex())),
                ("light", bool(theme.currentIndex())),
                ("session", session.isChecked()),
                ("destination", destination.text().strip()),
            ]:
                prefs.setValue(key, val)
            prefs.sync()

        self.accepted.connect(save)

    def delete(self):
        if (
            QMessageBox.question(
                self,
                "Clear index",
                "Permanently delete the face index for all folders?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            == QMessageBox.Yes
        ):
            try:
                clear_index(self.db)
                self.clear.setEnabled(False)
            except OSError as e:
                QMessageBox.warning(self, "Could not delete index", str(e))
