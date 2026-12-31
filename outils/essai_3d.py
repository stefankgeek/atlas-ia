"""La 3D ne perd rien d'une version à l'autre : python outils/essai_3d.py [ancienne.zip]

Des données fabriquées sont lues par la version publiée précédente, puis par celle-ci : mêmes réseaux, mêmes neurones,
mêmes fiches, en base et dans la 3D. La 3D s'ouvre ensuite dans un vrai navigateur, base libre puis base verrouillée, et
ses boutons doivent répondre. Un échec bloque la publication. (0.80.1 : une base verrouillée avait vidé la 3D.)
"""
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "Atlas_Transfert_Claude"
API = "https://api.github.com/repos/stefankgeek/atlas-ia/releases?per_page=20"
NETS, NOTES = 40, 300
TRIES = 40                                    # plus que les 24 montrés hors « Maximale »
BRANCHES = {"coeur": "cœur", "appr": "apprentissage", "skills": "skills et agents"}
SEED = f"""
import json, sys, time
from atlas.evolutive.store import Store
from atlas.memory import Memory
from pathlib import Path
data = Path(sys.argv[1]); (data / "evolutive").mkdir(parents=True, exist_ok=True)
s, m = Store(data / "evolutive" / "evolutive.sqlite3"), Memory(data / "atlas.sqlite3")
for i in range({NETS} + {TRIES}):              # essais non retenus : ils vont dans « Apprentissage »
    layers = [{{"op": "embed_octets", "dim": 8}}, {{"op": "dense", "dim": 64 + i}}, {{"op": "résiduel", "corps": [{{"op": "dense", "dim": 32}}]}}]
    s.execute("INSERT INTO networks(name,domain,hash,version,spec,params,state,metrics,path,parent,origin,created) VALUES(?,?,?,1,?,1000,?,'{{}}','',NULL,'usine',?)",
              (f"essai{{i}}", f"essai{{i}}", f"h{{i}}", json.dumps({{"nom": "essai", "couches": layers}}), "actif" if i < {NETS} else "rejeté", time.time() - i * 9000))
for i in range({NOTES}):
    m.add_note(f"Fiche d'essai {{i}}", f"Texte fabriqué numéro {{i}}.", ("note", "cours", "web")[i % 3])
"""


def check(what, good, seen=""):
    print("OK   " if good else "ÉCHEC", what, seen, flush=True)
    if not good:
        raise SystemExit(1)


def previous(folder):
    """Dernière version publiée, autre que celle-ci."""
    mine = re.search(r'__version__\s*=\s*"([^"]+)"', (APP / "atlas" / "__init__.py").read_text("utf-8"))[1]
    head = {"Accept": "application/vnd.github+json", **({"Authorization": "Bearer " + os.environ["GH_TOKEN"]} if os.getenv("GH_TOKEN") else {})}
    for r in json.load(urllib.request.urlopen(urllib.request.Request(API, headers=head), timeout=60)):
        if r["tag_name"] != "v" + mine and not r["draft"]:
            for a in r["assets"]:
                if a["name"].startswith("atlas_v") and a["name"].endswith(".zip"):
                    print("Version précédente :", r["tag_name"], flush=True)
                    urllib.request.urlretrieve(a["browser_download_url"], folder / "ancienne.zip")
                    return folder / "ancienne.zip"
    raise SystemExit("ÉCHEC aucune version précédente trouvée")


class Atlas:
    """Atlas, lancé pour de vrai sur ces données."""
    def __init__(self, app, data, port):
        self.base, self.log = f"http://127.0.0.1:{port}", open(data.parent / f"journal-{port}.txt", "w+", encoding="utf-8")
        self.run = subprocess.Popen([sys.executable, "lancer.py", "--no-browser", "--no-ollama", "--data-dir", str(data), "--port", str(port)], cwd=app, stdout=self.log, stderr=self.log,
                                    env={**os.environ, "PYTHONUTF8": "1", "ATLAS_UPDATE_AUTO": "0"})

    def __enter__(self):
        end = time.monotonic() + 120
        while time.monotonic() < end and self.run.poll() is None:
            try:
                page = urllib.request.urlopen(self.base + "/", timeout=5).read().decode()
                self.token = re.search(r'atlas-token" content="([^"]+)"', page)[1]
                return self
            except OSError:
                time.sleep(.5)
        self.__exit__(1)
        raise SystemExit("ÉCHEC Atlas ne démarre pas")

    def __exit__(self, failed, *_):
        import psutil
        try:
            for p in [*psutil.Process(self.run.pid).children(recursive=True), psutil.Process(self.run.pid)]:
                p.kill()
        except psutil.Error:
            pass
        self.run.wait(20)
        if failed:
            self.log.seek(0)
            print(self.log.read()[-3000:])

    def view(self):
        head = {"X-Local-Token": self.token, "Origin": self.base}
        return json.load(urllib.request.urlopen(urllib.request.Request(self.base + "/api/neural?density=max", headers=head), timeout=60))

    def counts(self):
        """Ce que reçoit la 3D, une fois ses lectures de fond finies."""
        end, seen = time.monotonic() + 60, {}
        while time.monotonic() < end:
            d = self.view()
            facts = [n for n in d["nodes"] if n[2] == "Catégorie de fiches"]
            births = d.get("births") or {}
            seen = {"réseaux": births.get("nets", 0), "neurones": births.get("neurons", 0), "catégories de fiches": len(facts), "fiches": sum(n[2] == "Note" for n in d["nodes"]), "essais": sum(n[2] == "Essai non retenu" for n in d["nodes"]), **{name: sum(n[1] == key for n in d["nodes"]) for key, name in BRANCHES.items()}}
            if births.get("ready") and facts and seen["skills et agents"]:
                break
            time.sleep(1)
        return seen


