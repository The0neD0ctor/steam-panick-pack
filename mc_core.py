# ================= ЯДРО MINECRAFT: СКАЧИВАНИЕ И ЗАПУСК =================
import updater
import os, time, shutil, uuid as uuidlib, zipfile, urllib.request, subprocess, socket
import minecraft_launcher_lib as mll



MC_DIR = os.path.join(os.path.expanduser("~"), ".steam_panick", "minecraft")
JAVA_DIR = os.path.join(os.path.expanduser("~"), ".steam_panick", "java17")
RAM_GB = 8
FORGE_VERSION = "1.18.2-40.3.0"
RADMIN_SERVER_IP = "26.15.9.151:25565"
LANG = "ru_ru"
WIN = os.name == "nt"
CREATE_NO_WINDOW = 0x08000000 if WIN else 0

# ---------- путь к игре ----------
# приоритет: mc_dir из конфига → C:\SteamPanick (ASCII-путь, дружелюбный к
# установщику Forge) → профиль пользователя (запасной вариант)
_CFG_PATH = os.path.join(os.path.expanduser("~"), ".steam_panick", "panel_config.json")

def _resolve_mc_dir():
    try:
        import json
        with open(_CFG_PATH, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        if cfg.get("mc_dir"):
            base = os.path.abspath(os.path.expanduser(cfg["mc_dir"]))
            return os.path.join(base, "minecraft"), os.path.join(base, "java17")
    except Exception:
        pass
    try:
        base = os.path.join("C:\\", "SteamPanick")
        d = os.path.join(base, "minecraft")
        os.makedirs(d, exist_ok=True)
        # проверим, что реально имеем право писать, а не просто создать папку
        probe = os.path.join(d, ".write_test")
        with open(probe, "w") as f:
            f.write("ok")
        os.remove(probe)
        return d, os.path.join(base, "java17")
    except OSError:
        base = os.path.join(os.path.expanduser("~"), ".steam_panick")
        return (os.path.join(base, "minecraft"),
                os.path.join(base, "java17"))

MC_DIR, JAVA_DIR = _resolve_mc_dir()


_GAME_LOG_FILE = None   # держим открытым, пока идёт сессия игры


def ensure_lang_ru(game_dir):
    path = os.path.join(game_dir, "options.txt")
    lines = []
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            lines = f.read().splitlines()
    found = False
    for i, line in enumerate(lines):
        if line.startswith("lang:"):
            lines[i] = f"lang:{LANG}"
            found = True
            break
    if not found:
        lines.append(f"lang:{LANG}")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

def radmin_connected():
    try:
        for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
            if ip.startswith("26."):
                return True
    except Exception:
        pass
    return False

def _nbt_str(s):
    b = s.encode("utf-8")
    return len(b).to_bytes(2, "big") + b

def ensure_server(game_dir, ip, name="STEAM_PANICK"):
    path = os.path.join(game_dir, "servers.dat")
    if os.path.exists(path) and os.path.getsize(path) > 30:
        return  # у игрока уже есть свои серверы — не вмешиваемся
    entry = (b"\x0a"
             + b"\x08" + _nbt_str("name") + _nbt_str(name)
             + b"\x08" + _nbt_str("ip")   + _nbt_str(ip)
             + b"\x00")
    payload = (b"\x09" + _nbt_str("servers") + b"\x0a"
               + (1).to_bytes(4, "big") + entry + b"\x00")
    data = b"\x0a" + _nbt_str("") + payload + b"\x00"
    with open(path, "wb") as f:
        f.write(data)

# ================= СИНХРОНИЗАЦИЯ СБОРКИ =================
import hashlib, json

PACK_MANIFEST_URL = "https://raw.githubusercontent.com/The0neD0ctor/steam-panick-pack/main/pack.json"


def _sha1(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _file_hash(path, algo):
    h = hashlib.new(algo)
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _download(url, dest, log, prefix=""):
    req = urllib.request.Request(url, headers={"User-Agent": "SteamPanick/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r, open(dest, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        got, last_pct, last_mb = 0, -5, -1
        while True:
            chunk = r.read(65536)
            if not chunk:
                break
            f.write(chunk)
            got += len(chunk)
            mb = got // 1048576
            if total > 5 * 1048576:
                # крупные файлы (java, крупные моды): отчёт каждые 5%
                pct = int(got * 100 / total)
                if pct - last_pct >= 5 or pct == 100:
                    last_pct = pct
                    log(f"{prefix} · {mb} МБ · {pct}%")
            elif mb > last_mb and mb % 2 == 0:
                # размер неизвестен: отмечаемся каждые 2 МБ
                last_mb = mb
                log(f"{prefix} · {mb} МБ")
    return got


def sync_mods(log):
    mods_dir = os.path.join(MC_DIR, "mods")
    os.makedirs(mods_dir, exist_ok=True)
    log("СИНХРОНИЗАЦИЯ СБОРКИ · ЗАПРОС МАНИФЕСТА")
    try:
        req = urllib.request.Request(PACK_MANIFEST_URL,
                                     headers={"User-Agent": "SteamPanick/1.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            manifest = json.loads(r.read().decode("utf-8"))

    except Exception as e:
        log(f"МАНИФЕСТ НЕДОСТУПЕН: {type(e).__name__} {e}"[:70])
        return

    wanted = {os.path.basename(m["url"]): m for m in manifest.get("mods", [])}

    for fname in os.listdir(mods_dir):
        if fname.lower().endswith(".jar") and fname not in wanted:
            os.remove(os.path.join(mods_dir, fname))
            log(f"УДАЛЁН ЛИШНИЙ МОД: {fname[:40]}")

    total = len(wanted)
    for idx, (name, m) in enumerate(wanted.items(), 1):
        path = os.path.join(mods_dir, name)
        need = True
        if os.path.exists(path):
            expected = m.get("sha1")
            need = _sha1(path) != expected.lower() if expected else False
        if need:
            log(f"МОДЫ {idx}/{total} · ЗАГРУЗКА: {name[:32]}")
            try:
                _download(m["url"], path, log, prefix=f"МОДЫ {idx}/{total}")
            except Exception as e:
                log(f"ОШИБКА СКАЧИВАНИЯ {name[:30]}: {type(e).__name__}"[:70])
                if os.path.exists(path):
                    os.remove(path)
                raise
    sync_skins(log, manifest)
    log(f"СБОРКА СИНХРОНИЗИРОВАНА · МОДОВ: {total}")


def sync_skins(log, manifest):
    skins_dir = os.path.join(MC_DIR, "CustomSkinLoader", "LocalSkin", "skins")
    os.makedirs(skins_dir, exist_ok=True)
    raw = manifest.get("skins", [])
    # единый формат: список {url, sha1|sha256}, ник берём из имени файла
    entries = []
    if isinstance(raw, dict):
        for nick, url in raw.items():
            entries.append({"url": url, "nick": nick})
    elif isinstance(raw, list):
        for item in raw:
            if isinstance(item, str):
                entries.append({"url": item})
            elif isinstance(item, dict) and item.get("url"):
                entries.append(item)
    if not entries:
        return
    log(f"СИНХРОНИЗАЦИЯ СКИНОВ · {len(entries)} ШТ")
    for e in entries:
        url = e["url"]
        nick = e.get("nick") or os.path.basename(url).rsplit(".", 1)[0]
        if not nick or "/" in nick or "\\" in nick:
            continue  # защита от кривого имени
        path = os.path.join(skins_dir, f"{nick}.png")
        need = True
        if os.path.exists(path):
            if e.get("sha256"):
                need = _file_hash(path, "sha256") != e["sha256"].lower()
            elif e.get("sha1"):
                need = _file_hash(path, "sha1") != e["sha1"].lower()
            else:
                need = False  # нет хэша — считаем, что скин уже на месте
        if need:
            log(f"СКИН · ЗАГРУЗКА: {nick[:20]}")
            try:
                _download(url, path, log, prefix=f"СКИН {nick[:12]}")
                log(f"СКИН УСТАНОВЛЕН: {nick[:20]}")
            except Exception as ex:
                log(f"ОШИБКА СКИНА {nick[:16]}: {type(ex).__name__}"[:70])
                if os.path.exists(path):
                    os.remove(path)
    log("СКИНЫ СИНХРОНИЗИРОВАНЫ")

def _ensure_csl_config(log):
    """CSL по умолчанию ставит Mojang API выше LocalSkin: лицензионный ник
    получает скин с официального сервера, а наш локальный игнорируется.
    Локальный источник обязан быть первым в loadlist."""
    csl_dir = os.path.join(MC_DIR, "CustomSkinLoader")
    os.makedirs(csl_dir, exist_ok=True)
    cfg_path = os.path.join(csl_dir, "CustomSkinLoader.json")
    local = {
        "name": "LocalSkin", "type": "Legacy", "checkPNG": False,
        "skin": "LocalSkin/skins/{USERNAME}.png",
        "cape": "LocalSkin/capes/{USERNAME}.png",
        "elytra": "LocalSkin/elytras/{USERNAME}.png",
        "model": "auto",
    }
    mojang = {
        "name": "Mojang", "type": "MojangAPI",
        "apiRoot": "https://api.mojang.com/",
        "sessionRoot": "https://sessionserver.mojang.com/",
    }
    try:
        with open(cfg_path, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        if not isinstance(cfg, dict):
            cfg = {}
    except Exception:
        cfg = {}
    loadlist = cfg.get("loadlist")
    changed = False
    if not isinstance(loadlist, list) or not loadlist:
        loadlist = [mojang]
        changed = True
    if not loadlist or loadlist[0].get("name") != "LocalSkin":
        loadlist = [e for e in loadlist if e.get("name") != "LocalSkin"]
        loadlist.insert(0, local)
        changed = True
    if changed:
        cfg["enable"] = cfg.get("enable", True)
        cfg["loadlist"] = loadlist
        with open(cfg_path, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
        log("СКИНЫ · ПРИОРИТЕТ ЛОКАЛЬНЫХ УСТАНОВЛЕН")
        # старый кэш может держать чужой скин с Mojang — сбрасываем,
        # папки Cache* CSL пересоздаст сам
        for d in os.listdir(csl_dir):
            full = os.path.join(csl_dir, d)
            if d.lower().startswith("cache") and os.path.isdir(full):
                shutil.rmtree(full, ignore_errors=True)



def _java_exe():
    if WIN:
        return os.path.join(JAVA_DIR, "bin", "java.exe")
    return os.path.join(JAVA_DIR, "bin", "java")

def find_java():
    ours = _java_exe()
    if os.path.exists(ours):
        return ours
    try:
        r = subprocess.run(["java", "-version"], capture_output=True, text=True,
                           timeout=10, creationflags=CREATE_NO_WINDOW)
        out = (r.stderr or "") + (r.stdout or "")
        for v in ("17", "18", "19", "21"):
            if f'version "{v}' in out:
                return "java"
    except Exception:
        pass
    return None

def download_java17(log):
    os.makedirs(JAVA_DIR, exist_ok=True)
    if WIN:
        url = ("https://api.adoptium.net/v3/binary/latest/17/ga/windows/"
               "x64/jre/hotspot/normal/eclipse?project=jdk")
    else:
        url = ("https://api.adoptium.net/v3/binary/latest/17/ga/linux/"
               "x64/jre/hotspot/normal/eclipse?project=jdk")
    log("СКАЧИВАНИЕ JAVA 17 · ЭТО ЗАЙМЁТ НЕСКОЛЬКО МИНУТ")
    zip_path = JAVA_DIR + "_tmp.zip"
    _download(url, zip_path, log, prefix="JAVA")
    log("РАСПАКОВКА JAVA 17")
    import shutil
    tmp = JAVA_DIR + "_unpacked"
    os.makedirs(tmp, exist_ok=True)
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(tmp)
    root = os.listdir(tmp)[0]
    src = os.path.join(tmp, root)
    if os.path.exists(JAVA_DIR):
        shutil.rmtree(JAVA_DIR)
    os.rename(src, JAVA_DIR)
    shutil.rmtree(tmp, ignore_errors=True)
    if os.path.exists(zip_path):
        os.remove(zip_path)
    j = _java_exe()
    if not os.path.exists(j):
        raise RuntimeError("JAVA НЕ РАСПАКОВАЛАСЬ")
    return j


def _cb(log):
    state = {"max": 1, "last_pct": -100, "last_time": 0.0}

    def setMax(v):
        state["max"] = v if v else 1
        state["last_pct"] = -100

    def setProgress(v):
        pct = int(v * 100 / state["max"]) if state["max"] else 0
        now = time.time()
        # каждые 2%, но не чаще раза в 0.3с — консоль не захлёбывается
        if (pct - state["last_pct"] >= 2 and now - state["last_time"] > 0.3) \
                or pct == 100:
            state["last_pct"] = pct
            state["last_time"] = now
            log(f"ПРОГРЕСС: {pct}%")

    def setStatus(text):
        state["last_pct"] = -100
        log(str(text)[:60].upper())

    return {"setStatus": setStatus, "setProgress": setProgress, "setMax": setMax}


def _retry_step(fn, log, what, attempts=3, pause=5):
    """Повторяет шаг установки: сеть иногда рвёт TLS посреди загрузки.
    Каждая попытка начинается с чистого временного каталога — мусор
    в %TEMP% безвреден и подчистится сам."""
    last = None
    for i in range(1, attempts + 1):
        try:
            log(f"{what} · ПОПЫТКА {i}/{attempts}")
            fn()
            return
        except Exception as e:
            last = e
            log(f"ЗАГРУЗКА СОРВАЛАСЬ ({type(e).__name__}) · ПОВТОР ЧЕРЕЗ {pause} С")
            time.sleep(pause)
    raise last

def _version_files_ok(version_id):
    """Проверяет, что все библиотеки версии реально лежат на диске.
    Прерванная установка могла оставить дыры — Forge на этом падает с
    'Invalid paths argument, contained no existing paths'."""
    vp = os.path.join(MC_DIR, "versions", version_id, version_id + ".json")
    try:
        with open(vp, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return False
    for lib in data.get("libraries", []):
        art = (lib.get("downloads") or {}).get("artifact") or {}
        p = art.get("path")
        if p and not os.path.exists(os.path.join(MC_DIR, "libraries", *p.split("/"))):
            return False
    return True

_FORGE_CLIENT_URL = (
    "https://maven.minecraftforge.net/net/minecraftforge/forge/"
    f"{FORGE_VERSION}/forge-{FORGE_VERSION}-client.jar")
_FORGE_INSTALLER_URL = (
    "https://maven.minecraftforge.net/net/minecraftforge/forge/"
    f"{FORGE_VERSION}/forge-{FORGE_VERSION}-installer.jar")

def _heal_core_files(log):
    """srg/extra-джарники не лежат на maven — их генерирует установщик Forge
    на месте. Установщику нужны ванильное ядро и launcher_profiles.json;
    недостающий forge-client качаем напрямую, остальное добиваем
    официальным установщиком."""
    # установщику нужны: ванильный json + jar + профиль лаунчера
    vanilla_dir = os.path.join(MC_DIR, "versions", "1.18.2")
    vanilla_json = os.path.join(vanilla_dir, "1.18.2.json")
    vanilla_jar = os.path.join(vanilla_dir, "1.18.2.jar")
    profiles = os.path.join(MC_DIR, "launcher_profiles.json")
    if not (os.path.exists(vanilla_json) and os.path.exists(vanilla_jar)
            and os.path.exists(profiles)):
        log("ХИЛКА ЯДРА · ВАНИЛЬНОЕ ЯДРО 1.18.2 НЕПОЛНОЕ · УСТАНОВКА")
        _retry_step(lambda: mll.install.install_minecraft_version(
            "1.18.2", MC_DIR, callback=_cb(log)), log, "ВАНИЛЬНОЕ ЯДРО 1.18.2")
        if not os.path.exists(profiles):
            # установщик Forge проверяет именно этот файл
            with open(profiles, "w", encoding="utf-8") as f:
                json.dump({"profiles": {}, "settings": {}}, f)

    base = os.path.join(MC_DIR, "libraries", "net", "minecraft", "client",
                        "1.18.2-20220404.173914")
    srg = os.path.join(base, "client-1.18.2-20220404.173914-srg.jar")
    extra = os.path.join(base, "client-1.18.2-20220404.173914-extra.jar")
    fclient = os.path.join(MC_DIR, "libraries", "net", "minecraftforge",
                           "forge", FORGE_VERSION,
                           f"forge-{FORGE_VERSION}-client.jar")
    if os.path.exists(srg) and os.path.exists(extra):
        if not os.path.exists(fclient):
            os.makedirs(os.path.dirname(fclient), exist_ok=True)
            log("ХИЛКА ЯДРА · ДОКАЧИВАЮ FORGE CLIENT JAR")
            _retry_step(lambda: _download(_FORGE_CLIENT_URL, fclient, log,
                                          prefix="ХИЛКА ЯДРА"),
                        log, "ХИЛКА ЯДРА")
        return
    # srg/extra создаёт только официальный установщик — запускаем его
    java = _java_exe()
    if not os.path.exists(java):
        java = "java"
    inst = os.path.join(MC_DIR, "forge-installer.jar")
    log("ХИЛКА ЯДРА · ЗАПУСК ОФИЦИАЛЬНОГО УСТАНОВЩИКА FORGE")
    _retry_step(lambda: _download(_FORGE_INSTALLER_URL, inst, log,
                                  prefix="УСТАНОВЩИК FORGE"),
                log, "УСТАНОВЩИК FORGE")

    def _run_installer():
        r = subprocess.run(
            [java, "-jar", inst, "--installClient", MC_DIR],
            capture_output=True, text=True, encoding="utf-8",
            errors="replace", creationflags=CREATE_NO_WINDOW)
        # полный лог установщика — в файл, чтобы ничего не потерять
        try:
            with open(os.path.join(MC_DIR, "forge_installer.log"),
                      "w", encoding="utf-8", errors="replace") as f:
                f.write((r.stdout or "") + "\n--- STDERR ---\n" + (r.stderr or ""))
        except OSError:
            pass
        if r.returncode != 0:
            tail = ((r.stdout or "") + (r.stderr or "")).strip().splitlines()[-10:]
            for ln in tail:
                log(f"УСТАНОВЩИК: {ln[:70]}")
            raise RuntimeError(f"УСТАНОВЩИК FORGE КОД {r.returncode}")

    _retry_step(_run_installer, log, "УСТАНОВЩИК FORGE")

    if not (os.path.exists(srg) and os.path.exists(extra)):
        log("ХИЛКА ЯДРА · УСТАНОВЩИК НЕ ДОДЕЛАЛ · ПЛАН Б")
        _retry_step(lambda: mll.forge.install_forge_version(
            FORGE_VERSION, MC_DIR, callback=_cb(log)), log, "FORGE ПЛАН Б")

    try:
        os.remove(inst)
    except OSError:
        pass
    if not (os.path.exists(srg) and os.path.exists(extra)):
        raise RuntimeError("УСТАНОВЩИК НЕ СОЗДАЛ SRG/EXTRA JAR")


def ensure_game(log):
    os.makedirs(MC_DIR, exist_ok=True)
    installed = [v["id"] for v in mll.utils.get_installed_versions(MC_DIR)]
    target = None
    for v in installed:
        if "forge" in v.lower() and "1.18.2" in v:
            target = v
            break
    if target is None:
        log("ЗАГРУЗКА ЯДРА 1.18.2 · ПЕРВЫЙ РАЗ ДОЛГО (~500 МБ)")
        _retry_step(lambda: mll.install.install_minecraft_version(
            "1.18.2", MC_DIR, callback=_cb(log)), log, "ЯДРО 1.18.2")
        log("УСТАНОВКА FORGE 40.3.0 · ЖДИТЕ, ИДЁТ УСТАНОВЩИК")
        _retry_step(lambda: mll.forge.install_forge_version(
            FORGE_VERSION, MC_DIR, callback=_cb(log)), log,
            f"FORGE {FORGE_VERSION}")
        installed = [v["id"] for v in mll.utils.get_installed_versions(MC_DIR)]
        for v in installed:
            if "forge" in v.lower() and "1.18.2" in v:
                target = v
                break
    elif not _version_files_ok(target):
        # версия числится установленной, но файлы дырявые — доустанавливаем
        log("ЯДРО УСТАНОВЛЕНО НЕПОЛНО · ПЕРЕУСТАНОВКА")
        _retry_step(lambda: mll.install.install_minecraft_version(
            "1.18.2", MC_DIR, callback=_cb(log)), log, "ЯДРО 1.18.2")
        _retry_step(lambda: mll.forge.install_forge_version(
            FORGE_VERSION, MC_DIR, callback=_cb(log)), log,
            f"FORGE {FORGE_VERSION}")
    else:
        log(f"ЯДРО НА МЕСТЕ · {target.upper()}")

    _heal_core_files(log)

    if target is None:
        raise RuntimeError("FORGE НЕ УСТАНОВЛЕН")
    os.makedirs(os.path.join(MC_DIR, "mods"), exist_ok=True)
    return target

def launch(username, log):
    java = find_java()
    if java is None:
        java = download_java17(log)
    version = ensure_game(log)
    sync_mods(log)
    _ensure_csl_config(log)

    log("ЗАПУСК СИНХРОНИЗАЦИИ · ВЫДЕЛЕНО ОЗУ: 8 ГБ")
    options = {
        "username": username,
        "uuid": str(uuidlib.uuid3(uuidlib.NAMESPACE_OID, username)),
        "token": "0",
        "executablePath": java,
        "jvmArguments": [f"-Xmx{RAM_GB}G", f"-Xms{RAM_GB // 2}G",
                         "-XX:+UseG1GC", "-XX:+UseStringDeduplication"],
        "gameDirectory": MC_DIR,
        "launcherName": "PanickPanel",
        "fullscreen": True,
    }

    cmd = mll.command.get_minecraft_command(version, MC_DIR, options)
    ensure_lang_ru(MC_DIR)
    if radmin_connected():
        ensure_server(MC_DIR, RADMIN_SERVER_IP)

    # вывод игры пишем в файл: без него java молчит, и ошибку не поймать
    global _GAME_LOG_FILE
    log_path = os.path.join(MC_DIR, "launcher_output.log")
    try:
        _GAME_LOG_FILE = open(log_path, "w", encoding="utf-8", errors="replace")
    except OSError:
        _GAME_LOG_FILE = None
    try:
        return subprocess.Popen(cmd, cwd=MC_DIR, creationflags=CREATE_NO_WINDOW,
                                stdout=(_GAME_LOG_FILE or subprocess.DEVNULL),
                                stderr=subprocess.STDOUT)
    finally:
        log("ПОЛНЫЙ ЛОГ ИГРЫ: launcher_output.log В ПАПКЕ ИГРЫ")


# ================= ПРОВЕРКА СБОРКИ =================
def verify_build(log=print):
    problems = []
    # ядро
    installed = [v["id"] for v in mll.utils.get_installed_versions(MC_DIR)]
    forge = next((v for v in installed if "forge" in v.lower()
                  and "1.18.2" in v), None)
    if forge:
        log(f"ЯДРО: {forge.upper()} · OK")
    else:
        problems.append("ЯДРО: FORGE 1.18.2 НЕ УСТАНОВЛЕН")
    # java
    if find_java():
        log("JAVA: OK")
    else:
        problems.append("JAVA: НЕ НАЙДЕНА · БУДЕТ СКАЧАНА ПРИ ЗАПУСКЕ")
    # манифест + моды + скины
    manifest = None
    try:
        req = urllib.request.Request(PACK_MANIFEST_URL,
                                     headers={"User-Agent": "SteamPanick/1.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            manifest = json.loads(r.read().decode("utf-8"))

        log("МАНИФЕСТ: OK")
    except Exception as e:
        problems.append(f"МАНИФЕСТ: НЕДОСТУПЕН ({type(e).__name__})")
    mods_dir = os.path.join(MC_DIR, "mods")
    if manifest:
        for m in manifest.get("mods", []):
            name = os.path.basename(m["url"])
            path = os.path.join(mods_dir, name)
            if not os.path.exists(path):
                problems.append(f"МОД ОТСУТСТВУЕТ: {name[:44]}")
            else:
                exp = m.get("sha1") or m.get("sha256")
                algo = "sha1" if m.get("sha1") else "sha256"
                if exp and _file_hash(path, algo) != exp.lower():
                    problems.append(f"МОД ПОВРЕЖДЁН: {name[:44]}")
        skins_dir = os.path.join(MC_DIR, "CustomSkinLoader",
                                 "LocalSkin", "skins")
        for e in manifest.get("skins", []):
            if isinstance(e, dict) and e.get("url"):
                nick = (e.get("nick")
                        or os.path.basename(e["url"]).rsplit(".", 1)[0])
                if not os.path.exists(os.path.join(skins_dir,
                                                   nick + ".png")):
                    problems.append(f"СКИН ОТСУТСТВУЕТ: {nick[:20]}")
    # сервер в списке (с самозалечиванием файла)
    try:
        ensure_server(MC_DIR, RADMIN_SERVER_IP)
        sp = os.path.join(MC_DIR, "servers.dat")
        with open(sp, "rb") as f:
            raw = f.read()
        if RADMIN_SERVER_IP.encode() in raw:
            log("SERVERS.DAT: OK")
        else:
            problems.append("СЕРВЕР ОТСУТСТВУЕТ В СПИСКЕ СЕТЕВОЙ ИГРЫ")
    except Exception:
        problems.append("СЕРВЕР: ФАЙЛ SERVERS.DAT ПОВРЕЖДЁН")

def server_online(timeout=3):
    """TCP-пинг Minecraft-сервера: порт слушается — значит включен."""
    try:
        ip, port = RADMIN_SERVER_IP.rsplit(":", 1)
        with socket.create_connection((ip, int(port)), timeout=timeout):
            return True
    except OSError:
        return False


    # radmin vpn
    if not radmin_installed():
        problems.append("RADMIN VPN: НЕ УСТАНОВЛЕН")
    elif not radmin_connected():
        problems.append("RADMIN VPN: НЕ ПОДКЛЮЧЁН")
    else:
        log("RADMIN VPN: OK")

    # лаунчер
    import updater
    try:
        if not updater.launcher_is_current(log):
            problems.append("ЛАУНЧЕР: УСТАРЕЛ · ПЕРЕЗАПУСТИ ДЛЯ ОБНОВЛЕНИЯ")
    except Exception:
        pass  # нет сети — не считаем это проблемой сборки

    return problems



def open_game_folder():
    os.makedirs(MC_DIR, exist_ok=True)
    os.startfile(MC_DIR)


# ================= RADMIN VPN =================
RADMIN_NETWORK = "STEAM_PANICK"
RADMIN_EXES = [r"C:\Program Files (x86)\Radmin VPN\RadminVPN.exe",
               r"C:\Program Files\Radmin VPN\RadminVPN.exe"]

_radmin_installed_cache = None  # проверка установки дорогая — кэшируем

def radmin_installed():
    global _radmin_installed_cache
    if _radmin_installed_cache is not None:
        return _radmin_installed_cache
    result = False
    for p in RADMIN_EXES:
        if os.path.exists(p):
            result = True
            break
    if not result:
        try:
            import winreg
            for view in (winreg.KEY_WOW64_64KEY,
                         winreg.KEY_WOW64_32KEY):
                try:
                    root = winreg.OpenKey(
                        winreg.HKEY_LOCAL_MACHINE,
                        r"SOFTWARE\Microsoft\Windows"
                        r"\CurrentVersion\Uninstall",
                        0, winreg.KEY_READ | view)
                except OSError:
                    continue
                i = 0
                while True:
                    try:
                        sub = winreg.EnumKey(root, i)
                        i += 1
                    except OSError:
                        break
                    if "radmin" in sub.lower():
                        result = True
                        break
                if result:
                    break
        except Exception:
            pass
    if not result:
        try:
            out = subprocess.run(
                ["tasklist"], capture_output=True,
                text=True, encoding="cp866", errors="replace",
                creationflags=CREATE_NO_WINDOW).stdout
            if "radminvpn" in out.lower():
                result = True
        except Exception:
            pass
    if not result:
        result = radmin_connected()
    _radmin_installed_cache = result
    return result

def ensure_radmin(log, timeout=180):
    if radmin_connected():
        return
    if not radmin_installed():
        log("RADMIN VPN НЕ НАЙДЕН · СКАЧАЙ С САЙТА")
        os.startfile("https://www.radmin-vpn.com/ru/")
        raise RuntimeError("RADMIN НЕ УСТАНОВЛЕН")
    log(f"ПОДКЛЮЧИСЬ К СЕТИ: {RADMIN_NETWORK}")
    log("ПАРОЛЬ СЕТИ ПОЛУЧИ У АДМИНА · ВВОД ВРУЧНУЮ")
    log("В RADMIN: NETWORK > JOIN NETWORK")
    try:
        for p in RADMIN_EXES:
            if os.path.exists(p):
                subprocess.Popen([p])
                break
    except Exception:
        pass
    log("ОЖИДАНИЕ ПОДКЛЮЧЕНИЯ · ДО 3 МИН")
    deadline = time.time() + timeout
    while time.time() < deadline:
        if radmin_connected():
            log("RADMIN ПОДКЛЮЧЁН")
            return
        time.sleep(2)
    raise RuntimeError(
        f"RADMIN НЕ ПОДКЛЮЧЁН · СЕТЬ: {RADMIN_NETWORK} "
        "· ПОДКЛЮЧИСЬ ВРУЧНУЮ И ПОВТОРИ ЗАПУСК")
