import os, sys
from PyQt6.QtCore import Qt

T = {
    "bg": "#0b0f11", "bg2": "#0f1518", "panel": "#121b1f", "panel2": "#162126",
    "border": "#2b3a45", "border2": "#2b454d", "text": "#c8d6d9",
    "dim": "#93a7b4", "accent": "#4fd1c5", "accent_d": "#2a6f68",
    "accent_t": "#06181a", "warn": "#e0a24f",
}
MONO = "Consolas"
BOOST = 1.18        # ← вот это. 1.1 чуть крупнее, 1.3 заметно крупнее
_DPI_CACHE = None
RAM_GB = 8
APP_KEY = "SteamPanick"
AGREEMENT_KEY = "agreement_accepted_v1"
ELIDE = Qt.TextElideMode.ElideRight


def _dpi_scale():
    global _DPI_CACHE
    if _DPI_CACHE is None:
        try:
            from PyQt6.QtGui import QGuiApplication
            scr = QGuiApplication.primaryScreen()
            _DPI_CACHE = scr.logicalDotsPerInch() / 96.0
        except Exception:
            _DPI_CACHE = 1.0
        _DPI_CACHE = max(1.0, min(1.8, _DPI_CACHE))
    return _DPI_CACHE


def S(v):
    return max(10, int(round(v * _dpi_scale() * BOOST)))



def qss():
    return f"""
    QMainWindow {{ background-color: {T['bg']}; }}
    QLabel {{ color: {T['text']}; font-family: '{MONO}'; }}
    QLineEdit {{
        background-color: {T['panel']}; color: {T['accent']};
        border: 1px solid {T['border']}; border-radius: 4px;
        padding: {S(11)}px {S(14)}px; font-family: '{MONO}'; font-size: {S(14)}px;
        letter-spacing: 1px; selection-background-color: {T['accent_d']};
    }}
    QLineEdit:focus {{ border-color: {T['accent_d']}; }}
    QPushButton {{
        background-color: {T['panel']}; color: {T['text']};
        border: 1px solid {T['border']}; border-radius: 3px;
        padding: {S(9)}px {S(14)}px; font-family: '{MONO}'; font-size: {S(12)}px;
    }}
    QPushButton:hover {{ border-color: {T['accent']}; color: {T['accent']}; }}
    QPushButton:pressed {{ background-color: {T['panel2']}; }}
    """


PLAY_QSS = f"""
QPushButton {{
    background-color: {T['accent']}; color: {T['accent_t']};
    font-family: '{MONO}'; font-size: {S(15)}px; font-weight: bold;
    letter-spacing: 3px; border: none; border-radius: 3px; padding: {S(14)}px;
}}
QPushButton:hover {{ background-color: #6ee3d8; }}
QPushButton:pressed {{ background-color: {T['accent_d']}; }}
QPushButton:disabled {{ background-color: {T['accent_d']}; color: {T['accent_t']}; }}
"""

TITLEBTN_QSS = f"""
QPushButton {{
    background-color: transparent; color: {T['dim']};
    border: 1px solid transparent; border-radius: 3px;
    font-family: '{MONO}'; font-size: {S(12)}px; padding: 0 10px; min-height: 22px;
}}
QPushButton:hover {{ color: {T['accent']}; border-color: {T['accent_d']}; }}
QPushButton#closeBtn:hover {{ color: #ff6b5e; border-color: #c0392b; }}
"""


def resource_path(rel):
    if hasattr(sys, "_MEIPASS"):
        return os.path.join(sys._MEIPASS, rel)
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), rel)
