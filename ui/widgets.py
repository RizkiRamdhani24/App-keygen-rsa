import random
from shiboken6 import isValid
from PySide6.QtCore import (Property, QEasingCurve, QPoint, QPointF, QPropertyAnimation,
                            QRectF, Qt, QTimer)
from PySide6.QtGui import (QColor, QFontMetrics, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF)
from PySide6.QtWidgets import QAbstractButton, QGraphicsOpacityEffect, QLineEdit, QWidget
from .theme import BG, PANEL, RED, WHITE, DIM, font


# ------------------------------------------------------------------ GLITCH
class GlitchOverlay(QWidget):
    """Snapshot layar -> digeser per irisan + bayangan merah/cyan (~330 ms)."""
    N = 5

    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.hide()
        self.n = 0
        self.timer = QTimer(self)
        self.timer.setInterval(30)
        self.timer.timeout.connect(self._tick)

    @staticmethod
    def _tint(pix, size, col):
        out = QPixmap(pix)
        p = QPainter(out)
        p.setCompositionMode(QPainter.CompositionMode_Multiply)
        p.fillRect(QRectF(0, 0, size.width(), size.height()), col)
        p.end()
        return out

    def start(self):
        if self.timer.isActive():
            return
        par = self.parentWidget()
        self.hide()
        self.setGeometry(par.rect())
        self.snap = par.grab()
        self.red = self._tint(self.snap, par.size(), QColor(255, 60, 80))
        self.cyan = self._tint(self.snap, par.size(), QColor(0, 220, 255))
        self.n = 0
        self.show()
        self.raise_()
        self.timer.start()

    def _tick(self):
        self.n += 1
        if self.n >= self.N:
            self.timer.stop()
            self.hide()
        else:
            self.update()

    def paintEvent(self, _):
        if not hasattr(self, "snap"):
            return
        p = QPainter(self)
        W, H = self.width(), self.height()
        r = self.snap.devicePixelRatio()
        k = 1 - self.n / self.N                       # intensitas menurun
        p.drawPixmap(0, 0, self.snap)
        dx = int(22 * k) + 2
        p.setCompositionMode(QPainter.CompositionMode_Plus)
        p.setOpacity(0.55)
        p.drawPixmap(QPointF(-dx, 0), self.red)
        p.drawPixmap(QPointF(dx, 0), self.cyan)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        p.setOpacity(1)
        for _i in range(random.randint(3, 6)):        # irisan bergeser
            y = random.randint(0, max(1, H - 30))
            h = random.randint(6, 60)
            sx = random.randint(-int(60 * k) - 4, int(60 * k) + 4)
            p.drawPixmap(QRectF(sx, y, W, h), self.snap,
                         QRectF(0, y * r, W * r, h * r))
        if random.random() < 0.6:                     # garis kilat
            p.fillRect(0, random.randint(0, H), W, 2, QColor(255, 70, 85, 160))


def fire(widget):
    """Mulai glitch di jendela yang memuat widget."""
    g = getattr(widget.window(), "glitch", None)
    if g:
        g.start()


# ------------------------------------------------------------------ REVEAL
def reveal(widgets, step=45, dist=30, dur=260, delay=0):
    """Muncul berurutan: fade + geser dari kiri."""
    for i, w in enumerate(widgets):
        eff = QGraphicsOpacityEffect(w)
        eff.setOpacity(0)
        w.setGraphicsEffect(eff)
        token = w._rev = object()          # batalkan reveal lama pada widget ini

        def go(w=w, eff=eff, token=token):
            if not isValid(w) or getattr(w, "_rev", None) is not token:
                return
            end = w.pos()
            a = QPropertyAnimation(eff, b"opacity", w)
            a.setDuration(dur); a.setStartValue(0.0); a.setEndValue(1.0)
            b = QPropertyAnimation(w, b"pos", w)
            b.setDuration(dur); b.setStartValue(end + QPoint(-dist, 0))
            b.setEndValue(end); b.setEasingCurve(QEasingCurve.OutCubic)
            a.finished.connect(lambda: QTimer.singleShot(
                0, lambda: w.setGraphicsEffect(None) if isValid(w) and getattr(w, "_rev", None) is token else None))
            w._anims = (a, b)
            a.start(); b.start()
        QTimer.singleShot(delay + i * step + 30, go)


