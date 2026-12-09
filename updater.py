# ================= САМООБНОВЛЕНИЕ ЛАУНЧЕРА =================
import os, sys, json, subprocess, urllib.request

LAUNCHER_VERSION = "2.2.0"
UPDATE_INFO_URL = ("https://raw.githubusercontent.com/The0neD0ctor/"
                   "steam-panick-pack/main/launcher.json")
EXE_NAME = "SteamPanick.exe"
UA = {"User-Agent": "SteamPanick/1.0"}


def _version_tuple(s):
    return tuple(int(x) for x in s.strip().split("."))


def check_update(log=print):
    try:
        req = urllib.request.Request(UPDATE_INFO_URL, headers=UA)
        with urllib.request.urlopen(req, timeout=10) as r:
            info = json.loads(r.read().decode("utf-8"))
    except Exception:
        return

    latest = str(info.get("version", "")).strip()
    url = str(info.get("url", "")).strip()
    new_name = str(info.get("exe_name", "")).strip() or EXE_NAME
    try:
        newer = bool(latest) and _version_tuple(latest) > _version_tuple(LAUNCHER_VERSION)
    except ValueError:
        return
    if not newer or not url:
        return

    exe = os.path.abspath(sys.argv[0])
    if not exe.lower().endswith(".exe"):
        return

    log(f"ОБНОВЛЕНИЕ {LAUNCHER_VERSION} → {latest} · СКАЧИВАЮ")
    temp = exe + ".new"
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=60) as r, \
                open(temp, "wb") as f:
            got = 0
            while True:
                chunk = r.read(65536)
                if not chunk:
                    break
                f.write(chunk)
                got += len(chunk) // 1048576
                if got and got % 2 == 0:
                    log(f"ОБНОВЛЕНИЕ · {got} МБ")
    except Exception as e:
        log(f"ОБНОВЛЕНИЕ НЕ СКАЧАЛОСЬ: {type(e).__name__}")
        if os.path.exists(temp):
            try:
                os.remove(temp)
            except OSError:
                pass
        return

    log("ОБНОВЛЕНИЕ СКАЧАНО · ПЕРЕЗАПУСК")
    new_full = os.path.join(os.path.dirname(exe), new_name)
    bat = exe + "_upd.bat"
    with open(bat, "w", encoding="cp866") as f:
        f.write(f"""@echo off
timeout /t 2 /nobreak >nul
if exist "{exe}.old" del "{exe}.old"
ren "{exe}" "{os.path.basename(exe)}.old"
move /y "{temp}" "{new_full}"
if /I not "{new_full}"=="{exe}" copy /y "{new_full}" "{exe}"
start "" "{exe}"
del "%~f0"
""")
    subprocess.Popen([bat], creationflags=0x08000000)
    sys.exit(0)



def launcher_is_current(log=print):
    """Проверка для verify_build: только сообщает, не качает."""
    try:
        req = urllib.request.Request(UPDATE_INFO_URL, headers=UA)
        with urllib.request.urlopen(req, timeout=10) as r:
            info = json.loads(r.read().decode("utf-8"))
        latest = str(info.get("version", "")).strip()
        if latest and _version_tuple(latest) > _version_tuple(LAUNCHER_VERSION):
            log(f"ЛАУНЧЕР: УСТАРЕЛ ({LAUNCHER_VERSION} → {latest}) · ПЕРЕЗАПУСТИ")
            return False
    except (ValueError, Exception):
        pass
    log(f"ЛАУНЧЕР: {LAUNCHER_VERSION} · АКТУАЛЕН")
    return True
