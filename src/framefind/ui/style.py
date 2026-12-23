from PIL.ImageQt import ImageQt
from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPalette, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QApplication,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from ..resources import ROOT

PATHS = {
    "settings": "M10 3h4l.6 2.1 1.8 1 2.1-.5 2 3.5-1.5 1.6v2.5l1.5 1.7-2 3.5-2.1-.5-1.8 1L14 21h-4l-.6-2.1-1.8-1-2.1.5-2-3.5L5 13.2v-2.5L3.5 9l2-3.5 2.1.5 1.8-1z M15.2 12a3.2 3.2 0 1 1-6.4 0 3.2 3.2 0 1 1 6.4 0",
    "cpu": "M5 5h14v14H5zM9 9h6v6H9zM9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3m14-6h3m-3 6h3",
    "folder": "M3 18V6a2 2 0 0 1 2-2h5l2 3h7a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2zM3 10h18",
    "search": "M17 10.5a6.8 6.8 0 1 1-13.6 0 6.8 6.8 0 1 1 13.6 0M15 15l6 6",
    "shield": "M12 2l8 3v6q0 7-8 11-8-4-8-11V5zM8.8 11.8l2.2 2.3 4.6-5",
    "plus": "M5 12h14M12 5v14",
    "left": "M14 5l-7 7 7 7",
    "right": "M10 5l7 7-7 7",
    "export": "M4 15v4h16v-4M12 15V3M7 8l5-5 5 5",
    "pause": "M8 5v14M16 5v14",
    "close": "M6 6l12 12M6 18L18 6",
}
DARK = ("#0B0B0D", "#151518", "#202024", "#303036", "#F5F5F7", "#A2A3AE", "#80A8FF", "#152448")
LIGHT = ("#F5F6FA", "#FFFFFF", "#ECEFF5", "#D6DAE4", "#14161C", "#585E70", "#215BD8", "#E2EBFF")
colors = DARK


def initialize(app: QApplication):
    app.setStyle("Fusion")
    family = QFontDatabase.addApplicationFont(str(ROOT / "assets" / "Inter.ttf"))
    font = QFont(QFontDatabase.applicationFontFamilies(family)[0] if family >= 0 else "Segoe UI")
    font.setPixelSize(14)
    app.setFont(font)
    app.setWindowIcon(QIcon(str(ROOT / "assets" / "framefind.svg")))


def icon(name, color=None, size=18):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{PATHS[name]}" fill="none" stroke="{color or colors[4]}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    return QIcon(render(svg, size, size))


def render(svg, w, h):
    px = QPixmap(w * 2, h * 2)
    px.fill(Qt.transparent)
    p = QPainter(px)
    QSvgRenderer(svg.encode()).render(p)
    p.end()
    px.setDevicePixelRatio(2)
    return px


def pixmap(image):
    return QPixmap.fromImage(ImageQt(image.convert("RGBA")))