# ------------------------------------------------------------------ BUTTON
class ValButton(QAbstractButton):
    def __init__(self, text, primary=True, parent=None, glitch=False):
        super().__init__(parent)
        self.setText(text.upper())
        self.primary = primary
        self._h = 0.0
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(46)
        self.setMinimumWidth(190)
        self.setFont(font(13, spacing=1.5))
        self._anim = QPropertyAnimation(self, b"hover", self)
        self._anim.setDuration(200)
        if glitch:
            self.clicked.connect(lambda: fire(self))   # dijalankan sebelum slot lain

    def _get(self): return self._h
    def _set(self, v): self._h = v; self.update()
    hover = Property(float, _get, _set)

    def setPrimary(self, v):
        self.primary = v; self.update()

    def _go(self, v):
        self._anim.stop(); self._anim.setStartValue(self._h)
        self._anim.setEndValue(v); self._anim.start()

    def enterEvent(self, e): self._go(1.0 if self.isEnabled() else 0.0)
    def leaveEvent(self, e): self._go(0.0)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if not self.isEnabled():
            p.setOpacity(0.35)
        w, h, c = self.width(), self.height(), 12
        path = QPainterPath()
        path.moveTo(c, 0); path.lineTo(w, 0); path.lineTo(w, h - c)
        path.lineTo(w - c, h); path.lineTo(0, h); path.lineTo(0, c); path.closeSubpath()
        p.setClipPath(path)
        x = (w + 20) * self._h
        if self.primary:
            p.fillPath(path, RED)
            p.setPen(Qt.NoPen); p.setBrush(WHITE)
            p.drawPolygon(QPolygonF([QPointF(0, 0), QPointF(x, 0),
                                     QPointF(x - 18, h), QPointF(0, h)]))
            txt = BG if self._h > 0.5 else WHITE
        else:
            p.setPen(Qt.NoPen); p.setBrush(QColor(236, 232, 225, 30))
            p.drawPolygon(QPolygonF([QPointF(0, 0), QPointF(x, 0),
                                     QPointF(x - 18, h), QPointF(0, h)]))
            p.setClipping(False)
            p.setPen(QPen(QColor(236, 232, 225, 110), 1.5)); p.setBrush(Qt.NoBrush)
            p.drawPath(path)
            txt = WHITE
        p.setClipping(False)
        p.setPen(txt); p.setFont(self.font())
        p.drawText(QRectF(0, 0, w, h), Qt.AlignCenter, self.text())


# ------------------------------------------------------------------ CARD
class Card(QWidget):
    def __init__(self, title, value="-"):
        super().__init__()
        self.title, self.value = title.upper(), value
        self.setMinimumSize(210, 120)

    def set_value(self, v):
        self.value = v; self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h, c = self.width(), self.height(), 16
        path = QPainterPath()
        path.moveTo(0, 0); path.lineTo(w, 0); path.lineTo(w, h - c)
        path.lineTo(w - c, h); path.lineTo(0, h); path.closeSubpath()
        p.fillPath(path, PANEL)
        p.fillRect(0, 0, 4, h, RED)
        p.setPen(DIM); p.setFont(font(12, spacing=1.5))
        p.drawText(QRectF(22, 14, w - 30, 22), Qt.AlignLeft, self.title)
        p.setPen(WHITE)
        fs = 40
        p.setFont(font(fs, kind="tall", spacing=1))
        while fs > 14 and QFontMetrics(p.font()).horizontalAdvance(str(self.value)) > w - 44:
            fs -= 2; p.setFont(font(fs, kind="tall", spacing=1))
        p.drawText(QRectF(22, 44, w - 30, h - 52), Qt.AlignLeft | Qt.AlignVCenter, str(self.value))