def stored(data):
    with closing(sqlite3.connect(data / "evolutive" / "evolutive.sqlite3")) as a, closing(sqlite3.connect(data / "atlas.sqlite3")) as b:
        nets = a.execute("SELECT COUNT(*) FROM networks WHERE state='actif'").fetchone()[0]
        return {"réseaux": nets, "fiches": b.execute("SELECT COUNT(*) FROM notes").fetchone()[0]}


def browser(atlas, data):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(**({"channel": "msedge"} if os.name == "nt" else {}), args=["--enable-unsafe-swiftshader"])
        page, errors = b.new_page(viewport={"width": 1500, "height": 950}, locale="fr-FR"), []
        page.on("pageerror", lambda e: errors.append(str(e)))

        def frame():
            return page.evaluate("()=>{const x=document.querySelector('.nl-births:not(.nl-resources)');return {shown:!!x&&!x.hidden&&x.getBoundingClientRect().height>10,text:x?.innerText||''}}")

        def opened():
            page.goto(atlas.base + "/neural")
            page.wait_for_selector("canvas.nl-canvas", timeout=60000)
            page.wait_for_timeout(6000)

        def button(name):
            page.get_by_role("button", name=name, exact=True).first.click(timeout=10000)
            page.wait_for_timeout(700)
        opened()
        drawn = page.evaluate("()=>{const v=[...NeuralLive.feed.views].find(v=>!v.mini);return {points:v.cells.data.length/4,each:v.cells.each,own:v.cells.own,tried:v.cells.tried}}")
        check("les neurones sont dessinés", drawn["points"] > 0 and drawn["own"] > 0 and drawn["tried"] > 0, drawn)
        for lock in (None, sqlite3.connect(data / "evolutive" / "evolutive.sqlite3", isolation_level=None)):
            if lock:                                # comme un moteur figé au mauvais moment
                lock.execute("PRAGMA locking_mode=EXCLUSIVE")
                lock.execute("BEGIN EXCLUSIVE")
                page.wait_for_timeout(45000)            # SQLite attend 30 s avant de dire que la base est prise
                check("base verrouillée : la 3D garde ses réseaux", atlas.view()["births"].get("nets") == NETS)
            was = frame()["shown"]
            button("Neurones")
            now = frame()
            button("Neurones")
            check("le bouton « Neurones » répond" + (", base verrouillée" if lock else ""), now["shown"] != was and frame()["shown"] == was and (now if now["shown"] else frame())["text"].strip() != "")
            if lock:
                lock.execute("ROLLBACK")
                lock.close()
        turn = page.get_by_role("button", name="Rotation", exact=True).first
        before = turn.get_attribute("aria-pressed")
        button("Rotation")
        check("le bouton « Rotation » répond", turn.get_attribute("aria-pressed") != before)
        button("Vue d'ensemble")
        check("aucune erreur dans la page", not errors, errors[:3])
        b.close()


def main(archive=None):
    with tempfile.TemporaryDirectory(prefix="atlas-3d-", ignore_cleanup_errors=True) as tmp:
        tmp = Path(tmp)
        old, data = tmp / "ancienne", tmp / "donnees"
        with zipfile.ZipFile(archive or previous(tmp)) as z:
            z.extractall(old)
        data.mkdir()
        subprocess.run([sys.executable, "-c", SEED, str(data)], cwd=old, check=True, env={**os.environ, "PYTHONUTF8": "1"})
        with Atlas(old, data, 8791) as a:
            before, base = a.counts(), stored(data)
        print("Avant :", base, before, flush=True)
        check("la version précédente lit les données d'essai", before["réseaux"] == base["réseaux"] == NETS and base["fiches"] >= NOTES)
        with Atlas(APP, data, 8792) as a:
            after, now = a.counts(), stored(data)
            print("Après :", now, after, flush=True)
            check("rien ne manque en base", all(now[k] >= base[k] for k in base))
            check("mêmes réseaux et neurones dans la 3D", (after["réseaux"], after["neurones"]) == (before["réseaux"], before["neurones"]))
            check("tous les essais sont montrés en « Maximale »", after["essais"] == TRIES, after["essais"])
            check("aucune branche ne se vide", all(after[k] >= before[k] > 0 for k in ("catégories de fiches", "fiches", *BRANCHES.values())))
            browser(a, data)
    print("La 3D n'a rien perdu.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main(*sys.argv[1:])
