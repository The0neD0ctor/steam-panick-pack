import os, json, math, threading, traceback
from PyQt6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QPushButton, QLineEdit, QFrame, QPlainTextEdit, QCheckBox,
                             QDialog, QProgressBar, QMessageBox, QSizeGrip, QApplication,
                             QScrollArea)
from PyQt6.QtCore import (Qt, pyqtSignal, QTimer, QVariantAnimation,
                          QPropertyAnimation, QEasingCurve, QRectF,
                          QThread)
from PyQt6.QtGui import QImage, QFont, QFontMetrics, QColor, QPainter, QTextCursor
from theme import T, S, qss, PLAY_QSS, MONO, ELIDE
from skin2d import SkinWidget, convert_skin, make_default_skin
from widgets import ToggleSwitch
import updater
import sound


try:
    import mc_core
except ImportError:
    mc_core = None


ACCENT = T.get("accent", "#59d8c9")
BG     = T.get("bg", "#0b0e11")
BG2    = T.get("bg2", "#10141a")
CARD   = T.get("card", "#12171e")
BORDER = T.get("border", "#1e2630")
DIM    = T.get("dim", "#5d6b78")
ERR    = "#ff5c4d"
OK     = "#7cffb2"
WARN   = "#ffb454"

CFG_PATH = os.path.join(os.path.expanduser("~"), ".steam_panick", "panel_config.json")