# ------------------------------------------------------------------ BACKGROUND
class Backdrop(QWidget):
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), BG)
        p.setPen(QPen(QColor(255, 255, 255, 7), 1))
        for x in range(0, w + h, 30):
            p.drawLine(x, 0, x - h, h)
        p.setPen(Qt.NoPen); p.setBrush(QColor(255, 70, 85, 22))
        p.drawPolygon(QPolygonF([QPointF(w * .62, 0), QPointF(w * .78, 0),
                                 QPointF(w * .46, h), QPointF(w * .30, h)]))
        p.setBrush(QColor(255, 70, 85, 12))
        p.drawPolygon(QPolygonF([QPointF(w * .82, 0), QPointF(w * .90, 0),
                                 QPointF(w * .58, h), QPointF(w * .50, h)]))


# ------------------------------------------------------------------ WINDOW BUTTONS
class WinBtn(QAbstractButton):
    """Tombol minimize / maximize / close yang digambar sendiri (tanpa font)."""
    def __init__(self, kind):
        super().__init__()
        self.kind, self.maximized = kind, False
        self.setFixedSize(46, 34); self.setCursor(Qt.PointingHandCursor)

    def enterEvent(self, e): self.update()
    def leaveEvent(self, e): self.update()

    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        if self.underMouse():
            p.fillRect(self.rect(), RED if self.kind == "close" else QColor(255, 255, 255, 28))
        p.setPen(QPen(WHITE, 1.5)); p.setBrush(Qt.NoBrush)
        cx, cy = w / 2, h / 2
        if self.kind == "min":
            p.drawLine(QPointF(cx - 6, cy + 3), QPointF(cx + 6, cy + 3))
        elif self.kind == "max":
            if self.maximized:
                p.drawRect(QRectF(cx - 3, cy - 7, 9, 9)); p.drawRect(QRectF(cx - 6, cy - 3, 9, 9))
            else:
                p.drawRect(QRectF(cx - 6, cy - 6, 12, 12))
        else:
            p.drawLine(QPointF(cx - 6, cy - 6), QPointF(cx + 6, cy + 6))
            p.drawLine(QPointF(cx - 6, cy + 6), QPointF(cx + 6, cy - 6))


# ------------------------------------------------------------------ PASSWORD + IKON MATA
def eye_icon(open_eye: bool) -> QIcon:
    pm = QPixmap(48, 48); pm.fill(Qt.transparent)
    p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(WHITE if open_eye else QColor('#A8B0AC'), 5.4, Qt.SolidLine, Qt.RoundCap))
    path = QPainterPath(); path.moveTo(5, 24); path.quadTo(24, 4, 43, 24); path.quadTo(24, 44, 5, 24)
    p.drawPath(path); p.drawEllipse(QPointF(24, 24), 8, 8)
    if not open_eye:
        p.setPen(QPen(RED, 5.4, Qt.SolidLine, Qt.RoundCap)); p.drawLine(QPointF(9, 40), QPointF(39, 8))
    p.end()
    return QIcon(pm)


class PasswordEdit(QLineEdit):
    """Input password dengan ikon mata untuk melihat/menyembunyikan isinya."""
    def __init__(self):
        super().__init__()
        self._ic = (eye_icon(False), eye_icon(True))
        self.act = self.addAction(self._ic[0], QLineEdit.TrailingPosition)
        self.act.triggered.connect(self.toggle)
        self.reset_mode()

    def reset_mode(self):
        self.setEchoMode(QLineEdit.Password)
        self.act.setIcon(self._ic[0]); self.act.setToolTip("Tampilkan password")

    def toggle(self):
        show = self.echoMode() == QLineEdit.Password
        self.setEchoMode(QLineEdit.Normal if show else QLineEdit.Password)
        self.act.setIcon(self._ic[1 if show else 0])
        self.act.setToolTip("Sembunyikan password" if show else "Tampilkan password")

    def reset(self):
        self.clear(); self.reset_mode()
