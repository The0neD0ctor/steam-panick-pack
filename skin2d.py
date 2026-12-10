# ================= СКИН-ГОЛОГРАММА: 3D-ОСМОТР НА QPainter =================
import math
from PyQt6.QtCore import Qt, QPointF, QRectF, QTimer
from PyQt6.QtGui import QImage, QPainter, QColor, QTransform, QPolygonF
from PyQt6.QtWidgets import QWidget


def convert_skin(img):
    """Приводит скин к 64×64 ARGB32 (старые 64×32 — расширяет пустым низом)."""
    if img is None or img.isNull():
        return None
    img = img.convertToFormat(QImage.Format.Format_ARGB32)
    if img.height() == 32:
        out = QImage(64, 64, QImage.Format.Format_ARGB32)
        out.fill(0)
        p = QPainter(out)
        p.drawImage(0, 0, img)
        p.end()
        img = out
    return img


def make_default_skin():
    """Заглушка-оператор, пока не загружена личность."""
    img = QImage(64, 64, QImage.Format.Format_ARGB32)
    img.fill(0)
    p = QPainter(img)
    skin = QColor("#c8956c")
    skin_dark = QColor("#8a5a3b")
    hair = QColor("#3a2a1e")
    shirt = QColor("#2e8b8b")
    shirt_dark = QColor("#1f6363")
    jeans = QColor("#35508f")
    jeans_dark = QColor("#27407a")
    # голова: лицо / бока / затылок / макушка
    p.fillRect(8, 8, 8, 8, skin)
    p.fillRect(0, 8, 8, 8, skin_dark)
    p.fillRect(16, 8, 8, 8, skin_dark)
    p.fillRect(24, 8, 8, 8, hair)
    p.fillRect(8, 0, 8, 8, hair)
    p.fillRect(16, 0, 8, 8, hair)
    # глаза и рот на лице
    p.fillRect(10, 12, 2, 2, QColor("#ffffff"))
    p.fillRect(11, 12, 1, 2, QColor("#3a4ba8"))
    p.fillRect(13, 12, 2, 2, QColor("#ffffff"))
    p.fillRect(14, 12, 1, 2, QColor("#3a4ba8"))
    p.fillRect(11, 15, 4, 1, QColor("#7a4a2b"))
    # тело: футболка
    p.fillRect(20, 20, 8, 12, shirt)
    p.fillRect(16, 20, 4, 12, shirt_dark)
    p.fillRect(28, 20, 4, 12, shirt_dark)
    p.fillRect(32, 20, 8, 12, shirt_dark)
    p.fillRect(20, 16, 8, 4, shirt_dark)
    p.fillRect(28, 16, 8, 4, shirt)
    # правая рука: рукав + кисть
    p.fillRect(44, 20, 4, 12, shirt)
    p.fillRect(40, 20, 4, 12, shirt_dark)
    p.fillRect(48, 20, 4, 12, shirt_dark)
    p.fillRect(52, 20, 4, 12, shirt_dark)
    p.fillRect(44, 16, 4, 4, shirt_dark)
    p.fillRect(48, 16, 4, 4, shirt)
    # левая рука
    p.fillRect(36, 52, 4, 12, shirt)
    p.fillRect(32, 52, 4, 12, shirt_dark)
    p.fillRect(40, 52, 4, 12, shirt_dark)
    p.fillRect(44, 52, 4, 12, shirt_dark)
    p.fillRect(36, 48, 4, 4, shirt_dark)
    p.fillRect(40, 48, 4, 4, shirt)
    # ноги: джинсы
    p.fillRect(4, 20, 4, 12, jeans)
    p.fillRect(0, 20, 4, 12, jeans_dark)
    p.fillRect(8, 20, 4, 12, jeans_dark)
    p.fillRect(12, 20, 4, 12, jeans_dark)
    p.fillRect(4, 16, 4, 4, jeans_dark)
    p.fillRect(8, 16, 4, 4, jeans)
    p.fillRect(20, 52, 4, 12, jeans)
    p.fillRect(16, 52, 4, 12, jeans_dark)
    p.fillRect(24, 52, 4, 12, jeans_dark)
    p.fillRect(28, 52, 4, 12, jeans_dark)
    p.fillRect(20, 48, 4, 4, jeans_dark)
    p.fillRect(24, 48, 4, 4, jeans)
    p.end()
    return img