def load_cfg():
    try:
        with open(CFG_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def save_cfg(cfg):
    os.makedirs(os.path.dirname(CFG_PATH), exist_ok=True)
    with open(CFG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f)

def _mix(c1, c2, t):
    a, b = QColor(c1), QColor(c2)
    return QColor(round(a.red()+(b.red()-a.red())*t),
                  round(a.green()+(b.green()-a.green())*t),
                  round(a.blue()+(b.blue()-a.blue())*t))


class PulseDot(QWidget):
    """Пульсирующая точка статуса."""
    def __init__(self, color=OK, pulsing=True):
        super().__init__()
        self._color, self._pulsing, self._phase = QColor(color), pulsing, 0.0
        self.setFixedSize(10, 10)
        self._t = QTimer(self, interval=40, timeout=self._tick)
        if pulsing:
            self._t.start()

    def _tick(self):
        self._phase = (self._phase + 0.06) % (2 * math.pi)
        self.update()

    def set_state(self, color, pulsing=True):
        self._color, self._pulsing = QColor(color), pulsing
        (self._t.start if pulsing else self._t.stop)()
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        a = (0.45 + 0.55 * (0.5 + 0.5 * math.sin(self._phase))) if self._pulsing else 1.0
        c = QColor(self._color); c.setAlphaF(a)
        p.setBrush(c); p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(self.rect().adjusted(1, 1, -1, -1))


class TopBar(QWidget):
    """Верхняя панель: название, часы, настройки и кнопки окна.
    За неё перетаскивается окно; двойной клик — разворот/возврат."""
    def __init__(self, win, on_settings):
        super().__init__()
        self._win = win
        self._drag = None
        self.setFixedHeight(52)
        self.setStyleSheet(f"background:{BG2}; border-bottom:1px solid {BORDER};")
        tl = QHBoxLayout(self)
        tl.setContentsMargins(24, 0, 0, 0)
        tl.setSpacing(8)
        t1 = QLabel("LAUNCHER")
        t1.setStyleSheet(f"color:{ACCENT}; font-family:'{MONO}'; font-size:{S(16)}px;"
                         f"font-weight:600; letter-spacing:5px; background:transparent;")
        tl.addWidget(t1)
        t2 = QLabel(f"MineCraft EDEM 2.0 · v{getattr(updater, 'LAUNCHER_VERSION', '')}")
        t2.setStyleSheet(f"color:{DIM}; font-family:'{MONO}'; font-size:{S(13)}px;"
                         f"letter-spacing:2px; background:transparent;")
        tl.addWidget(t2)
        tl.addStretch()
        self.lbl_clock = QLabel()
        self.lbl_clock.setStyleSheet(f"color:{DIM}; font-family:'{MONO}'; font-size:{S(13)}px;"
                                     "background:transparent;")
        tl.addWidget(self.lbl_clock)
        btn_cfg = QPushButton("НАСТРОЙКИ")
        btn_cfg.setFixedSize(S(120), S(30))
        btn_cfg.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_cfg.setStyleSheet(
            f"QPushButton {{ background:transparent; color:{DIM}; border:1px solid {BORDER};"
            f"font-family:'{MONO}'; font-size:{S(11)}px; letter-spacing:1px; }}"
            f"QPushButton:hover {{ color:{ACCENT}; border-color:{ACCENT}; }}")
        btn_cfg.clicked.connect(on_settings)
        tl.addWidget(btn_cfg)
        tl.addSpacing(8)
        self.btn_max = self._wbtn("▢", self._toggle_max)
        tl.addWidget(self._wbtn("—", self._win.showMinimized))
        tl.addWidget(self.btn_max)
        tl.addWidget(self._wbtn("✕", self._win.close, danger=True))

    def _wbtn(self, text, cb, danger=False):
        b = QPushButton(text)
        b.setFixedSize(46, 52)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        color = "#e05555" if danger else DIM
        hov = "#5a1e1e" if danger else BORDER
        b.setStyleSheet(
            f"QPushButton {{ background:transparent; border:none; color:{color};"
            f"font-family:'{MONO}'; font-size:{S(15)}px; }}"
            f"QPushButton:hover {{ background:{hov}; color:#e8f0f2; }}")
        b.clicked.connect(cb)
        return b

    def _toggle_max(self):
        if self._win.isMaximized():
            self._win.showNormal()
            self.btn_max.setText("▢")
        else:
            self._win.showMaximized()
            self.btn_max.setText("❐")

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and not self._win.isMaximized():
            self._drag = (e.globalPosition().toPoint()
                          - self._win.frameGeometry().topLeft())

    def mouseMoveEvent(self, e):
        if self._drag is None or not (e.buttons() & Qt.MouseButton.LeftButton):
            return
        self._win.move(e.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, e):
        self._drag = None

    def mouseDoubleClickEvent(self, e):
        self._toggle_max()


class StatusBar(QWidget):
    """Нижняя строка: статус-текст + индикаторная полоса по нижней грани."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(32)
        self._pct = None
        self._busy = False
        self._phase = 0.0
        v = QVBoxLayout(self)
        v.setContentsMargins(26, 0, 6, 2)
        v.setSpacing(0)
        self.lbl = QLabel()
        v.addWidget(self.lbl)
        self._grip = QSizeGrip(self)
        self._t = QTimer(self, interval=40, timeout=self._tick)
        self._t.start()

    def resizeEvent(self, e):
        self._grip.move(self.width() - 18, self.height() - 18)
        super().resizeEvent(e)

    def _tick(self):
        if self._busy and self._pct is None:
            self._phase = (self._phase + 0.02) % 1.3
            self.update()

    def set_progress(self, pct):
        """pct 0..100 — заполняем полосу; None — полоса не активна."""
        self._pct = None if pct is None else max(0.0, min(100.0, float(pct)))
        self.update()

    def set_busy(self, busy):
        self._busy = bool(busy)
        if not busy:
            self._phase = 0.0
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor(BG2))
        p.setPen(QColor(BORDER))
        p.drawLine(0, 0, w, 0)
        if self._pct is not None:              # известный процент — заполняем
            p.fillRect(0, h - 3, int(w * self._pct / 100), 3, QColor(ACCENT))
        elif self._busy:                       # прогресс неизвестен — бежит сегмент
            seg = max(80, int(w * 0.16))
            travel = w + seg
            x = max(-seg, min(w, int((self._phase - 0.15) * travel)))
            p.fillRect(x, h - 3, seg, 3, QColor(ACCENT))
        else:                                  # покой — тонкая тёмная линия
            p.fillRect(0, h - 2, w, 2, QColor(BORDER))


class BuildCard(QFrame):
    clicked = pyqtSignal(object)

    def __init__(self, name, sub, locked=False):
        super().__init__()
        self.name, self.locked, self._selected, self._hover = name, locked, False, 0.0
        self._breath = 0.0
        self._breath_t = QTimer(self, interval=40, timeout=self._breath_tick)
        self.setFixedHeight(72)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        v = QVBoxLayout(self)
        v.setContentsMargins(18, 10, 16, 10)
        v.setSpacing(3)
        self.lbl_name = QLabel(name)
        self.lbl_name.setStyleSheet(
            f"color:{ACCENT}; font-family:'{MONO}'; font-size:{S(15)}px;"
            f"font-weight:600; letter-spacing:2px; background:transparent;")
        self.lbl_sub = QLabel(sub)
        self.lbl_sub.setStyleSheet(
            f"color:{DIM}; font-family:'{MONO}'; font-size:{S(11)}px;"
            f"letter-spacing:1px; background:transparent;")
        self.lbl_tag = QLabel("СИМУЛЯЦИЯ НЕДОСТУПНА" if locked else "")
        self.lbl_tag.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.lbl_tag.setStyleSheet(
            f"color:{DIM}; font-family:'{MONO}'; font-size:{S(10)}px; background:transparent;")
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        col = QVBoxLayout(); col.setSpacing(2)
        col.addWidget(self.lbl_name); col.addWidget(self.lbl_sub)
        row.addLayout(col, 1); row.addWidget(self.lbl_tag)
        v.addLayout(row)
        self._anim = QVariantAnimation(self, duration=180, startValue=0.0, endValue=1.0,
                                       valueChanged=self._on_hover,
                                       easingCurve=QEasingCurve.Type.OutCubic)

    def _on_hover(self, val):
        self._hover = float(val)
        self.update()

    def enterEvent(self, e):
        if not self.locked:
            self._anim.setDirection(QVariantAnimation.Direction.Forward); self._anim.start()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._anim.setDirection(QVariantAnimation.Direction.Backward); self._anim.start()
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        self.clicked.emit(self)

    def set_selected(self, on):
        self._selected = on
        if on:
            self._breath_t.start()
        else:
            self._breath = 0.0
            self._breath_t.stop()
        self.update()

    def _breath_tick(self):
        if not self._selected:
            self._breath_t.stop()
            return
        self._breath = (self._breath + 0.025) % 1.0
        self.update()

    def start_flash(self):
        n = {"i": 0}
        def tick():
            n["i"] += 1
            self._flash = (n["i"] % 2 == 1)
            self.update()
            if n["i"] > 5:
                self._flash = False
                self._t_flash.stop()
        self._flash = False
        self._t_flash = QTimer(self, interval=120, timeout=tick)
        self._t_flash.start()

    def paintEvent(self, e):
        p = QPainter(self)
        bg = _mix(BG2, CARD, 0.5 + 0.5 * self._hover)
        border = _mix(BORDER, ACCENT, 0.55 * self._hover)
        if self._selected:
            glow = _mix(ACCENT, "#ffffff",
                        0.5 + 0.5 * math.sin(self._breath * 2 * math.pi))
            border = glow

        if getattr(self, "_flash", False):
            border = QColor(ERR)
        p.fillRect(self.rect(), bg)
        p.setPen(QColor(border)); p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(self.rect().adjusted(0, 0, -1, -1))
        p.fillRect(0, 0, 3 if self._selected else 0, self.height(), QColor(ACCENT))
        p.setPen(QColor(border))
        L = 10
        p.drawLine(0, 0, L, 0); p.drawLine(0, 0, 0, L)
        w = self.width()
        p.drawLine(w - L, self.height() - 1, w - 1, self.height() - 1)
        p.drawLine(w - 1, self.height() - L, w - 1, self.height() - 1)

class ServersPanel(QFrame):
    ip_copied = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.setStyleSheet(f"background-color:{BG2}; border:1px solid {BORDER};")
        v = QVBoxLayout(self)
        v.setContentsMargins(14, 10, 14, 10)
        v.setSpacing(6)
        self.rows = {}
        ip = getattr(mc_core, "RADMIN_SERVER_IP", "") if mc_core else ""
        for name, sub in (("STEAM_PANICK", "26.15.9.151:25565 · RADMIN NET"),
                          ("EDEM 2.0", "ЗАБЛОКИРОВАНО"), ("PANDORA", "ЗАБЛОКИРОВАНО")):
            r = self._row(name, sub, locked=(name != "STEAM_PANICK"),
                          ip=(ip if name == "STEAM_PANICK" else None))
            v.addWidget(r)
        v.addSpacing(4)
        self.rad_dot, self.rad_lbl = self._radrow(v)
        # панель не сжимается: у неё есть собственный размер
        self.setMaximumHeight(S(220))

    def _row(self, name, sub, locked, ip=None):
        frame = QFrame()
        frame.setFixedHeight(S(46))
        frame.setStyleSheet("background:transparent; border:none;")
        r = QHBoxLayout(frame)
        r.setContentsMargins(0, 0, 0, 0)
        r.setSpacing(10)
        dot = PulseDot(ACCENT if not locked else DIM, pulsing=not locked)
        box = QVBoxLayout(); box.setSpacing(2)
        l1 = QLabel(name)
        l1.setFixedHeight(S(16))
        l1.setStyleSheet(f"color:{'#d6e2ea' if not locked else DIM};"
                         f"font-family:'{MONO}'; font-size:{S(13)}px; letter-spacing:1px;"
                         f"background:transparent; border:none;")
        l2 = QLabel(sub)
        l2.setFixedHeight(S(14))
        l2.setStyleSheet(f"color:{DIM}; font-family:'{MONO}'; font-size:{S(11)}px;"
                         f"background:transparent; border:none;")
        box.addWidget(l1); box.addWidget(l2)
        st = QLabel("АКТИВЕН · 0 МС" if not locked else "ЗАБЛОКИРОВАНО")
        st.setStyleSheet(f"color:{ACCENT if not locked else DIM}; font-family:'{MONO}';"
                         f"font-size:{S(11)}px; background:transparent; border:none;")
        r.addWidget(dot); r.addLayout(box, 1); r.addWidget(st)
        self.rows[name] = (dot, st)
        if ip:
            frame.setCursor(Qt.CursorShape.PointingHandCursor)
            frame.setToolTip("КЛИК · СКОПИРОВАТЬ IP СЕРВЕРА")
            frame.mousePressEvent = lambda e, i=ip: self.ip_copied.emit(i)
        return frame

    def _radrow(self, v):
        r = QHBoxLayout(); r.setSpacing(10)
        dot = PulseDot(DIM, pulsing=False)
        lbl = QLabel("RADMIN VPN · ПРОВЕРКА…")
        lbl.setFixedHeight(S(16))
        lbl.setStyleSheet(f"color:{DIM}; font-family:'{MONO}'; font-size:{S(12)}px;"
                          f"letter-spacing:1px; background:transparent; border:none;")
        r.addWidget(dot); r.addWidget(lbl); r.addStretch()
        v.addLayout(r)
        return dot, lbl

    def set_radmin(self, state):
        m = {"active": (OK, True, "RADMIN VPN · АКТИВНО", OK),
             "off":    (WARN, True, "RADMIN VPN · НЕ ПОДКЛЮЧЁН", WARN),
             "missing":(ERR, False, "RADMIN VPN · НЕ НАЙДЕНО", ERR)}
        c, pl, txt, col = m[state]
        self.rad_dot.set_state(c, pl)
        self.rad_lbl.setText(txt)
        self.rad_lbl.setStyleSheet(f"color:{col}; font-family:'{MONO}';"
                                   f"font-size:{S(12)}px; letter-spacing:1px;"
                                   f"background:transparent; border:none;")
        dot, st = self.rows["STEAM_PANICK"]
        if state == "active":
            dot.set_state(ACCENT, True); st.setText("АКТИВЕН · 0 МС")
        else:
            dot.set_state(WARN, True); st.setText("ОЖИДАНИЕ СЕТИ")

class ConsolePanel(QWidget):
    """Консоль синхронизации: слайд-панель с логом и прогрессом."""
    def __init__(self):
        super().__init__()
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)
        cap = QLabel("СИНХРОНИЗАЦИЯ // КОНСОЛЬ")
        cap.setStyleSheet(f"color:{DIM}; font-family:'{MONO}'; font-size:{S(11)}px;"
                          f"letter-spacing:2px;")
        v.addWidget(cap)
        self.view = QPlainTextEdit()
        self.view.setReadOnly(True)
        self.view.setMaximumBlockCount(500)
        self.view.setStyleSheet(
            f"background:{BG2}; border:1px solid {BORDER}; color:#c3d2dd;"
            f"font-family:'{MONO}'; font-size:{S(12)}px; padding:8px;"
            f"selection-background-color:{ACCENT};")
        v.addWidget(self.view, 1)
        self.bar = QProgressBar()
        self.bar.setFixedHeight(S(8))
        self.bar.setTextVisible(False)
        self.bar.setStyleSheet(
            f"QProgressBar {{ background:{BG2}; border:1px solid {BORDER}; }}"
            f"QProgressBar::chunk {{ background:{ACCENT}; }}")
        v.addWidget(self.bar)
        self.setMaximumHeight(0)

    def open_me(self):
        a = QPropertyAnimation(self, b"maximumHeight", self)
        a.setDuration(260); a.setStartValue(self.maximumHeight())
        a.setEndValue(S(240))
        a.setEasingCurve(QEasingCurve.Type.OutCubic)
        a.start(); self._last_anim = a

    def close_me(self):
        a = QPropertyAnimation(self, b"maximumHeight", self)
        a.setDuration(200); a.setStartValue(self.maximumHeight()); a.setEndValue(0)
        a.setEasingCurve(QEasingCurve.Type.InCubic)
        a.start(); self._last_anim = a

    def log(self, text, color=None):
        import html as _h
        col = color or "#c3d2dd"
        self.view.appendHtml(f'<span style="color:{col}">{_h.escape(str(text))}</span>')
        self.view.moveCursor(QTextCursor.MoveOperation.End)

    def progress(self, f):
        self.bar.setValue(int(f * 100))


class Scanlines(QWidget):
    """Едва заметные строки развёртки поверх всего окна."""
    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)

    def paintEvent(self, e):
        p = QPainter(self)
        c = QColor(0, 0, 0, 26)
        for y in range(0, self.height(), 3):
            p.fillRect(0, y, self.width(), 1, c)


class SettingsDialog(QDialog):
    def __init__(self, parent, cfg):
        super().__init__(parent)
        self.setWindowTitle("НАСТРОЙКИ ПАНЕЛИ")
        self.setFixedSize(420, 300)
        self.setStyleSheet(f"background:{BG}; color:#d6e2ea; font-family:'{MONO}';")
        v = QVBoxLayout(self)
        v.setContentsMargins(22, 18, 22, 14)
        v.setSpacing(12)
        t = QLabel("НАСТРОЙКИ // СИСТЕМА")
        t.setStyleSheet(f"color:{ACCENT}; font-size:{S(14)}px; letter-spacing:2px;")
        v.addWidget(t)
        self.tgl_debug = ToggleSwitch("ОТЛАДОЧНАЯ КОНСОЛЬ")
        self.tgl_debug.setChecked(bool(cfg.get("debug_console", False)))
        v.addWidget(self.tgl_debug)

        self.tgl_hints = ToggleSwitch("ПОДСКАЗКИ ОПЕРАТОРА")
        self.tgl_hints.setChecked(bool(cfg.get("hints", True)))
        v.addWidget(self.tgl_hints)

        self.tgl_sound = ToggleSwitch("ЗВУК ТЕРМИНАЛА")
        self.tgl_sound.setChecked(bool(cfg.get("sound", True)))
        v.addWidget(self.tgl_sound)
        hint = QLabel("Подсказки ведут по шагам: ник → личность → сборка.\n"
                      "Клик по серверу в статусе копирует его IP.\n"
                      "Отладка показывает консоль сразу при старте.")
        hint.setStyleSheet(f"color:{DIM}; font-family:'{MONO}'; font-size:{S(11)}px;")
        v.addWidget(hint)
        v.addStretch()
        b = QPushButton("ПРИМЕНИТЬ")
        b.setFixedHeight(36)
        b.setStyleSheet(
            f"QPushButton {{ background:{BG2}; color:{ACCENT}; border:1px solid {BORDER};"
            f"font-family:'{MONO}'; letter-spacing:2px; }}"
            f"QPushButton:hover {{ border-color:{ACCENT}; color:#fff; }}")
        b.clicked.connect(self.accept)
        v.addWidget(b)

class _ServerCheck(QThread):
    done = pyqtSignal(bool, int)

    def run(self):
        import time as _t
        t0 = _t.monotonic()
        ok = bool(mc_core and mc_core.server_online(timeout=2))
        self.done.emit(ok, int((_t.monotonic() - t0) * 1000))

class Launcher(QMainWindow):
    started_sig = pyqtSignal(object)
    game_end_sig = pyqtSignal()
    radmin_sig = pyqtSignal(str)
    log_sig = pyqtSignal(str, object)
    done_sig = pyqtSignal(bool)
    check_sig = pyqtSignal(object)

    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"EDEM LAUNCHER · v{updater.LAUNCHER_VERSION}")

        from PyQt6.QtGui import QGuiApplication
        scr = QGuiApplication.primaryScreen().availableGeometry()
        w = min(1280, int(scr.width() * 0.92))
        h = min(780, int(scr.height() * 0.92))
        self.resize(w, h)
        self.setMinimumSize(min(940, scr.width()), min(640, scr.height()))
        self.move(scr.x() + (scr.width() - w) // 2,
                  scr.y() + (scr.height() - h) // 2)

        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.cfg = load_cfg()
        sound.set_enabled(bool(self.cfg.get("sound", True)))

        self.selected_build = None
        self.launching = False
        self.checking = False
        self._skin_ready = False

        self.log_sig.connect(self._on_log)
        self.done_sig.connect(self._on_done)
        self.check_sig.connect(self._show_check)
        self.started_sig.connect(self._on_started)
        self.game_end_sig.connect(self._on_game_end)

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ---- верхняя панель с кнопками окна ----
        self.topbar = TopBar(self, self.open_settings)
        self.lbl_clock = self.topbar.lbl_clock
        root.addWidget(self.topbar)
        self._clock_t = QTimer(self, interval=1000, timeout=self._tick_clock)
        self._clock_t.start()

        # ---- тело ----
        body = QWidget()
        bl = QHBoxLayout(body)
        bl.setContentsMargins(26, 18, 26, 10)
        bl.setSpacing(24)
        
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)                 # контент растягивается при развороте окна
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setWidget(body)
        root.addWidget(scroll, 1)


        # левая колонка
        left = QVBoxLayout()
        head = QHBoxLayout()
        head.addWidget(self._cap("РЕЕСТР СБОРОК"))
        head.addStretch()
        left.addLayout(head)
        self.cards = []
        builds = [("STEAM_PANICK", "VER 1.18.2 · ERA: STEAM_01", False),
                  ("EDEM_CORE",    "VER 2.0 · ERA: DYSTOPIA_02", True),
                  ("PANDORA_SYS",  "VER N/A · ERA: DARK_03", True)]
        for name, sub2, locked in builds:
            card = BuildCard(name, sub2, locked=locked)
            card.clicked.connect(lambda c=card: self.select_build(c))
            left.addWidget(card)
            self.cards.append(card)
        left.addSpacing(6)

        # статус серверов — сворачиваемая шторка
        self.servers = ServersPanel()
        self.servers.ip_copied.connect(self._ip_copied)
        self.radmin_sig.connect(self.servers.set_radmin)
        self.servers.setVisible(False)
        self.btn_status = self._mini_btn("СОСТОЯНИЕ СЕРВЕРОВ ▸", h=28)
        self.btn_status.clicked.connect(self._toggle_status)
        left.addWidget(self.btn_status)
        left.addWidget(self.servers)

        # строка состояния сервера — видна всегда, под шторкой
        self.server_label = QLabel("СЕРВЕР · ПРОВЕРЯЮ…")
        self.server_label.setStyleSheet(
            f"color:{DIM}; font-family:'{MONO}'; font-size:{S(11)}px;"
            f"letter-spacing:1px; background:transparent;")
        left.addWidget(self.server_label)

        self._srv_timer = QTimer(self)
        self._srv_timer.timeout.connect(self.check_server_now)
        self._srv_timer.start(30_000)
        QTimer.singleShot(300, self.check_server_now)

        # подсказка оператору
        self.lbl_hint = QLabel("")
        self.lbl_hint.setWordWrap(True)
        self.lbl_hint.setStyleSheet(f"color:{ACCENT}; font-family:'{MONO}';"
                                    f"font-size:{S(11)}px; letter-spacing:1px;"
                                    f"background:transparent;")
        left.addWidget(self.lbl_hint)
        left.addStretch()
        bl.addLayout(left, 4)

        # правая колонка: оператор
        right = QVBoxLayout()
        right.addWidget(self._cap("ЛИЧНОЕ ДЕЛО ОПЕРАТОРА", center=True))
        self.portrait = QFrame()
        self.portrait.setMinimumSize(340, 500)
        self.portrait.setMaximumWidth(420)
        pl = QVBoxLayout(self.portrait)
        pl.setContentsMargins(8, 22, 8, 8)
        self.scanner_gl = SkinWidget()
        pl.addWidget(self.scanner_gl)
        right.addWidget(self.portrait, 0, Qt.AlignmentFlag.AlignHCenter)
        self.lbl_skin_status = QLabel("> ОПЕРАТОР НЕ ИДЕНТИФИЦИРОВАН")
        self.lbl_skin_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_skin_status.setStyleSheet(f"color:{ACCENT}; font-family:'{MONO}';"
                                           f"font-size:{S(13)}px;")
        right.addWidget(self.lbl_skin_status)

        # идентификатор оператора — в том же стиле, что и кнопки панели
        self.input_nick = QLineEdit()
        self.input_nick.setPlaceholderText("ИДЕНТИФИКАТОР ОПЕРАТОРА…")
        self.input_nick.setMaxLength(20)
        self.input_nick.setFixedHeight(max(38, S(38)))
        self.input_nick.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.input_nick.setStyleSheet(
            f"QLineEdit {{ background:{BG2}; color:{ACCENT}; border:1px solid {BORDER};"
            f"font-family:'{MONO}'; font-size:{S(12)}px; letter-spacing:1px;"
            f"padding:0 14px; selection-background-color:{ACCENT};"
            f"selection-color:{BG2}; }}"
            f"QLineEdit:focus {{ border-color:{ACCENT}; color:#e8f0f2; }}")
        self.input_nick.textChanged.connect(self._sync_operator_label)
        right.addWidget(self.input_nick)

        self.btn_install = self._mini_btn("▸ ЗАГРУЗИТЬ ЛИЧНОСТЬ", h=38)
        self.btn_install.clicked.connect(self.choose_skin)
        right.addWidget(self.btn_install)

        # диагностика и файлы — на одном уровне с загрузкой личности
        row_tools = QHBoxLayout()
        row_tools.setSpacing(10)
        self.btn_check = self._mini_btn("ПРОВЕРИТЬ СБОРКУ", h=38)
        self.btn_files = self._mini_btn("ПОСМОТРЕТЬ ФАЙЛЫ", h=38)
        self.btn_check.clicked.connect(self.run_check)
        self.btn_files.clicked.connect(self.open_files)
        row_tools.addWidget(self.btn_check)
        row_tools.addWidget(self.btn_files)
        right.addLayout(row_tools)
        bl.addLayout(right, 3)

        # консоль + нижний ряд
        self.console = ConsolePanel()
        root.addWidget(self.console)
        if self.cfg.get("debug_console"):
            self.console.open_me()

        bottom = QHBoxLayout()
        bottom.setContentsMargins(26, 4, 26, 10)
        bottom.setSpacing(14)
        self.btn_play = QPushButton("ЗАПУСК СИНХРОНИЗАЦИИ")
        self.btn_play.setFixedSize(S(300), S(50))
        self.btn_play.setStyleSheet(PLAY_QSS)
        self.btn_play.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_play.clicked.connect(self.start_game)
        bottom.addStretch(1)          # кнопка прижимается вправо
        bottom.addWidget(self.btn_play)
        root.addLayout(bottom)


        # нижняя строка: статус + полоса индикации по нижней грани
        self.status = StatusBar()
        self.lbl_footer = self.status.lbl
        root.addWidget(self.status)

        self.set_footer("СИСТЕМА АКТИВНА · ОЗУ: 8 ГБ ЗАРЕЗЕРВИРОВАНО")
        self.scanner_gl.set_skin_image(make_default_skin())

        # восстановление личности прошлой сессии: ник и скин
        self.input_nick.setText(str(self.cfg.get("last_nick", "") or ""))
        self._restore_skin()

        self.setStyleSheet(qss() + self._extra_qss())
       

        self.setWindowOpacity(0.0)
        self._fade = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade.setDuration(420)
        self._fade.setStartValue(0.0); self._fade.setEndValue(1.0)
        self._fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        QTimer.singleShot(60, self._fade.start)

        self._scan = Scanlines(central)
        self._scan.setGeometry(central.rect())
        self._rad_t = QTimer(self, interval=4000, timeout=self.refresh_radmin)
        self._rad_t.start()
        QTimer.singleShot(300, self.refresh_radmin)
        self._update_hints()

    # ---------- статус сервера ----------
    def check_server_now(self):
        chk = getattr(self, "_chk", None)
        if chk is not None and chk.isRunning():
            return
        self.server_label.setText("СЕРВЕР · ПРОВЕРЯЮ…")
        self.server_label.setStyleSheet(
            f"color:{DIM}; font-family:'{MONO}'; font-size:{S(11)}px;"
            f"letter-spacing:1px; background:transparent;")
        self._chk = _ServerCheck()
        self._chk.done.connect(self._on_server_checked)
        self._chk.start()

    def _on_server_checked(self, ok, ms):
        if ok:
            self.server_label.setText(f"СЕРВЕР · ОНЛАЙН · {ms} МС")
            self.server_label.setStyleSheet(
                f"color:{OK}; font-family:'{MONO}'; font-size:{S(11)}px;"
                f"letter-spacing:1px; background:transparent;")
        else:
            self.server_label.setText("СЕРВЕР · ВЫКЛЮЧЕН")
            self.server_label.setStyleSheet(
                f"color:{ERR}; font-family:'{MONO}'; font-size:{S(11)}px;"
                f"letter-spacing:1px; background:transparent;")
        dot, st = self.servers.rows.get("STEAM_PANICK", (None, None))
        if st is not None:
            st.setText(f"ОНЛАЙН · {ms} МС" if ok else "ВЫКЛЮЧЕН")
            dot.set_state(ACCENT if ok else WARN, True)
            
# ---------- служебное ----------
    def _cap(self, text, center=False):
        l = QLabel(text)
        if center:
            l.setAlignment(Qt.AlignmentFlag.AlignCenter)
        l.setStyleSheet(f"color:{DIM}; font-family:'{MONO}'; font-size:{S(11)}px;"
                        f"letter-spacing:2px;")
        return l

    def _mini_btn(self, text, h=34):
        b = QPushButton(text)
        b.setFixedHeight(max(h, S(h)))
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setStyleSheet(
            f"QPushButton {{ background:{BG2}; color:{DIM}; border:1px solid {BORDER};"
            f"font-family:'{MONO}'; font-size:{S(12)}px; letter-spacing:1px; }}"
            f"QPushButton:hover {{ color:{ACCENT}; border-color:{ACCENT}; }}"
            f"QPushButton:disabled {{ color:#3a4650; }}")
        return b

    def _toggle_status(self):
        vis = not self.servers.isVisible()
        self.servers.setVisible(vis)
        if vis:
            self.servers.adjustSize()
        self.btn_status.setText("СОСТОЯНИЕ СЕРВЕРОВ ▾" if vis
                                else "СОСТОЯНИЕ СЕРВЕРОВ ▸")


    def _extra_qss(self):
        return f"""
            QScrollArea {{ background:{BG}; border:none; }}
            QScrollArea > QWidget > QWidget {{ background:transparent; }}
            QScrollBar:vertical {{ background:transparent; width:8px; }}
            QScrollBar::handle:vertical {{ background:{BORDER}; min-height:30px; border-radius:4px; }}
            QScrollBar::handle:vertical:hover {{ background:{ACCENT}; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height:0; }}
            QScrollBar:horizontal {{ height:0; }}
            QPlainTextEdit QScrollBar:vertical {{ background:transparent; width:8px; }}
            QPlainTextEdit QScrollBar::handle:vertical {{ background:{BORDER}; min-height:30px; }}
            QPlainTextEdit QScrollBar::add-line, QPlainTextEdit QScrollBar::sub-line {{ height:0; }}
            QLineEdit {{ background:{BG2}; border:1px solid {BORDER}; color:#d6e2ea;
                font-family:'{MONO}'; font-size:{S(13)}px; padding:0 14px; }}
            QLineEdit:focus {{ border-color:{ACCENT}; }}
            QLabel {{ background:transparent; }}
        """

    def _tick_clock(self):
        import datetime
        self.lbl_clock.setText(datetime.datetime.now().strftime("%H:%M:%S"))

    def refresh_radmin(self):
        if mc_core is None:
            self.servers.set_radmin("missing")
            return

        def job():
            try:
                if not mc_core.radmin_installed():
                    st = "missing"
                elif mc_core.radmin_connected():
                    st = "active"
                else:
                    st = "off"
            except Exception:
                st = "missing"
            self.radmin_sig.emit(st)

        threading.Thread(target=job, daemon=True).start()

    # ---------- подсказки и копирование IP ----------
    def _ip_copied(self, ip):
        QApplication.clipboard().setText(ip)
        sound.copy_ip()

        if self.cfg.get("hints", True):
            self.set_footer(f"IP СКОПИРОВАН: {ip} · СЕТЕВАЯ ИГРА → CTRL+V", OK)
        else:
            self.set_footer("IP СКОПИРОВАН", OK)

    def _find_nick_skin(self, nick):
        """Ищет скин с ником оператора в локальной папке сборки."""
        if mc_core is None or not nick:
            return None
        d = os.path.join(getattr(mc_core, "MC_DIR", ""),
                         "CustomSkinLoader", "LocalSkin", "skins")
        try:
            for fn in os.listdir(d):
                if fn.lower() == nick.lower() + ".png":
                    return os.path.join(d, fn)
        except OSError:
            pass
        return None

    def _update_hints(self):
        if not self.cfg.get("hints", True):
            self.lbl_hint.setText("")
            self.lbl_hint.setVisible(False)
            return
        self.lbl_hint.setVisible(True)
        nick = self.input_nick.text().strip()
        if not nick:
            self.lbl_hint.setText("◆ ШАГ 1/3 · ВВЕДИ ИДЕНТИФИКАТОР ОПЕРАТОРА")
        elif not self._skin_ready:
            if self._find_nick_skin(nick):
                self.lbl_hint.setText(
                    f"◆ ШАГ 2/3 · В СБОРКЕ ЕСТЬ СКИН «{nick}.PNG» · ЖМИ ЗАГРУЗИТЬ ЛИЧНОСТЬ")
            else:
                self.lbl_hint.setText(
                    "◆ ШАГ 2/3 · СКИНА С ТВОИМ НИКОМ НЕТ · ЗАГРУЗИ СВОЙ PNG 64×64")
        elif not self.selected_build:
            self.lbl_hint.setText("◆ ШАГ 3/3 · ВЫБЕРИ СБОРКУ В РЕЕСТРЕ")
        else:
            self.lbl_hint.setText("◆ СИСТЕМА ГОТОВА · ЖМИ ЗАПУСК СИНХРОНИЗАЦИИ")

    def open_console(self):
        """Единственная точка открытия консоли: уважает настройку."""
        if self.cfg.get("debug_console"):
            self.console.open_me()

    # ---------- сборки / скин ----------
    def select_build(self, card):
        if self.launching:
            return
        if card.locked:
            card.start_flash()
            sound.error()
            self.set_footer(f"ОТКАЗ — МОДУЛЬ {card.name} ЗАПЕРТ", ERR)
            return
        for c in self.cards:
            c.set_selected(c is card)
        self.selected_build = card.name
        self.set_footer(f"МОДУЛЬ «{card.name}» ГОТОВ К СИНХРОНИЗАЦИИ")
        self._update_hints()

    def _sync_operator_label(self):
        nick = self.input_nick.text().strip()
        self.lbl_skin_status.setText(
            f"> ОПЕРАТОР: {nick}" if nick else "> ОПЕРАТОР НЕ ИДЕНТИФИЦИРОВАН")
        self._update_hints()

    def choose_skin(self):
        nick = self.input_nick.text().strip()
        found = self._find_nick_skin(nick) if nick else None
        if found:
            path = found
        else:
            from PyQt6.QtWidgets import QFileDialog
            path, _ = QFileDialog.getOpenFileName(self, "Загрузка личности",
                                                  "", "PNG (*.png)")
            if not path:
                return
        img = QImage(path)
        if img.isNull() or img.width() != 64 or img.height() not in (32, 64):
            QMessageBox.warning(self, "ОТКАЗ В ДОСТУПЕ",
                                "ЛИЧНОСТЬ НЕ РАСПОЗНАНА.\nТребуется PNG 64×64 (или 64×32).")
            return
        self.scanner_gl.set_skin_image(convert_skin(img))
        self._skin_ready = True
        try:
            import shutil
            shutil.copyfile(path, self._skin_store_path())
        except OSError:
            pass

        src = "ИЗ СБОРКИ" if found else os.path.basename(path)
        self.lbl_skin_status.setText(f"> ЛИЧНОСТЬ ЗАГРУЖЕНА: {src}")
        self._update_hints()

    # ---------- личность: хранение и восстановление ----------
    def _skin_store_path(self):
        return os.path.join(os.path.dirname(CFG_PATH), "last_skin.png")

    def _restore_skin(self):
        p = self._skin_store_path()
        if not os.path.exists(p):
            return
        img = QImage(p)
        if img.isNull() or img.width() != 64 or img.height() not in (32, 64):
            return
        self.scanner_gl.set_skin_image(convert_skin(img))
        self._skin_ready = True
        nick = str(self.cfg.get("last_nick", "") or "")
        self.lbl_skin_status.setText(
            f"> ЛИЧНОСТЬ ВОССТАНОВЛЕНА: {nick}" if nick
            else "> ЛИЧНОСТЬ ВОССТАНОВЛЕНА")
        self._update_hints()

    # ---------- слежение за процессом игры ----------
    def _on_started(self, proc):
        # лаунчер мягко сворачивается, уступая сцену игре
        QTimer.singleShot(1200, self.showMinimized)
        if proc is not None:
            threading.Thread(target=self._watch_game, args=(proc,),
                             daemon=True).start()

    def _watch_game(self, proc):
        try:
            proc.wait()
        except Exception:
            pass
        self.game_end_sig.emit()

    def _on_game_end(self):
        self.set_footer("СЕССИЯ ЗАВЕРШЕНА · ВОЗВРАЩАЙСЯ ПОСКОРЕЙ", OK)
        box = QMessageBox(self)
        box.setWindowTitle("ДО ВСТРЕЧИ")
        box.setText("ВОЗВРАЩАЙСЯ ПОСКОРЕЙ, ОПЕРАТОР ◆")
        box.setStyleSheet(f"background:{BG2}; color:{ACCENT};"
                          f"font-family:'{MONO}'; font-size:{S(13)}px;")
        box.setStandardButtons(QMessageBox.StandardButton.Ok)
        box.exec()
        sound.exit_sound()
        self.close()

    # ---------- настройки ----------
    def open_settings(self):
        dlg = SettingsDialog(self, self.cfg)
        if dlg.exec():
            self.cfg["debug_console"] = dlg.tgl_debug.isChecked()
            self.cfg["hints"] = dlg.tgl_hints.isChecked()
            self.cfg["sound"] = dlg.tgl_sound.isChecked()
            sound.set_enabled(self.cfg["sound"])
            save_cfg(self.cfg)
            self._update_hints()
            (self.console.open_me if self.cfg["debug_console"] else self.console.close_me)()
            self.set_footer(f"НАСТРОЙКИ ПРИМЕНЕНЫ · ПОДСКАЗКИ: "
                            f"{'ВКЛ' if self.cfg['hints'] else 'ВЫКЛ'} · "
                            f"ЗВУК: {'ВКЛ' if self.cfg['sound'] else 'ВЫКЛ'}")

    # ---------- проверка сборки ----------
    def run_check(self):
        if self.checking or mc_core is None or not hasattr(mc_core, "verify_build"):
            if mc_core is None:
                QMessageBox.critical(self, "ОТКАЗ В ДОСТУПЕ", "ЯДРО ЗАПУСКА ПОВРЕЖДЕНО.")
            return
        self.checking = True
        self.btn_check.setEnabled(False)
        self.set_footer("ДИАГНОСТИКА СБОРКИ · ВЫПОЛНЯЕТСЯ", WARN)
        self.status.set_busy(True)
        self.open_console()
        threading.Thread(target=self._check_job, daemon=True).start()

    def _check_job(self):
        try:
            problems = mc_core.verify_build(log=lambda t: self.log_sig.emit(str(t).upper(), None))
            self.check_sig.emit(problems)
        except Exception:
            self.check_sig.emit([traceback.format_exc()])

    def _show_check(self, problems):
        self.checking = False
        self.btn_check.setEnabled(True)
        self.status.set_busy(False)
        if not problems:
            self.console.log(">>> ВСЕ ОК", OK)
            self.set_footer("ДИАГНОСТИКА · ВСЕ ОК", OK)
            box = QMessageBox(self)
            box.setWindowTitle("ДИАГНОСТИКА")
            box.setText("ВСЕ ОК")
            box.setStyleSheet(f"background:{BG2}; color:{OK}; font-family:'{MONO}';")
            box.exec()
        else:
            for pr in problems:
                self.console.log(pr, ERR)
            self.set_footer(f"ДИАГНОСТИКА · ПРОБЛЕМ: {len(problems)}", ERR)
            box = QMessageBox(self)
            box.setWindowTitle("ДИАГНОСТИКА · ОТЧЁТ")
            sound.denied()
            box.setText("ОБНАРУЖЕНЫ ОТКЛОНЕНИЯ:\n\n" + "\n".join(problems))
            box.setStyleSheet(f"background:{BG2}; color:{ERR}; font-family:'{MONO}';")
            box.exec()

    def open_files(self):
        if mc_core is None:
            return
        try:
            mc_core.open_game_folder()
        except Exception as e:
            sound.error()
            self.set_footer(f"НЕ УДАЛОСЬ ОТКРЫТЬ ПАПКУ: {type(e).__name__}", ERR)

    # ---------- запуск игры ----------
    def start_game(self):
        if self.launching:
            return
        nick = self.input_nick.text().strip()
        if not nick:
            sound.error()
            QMessageBox.warning(self, "ОТКАЗ В ДОСТУПЕ",
                                "ИДЕНТИФИКАТОР ОПЕРАТОРА НЕ УКАЗАН.")
            return
        if not self.selected_build:
            sound.error()
            QMessageBox.warning(self, "ОТКАЗ В ДОСТУПЕ",
                                "СБОРКА НЕ ВЫБРАНА.\nВыберите запись в реестре сборок.")
            return
        if mc_core is None or not hasattr(mc_core, "launch"):
            sound.error()
            QMessageBox.critical(self, "ОТКАЗ В ДОСТУПЕ",
                                 "ЯДРО ЗАПУСКА ПОВРЕЖДЕНО.\n"
                                 "Файл mc_core.py не найден или в нём нет функции launch.")
            return
        self.cfg["last_nick"] = nick
        save_cfg(self.cfg)
        sound.launch()                # <-- взлёт синхронизации
        self.launching = True
        self.btn_play.setEnabled(False)
        self.status.set_busy(True)
        self.status.set_progress(None)
        self.open_console()
        threading.Thread(target=self._launch_job, args=(nick,), daemon=True).start()

        

    def _launch_job(self, nick):
        try:
            proc = mc_core.launch(nick, log=self._job_log)
            self.started_sig.emit(proc)
            self.done_sig.emit(True)
        except Exception:
            for line in traceback.format_exc().splitlines():
                if line.strip():
                    self.log_sig.emit(line[:76], ERR)
            self.done_sig.emit(False)

    def _job_log(self, text):
        self.log_sig.emit(str(text).upper(), None)

    def _on_log(self, text, color):
        self.console.log(text, color)
        if text.startswith("ПРОГРЕСС:"):
            try:
                pct = int(text.split("ПРОГРЕСС:")[1].strip().rstrip("%"))
                self.console.progress(pct / 100.0)
                self.status.set_progress(pct)      # полоса внизу видит тот же процент
            except (ValueError, IndexError):
                pass
        self.set_footer(text[:70])

    def _on_done(self, ok):
        self.launching = False
        self.btn_play.setEnabled(True)
        self.status.set_busy(False)
        self.status.set_progress(None)
        if ok:
            self.console.log(">>> СИНХРОНИЗАЦИЯ ЗАВЕРШЕНА", OK)
            self.set_footer("МОДУЛЬ " + (self.selected_build or "") +
                            " · ИГРА ЗАПУЩЕНА", OK)
            if not self.cfg.get("debug_console"):
                QTimer.singleShot(4000, self.console.close_me)
        else:
            sound.denied() 
            self.console.log(">>> СИНХРОНИЗАЦИЯ ПРОВАЛЕНА", ERR)
            self.set_footer("СИНХРОНИЗАЦИЯ ПРОВАЛЕНА · СМОТРИ КОНСОЛЬ", ERR)

    # ---------- статус с «печатной машинкой» ----------
    def set_footer(self, text, color=DIM):
        self._ft_text = f"СТАТУС: {text}"
        self._ft_col = color
        self._ft_n = 0
        if not hasattr(self, "_type_t"):
            self._type_t = QTimer(self, timeout=self._type_tick)
        self._type_t.stop()
        self._type_t.start(16)

    def _type_tick(self):
        self._ft_n = min(len(self._ft_text), self._ft_n + 2)
        self.lbl_footer.setText(self._ft_text[:self._ft_n])
        self.lbl_footer.setStyleSheet(f"color:{self._ft_col}; font-family:'{MONO}';"
                                      f"font-size:{S(12)}px; background:transparent;")
        if self._ft_n >= len(self._ft_text):
            self._type_t.stop()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._scan.setGeometry(self.centralWidget().rect())

    def closeEvent(self, e):
        nick = self.input_nick.text().strip()
        if nick and nick != self.cfg.get("last_nick"):
            self.cfg["last_nick"] = nick
            save_cfg(self.cfg)
        super().closeEvent(e)
