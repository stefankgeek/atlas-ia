"""Vraie désinstallation d'Atlas sur un Windows jetable (CI) : python outils/test_desinstallation.py dist/Atlas-IA-Setup-X.exe <captures>

NE PAS lancer sur un PC personnel : le test installe puis supprime réellement Atlas, Ollama, Tailscale et Python 3.12 du compte courant.
Il refuse de tourner ailleurs que sur GitHub Actions.

1. plan sans export valable : refusé, Atlas reste installé ;
2. discussions exportées, souvenirs supprimés, le reste gardé ; réinstallation ; reprise de l'export ;
3. Ollama et un petit modèle installés par Atlas : Ollama n'est pas coché tant qu'un modèle d'ailleurs s'en sert ;
4. la vraie fenêtre, photographiée ;
5. tout supprimer : programme, données, modèles, Ollama, Tailscale et Python disparaissent.

Entre 3 et 4 (« 3 bis »), les cases « dictée, navigateur, contrôle du PC, 7-Zip » et « Tailscale » de l'installeur sont exécutées pour de vrai.
"""
import base64
import functools
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

print = functools.partial(print, flush=True)
LOCAL, HOME = Path(os.environ["LOCALAPPDATA"]), Path.home()
APP, DATA = LOCAL / "Programs" / "Atlas IA", LOCAL / "Atlas IA Local"
WORK = Path(os.environ.get("RUNNER_TEMP", ".")) / "desinstallation"
PY312 = LOCAL / "Programs" / "Python" / "Python312" / "python.exe"
MODEL = "qwen3:0.6b"


def check(ok, text):
    print(("OK     " if ok else "ÉCHEC  ") + text)
    if not ok:
        for log in sorted(WORK.glob("*.log")):
            print(f"--- {log.name}\n" + log.read_text(encoding="utf-8-sig", errors="replace")[-3000:])
        sys.exit(1)


def wait(test, text, seconds=240):
    end = time.monotonic() + seconds
    while time.monotonic() < end and not test():
        time.sleep(1)
    check(test(), text)