def theme(light=False):
    global colors
    colors = LIGHT if light else DARK
    bg, surface, hover, line, fg, muted, blue, tint = colors
    app = QApplication.instance()
    palette = app.style().standardPalette()
    for role, color in [
        (QPalette.Window, bg),
        (QPalette.Text, fg),
        (QPalette.WindowText, fg),
        (QPalette.Base, surface),
        (QPalette.Button, surface),
        (QPalette.ButtonText, fg),
        (QPalette.Highlight, "#3068FA"),
        (QPalette.HighlightedText, "#FFFFFF"),
        (QPalette.ToolTipBase, surface),
        (QPalette.ToolTipText, fg),
    ]:
        palette.setColor(role, QColor(color))
    app.setPalette(palette)
    assets = (ROOT / "assets").as_posix()
    app.setStyleSheet(f"""
    QWidget {{color:{fg}; selection-background-color:#3068fa; selection-color:white;}}
    QMainWindow, QDialog, QMessageBox, #page {{ background:{bg}; }}
    #bar {{background:{bg}; border-bottom:1px solid {line};}}
    #footer {{border-top:1px solid {line};}}
    #panel {{background:{surface};border-radius:10px;border:1px solid {line};}}
    #rail {{background:{surface};border-right:1px solid {line};}}
    #rule {{background:{line}; max-height:1px; min-height:1px;}}
    QLabel {{background:transparent; border:0;}}
    QLabel#title {{font-size:32px; font-weight:650;}}
    QLabel#heading {{font-size:21px; font-weight:620;}}
    QLabel#brand {{font-size:20px; font-weight:680;}}
    QLabel#strong {{font-size:15px; font-weight:600;}}
    QLabel#muted {{color:{muted}; font-size:13px;}}
    QLabel#sub {{color:{muted}; font-size:15px;}}
    QLabel#value {{color:{blue};font-weight:600;}}
    QLabel#warning {{color:{"#945000" if light else "#FFCA80"};font-size:13px;}}
    QToolTip {{color:{fg};background:{surface};padding:5px;border:1px solid {line};}}
    QPushButton, QComboBox, QLineEdit {{background:{surface};border:1px solid {line};
        padding:8px 13px; border-radius:7px; min-height:20px; font-weight:500;}}
    QLineEdit {{background:{bg};}}
    QPushButton#flat {{border-color:transparent; background:transparent;}}
    QPushButton:hover, QPushButton#flat:hover, QComboBox:hover {{background:{hover};}}
    QPushButton:pressed, QPushButton:checked {{background:{tint};border-color:{blue};}}
    QPushButton#primary {{ background:#3068fa; color:white; border-color:#4377ff; font-weight:600;}}
    QPushButton#primary:hover {{ background:#437aff;}}
    QPushButton#primary:pressed {{ background:#2257de;}}
    QPushButton:disabled {{color:{muted};background:{hover};}}
    QPushButton#primary:disabled {{background:{"#799AEC" if light else "#224294"};color:{"#FFFFFF" if light else "#BBCDFB"};border-color:transparent;}}
    QPushButton:focus, QLineEdit:focus, QComboBox:focus, QListView:focus {{border:1px solid {blue};}}
    QPushButton#drop {{background:{surface};border:1px dashed {muted};border-radius:11px;}}
    QPushButton#drop:hover, QPushButton#drop:focus {{background:{tint};border-color:{blue};}}
    QComboBox {{padding-right:23px;}}
    QComboBox::drop-down {{border:0;width:28px;}}
    QComboBox::down-arrow {{image:url("{assets}/down.svg");width:14px;height:14px;}}
    QComboBox QAbstractItemView {{background:{surface};outline:none;padding:5px;}}
    QComboBox QAbstractItemView::item {{padding:6px;}}
    QCheckBox {{spacing:8px;}}
    QCheckBox::indicator {{width:15px;height:15px;border:1px solid {muted};border-radius:4px;}}
    QCheckBox::indicator:checked {{background:#3068FA;border-color:#3068FA;image:url("{assets}/check.svg");}}
    QCheckBox::indicator:focus, QCheckBox::indicator:hover {{border-color:{blue};}}
    QSlider::groove:horizontal {{height:5px;background:{line};border-radius:2px;}}
    QSlider::sub-page:horizontal {{background:#3976ff;border-radius:2px;}}
    QSlider::handle:horizontal {{background:white;width:13px;border:3px solid #3976ff;margin:-7px 0;border-radius:9px;}}
    QSlider:focus::handle:horizontal {{border-color:{blue};}}
    QProgressBar {{background:{line};border:0;border-radius:3px;height:6px;max-height:6px;}}
    QProgressBar::chunk {{background:#3976ff;border-radius:3px;}}
    QListView, QScrollArea, QGraphicsView {{background:transparent;border:1px solid transparent;}}
    QListView::item {{border-radius:6px; padding:5px;}}
    QListView::item:selected {{background:{tint};color:{fg};}}
    QScrollBar:vertical {{background:transparent;width:10px;}}
    QScrollBar::handle:vertical {{background:{line};border-radius:4px;min-height:30px;}}
    QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {{height:0;}}
    """)
    for b in app.allWidgets():
        if isinstance(b, QPushButton) and b.property("symbol"):
            b.setIcon(icon(b.property("symbol"), "white" if b.objectName() == "primary" else fg))


def box(parent=None, margin=0, gap=12, horizontal=False):
    layout = (QHBoxLayout if horizontal else QVBoxLayout)(parent)
    layout.setContentsMargins(margin, margin, margin, margin)
    layout.setSpacing(gap)
    return layout


def row(*items, gap=10):
    layout = box(gap=gap, horizontal=True)
    for item in items:
        if item is None:
            layout.addStretch()
        else:
            layout.addWidget(item)
    return layout


def label(text="", kind="", wrap=False):
    w = QLabel()
    w.setTextFormat(Qt.PlainText)
    w.setText(text)
    w.setObjectName(kind)
    w.setWordWrap(wrap)
    if wrap:
        policy = QSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        policy.setHeightForWidth(True)
        w.setSizePolicy(policy)
    return w


def button(text, slot=None, kind="", symbol="", tip=""):
    b = QPushButton(text)
    b.setObjectName(kind)
    b.setCursor(Qt.PointingHandCursor)
    b.setAutoDefault(False)
    if symbol:
        b.setProperty("symbol", symbol)
        b.setIcon(icon(symbol, "white" if kind == "primary" else None))
        b.setIconSize(QSize(18, 18))
    if slot:
        b.clicked.connect(slot)
    if tip:
        b.setToolTip(tip)
        b.setAccessibleName(tip)
    return b


def slider(name, lo, hi, value):
    s = QSlider(Qt.Horizontal)
    s.setRange(lo, hi)
    s.setValue(value)
    s.setAccessibleName(name)
    s.setMinimumHeight(24)
    return s


def fade(widget: QWidget):
    effect = QGraphicsOpacityEffect(widget)
    widget.setGraphicsEffect(effect)
    anim = QPropertyAnimation(effect, b"opacity", effect)
    anim.setDuration(160)
    anim.setEasingCurve(QEasingCurve.OutCubic)
    anim.setStartValue(0.42)
    anim.setEndValue(1.0)
    anim.finished.connect(lambda: widget.setGraphicsEffect(None))
    anim.start()