def _rot(p, yaw, pitch):
    """Поворот точки: сначала вокруг Y (рыскание), потом вокруг X (тангаж)."""
    x, y, z = p
    cy, sy = math.cos(yaw), math.sin(yaw)
    x2 = x * cy + z * sy
    z2 = -x * sy + z * cy
    cp, sp = math.cos(pitch), math.sin(pitch)
    y2 = y * cp - z2 * sp
    z3 = y * sp + z2 * cp
    return (x2, y2, z3)


def _mk_rects(front, back, right, left, top, bottom):
    return {"front": front, "back": back, "right": right,
            "left": left, "top": top, "bottom": bottom}


# Текстурные зоны стандартного скина 64×64 (в пикселях: x, y, w, h)
_HEAD  = _mk_rects((8, 8, 8, 8), (24, 8, 8, 8), (0, 8, 8, 8),
                   (16, 8, 8, 8), (8, 0, 8, 8), (16, 0, 8, 8))
_BODY  = _mk_rects((20, 20, 8, 12), (32, 20, 8, 12), (16, 20, 4, 12),
                   (28, 20, 4, 12), (20, 16, 8, 4), (28, 16, 8, 4))
_ARM_R = _mk_rects((44, 20, 4, 12), (52, 20, 4, 12), (40, 20, 4, 12),
                   (48, 20, 4, 12), (44, 16, 4, 4), (48, 16, 4, 4))
_ARM_L = _mk_rects((36, 52, 4, 12), (44, 52, 4, 12), (32, 52, 4, 12),
                   (40, 52, 4, 12), (36, 48, 4, 4), (40, 48, 4, 4))
_LEG_R = _mk_rects((4, 20, 4, 12), (12, 20, 4, 12), (0, 20, 4, 12),
                   (8, 20, 4, 12), (4, 16, 4, 4), (8, 16, 4, 4))
_LEG_L = _mk_rects((20, 52, 4, 12), (28, 52, 4, 12), (16, 52, 4, 12),
                   (24, 52, 4, 12), (20, 48, 4, 4), (24, 48, 4, 4))

# Габариты частей в «пикселях модели»: (x0, y0, z0, x1, y1, z1)
_PARTS = [
    ((-4, 0, -2, 0, 12, 2), _LEG_R),
    ((0, 0, -2, 4, 12, 2), _LEG_L),
    ((-4, 12, -2, 4, 24, 2), _BODY),
    ((-8, 12, -2, -4, 24, 2), _ARM_R),
    ((4, 12, -2, 8, 24, 2), _ARM_L),
    ((-4, 24, -4, 4, 32, 4), _HEAD),
]


def _face_data(b, tex):
    """Грани кубоида: имя, нормаль, углы (TL, TR, BR, BL), зона текстуры."""
    x0, y0, z0, x1, y1, z1 = b
    return [
        ("front",  (0, 0, 1),  ((x0, y1, z1), (x1, y1, z1),
                                (x1, y0, z1), (x0, y0, z1)), tex["front"]),
        ("back",   (0, 0, -1), ((x1, y1, z0), (x0, y1, z0),
                                (x0, y0, z0), (x1, y0, z0)), tex["back"]),
        ("right",  (1, 0, 0),  ((x1, y1, z1), (x1, y1, z0),
                                (x1, y0, z0), (x1, y0, z1)), tex["right"]),
        ("left",   (-1, 0, 0), ((x0, y1, z0), (x0, y1, z1),
                                (x0, y0, z1), (x0, y0, z0)), tex["left"]),
        ("top",    (0, 1, 0),  ((x0, y1, z0), (x1, y1, z0),
                                (x1, y1, z1), (x0, y1, z1)), tex["top"]),
        ("bottom", (0, -1, 0), ((x0, y0, z1), (x1, y0, z1),
                                (x1, y0, z0), (x0, y0, z0)), tex["bottom"]),
    ]


