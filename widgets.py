import math, random, threading, time
from PyQt6.QtCore import (Qt, QTimer, QRectF, pyqtSignal, QPropertyAnimation,
                          QEasingCurve, pyqtProperty, QSize)
from PyQt6.QtGui import QPainter, QColor, QPen, QFont, QFontMetrics
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QPushButton, QFrame, QGraphicsOpacityEffect)
from theme import T, S, PLAY_QSS, TITLEBTN_QSS, qss, MONO, ELIDE
from netprobe import ping_server



HOST, PORT = "26.15.9.151", 25565   # твой Radmin-сервер из mc_core


def qc(color, alpha=None):
    c = QColor(color)
    if alpha is not None:
        c.setAlpha(alpha)
    return c


def frame_corners(p, x, y, w, h, color, size=14, width=2):
    p.setPen(QPen(QColor(color), width))
    for cx, cy, dx, dy in ((x, y, 1, 1), (x + w, y, -1, 1),
                           (x, y + h, 1, -1), (x + w, y + h, -1, -1)):
        p.drawLine(cx, cy, cx + dx * size, cy)
        p.drawLine(cx, cy, cx, cy + dy * size)


def heat_color(ratio):
    c_a, c_b, c_c = QColor(T["accent"]), QColor("#e0a24f"), QColor("#e0523f")
    ratio = max(0.0, min(1.0, ratio))
    if ratio <= 0.5:
        t, c1, c2 = ratio / 0.5, c_a, c_b
    else:
        t, c1, c2 = (ratio - 0.5) / 0.5, c_b, c_c
    return QColor(int(c1.red() + (c2.red() - c1.red()) * t),
                  int(c1.green() + (c2.green() - c1.green()) * t),
                  int(c1.blue() + (c2.blue() - c1.blue()) * t))


def caption_label(text):
    lbl = QLabel(text)
    lbl.setStyleSheet(f"color: {T['dim']}; font-family: '{MONO}'; "
                      f"font-size: {S(11)}px; letter-spacing: 3px;")
    return lbl