def setup(exe, *more):
    subprocess.run([exe, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/TASKS=", *more, f"/LOG={WORK / 'setup.log'}"], check=True, timeout=600)
    check((APP / "atlas" / "uninstall.py").is_file(), "Atlas est installé")
    subprocess.run([PY312, "-m", "venv", APP / ".venv"], check=True)
    subprocess.run([APP / ".venv/Scripts/python.exe", "-m", "pip", "install", "-q", "--disable-pip-version-check", "-r", APP / "requirements.txt"], check=True)


def atlas(code):
    """Exécute du code avec le Python et les modules de l'Atlas installé."""
    p = subprocess.run([APP / ".venv/Scripts/python.exe", "-c", "import json,sys\nfrom pathlib import Path\nfrom atlas import mesdonnees as md, uninstall as un\nP=md.Places()\n" + code],
                       cwd=APP, capture_output=True, text=True, encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1"}, timeout=1800)
    if p.returncode:
        check(False, p.stdout + p.stderr)
    return p.stdout.strip()


def uninstall(plan, name):
    (WORK / f"{name}.json").write_text(json.dumps(plan), encoding="utf-8")
    log = WORK / f"{name}.log"
    exe = next(APP.glob("unins*.exe"))
    subprocess.run([exe, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", f"/ATLASPLAN={WORK / (name + '.json')}", f"/LOG={log}"], timeout=1800)
    wait(lambda: log.is_file() and "Log closed." in log.read_text(encoding="utf-8-sig", errors="replace"), f"désinstallation « {name} » terminée", 900)


def lib_intact():
    return (Path(sys.base_prefix) / "Lib/encodings/utf_8_sig.py").is_file()


def main():
    if os.environ.get("GITHUB_ACTIONS") != "true":
        print(__doc__)
        return 1
    exe, shots = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    WORK.mkdir(parents=True, exist_ok=True)
    shots.mkdir(parents=True, exist_ok=True)

    if sys.version_info[:2] == (3, 12):
        # L'installeur de Python 3.12 retire la copie « tous les utilisateurs » de même version : le test ne peut pas s'en servir.
        print("Lancer ce test avec un autre Python que 3.12.")
        return 1
    installer = WORK / "python-3.12.10-amd64.exe"
    urllib.request.urlretrieve("https://www.python.org/ftp/python/3.12.10/" + installer.name, installer)
    for _ in range(20):
        code = subprocess.run([installer, "/quiet", "InstallAllUsers=0", "PrependPath=0", "Include_launcher=0"], timeout=900).returncode
        if code != 1618:                                    # 1618 : le Windows de GitHub termine une autre installation
            break
        time.sleep(15)
    check(code == 0, f"installeur de Python : code {code}")
    check(PY312.is_file(), "Python 3.12 installé comme le fait INSTALLER.bat")
    hosted = [str(p) for p in Path(os.environ.get("RUNNER_TOOL_CACHE", "C:/hostedtoolcache/windows")).glob("Python/3.12*/x64")]
    print("Python 3.12 de GitHub, bibliothèque présente :", {p: (Path(p) / "Lib/encodings/utf_8_sig.py").is_file() for p in hosted})
    check(lib_intact(), "le Python du test est intact")
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "python_installe_par_atlas.txt").write_text("python.org")

    setup(exe, "/ATLASWEBVIEW=absent")
    log = (WORK / "setup.log").read_text(encoding="utf-8-sig", errors="replace")
    check("WebView2 : signature valide" in log and "WebView2 : code" in log, "WebView2, annoncé absent, est téléchargé, contrôlé puis lancé")
    atlas("""
from atlas.server import State
s=State(P.data);c=s.memory.new_chat();s.memory.add_exchange(c,'question-temoin','reponse-temoin',{});s.personal.add('souvenir-temoin');s.close()
for p,t in ((P.data/'projets/x/source/a.py','print(1)'),(P.data/'journal.log','x'),(P.app/'_backups/v.zip','v'),(P.webview/'c','x'),(P.documents/'lettre.txt','bonjour')):
    p.parent.mkdir(parents=True,exist_ok=True);p.write_text(t)
""")
    keep = {k: "garder" for k in json.loads(atlas("print(json.dumps(md.IDS))"))}

    print("\n== 0. Les cases de l'installeur et la place libre ==")
    print(atlas(f"""
import ctypes,subprocess,time
from PIL import ImageGrab
u=ctypes.windll.user32;CB=ctypes.WINFUNCTYPE(ctypes.c_bool,ctypes.c_void_p,ctypes.c_void_p)
def text(h):
    b=ctypes.create_unicode_buffer(400);u.GetWindowTextW(ctypes.c_void_p(h),b,400);return b.value
def walk(call,*first):
    found=[];cb=CB(lambda h,_:found.append(h) or True);call(*first,cb,None);return found
p=subprocess.Popen([{str(exe)!r},'/TASKS='+','.join('prepare'+(chr(92)+t if t else '') for t in ('','neural','modele','outils','docker','kicad','telephone'))])
said='';win=0
for _ in range(60):
    time.sleep(1)
    for win in walk(u.EnumWindows):
        if u.IsWindowVisible(ctypes.c_void_p(win)) and 'Atlas IA' in text(win):
            said=next((t for t in map(text,walk(u.EnumChildWindows,ctypes.c_void_p(win))) if 'Il faut environ' in t),'')
            if said:break
    if said:break
u.SetForegroundWindow(ctypes.c_void_p(win));time.sleep(1)
ImageGrab.grab().save(Path({str(shots)!r})/'0-place-libre.png')
subprocess.run(['taskkill','/f','/t','/pid',str(p.pid)],capture_output=True)
assert said.startswith('Il faut environ 34 Go. Place libre : '),said
print(said)
"""))

    print("\n== 1. Plan refusé ==")
    uninstall({"data": {**keep, "discussions": "exporter"}, "items": [], "export": ""}, "refus")
    check((APP / "atlas" / "server.py").is_file() and (DATA / "atlas.sqlite3").is_file(), "sans export valable, Atlas et ses données restent")
    check(PY312.is_file() and (PY312.parent / "Lib/encodings/utf_8_sig.py").is_file(), "et Python reste intact")

    print("\n== 2. Exporter, supprimer, garder, puis reprendre ==")
    out = WORK / "Clé USB"
    out.mkdir()
    folder = atlas(f"print(md.export(P,['discussions'],{str(out)!r},lambda t:None))")
    uninstall({"data": {**keep, "discussions": "exporter", "souvenirs": "supprimer"}, "items": [], "export": folder}, "melange")
    wait(lambda: not (APP / "atlas").exists(), "programme supprimé")
    left = sorted(p.name for p in APP.iterdir()) if APP.exists() else []
    check(left == [".env", "_backups"], f"le dossier du programme ne garde que les clés et les sauvegardes : {left}")
    check((DATA / "projets/x/source/a.py").is_file() and (HOME / "Documents/Atlas/lettre.txt").is_file(), "projets et fichiers gardés")
    check(not (DATA / "journal.log").exists() and not (LOCAL / "fr.atlas.ia.local").exists(), "journaux et cache de la fenêtre supprimés")
    raw = (DATA / "atlas.sqlite3").read_bytes()
    check(b"question-temoin" not in raw and b"souvenir-temoin" not in raw, "discussions et souvenirs effacés de la base")
    check(PY312.is_file(), "Python, non coché, reste")
    setup(exe)
    check("question-temoin" in atlas(f"md.plan_restore(P,{folder!r});r=md.resume(P,lambda t:None);assert r['ok'],r\nfrom atlas.memory import Memory\nm=Memory(P.data/md.DB);print(m.messages(m.list_chats()[0]['id']))"),
          "après réinstallation, la discussion exportée est de retour")

    print("\n== 3. Ollama et ses modèles ==")
    print(atlas(f"""
import time
from atlas.setup_auto import install_ollama
from atlas.ollama import Engine,request
assert install_ollama(print,P.data/'telechargements')
from atlas import ollama
ollama.MODELS.setdefault({MODEL!r},{{'label':'essai','gb':0.6}})
e=Engine(P.data);e.start()
for _ in range(90):
    if e.ready() and ollama.port_busy():break
    time.sleep(1)
e.pull({MODEL!r})
while e.download['active']:time.sleep(1)
print(e.download)
request('/api/copy',{{'source':{MODEL!r},'destination':'perso:latest'}},timeout=60).close()
e.close()
"""))
    rows = {r["id"]: r for r in json.loads(atlas("print(json.dumps(un.items(P)))"))}
    print(json.dumps(rows, ensure_ascii=False, indent=1))
    check(rows["modele:" + MODEL]["checked"] and not rows["modele:perso:latest"]["checked"], "le modèle d'Atlas est coché, l'autre non")
    check(not rows["logiciel:ollama"]["checked"] and "perso" in rows["logiciel:ollama"]["warning"], "Ollama n'est pas coché : un autre modèle s'en sert")
    check(rows["logiciel:python"]["checked"], "Python, installé par Atlas et utilisé par lui seul, est coché")

    print("\n== 3 bis. Dictée, navigateur, contrôle du PC, 7-Zip et Tailscale ==")
    code = subprocess.run([APP / ".venv/Scripts/python.exe", "-m", "atlas.setup_auto", "installer", "--outils", "--telephone"], cwd=APP,
                          env={**os.environ, "PYTHONUTF8": "1"}, timeout=1800).returncode
    check(code == 0, f"installation des options : code {code}")
    state = json.loads(atlas("""
import numpy,time
from atlas import archives,plus,voice
from atlas.telephone import tailscale
from faster_whisper import WhisperModel
# 7-Zip est déjà sur le Windows de GitHub : Atlas s'en contente. Sa propre copie est donc essayée à part.
import subprocess
found=archives._tool('7z')
archives.install_7zip(P.data)
subprocess.run([P.data/'7zip/7z.exe','a',P.data/'essai.7z',P.app/'README.md'],check=True,capture_output=True)
subprocess.run([P.data/'7zip/7z.exe','t',P.data/'essai.7z'],check=True,capture_output=True)
name=next((Path.home()/'.cache/huggingface/hub').glob('models--Systran--faster-whisper-*')).name.rsplit('-',1)[-1]
t=time.monotonic();model=WhisperModel(name,device='cpu',compute_type='int8',local_files_only=True)
list(model.transcribe(numpy.zeros(16000,dtype='float32'),language='fr')[0])
print(json.dumps({'manque':plus.missing_tools(),'7z':found,'tailscale':tailscale(),'dictee':round(time.monotonic()-t,1)}))
""").splitlines()[-1])
    print(state)
    check(state["manque"] == [], "navigateur et contrôle du PC installés")
    check((DATA / "7zip/7z.exe").is_file() and bool(state["7z"]), "7-Zip d'Atlas, sans droits administrateur, crée et relit une archive")
    check(Path(state["tailscale"] or "absent").is_file(), "Tailscale est installé, sans fenêtre")
    folder_ia = WORK / "IA d'Atlas"
    (folder_ia / "essai").mkdir(parents=True)
    (folder_ia / "essai/x.gguf").write_text("poids")
    (folder_ia / "a-moi.txt").write_text("à garder")
    (DATA / "originaux_ia.json").write_text(json.dumps({"folder": str(folder_ia), "files": {"essai": [{"path": str(folder_ia / "essai/x.gguf"), "digest": ""}]}}), encoding="utf-8")
    rows = {r["id"]: r for r in json.loads(atlas("print(json.dumps(un.items(P)))"))}
    check(rows["logiciel:tailscale"]["checked"] and rows["logiciel:tailscale"]["possible"], "Tailscale, installé par Atlas, est coché")
    check("dictee" in {r["kind"] for r in rows.values()}, "le modèle de dictée est proposé au retrait")
    check(not rows["origine:essai"]["checked"], "la copie « IA d'Atlas » est montrée, pas cochée")

    print("\n== 4. La vraie fenêtre ==")
    print(atlas(f"""
from atlas import uninstall_ui as ui
from PIL import ImageGrab
assert ui.available()
w=ui.Chooser(P);steps=[]
def shot(n):
    w.root.attributes('-topmost',True);w.root.update()
    r=w.root;x,y=r.winfo_rootx(),r.winfo_rooty()
    ImageGrab.grab((x,y,x+r.winfo_width(),y+r.winfo_height())).save(Path({str(shots)!r})/(n+'.png'))
    ImageGrab.grab((x,y,x+r.winfo_width(),y+r.winfo_height())).save(Path({str(shots)!r})/(n+'.webp'),quality=80)
def ready():
    if not hasattr(w,'choices'):w.root.after(300,ready);return
    w.root.after(500,one)
def one():
    w.choices['discussions'].set('exporter');w.choices['projets'].set('supprimer');w.data_changed();w.root.update();shot('1-donnees');w.items_page();w.root.after(500,two)
def two():shot('2-logiciels');w.summary_page();w.root.after(500,three)
def three():
    shot('3-resume');steps.append(w.go.instate(['disabled']));w.cancel()
ready();w.root.mainloop()
assert steps==[True] and w.result is None
print('annuler ne renvoie aucun plan ; le bouton final attend la case « compris »')
"""))
    check((APP / "atlas").is_dir(), "annuler laisse Atlas en place")

    for p in sorted(shots.glob("*.webp")):
        print(f"PHOTO {p.name} {base64.b64encode(p.read_bytes()).decode()}")       # lisible depuis le journal, sans télécharger l'artefact

    print("\n== 5. Tout supprimer ==")
    uninstall({"data": {k: "supprimer" for k in keep}, "items": list(rows)}, "tout")
    wait(lambda: not APP.exists(), "dossier du programme supprimé")
    check(not DATA.exists(), "données supprimées")
    check(not (HOME / "Documents/Atlas").exists() and not (LOCAL / "fr.atlas.ia.local").exists(), "Documents\\Atlas et cache supprimés")
    check(not (LOCAL / "Programs/Ollama/ollama.exe").exists() and not (HOME / ".ollama").exists(), "Ollama et ses modèles supprimés")
    check(not Path(state["tailscale"]).exists(), "Tailscale désinstallé")
    check([p.name for p in folder_ia.iterdir()] == ["a-moi.txt"], "copie « IA d'Atlas » retirée, le fichier personnel reste")
    whisper = [p.name for p in (HOME / ".cache/huggingface/hub").glob("*whisper*")]
    check(not whisper, f"modèle de dictée supprimé : {whisper}")
    wait(lambda: not PY312.exists(), "Python 3.12 désinstallé en dernier")
    menu = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/Atlas IA"
    check(not menu.exists() and not (HOME / "Desktop/Atlas IA.lnk").exists(), "raccourcis supprimés")
    check((Path(folder) / "atlas-export.json").is_file(), "l'export, lui, est toujours là")
    print("\nRÉSULTAT : désinstallation complète validée sur un vrai Windows.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