class SkinWidget(QWidget):
    """Вращающийся оператор: тяни мышью, отпусти — крутится сам."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._img = None
        self._yaw = math.radians(-25)
        self._pitch = math.radians(-8)
        self._drag = None
        self._zoom = 1.10
        self.setMinimumSize(200, 300)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self._idle = QTimer(self, interval=40, timeout=self._tick)
        self._idle.start()

    def _tick(self):
        if self._drag is None:
            self._yaw = (self._yaw + 0.02) % (2 * math.pi)
            self.update()

    def set_skin_image(self, img):
        self._img = img
        self.update()

    def mousePressEvent(self, e):
        self._drag = (e.position().x(), e.position().y())
        self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseReleaseEvent(self, e):
        self._drag = None
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    def mouseMoveEvent(self, e):
        if self._drag is None:
            return
        x, y = e.position().x(), e.position().y()
        dx, dy = x - self._drag[0], y - self._drag[1]
        self._drag = (x, y)
        self._yaw = (self._yaw + dx * 0.01) % (2 * math.pi)
        self._pitch = max(-1.2, min(1.2, self._pitch + dy * 0.008))
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor("#0a0e13"))
        img = self._img
        if img is None:
            return
        yaw, pitch = self._yaw, self._pitch
        scale = min(w / 30.0, h / 32.0)
        cx, cy = w / 2.0, h * 0.86

        # тень под ногами
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor("#0a0e13"))
        img = self._img
        if img is None:
            return
        yaw, pitch = self._yaw, self._pitch
        scale = min(w / 38.0, h / 44.0) * self._zoom
        cx, cy = w / 2.0, h * 0.86

        def proj(pt):
            x, y, z = _rot(pt, yaw, pitch)
            return QPointF(cx + x * scale, cy - y * scale)

        # тень: эллипс в плоскости земли — повторяет наклон камеры.
        # При взгляде снизу (pitch <= 0) её не видно, как и в жизни.
        if pitch > 0.03:
            o = proj((0, 0, 0))
            dx1, dy1 = proj((9, 0, 0)).x() - o.x(), proj((9, 0, 0)).y() - o.y()
            dx2, dy2 = proj((0, 0, 4)).x() - o.x(), proj((0, 0, 4)).y() - o.y()
            t = QTransform(dx1, dy1, dx2, dy2, o.x(), o.y())
            p.save()
            p.setTransform(t)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, 90))
            p.drawEllipse(QRectF(-1, -1, 2, 2))
            p.restore()

        draw = []
        for bounds, tex in _PARTS:
            for name, normal, corners, rect in _face_data(bounds, tex):
                nx, ny, nz = _rot(normal, yaw, pitch)
                if nz <= 0.02:      # грань отвёрнута — не рисуем
                    continue
                zs = [_rot(c, yaw, pitch)[2] for c in corners]
                pts = [proj(c) for c in corners]
                dark = 1.0 - (0.72 + 0.28 * max(0.0, min(1.0, nz)))
                draw.append((sum(zs) / 4.0, pts, rect, dark))
        draw.sort(key=lambda f: f[0])   # дальние раньше ближних

        for _, pts, (sx, sy, sw, sh), dark in draw:
            # аффинное отображение: грань при ортопроекции — параллелограмм
            p0 = pts[0]
            ux, uy = pts[1].x() - p0.x(), pts[1].y() - p0.y()
            vx, vy = pts[3].x() - p0.x(), pts[3].y() - p0.y()
            t = QTransform(ux, uy, vx, vy, p0.x(), p0.y())
            p.save()
            p.setTransform(t)
            # рисуем чуть больше единичного квадрата — чтобы не было щелей
            p.drawImage(QRectF(-0.015, -0.015, 1.03, 1.03), img,
                        QRectF(sx, sy, sw, sh))
            p.restore()
            if dark > 0.02:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(0, 0, 0, int(150 * dark)))
                p.drawPolygon(QPolygonF(pts))
