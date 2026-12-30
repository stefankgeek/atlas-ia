"""Grandes bibliothèques de dépannage et d'électronique (v0.50.0), à télécharger si on le souhaite, puis lues sans Internet.

- Archives ZIM du projet Kiwix/openZIM : guides iFixit, questions-réponses Stack Exchange, cours LibreTexts. Rien n'est téléchargé sans un clic.
- Le téléchargement reprend où il s'est arrêté. Le fichier ne sert qu'après contrôle de l'empreinte SHA-256 publiée par Kiwix.
- La recherche se fait sur ce PC, dans un programme à part (``lecteur_zim.py``). Les questions ne partent nulle part.
- Pour une bibliothèque en anglais, l'IA locale traduit d'abord les mots de la recherche, puis répond en français avec le lien d'origine.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from xml.etree import ElementTree

from ..worker import secure_write
from ..neural_live import paquets
from . import about, block, diagnostic, find, follows, sheets, view, words

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
READER = Path(__file__).with_name("lecteur_zim.py")
CATALOG = "https://library.kiwix.org/catalog/v2/entries?count=1&name="
MAIN, MIRROR = "https://lb.download.kiwix.org/zim/", "https://ftp.fau.de/kiwix/zim/"      # adresse officielle, puis miroir de l'université d'Erlangen
PACKAGE = "libzim==4.1.0"
GB = 1e9
SE = "Stack Exchange, licence Creative Commons BY-SA"


def _se(name, title, gb, pages, text):
    return {"nom": title, "zim": name + "_en_all", "genre": "stackexchange", "langue": "anglais", "go": gb, "pages": pages, "resume": text, "licence": SE, "site": f"https://{name}/"}


LIBRARIES = {
    "ifixit-fr": {"nom": "iFixit en français", "zim": "ifixit_fr_all", "genre": "ifixit", "langue": "français", "go": 3.7, "pages": 105678, "conseil": True,
                  "resume": "Démontage et réparation pas à pas, avec outils et étapes : consoles, téléphones, PC, électroménager.",
                  "licence": "iFixit, licence Creative Commons", "site": "https://fr.ifixit.com/"},
    "electronique": {**_se("electronics.stackexchange.com", "Electronics Stack Exchange", 4.3, 325921, "Réponses d'ingénieurs et de techniciens : composants, alimentations, pannes, mesures, conception."), "conseil": True},
    "ifixit-en": {"nom": "iFixit en anglais", "zim": "ifixit_en_all", "genre": "ifixit", "langue": "anglais", "go": 4.3, "pages": 137179,
                  "resume": "La version d'origine : plus de guides et plus d'appareils que la version française.",
                  "licence": "iFixit, licence Creative Commons", "site": "https://www.ifixit.com/"},
    "arduino": _se("arduino.stackexchange.com", "Arduino", 0.3, 46661, "Montages, programmes et pannes des cartes Arduino et ESP."),
    "raspberry": _se("raspberrypi.stackexchange.com", "Raspberry Pi", 0.3, 77173, "Démarrage, alimentation, broches et systèmes du Raspberry Pi."),
    "retro": _se("retrocomputing.stackexchange.com", "Ordinateurs et consoles rétro", 0.13, 13717, "Fonctionnement et réparation des anciennes machines."),
    "inverse": _se("reverseengineering.stackexchange.com", "Rétro-ingénierie", 0.12, 18433, "Comprendre une carte ou un micrologiciel sans documentation."),
    "3d": _se("3dprinting.stackexchange.com", "Impression 3D", 0.12, 11901, "Pannes et réglages des imprimantes 3D."),
    "objets": _se("iot.stackexchange.com", "Objets connectés", 0.02, 5152, "Maison connectée, capteurs, MQTT, Zigbee."),
    "robots": _se("robotics.stackexchange.com", "Robotique", 0.25, 57109, "Moteurs, capteurs, asservissement."),
    "radio": _se("ham.stackexchange.com", "Radio", 0.08, 9294, "Antennes, émetteurs et récepteurs."),
    "audio": _se("sound.stackexchange.com", "Son", 0.08, 19680, "Matériel audio, câblage, bruit et souffle."),
    "signal": _se("dsp.stackexchange.com", "Traitement du signal", 0.4, 48022, "Filtres, échantillonnage, mesures."),
    "ingenierie": _se("engineering.stackexchange.com", "Ingénierie", 0.3, 31534, "Mécanique, thermique, matériaux, électricité."),
    "maison": _se("diy.stackexchange.com", "Maison et électricité", 2.1, 166735, "Électroménager, chauffage, électricité. Attention : les normes citées sont souvent américaines (120 V)."),
    "auto": _se("mechanics.stackexchange.com", "Automobile", 0.35, 55050, "Pannes de voitures et de motos, électricité automobile."),
    "pc": _se("superuser.com", "Super User", 4.0, 908515, "Pannes de PC, Windows, disques, réseau."),
    "cours": {"nom": "Cours d'ingénierie LibreTexts", "zim": "libretexts.org_en_eng", "genre": "libretexts", "langue": "anglais", "go": 0.7, "pages": 19644,
              "resume": "Manuels universitaires libres : circuits, transistors, électronique de puissance, matériaux.",
              "licence": "LibreTexts, licences Creative Commons (selon le livre)", "site": "https://eng.libretexts.org/"},
}

# Sites à connaître, dans plusieurs langues. « Apprendre » les fait lire par « Apprendre un site », avec les réglages de cette fenêtre.
SITES = [
    {"nom": "iFixit", "lien": "https://fr.ifixit.com/", "langue": "français", "resume": "Guides de démontage et forum de réponses."},
    {"nom": "CommentReparer", "lien": "https://www.commentreparer.com/", "langue": "français", "resume": "Entraide entre particuliers, tous appareils."},
    {"nom": "Futura, forum Dépannage", "lien": "https://forums.futura-sciences.com/depannage/", "langue": "français", "resume": "Pannes électroniques, avec des techniciens."},
    {"nom": "Spareka", "lien": "https://www.spareka.fr/", "langue": "français", "resume": "Pannes d'électroménager et pièces détachées."},
    {"nom": "ConsoleMods", "lien": "https://consolemods.org/", "langue": "anglais", "resume": "Encyclopédie des consoles : pannes, condensateurs, modifications."},
    {"nom": "Repair Wiki", "lien": "https://repair.wiki/", "langue": "anglais", "resume": "Dépannage de cartes mères au composant près."},
    {"nom": "RetroSix Wiki", "lien": "https://retrosix.wiki/", "langue": "anglais", "resume": "Consoles portables Nintendo et Sega : schémas et pannes."},
    {"nom": "Sci.Electronics.Repair FAQ", "lien": "https://www.repairfaq.org/", "langue": "anglais", "resume": "La référence historique : alimentations, écrans, fours, lasers."},
    {"nom": "Badcaps", "lien": "https://www.badcaps.net/", "langue": "anglais", "resume": "Forum : cartes mères, alimentations, téléviseurs."},
    {"nom": "EEVblog", "lien": "https://www.eevblog.com/forum/", "langue": "anglais", "resume": "Forum d'électronique et d'appareils de mesure."},
    {"nom": "All About Circuits", "lien": "https://www.allaboutcircuits.com/", "langue": "anglais", "resume": "Cours complet d'électronique."},
    {"nom": "GBAtemp", "lien": "https://gbatemp.net/", "langue": "anglais", "resume": "Forum sur les consoles, dont la réparation."},
    {"nom": "Fluke", "lien": "https://www.fluke.com/en-us/learn", "langue": "anglais", "resume": "Bien mesurer au multimètre, à la pince et à l'oscilloscope."},
    {"nom": "Espressif", "lien": "https://docs.espressif.com/", "langue": "anglais", "resume": "Documentation officielle des ESP32 et ESP8266."},
    {"nom": "Elektroda", "lien": "https://www.elektroda.com/", "langue": "polonais, anglais", "resume": "Très grand forum de réparation."},
    {"nom": "Mikrocontroller.net", "lien": "https://www.mikrocontroller.net/", "langue": "allemand", "resume": "Forum et articles d'électronique."},
    {"nom": "Electronicwerkstatt", "lien": "https://forum.electronicwerkstatt.de/", "langue": "allemand", "resume": "Forum de réparation d'appareils."},
    {"nom": "Foros de Electrónica", "lien": "https://www.forosdeelectronica.com/", "langue": "espagnol", "resume": "Forum d'électronique et de réparation."},
    {"nom": "ElectroYou", "lien": "https://www.electroyou.it/", "langue": "italien", "resume": "Forum et articles d'électrotechnique."},
    {"nom": "Eletrônica BR", "lien": "https://eletronicabr.com/", "langue": "portugais", "resume": "Forum des réparateurs, cartes et téléviseurs."},
]

KEYWORDS = ('Tu prépares une recherche dans une documentation de réparation et d\'électronique. Réponds seulement en JSON : '
            '{"francais":"…","anglais":"…"}. Dans chaque champ : 2 à 5 mots-clés techniques, le plus important d\'abord (appareil ou composant, puis panne), sans phrase ni ponctuation.')


def amount(done, size):
    return f"{done / GB:.1f} sur {size / GB:.1f} Go".replace(".", ",") if size >= GB else f"{done // 10 ** 6} sur {size // 10 ** 6} Mo"


class Paused(Exception):
    pass


class Libraries:
    def __init__(self, path):
        self.root = Path(path) / "bibliotheques"
        self.lock, self.halt = threading.RLock(), threading.Event()
        self.job = {"active": False, "id": "", "text": "", "percent": 0, "error": ""}
        self.worker = None
        try:
            data = json.loads((self.root / "bibliotheques.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        self.data = {"chat": data.get("chat") is not False, "installed": {k: v for k, v in (data.get("installed") or {}).items() if k in LIBRARIES}}

    # ---------------------------------------------------------------- état
    def _save(self):
        secure_write(self.root / "bibliotheques.json", json.dumps(self.data, ensure_ascii=False, indent=2).encode())

    def file(self, lid):
        return self.root / f"{lid}.zim"

    def part(self, lid):
        return self.root / f"{lid}.partiel"

    def ready(self):
        return [k for k in self.data["installed"] if self.file(k).is_file()]

    def view(self):
        with self.lock:
            job, ready = dict(self.job), self.ready()
        rows = [{**{k: v for k, v in row.items() if k not in ("zim", "genre")}, "id": lid, "installee": lid in ready, "date": self.data["installed"].get(lid, {}).get("date", ""),
                 "commencee": round(self.part(lid).stat().st_size / GB, 1) if self.part(lid).is_file() else 0} for lid, row in LIBRARIES.items()]
        folder = next(p for p in (self.root, *self.root.parents) if p.is_dir())
        return {**view(), "diagnostics": diagnostic.view(), "bibliotheques": rows, "sites": SITES, "job": job, "chat": self.data["chat"], "libre": round(shutil.disk_usage(folder).free / GB, 1)}

    def configure(self, chat):
        with self.lock:
            self.data["chat"] = chat is True
            self._save()
        return self.view()

    # ---------------------------------------------------------------- téléchargement
    def install(self, lid):
        if lid not in LIBRARIES:
            raise ValueError("Bibliothèque inconnue.")
        with self.lock:
            if self.job["active"]:
                raise ValueError("Un téléchargement est déjà en cours. Attends sa fin, ou mets-le en pause.")
            self.root.mkdir(parents=True, exist_ok=True)
            self.halt.clear()
            self.job = {"active": True, "id": lid, "text": "Recherche de la dernière version…", "percent": 0, "error": ""}
        self.worker = threading.Thread(target=self._install, args=(lid,), daemon=True)
        self.worker.start()
        return self.view()

    def pause(self):
        self.halt.set()
        return self.view()

    def close(self):
        self.halt.set()

    def delete(self, lid):
        if lid not in LIBRARIES:
            raise ValueError("Bibliothèque inconnue.")
        with self.lock:
            if self.job["active"] and self.job["id"] == lid:
                raise ValueError("Mets d'abord le téléchargement en pause.")
            for f in (self.file(lid), self.part(lid), self.part(lid).with_suffix(".json")):
                f.unlink(missing_ok=True)
            self.data["installed"].pop(lid, None)
            self._save()
            if self.job["id"] == lid:
                self.job = {"active": False, "id": "", "text": "", "percent": 0, "error": ""}
        return self.view()

    def _step(self, text, percent=None):
        if self.halt.is_set():
            raise Paused
        with self.lock:
            self.job.update(text=text, **({} if percent is None else {"percent": int(percent)}))

    def _install(self, lid):
        name, error, text = LIBRARIES[lid]["nom"], "", ""
        try:
            latest = self._latest(lid)
            if self.file(lid).is_file() and self.data["installed"].get(lid, {}).get("nom") == latest["nom"]:
                text = f"{name} est déjà à jour."
            else:
                self._reader()
                self._download(lid, latest)
                self._step(f"Essai de {name}…", 99)
                test = self._ask({"essai": str(self.part(lid))})
                if not test.get("recherche"):
                    raise RuntimeError("cette version ne permet pas la recherche")
                with self.lock:
                    os.replace(self.part(lid), self.file(lid))
                    self.part(lid).with_suffix(".json").unlink(missing_ok=True)
                    self.data["installed"][lid] = {"nom": latest["nom"], "date": latest["date"], "pages": test["articles"]}
                    self._save()
                text = f"{name} est prête : Atlas la consulte quand ta question s'y prête."
        except Paused:
            text = "En pause. Ce qui est déjà téléchargé est gardé."
        except Exception as exc:
            text = error = f"{name} n'a pas pu être installée : {str(exc).rstrip('.')}. " + ("Ce qui est déjà téléchargé est gardé : recommence pour continuer." if self.part(lid).is_file() else "Vérifie la connexion Internet, puis recommence.")
        with self.lock:
            self.job.update(active=False, text=text, error=error, percent=100 if not error and lid in self.ready() else self.job["percent"])

    @staticmethod
    def _open(url, headers=None):
        return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Atlas-IA", **(headers or {})}), timeout=60)

    def _latest(self, lid):
        """Dernière version publiée : nom, taille et empreinte annoncés par Kiwix."""
        with self._open(CATALOG + urllib.parse.quote(LIBRARIES[lid]["zim"])) as r:
            tree = ElementTree.fromstring(r.read(1 << 20))
        link = next((x for x in tree.iter("{http://www.w3.org/2005/Atom}link") if x.get("type") == "application/x-zim"), None)
        found = re.fullmatch(r"https://(?:lb\.)?download\.kiwix\.org/zim/([a-z_]+/([\w.-]+)\.zim)", link.get("href", "")) if link is not None else None
        if not found:
            raise RuntimeError("elle est introuvable dans le catalogue de Kiwix")
        with self._open(MAIN + found[1] + ".sha256") as r:
            digest = r.read(500).decode("ascii", "replace").split()[:1]
        if not digest or not re.fullmatch(r"[0-9a-f]{64}", digest[0]):
            raise RuntimeError("son empreinte de contrôle est introuvable")
        return {"chemin": found[1], "nom": found[2], "date": found[2].rsplit("_", 1)[-1], "taille": int(link.get("length", 0)), "sha256": digest[0]}

    def _download(self, lid, latest):
        part, note, size = self.part(lid), self.part(lid).with_suffix(".json"), latest["taille"]
        try:
            same = json.loads(note.read_text(encoding="utf-8")).get("sha256") == latest["sha256"]
        except (OSError, ValueError):
            same = False
        if not same:                                              # une autre version avait été commencée
            part.unlink(missing_ok=True)
        done = part.stat().st_size if part.is_file() else 0
        if shutil.disk_usage(self.root).free < size - done + GB:
            raise RuntimeError(f"pas assez de place sur le disque : il faut {(size - done) / GB + 1:.1f} Go libres".replace(".", ","))
        secure_write(note, json.dumps(latest).encode())
        problem = None
        for base in (MAIN, MIRROR):
            try:
                self._fetch(base + latest["chemin"], part, size, LIBRARIES[lid]["nom"])
                break
            except OSError as exc:                                # coupure ou miroir en panne : l'autre adresse continue le même fichier
                problem = exc
        if not part.is_file() or part.stat().st_size != size:
            raise RuntimeError(f"téléchargement interrompu ({problem or 'fichier incomplet'})")
        self._step("Contrôle du fichier…", 97)
        digest = hashlib.sha256()
        with open(part, "rb") as f:
            while chunk := f.read(1 << 22):
                digest.update(chunk)
                self._step("Contrôle du fichier…")
        if digest.hexdigest() != latest["sha256"]:
            part.unlink()
            raise RuntimeError("le fichier reçu est abîmé ou modifié, il a été supprimé")

    def _fetch(self, url, part, size, name):
        done = part.stat().st_size if part.is_file() else 0
        if done == size:
            return
        if done > size:
            part.unlink()
            done = 0
        with self._open(url, {"Range": f"bytes={done}-"} if done else {}) as r:
            if done and r.status != 206:                          # ce serveur ne sait pas reprendre
                done = 0
            with open(part, "ab" if done else "wb") as out:
                while done < size and (chunk := r.read(1 << 20)):
                    out.write(chunk)
                    done += len(chunk)
                    self._step(f"Téléchargement de {name} : {amount(done, size)}", 96 * done / size)

    # ---------------------------------------------------------------- lecture
    def _reader(self):
        """Installe libzim dans le dossier des bibliothèques, sans toucher au reste d'Atlas."""
        libs = self.root / "libs"
        if (libs / "libzim").exists() or any(libs.glob("libzim*.so")) or any(libs.glob("libzim*.pyd")):
            return
        self._step("Installation du lecteur de bibliothèques…", 1)
        r = subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--no-input", "--no-deps", "--only-binary=:all:", "--target", str(libs), PACKAGE],
                           capture_output=True, text=True, errors="replace", timeout=600, creationflags=NO_WINDOW)
        if r.returncode:
            shutil.rmtree(libs, ignore_errors=True)
            raise RuntimeError("le lecteur de bibliothèques ne s'installe pas sur ce PC (il demande Python 3.11 ou plus récent)")

    def _ask(self, ask, timeout=60):
        r = subprocess.run([sys.executable, str(READER), str(self.root / "libs")], input=json.dumps(ask).encode(), capture_output=True, timeout=timeout, creationflags=NO_WINDOW)
        try:
            return json.loads(r.stdout)
        except ValueError as exc:
            raise RuntimeError("le lecteur de bibliothèques ne répond pas : " + (r.stderr.decode("utf-8", "replace").strip().splitlines() or ["arrêt"])[-1][:200]) from exc

    def search(self, terms, limit=3, size=1300, sure=False):
        """``terms`` : {"français": [mots], "anglais": [mots]}. Les pages les plus proches, toutes bibliothèques confondues."""
        jobs = [{"id": k, "fichier": str(self.file(k)), "genre": LIBRARIES[k]["genre"], "mots": terms[LIBRARIES[k]["langue"]][:6], "pages": max(2, limit), "taille": size, "sur": sure}
                for k in self.ready() if terms.get(LIBRARIES[k]["langue"])]
        if not jobs:
            return [], []
        out = self._ask({"recherches": jobs}, timeout=40)
        pages = sorted(out["pages"], key=lambda p: -p["note"])[:limit]
        for p in pages:
            row = LIBRARIES[p["bibliotheque"]]
            p.update(nom=row["nom"], langue=row["langue"], licence=row["licence"], lien=row["site"] + urllib.parse.quote(p["chemin"], safe="/:+()',!*~"))
        return pages, [f"La bibliothèque {LIBRARIES[e['id']]['nom']} n'a pas pu être lue : supprime-la, puis télécharge-la de nouveau." for e in out["erreurs"]]

    def terms(self, text, engine=None, model=""):
        """Mots de la recherche dans chaque langue. Sans IA, les mots de la demande servent aux bibliothèques françaises et les références (NE555, PS5) aux autres."""
        plain = words(text)
        out = {"français": plain[:6], "anglais": [w for w in plain if re.search(r"\d", w)][:6]}
        if engine and any(LIBRARIES[k]["langue"] == "anglais" for k in self.ready()):
            try:
                data = json.loads(engine.chat(model, [{"role": "system", "content": KEYWORDS}, {"role": "user", "content": text[:1500]}], json_mode=True, num_ctx=2048, num_predict=120))
                for key, lang in (("francais", "français"), ("anglais", "anglais")):
                    found = words(data.get(key) or "") if isinstance(data, dict) else []
                    if found:
                        out[lang] = found[:6]
            except Exception:                                     # l'IA n'a pas rendu de mots : les mots de la demande suffisent
                pass
        return out

    def look(self, text, engine=None, model=""):
        """Recherche de l'écran « Savoir technique » : fiches et pages."""
        text = str(text).strip()[:300]
        if not text:
            raise ValueError("Écris ce que tu cherches.")
        pages, notes = self.search(self.terms(text, engine, model), limit=8, size=700)
        found = find(text, limit=8) or find(text, limit=3, floor=2.0, strict=False)
        if found or pages:
            paquets.emit("MEM","s:savoir","s:interface",f"{len(found)} fiche(s), {len(pages)} page(s) trouvée(s)")
        return {"fiches": [s["id"] for s in found], "pages": pages, "notes": notes, "mots": self.ready() != []}

    def consult(self, text, before=(), engine=None, model="", num_ctx=8192, progress=lambda _: None, libraries=True):
        """Ce qu'Atlas donne à l'IA pour cette question : (texte, détails affichés sous la réponse). ``before`` : (question, fiches) du message précédent."""
        if not self.data["chat"]:
            return "", {}
        small = num_ctx <= 2048
        asked = text
        found = find(text, limit=1 if small else 3)
        if not found and before and before[1] and len(text) < 160:  # « et si ça ne change rien ? » continue la même panne
            same = [sheets()[f["id"]] for f in before[1] if f.get("id") in sheets()][:1 if small else 3]
            if same and follows(text, before[0], same):             # v0.58.0 : une question sur autre chose ne garde pas les fiches d'avant
                asked, found = before[0][:600] + "\n" + text, same
        parts, notes, pages = [block(found, 900 if small else 2400 if num_ctx < 8192 else 3600)] if found else [], [], []
        if libraries and not small and self.ready() and (found or about(text)):
            progress("Lecture des bibliothèques techniques…")
            try:
                pages, notes = self.search(self.terms(asked, engine, model), limit=1 if num_ctx < 8192 else 2 if found else 3, sure=True)
            except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
                notes = [f"Bibliothèques non consultées : {str(exc)[:200]}"]
            if pages:
                parts.append("PAGES DES BIBLIOTHÈQUES (avis de réparateurs, à vérifier ; réponds en français et cite [B1], [B2]…) :\n"
                             + "\n\n".join(f"[B{i + 1}] {p['titre']} ({p['nom']})\n{p['texte']}" for i, p in enumerate(pages)))
        if not parts and not notes:
            return "", {}
        if found or pages:
            paquets.emit("MEM","s:savoir","s:moteur",f"{len(found)} fiche(s), {len(pages)} page(s) fournies au modèle")
        return "\n\n".join(parts), {"fiches": [{**{k: s[k] for k in ("id", "titre", "danger", "sources")}, "diagnostic": diagnostic.of(s["id"])} for s in found],
                                    "pages": [{"titre": p["titre"], "lien": p["lien"], "nom": p["nom"], "langue": p["langue"]} for p in pages], "notes": notes}
