"""Aplikasi GUI bergaya Valorant. Jalankan: python main_gui.py"""
import sys
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QLabel
from backend import Backend
from ui.theme import QSS, font, load_fonts
from ui.window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    load_fonts()
    app.setFont(font(13, bold=False, spacing=0.3))
    app.setStyleSheet(QSS)
    be = Backend()
    if be.needs_seed():                      # pertama kali: buat kunci + data demo
        sp = QLabel("MENYIAPKAN DATA DEMO ...\nMEMBUAT KUNCI RSA-3072")
        sp.setWindowFlag(Qt.FramelessWindowHint); sp.setFont(font(20, kind="tall", spacing=2))
        sp.setStyleSheet("background:#0F1923;color:#FF4655;padding:40px;border-left:4px solid #FF4655;")
        sp.show(); app.processEvents()
        be.seed(); sp.close()
    win = MainWindow(be)
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
