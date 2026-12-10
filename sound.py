# ================= ЗВУКИ ЛАУНЧЕРА =================
import os, sys, winsound

_enabled = True

def set_enabled(v):
    global _enabled
    _enabled = bool(v)

def _res(name):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "assets", name)

def _play(name):
    if not _enabled:
        return
    path = _res(name)
    if os.path.exists(path):
        try:
            winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC |
                               winsound.SND_NODEFAULT)
        except Exception:
            pass

def exit_sound():
    """Звук выхода из лаунчера."""
    _play("exit.wav")

def denied():
    """Тяжёлый отказ: сборка повреждена, ядро сломано."""
    _play("denied.wav")

def copy_ip():
    """Звук подтверждения при копировании IP."""
    _play("copy.wav")

def launch():
    """Звук старта синхронизации."""
    _play("launch.wav")

def error():
    """Звук ошибки."""
    _play("error.wav")