class ServersPanel(QWidget):
    status_ready = pyqtSignal(object)
    ROW_H = 60

    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows = [("STEAM_PANICK", "main"), ("EDEM 2.0", "locked"), ("PANDORA", "locked")]
        self.active = False
        self.ping = None          # (ok, ms)
        self.flash_tick = [-1, -1, -1]
        self.glob_tick = 0
        self.setMinimumHeight(200)
        self.anim = QTimer(self)
        self.anim.timeout.connect(self._tick)
        self.anim.start(33)
        self.poll_timer = None
        self.status_ready.connect(self._apply_ping)

    def activate(self):
        self.active = True
        self._poll()
        if self.poll_timer is None:
            self.poll_timer = QTimer(self)
            self.poll_timer.timeout.connect(self._poll)
        self.poll_timer.start(10000)

    def _poll(self):
        threading.Thread(target=self._poll_job, daemon=True).start()

    def _poll_job(self):
        self.status_ready.emit(ping_server(HOST, PORT))

    def _apply_ping(self, res):
        self.ping = res
        self.update()

    def _tick(self):
        self.glob_tick += 1
        busy = any(t >= 0 and self.glob_tick - t < 28 for t in self.flash_tick)
        if self.active or busy:
            self.update()

    def _row_at(self, y):
        return max(0, min(2, (y - 12) // self.ROW_H))

    def mousePressEvent(self, e):
        i = self._row_at(e.position().toPoint().y())
        if self.rows[i][1] == "locked":
            self.flash_tick[i] = self.glob_tick

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(0, 0, w, h, QColor(T["panel"]))
        p.setPen(QPen(QColor(T["border"]), 1))
        p.drawRect(0, 0, w - 1, h - 1)

        y = 12
        for i, (name, kind) in enumerate(self.rows):
            rh = self.ROW_H
            rect = QRectF(6, y, w - 12, rh - 8)
            flashing = (kind == "locked" and self.flash_tick[i] >= 0 and
                        self.glob_tick - self.flash_tick[i] < 28)
            if flashing:
                phase = (self.glob_tick - self.flash_tick[i]) / 28.0
                pulse = (math.sin(phase * math.pi * 6) + 1) / 2
                a = int(255 * (1.0 - phase))
                p.fillRect(rect, qc("#3a1214", max(30, int(110 + 100 * pulse))))
                edge = qc("#c0392b", a)
                status, scol, ncol = "ДОСТУП ЗАКРЫТ", "#ff6b5e", "#ff8a80"
            elif kind == "locked":
                p.fillRect(rect, QColor("#141a1c"))
                edge = QColor(T["border"])
                status, scol, ncol = "ЗАБЛОКИРОВАНО", "#6b777b", "#4a5558"
            else:
                p.fillRect(rect, QColor(T["panel2"]))
                edge = QColor(T["border2"])
                ncol = T["text"]
                if not self.active:
                    status, scol = "ОЖИДАЕТСЯ ВКЛЮЧЕНИЕ", T["warn"]
                elif self.ping and self.ping[0]:
                    status, scol = f"АКТИВЕН · {self.ping[1]} МС", T["accent"]
                else:
                    status, scol = "АКТИВЕН · СЕРВЕР НЕ ОТВЕЧАЕТ", T["warn"]

            p.setPen(QPen(edge, 1))
            p.drawRect(rect)
            p.fillRect(6, y, 3, rh - 8, edge)
            p.setFont(QFont(MONO, S(11), QFont.Weight.Bold))
            p.setPen(QColor(ncol))
            p.drawText(16, y + 18, name)
            p.setPen(QColor(scol))
            p.setFont(QFont(MONO, S(9)))
            p.drawText(w - 16 - p.fontMetrics().horizontalAdvance(status),
                       y + 18, status)
            y += rh


class BuildCard(QFrame):
    clicked = pyqtSignal()

    def __init__(self, name, sub, locked=False, parent=None):
        super().__init__(parent)
        self.name, self.sub, self.locked = name, sub, locked
        self.selected = False
        self.flash_tick = -1
        self.glob_tick = 0
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(66)
        self.anim = QTimer(self)
        self.anim.timeout.connect(self._anim)
        if self.locked:
            self.anim.start(33)

    def _anim(self):
        self.glob_tick += 1
        self.update()

    def start_flash(self):
        self.flash_tick = self.glob_tick

    def set_selected(self, sel):
        self.selected = sel
        self.update()

    def mousePressEvent(self, e):
        self.clicked.emit()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        flashing = self.locked and self.flash_tick >= 0 and \
                   self.glob_tick - self.flash_tick < 28
        if flashing:
            phase = (self.glob_tick - self.flash_tick) / 28.0
            pulse = (math.sin(phase * math.pi * 6) + 1) / 2
            a = int(255 * (1.0 - phase))
            p.fillRect(0, 0, w, h, qc("#3a1214", max(30, int(120 + 110 * pulse))))
            edge = qc("#c0392b", a)
            title, tcol = self.name, "#ff8a80"
            status, scol = "ДОСТУП ЗАКРЫТ", "#ff6b5e"
        elif self.locked:
            p.fillRect(0, 0, w, h, QColor("#141a1c"))
            edge = QColor(T["border"])
            title, tcol = self.name, "#4a5558"
            status, scol = "СИМУЛЯЦИЯ НЕДОСТУПНА", "#6b777b"
        else:
            p.fillRect(0, 0, w, h, QColor(T["panel2"] if self.selected else T["panel"]))
            edge = QColor(T["accent"] if self.selected else T["border"])
            title, tcol = self.name, None
            status, scol = ("LINK: SYNCED" if self.selected else "LINK: STANDBY"), None

        p.setPen(QPen(edge, 1))
        p.drawRect(0, 0, w - 1, h - 1)
        p.fillRect(0, 0, 3, h, edge)
        p.setPen(QColor(tcol) if tcol else
                 (QColor(T["accent"]) if self.selected else QColor(T["text"])))
        p.setFont(QFont(MONO, S(13), QFont.Weight.Bold))
        p.drawText(16, 28, title)
        if not self.locked:
            p.setPen(QColor(T["dim"]))
            p.setFont(QFont(MONO, S(9)))
            p.drawText(16, 48, self.sub)
        p.setPen(QColor(scol) if scol else
                 (QColor(T["accent"]) if self.selected else QColor(T["border2"])))
        p.setFont(QFont(MONO, S(8)))
        p.drawText(w - 14 - p.fontMetrics().horizontalAdvance(status), h - 12, status)


class GlitchTitle(QLabel):
    def __init__(self, text, parent=None):
        super().__init__(text, parent)
        self.base = text
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(400)

    def _tick(self):
        if random.random() < 0.22:
            chars = list(self.base)
            for _ in range(2):
                i = random.randrange(len(chars))
                if chars[i] != " ":
                    chars[i] = random.choice("▓▒░#/\\|")
            self.setText("".join(chars))
            QTimer.singleShot(90, lambda: self.setText(self.base))

    def restyle(self):
        self.setFixedWidth(int(S(250)))
        self.setStyleSheet(f"color: {T['accent']}; font-family: '{MONO}'; "
                           f"font-size: {S(20)}px; font-weight: bold; letter-spacing: 4px;")


class TitleBar(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedHeight(S(48))
        self._dragging = False
        self._offset = None
        lay = QHBoxLayout(self)
        lay.setContentsMargins(S(24), 0, S(12), 0)
        lay.setSpacing(S(12))
        self.title = GlitchTitle("ПАНЕЛЬ ОПЕРАТОРА")
        self.title.restyle()
        lay.addWidget(self.title)
        sub = QLabel("// ЕДИНАЯ СИСТЕМА ДОСТУПА")
        sub.setStyleSheet(f"color: {T['dim']}; font-family: '{MONO}'; font-size: {S(11)}px;")
        lay.addWidget(sub)
        lay.addStretch()
        self.lbl_clock = QLabel()
        self.lbl_clock.setStyleSheet(
            f"color: {T['text']}; font-family: '{MONO}'; font-size: {S(13)}px;")
        lay.addWidget(self.lbl_clock)
        btn_min = QPushButton("—")
        btn_min.setFixedSize(34, 26)
        btn_min.setStyleSheet(TITLEBTN_QSS)
        btn_min.clicked.connect(lambda: self.window().showMinimized())
        lay.addWidget(btn_min)
        btn_max = QPushButton("□")
        btn_max.setFixedSize(34, 26)
        btn_max.setStyleSheet(TITLEBTN_QSS)
        btn_max.clicked.connect(self._toggle_max)
        lay.addWidget(btn_max)
        btn_close = QPushButton("✕")
        btn_close.setObjectName("closeBtn")
        btn_close.setFixedSize(34, 26)
        btn_close.setStyleSheet(TITLEBTN_QSS)
        btn_close.clicked.connect(lambda: self.window().close())
        lay.addWidget(btn_close)
        self.clock_timer = QTimer(self)
        self.clock_timer.timeout.connect(self._tick_clock)
        self.clock_timer.start(500)

    def _toggle_max(self):
        w = self.window()
        w.showNormal() if (w.isFullScreen() or w.isMaximized()) else w.showMaximized()

    def _tick_clock(self):
        self.lbl_clock.setText(time.strftime("%H:%M:%S"))

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._offset = (e.globalPosition().toPoint() -
                            self.window().frameGeometry().topLeft())

    def mouseMoveEvent(self, e):
        if self._dragging:
            self.window().move(e.globalPosition().toPoint() - self._offset)

    def mouseReleaseEvent(self, e):
        self._dragging = False

    def mouseDoubleClickEvent(self, e):
        self._toggle_max()

class StatusOverlay(QWidget):
    """Консоль-накладка поверх портрета. Видна во время запуска игры."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._lines = []
        self._progress = None
        self._state = "busy"
        self.tick = 0
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        self._fx = QGraphicsOpacityEffect(self)
        self._fx.setOpacity(0.0)
        self.setGraphicsEffect(self._fx)
        self._fade = QPropertyAnimation(self._fx, b"opacity", self)
        self._fade.setDuration(350)

        self.anim = QTimer(self)
        self.anim.timeout.connect(self._tick)
        self.anim.start(33)
        self.hide()

    def _tick(self):
        if self.isVisible():
            self.tick += 1
            self.update()

    def begin(self):
        self._lines = []
        self._progress = None
        self._state = "busy"
        self.log("ПОДГОТОВКА СИМУЛЯЦИИ")
        self._fade_to(1.0)

    def log(self, text, color=None):
        self._lines.append((str(text).upper(), color))
        self._lines = self._lines[-9:]
        self.update()

    def progress(self, value):
        self._progress = max(0.0, min(1.0, value))
        self.update()

    def finish(self, ok=True):
        self._state = "done" if ok else "error"
        self.update()
        QTimer.singleShot(1500, lambda: self._fade_to(0.0, hide_after=True))

    def _fade_to(self, value, hide_after=False):
        self._fade.stop()
        self._fade.setStartValue(self._fx.opacity())
        self._fade.setEndValue(value)
        try:
            self._fade.finished.disconnect()
        except TypeError:
            pass
        if hide_after:
            self._fade.finished.connect(self.hide)
        self.show()
        self.raise_()
        self._fade.start()

    def paintEvent(self, e):
        if self._fx.opacity() < 0.02:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        if w < 40 or h < 40:
            return

        col = QColor("#ff5c4d") if self._state == "error" else QColor(T["accent"])
        p.fillRect(0, 0, w, h, QColor(6, 12, 14, 224))
        p.setPen(QPen(QColor(79, 209, 197, 10) if self._state != "error"
                      else QColor(255, 92, 77, 12), 1))
        for y in range(0, h, 4):
            p.drawLine(0, y, w, y)
        frame_corners(p, 5, 5, w - 10, h - 10, col.name(), size=12, width=1)

        p.setFont(QFont(MONO, S(9), QFont.Weight.Bold))
        p.setPen(col)
        p.drawText(14, 22, "СИНХРОНИЗАЦИЯ // КОНСОЛЬ")

        cx, cy, r = w // 2, h // 2 - 30, 15
        p.setPen(QPen(col, 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(QRectF(cx - r, cy - r, r * 2, r * 2),
                  (self.tick * 5) % 360 * 16, 110 * 16)

        fm = QFontMetrics(QFont(MONO, S(9)))
        line_h = fm.height() + 4
        y = h - 52 - line_h * len(self._lines)
        for i, (txt, lc) in enumerate(self._lines):
            age = len(self._lines) - 1 - i
            c = QColor(lc) if lc else QColor(col)
            c.setAlpha(max(70, 230 - age * 40))
            p.setPen(c)
            p.setFont(QFont(MONO, S(9)))
            p.drawText(QRectF(14, y, w - 28, line_h),
                       Qt.AlignmentFlag.AlignVCenter,
                       fm.elidedText(txt, ELIDE, w - 34))
            y += line_h

        bw = min(240, w - 50)
        bx, by = (w - bw) // 2, h - 40
        p.setPen(QPen(QColor(T["border2"]), 1))
        p.setBrush(QColor("#0a1416"))
        p.drawRect(QRectF(bx, by, bw, 10))
        p.setBrush(Qt.BrushStyle.NoBrush)

        if self._progress is not None:
            fill = int((bw - 4) * self._progress)
            p.fillRect(QRectF(bx + 2, by + 2, fill, 6), col)
            p.setFont(QFont(MONO, S(8)))
            p.setPen(QColor(T["dim"]))
            p.drawText(bx + bw + 6, by + 9, f"{int(self._progress * 100):03d}%")
        else:
            off = (self.tick * 3) % 24
            p.save()
            p.setClipRect(QRectF(bx + 2, by + 2, bw - 4, 6))
            p.setPen(QPen(col, 6))
            x = bx + 2 - 24 + off
            while x < bx + bw:
                p.drawLine(int(x), by + 9, int(x + 9), by + 1)
                x += 24
            p.restore()
class ToggleSwitch(QWidget):
    """Ползунок ВКЛ/ВЫКЛ в стиле панели оператора.
    API совместим с QCheckBox: isChecked()/setChecked()/stateChanged."""

    stateChanged = pyqtSignal(bool)

    def __init__(self, text, parent=None):
        super().__init__(parent)
        self.label = text
        self._checked = False
        self._pos = 0.0          # 0..1 — положение бегунка
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(S(30))
        self._anim = QPropertyAnimation(self, b"handlePos", self)
        self._anim.setDuration(150)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    # --- публичный API как у QCheckBox ---
    def isChecked(self):
        return self._checked

    def setChecked(self, on):
        on = bool(on)
        if on != self._checked:
            self._checked = on
            self._slide()
            self.stateChanged.emit(on)
        else:
            self._pos = 1.0 if on else 0.0
            self.update()

    def toggle(self):
        self.setChecked(not self._checked)

    # --- анимация ---
    def _slide(self):
        self._anim.stop()
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(1.0 if self._checked else 0.0)
        self._anim.start()

    def _get_pos(self):
        return self._pos

    def _set_pos(self, v):
        self._pos = float(v)
        self.update()

    handlePos = pyqtProperty(float, _get_pos, _set_pos)

    def mousePressEvent(self, e):
        self.toggle()

    def sizeHint(self):
        fm = QFontMetrics(QFont(MONO, S(11)))
        return QSize(fm.horizontalAdvance(self.label) + S(80), S(30))

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        on = self._checked
        tw, th = S(46), S(20)
        ty = (h - th) // 2
        tx = w - tw - 2
        track = QColor(T["accent"]) if on else QColor(T["panel2"]).darker(160)
        edge = QColor(T["accent"]) if on else QColor(T["border"])
        p.setPen(QPen(edge, 1))
        p.setBrush(track)
        p.drawRoundedRect(QRectF(tx, ty, tw, th), th / 2, th / 2)
        if on:  # свечение включённого трека
            p.setPen(Qt.PenStyle.NoPen)
            p.setOpacity(0.22)
            p.drawRoundedRect(QRectF(tx - 2, ty - 2, tw + 4, th + 4),
                              th / 2, th / 2)
            p.setOpacity(1.0)
        # бегунок
        r = th - S(6)
        px = tx + 3 + self._pos * (tw - r - S(6))
        p.setPen(QPen(edge, 1))
        p.setBrush(QColor(T["panel"]) if not on
                   else QColor(T["accent"]).darker(220))
        p.drawEllipse(QRectF(px, ty + 3, r, r))
        # подпись: включено — ярко, выключено — глухо
        p.setPen(QColor(T["text"] if on else T["dim"]))
        p.setFont(QFont(MONO, S(11), QFont.Weight.Bold))
        p.drawText(QRectF(0, 0, w - tw - S(10), h),
                   Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                   self.label)
