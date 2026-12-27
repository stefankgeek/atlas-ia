"""Vraie fenêtre de surveillance (Windows, CI) : elle s'ouvre à côté d'Atlas, ne lance pas un second Atlas, et se rouvre à la demande."""
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "Atlas_Transfert_Claude"


def wait(what, test, seconds=60):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        value = test()
        if value:
            print("OK ", what, flush=True)
            return value
        time.sleep(.5)
    raise SystemExit("ÉCHEC " + what)


def titles():
    """Titres des fenêtres visibles, par programme."""
    import ctypes
    from ctypes import wintypes
    user, out = ctypes.WinDLL("user32"), {}

    def look(hwnd, _):
        text, pid = ctypes.create_unicode_buffer(200), wintypes.DWORD()
        user.GetWindowTextW(wintypes.HWND(hwnd), text, 200)
        user.GetWindowThreadProcessId(wintypes.HWND(hwnd), ctypes.byref(pid))
        if text.value and user.IsWindowVisible(wintypes.HWND(hwnd)):
            out[text.value] = pid.value
        return True
    user.EnumWindows(ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)(look), 0)
    return out


data = tempfile.mkdtemp(prefix="atlas-neural-")
log = open(Path(data) / "journal.txt", "w+", encoding="utf-8")
server = subprocess.Popen([sys.executable, "lancer.py", "--no-browser", "--no-ollama", "--data-dir", data, "--port", "8799"], cwd=APP, stdout=log, stderr=log, env={**os.environ, "ATLAS_UPDATE_AUTO": "0"})
try:
    def page():
        try:
            return urllib.request.urlopen("http://127.0.0.1:8799/neural", timeout=5).read().decode()
        except OSError:
            return ""
    token = re.search(r'atlas-token" content="([^"]+)"', wait("la page de surveillance répond", page, 120))[1]

    def call(path, body=None):
        head = {"X-Local-Token": token, "Origin": "http://127.0.0.1:8799", "Content-Type": "application/json"}
        return json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8799" + path, None if body is None else json.dumps(body).encode(), head), timeout=60))

    first = call("/api/neural/window", {"ouvrir": True})
    assert first == {"window": True}, first
    pid = wait("la fenêtre « Atlas Neural Live » s'ouvre", lambda: titles().get("Atlas Neural Live"))
    assert call("/api/neural/window", {"ouvrir": True}).get("already"), "une seconde fenêtre s'est ouverte"
    assert "Atlas IA" not in titles(), "un second Atlas s'est ouvert"
    wait("elle lit les mesures", lambda: any("msedgewebview2" in p.name().lower() for p in psutil.Process(pid).children(recursive=True)))
    time.sleep(12)
    view = call("/api/neural")
    print("éléments réels :", view["totals"], "coût", view["cost"], "ms")
    assert any(n[0].startswith("p:") and "Affichage" in n[3] for n in view["nodes"]), "la fenêtre elle-même est un processus d'Atlas : elle doit figurer sur la carte"
    from PIL import ImageGrab
    (ROOT / "dist").mkdir(exist_ok=True)
    ImageGrab.grab().save(ROOT / "dist" / "neural-live.png")
    psutil.Process(pid).kill()
    wait("fermée par la personne", lambda: "Atlas Neural Live" not in titles(), 20)
    again = call("/api/neural/window", {"ouvrir": True})
    assert again == {"window": True}, again
    wait("elle se rouvre", lambda: titles().get("Atlas Neural Live"))
finally:
    server.kill()
    for p in psutil.process_iter(["name"]):
        if (p.info["name"] or "").lower() == "atlas-ia.exe":
            p.kill()
    log.seek(0)
    print(log.read()[-3000:])
