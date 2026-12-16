import sys
from pathlib import Path
from PySide6.QtGui import QColor, QFont, QFontDatabase

BG = QColor("#0F1923")
PANEL = QColor("#1F2326")
RED = QColor("#FF4655")
WHITE = QColor("#ECE8E1")
DIM = QColor("#768079")


def resource_path(rel: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return base / rel


def load_fonts():
    for f in sorted(resource_path("assets/fonts").glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(f))


FAMILY = {"tall": "Anton", "wide": "Archivo Wide Black", "body": "Poppins"}


def font(px=15, bold=True, spacing=2.0, kind="body") -> QFont:
    """kind: 'tall' = Anton (judul halaman), 'wide' = Krona One (logo), 'body' = Poppins."""
    f = QFont()
    f.setFamilies([FAMILY[kind], "Bahnschrift", "DejaVu Sans"])
    f.setPixelSize(px)
    f.setWeight(QFont.DemiBold if (kind == "body" and bold) else
                QFont.Medium if kind == "body" else QFont.Normal)
    f.setLetterSpacing(QFont.AbsoluteSpacing, spacing)
    return f


QSS = """
QWidget { color:#ECE8E1; }
QLabel { background:transparent; }
QLineEdit { background:#1F2326; border:none; border-left:3px solid #3A4046;
            padding:8px 12px; font-size:14px; selection-background-color:#FF4655; }
QLineEdit:focus { border-left:3px solid #FF4655; background:#262B2F; }
#panel { background:#1F2326; border-left:4px solid #FF4655; }
#panel QLineEdit, #panel QComboBox { background:#141A20; }
#panel QLineEdit:read-only { background:#181E24; }
QLineEdit:read-only { color:#9AA3A0; background:#1A1F23; }
QComboBox { background:#1F2326; border:none; border-left:3px solid #3A4046;
            padding:8px 12px; font-size:14px; }
QComboBox:focus, QComboBox:on { border-left:3px solid #FF4655; background:#262B2F; }
QComboBox::drop-down { border:none; width:34px; }
QComboBox::down-arrow { image:url(ARROW_URL); width:14px; height:10px; margin-right:12px; }
QComboBox QAbstractItemView { background:#1F2326; color:#ECE8E1; border:1px solid #3A4046;
            selection-background-color:#FF4655; selection-color:#0F1923; outline:none; }
QDateEdit { background:#1F2326; border:none; border-left:3px solid #3A4046; padding:8px 12px; font-size:14px; }
QDateEdit:focus { border-left:3px solid #FF4655; background:#262B2F; }
#panel QDateEdit { background:#141A20; }
QDateEdit::drop-down { border:none; width:34px; }
QDateEdit::down-arrow { image:url(ARROW_URL); width:14px; height:10px; margin-right:12px; }
QCalendarWidget QWidget { background:#1F2326; color:#ECE8E1; }
QCalendarWidget QAbstractItemView { selection-background-color:#FF4655; selection-color:#0F1923; }
QCalendarWidget QToolButton { color:#ECE8E1; background:transparent; }
QCheckBox { color:#ECE8E1; spacing:8px; }
QCheckBox::indicator { width:16px; height:16px; border:1px solid #768079; background:#141A20; }
QCheckBox::indicator:checked { background:#FF4655; border:1px solid #FF4655; }
QTextBrowser { border:none; background:#161C22; }
QTableWidget { font-size:13px; background:#161C22; border:none; gridline-color:transparent;
               alternate-background-color:#1A2128;
               selection-background-color:rgba(255,70,85,90); }
QTableWidget::item { padding:6px; border:none; }
QHeaderView::section { background:#0F1923; color:#FF4655; border:none;
                       padding:8px; font-weight:bold; }
QScrollBar:vertical { background:#0F1923; width:8px; }
QScrollBar::handle:vertical { background:#FF4655; min-height:24px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0; }
QPushButton#back { background:transparent; border:none; color:#FF4655; padding:6px 14px; }
QPushButton#back:hover { color:#ECE8E1; }
"""

QSS = QSS.replace("ARROW_URL", resource_path("assets/arrow_down.png").as_posix())
