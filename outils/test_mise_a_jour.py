"""Une mise à jour complète dans la vraie fenêtre Atlas-IA.exe (CI Windows) : python outils/test_mise_a_jour.py

Tout se passe dans une copie d'Atlas. GitHub et la boîte « Installer maintenant ? » sont remplacés par sitecustomize.py ; le reste est réel.
"""
import base64
import functools
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path

print = functools.partial(print, flush=True)
ROOT = Path(__file__).resolve().parent.parent
SOURCE, SHOTS = ROOT / "Atlas_Transfert_Claude", ROOT / "dist"
NEXT = "99.0.0-exp"
FAKE = '''
import ctypes, io, json, pathlib, urllib.request
LOT = pathlib.Path(%r)
real = urllib.request.urlopen
class Slow(io.BytesIO):
    """Téléchargement étalé sur quelques secondes, pour voir la barre avancer."""
    def read(self, n=-1):
        import time
        if n and n > 0: time.sleep(0.1)
        return super().read(n)
def urlopen(request, *a, **k):
    url = getattr(request, "full_url", request)
    if url.startswith("https://api.github.com/"): return io.BytesIO((LOT / "releases.json").read_bytes())
    if url.startswith("https://essai.invalid/"): return Slow((LOT / url.rsplit("/", 1)[1]).read_bytes())
    return real(request, *a, **k)
urllib.request.urlopen = urlopen
ctypes.windll.user32.MessageBoxW = lambda *a: 6
'''


def main():
    if os.environ.get("GITHUB_ACTIONS") != "true":
        print(__doc__)
        return 1
    from PIL import ImageGrab
    work = Path(os.environ["RUNNER_TEMP"]) / "atlas-maj"
    app, lot = work / "Atlas IA", work / "lot"
    lot.mkdir(parents=True)
    SHOTS.mkdir(exist_ok=True)
    shutil.copytree(SOURCE, app, ignore=shutil.ignore_patterns(".venv*", "__pycache__", "_backups", "atlas-bureau.log"))
    subprocess.run([sys.executable, "-m", "venv", app / ".venv"], check=True)
    subprocess.run([app / ".venv/Scripts/python.exe", "-m", "pip", "install", "-q", "-r", app / "requirements.txt"], check=True)

    name, memory = f"atlas_v{NEXT}.zip", io.BytesIO()
    with zipfile.ZipFile(memory, "w", zipfile.ZIP_DEFLATED) as z:
        for p in SOURCE.rglob("*"):
            rel = p.relative_to(SOURCE)
            if p.is_file() and not {"__pycache__", ".venv", ".venv_neural", "_backups", "atlas-bureau.log"} & set(rel.parts):
                z.writestr(rel.as_posix(), f'__version__="{NEXT}"\n' if rel.as_posix() == "atlas/__init__.py" else p.read_bytes())
    data = memory.getvalue()
    (lot / name).write_bytes(data)
    (lot / "SHA256SUMS.txt").write_text(f"{hashlib.sha256(data).hexdigest()}  {name}\n")
    asset = lambda n: {"name": n, "url": "https://essai.invalid/" + n, "size": (lot / n).stat().st_size}
    (lot / "releases.json").write_text(json.dumps([{"tag_name": "v" + NEXT, "body": "Essai", "assets": [asset(name), asset("SHA256SUMS.txt")]}]))
    (app / ".venv/Lib/site-packages/sitecustomize.py").write_text(FAKE % str(lot), encoding="utf-8")

    env = {**os.environ, "LOCALAPPDATA": str(work / "donnees")}
    env.pop("ATLAS_UPDATE_AUTO", None)
    progress, log = app / "_backups/avancement.json", app / "atlas-bureau.log"
    start, seen = time.monotonic(), []
    window = subprocess.Popen([app / "Atlas-IA.exe"], cwd=app, env=env)
    try:
        while time.monotonic() - start < 300:
            try:
                step = json.loads(progress.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                step = None
            text = step and step["text"].split("\n")[-1].split(" : ")[0]
            if text and text not in seen:
                seen.append(text)
                time.sleep(0.6)                                # la fenêtre relit l'avancement cinq fois par seconde
                ImageGrab.grab().save(SHOTS / f"maj-{len(seen)}.png")
                print(f"[{time.monotonic() - start:5.1f} s] {text}")
            if log.is_file() and "interface : http" in log.read_text(encoding="utf-8", errors="replace"):
                break
            time.sleep(0.05)
        took = time.monotonic() - start
        output = log.read_text(encoding="utf-8", errors="replace") if log.is_file() else ""
        result = json.loads((app / "_backups/derniere-maj.json").read_text(encoding="utf-8")) if (app / "_backups/derniere-maj.json").is_file() else {}
        for p in sorted(SHOTS.glob("maj-*.png")):
            from PIL import Image
            small = io.BytesIO()
            image = Image.open(p).convert("RGB")
            image.thumbnail((800, 800))
            image.save(small, "JPEG", quality=70)
            print(f"PHOTO {p.name} {base64.b64encode(small.getvalue()).decode()}")
        checks = (("la nouvelle version est installée", NEXT in (app / "atlas/__init__.py").read_text(encoding="utf-8")),
                  ("elle est déclarée saine", result.get("state") == "ok"),
                  ("Atlas s'est rouvert ensuite", "interface : http" in output),
                  ("plusieurs étapes ont été montrées", len(seen) >= 3),
                  ("la suite complète de tests n'a pas tourné", "Vérification complète" not in output))
        for text, ok in checks:
            print(("OK     " if ok else "ÉCHEC  ") + text)
        print(f"Durée totale, ouverture d'Atlas comprise : {took:.0f} s")
        if not all(ok for _, ok in checks):
            print(output[-4000:])
            return 1
        return 0
    finally:
        subprocess.run(["taskkill", "/PID", str(window.pid), "/T", "/F"], capture_output=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
