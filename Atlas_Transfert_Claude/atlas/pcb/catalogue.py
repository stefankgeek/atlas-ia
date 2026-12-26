"""Catalogue du commerce (v0.51.0) : les composants que le fabricant JLCPCB a en stock, avec prix et notices. Facultatif, puis cherché sans Internet.

- Source : le fichier public de CDFER/jlcpcb-parts-database (licence MIT), refait chaque jour à partir de yaqwsx/jlcparts. Il ne contient que les pièces en stock.
- Ce fichier vient d'Internet et n'a pas d'empreinte publiée : Atlas n'en recopie que du texte et des nombres, contrôlés un par un, dans sa propre base, puis l'efface.
- Une référence de ce catalogue sert à acheter. Elle ne dit ni le brochage, ni si le boîtier va sur l'empreinte de la carte : la personne compare.
"""
import json
import re
import shutil
import sqlite3
import threading
import time
import urllib.error
import urllib.request
from contextlib import closing
from email.utils import parsedate_to_datetime
from pathlib import Path

from ..worker import secure_write
from .bibliotheque import SMALL, TO_ENGLISH, key_of, plain
from .circuit import number

SOURCE = "https://cdfer.github.io/jlcpcb-parts-database/jlcpcb-components.sqlite3"
PAGE, SHEET = "https://jlcpcb.com/partdetail/C", "https://jlcpcb.com/api/file/downloadByFileSystemAccessId/"
MB, MOST = 520, 4 * 10 ** 9
COLUMNS = ("lcsc", "mfr", "package", "manufacturer", "subcategory", "description", "datasheet", "stock", "price", "library_type", "preferred", "fetched_at")
CODE = re.compile(r"C[1-9]\d{0,9}")
STEP = re.compile(r"(\d+)-(\d*):(\d+(?:\.\d+)?)")
WORDS = {**TO_ENGLISH, "resistance": "resistor", "resistances": "resistor", "condensateur": "capacitor", "condensateurs": "capacitor", "chimique": "electrolytic", "ceramique": "ceramic", "diode": "diode", "bornier": "terminal",
         "traversant": "plugin", "traversante": "plugin", "cms": "smd", "fusible": "fuse", "potentiometre": "potentiometer", "poussoir": "tactile", "barrette": "header", "buzzer": "buzzer", "thermistance": "ntc",
         "photoresistance": "photoresistor", "bobine": "inductor", "inductance": "inductor", "rouge": "red", "vert": "green", "verte": "green", "bleu": "blue", "bleue": "blue", "jaune": "yellow", "blanc": "white", "blanche": "white"}
# Pièces d'Atlas sans référence écrite : mots de recherche, et unité de leur valeur.
PLAIN = {"resistance": ("Through Hole Resistors 250mW", "Ω"), "condensateur": ("Through Hole Ceramic Capacitors", "F"), "condensateur_polarise": ("Aluminum Electrolytic Leaded", "F"), "inductance": ("Through Hole Inductors", "H"),
         "led": ("LED Indication Discrete Plugin D=5mm", ""), "diode_zener": ("Zener DO-35", ""), "photoresistance": ("Photoresistors", ""), "thermistance": ("NTC Thermistors Plugin", "Ω"), "potentiometre": ("3386P Potentiometers Plugin", "Ω"),
         "bouton": ("Tactile Switches Plugin 6mm", ""), "interrupteur": ("Slide Switches Plugin", ""), "buzzer": ("Buzzers Plugin", ""), "quartz": ("Crystals HC-49S", ""), "fusible": ("Resettable Fuses Plugin", ""),
         "usb_c": ("USB Connectors Type-C 6P", ""), "bornier_2": ("Screw Terminal 1x2P 5.08mm", ""), "bornier_3": ("Screw Terminal 1x3P 5.08mm", ""), "raspberry_pi": ("Female Headers 2x20P 2.54mm", ""),
         **{f"connecteur_{n}": (f"Pin Headers 1x{n}P 2.54mm", "") for n in (2, 3, 4, 5, 6, 8, 10)}}
NOT_SOLD = {"fixation", "arduino_nano", "arduino_uno"}
BODY = re.compile(r"(?:^|_)((?:DIP|SOIC|SOT|TO|SOD|DO|TSSOP|SSOP|MSOP|QFN|LQFP|TQFP|LGA|VSSOP|WQFN|VQFN)-\d+)|_(0201|0402|0603|0805|1206|1210|2512)_")

LEGS = re.compile(r"^(?:R_Axial|R_LDR|C_Disc|CP_Radial|L_Radial|D_DO|LED_D\d|PinHeader|PinSocket|TerminalBlock|SW_PUSH|SW_Slide|Buzzer|Potentiometer|Crystal_HC49|Fuse_Bel|Relay|DIP|TO-(?:92|220))")      # empreintes à trous


def unit(value, letter):
    """« 4k7 » et « Ω » -> « 4.7kΩ », comme l'écrit le catalogue."""
    n = number(value)
    if not n:
        return ""
    for scale, name in ((1e6, "M"), (1e3, "k"), (1, ""), (1e-3, "m"), (1e-6, "u"), (1e-9, "n"), (1e-12, "p")):
        if n >= scale * 0.9999 and not (letter == "F" and name == "m"):
            return f"{n / scale:.4g}{name}{letter}"
    return ""


def hint(kind, value, piece):
    """Recherche proposée pour une pièce du circuit."""
    if kind in NOT_SOLD:
        return ""
    if kind in PLAIN:
        words, letter = PLAIN[kind]
        return " ".join(filter(None, (unit(value, letter) if letter else value.replace("Bornier", "").replace("Bouton", "").replace("Buzzer", "").replace("Interrupteur", "") if kind in ("led", "diode_zener", "quartz") else "", words)))
    name = piece["label"] if piece.get("kicad") else value if re.search(r"\d", value) else piece["value"]
    body = BODY.search(piece["footprint"].split(":")[-1])
    return " ".join(filter(None, (name, body and (body[1] or body[2]))))


def fits(footprint, body):
    """La pièce va-t-elle sur l'empreinte ? True : même boîtier. False : il est différent. None : Atlas ne sait pas, la personne compare."""
    name = footprint.split(":")[-1]
    if LEGS.match(name) and re.search(r"(?i)\bSMD|(?<![\d.])(?:0201|0402|0603|0805|1206|1210|1812|2010|2512)(?!\d)", body):
        return False                                                                                     # une pièce à souder à plat n'a pas de pattes
    found = BODY.search(name)
    if found:
        return bool(re.search(rf"(?<![\w]){re.escape((found[1] or found[2]).upper())}(?!\d)", body.upper()))
    wide, across = re.search(r"_D(\d+(?:\.\d+)?)mm", name), re.search(r"D=?(\d+(?:\.\d+)?)", body)
    if wide and across and float(across[1]) > float(wide[1]) + 0.3:
        return False                                                                                     # trop gros pour sa place
    pitch, other = re.search(r"_P(\d+(?:\.\d+)?)mm", name), re.search(r"P=(\d+(?:\.\d+)?)mm", body)
    return False if pitch and other and abs(float(pitch[1]) - float(other[1])) > 0.3 else None


def cost(price, count):
    """Prix d'une pièce en dollars quand on en prend ``count``. None si le catalogue ne le donne pas."""
    steps = [(int(a), float(c)) for a, _, c in STEP.findall(price)]
    return next((c for a, c in reversed(steps) if a <= max(count, steps[0][0])), None) if steps else None


class Catalogue:
    def __init__(self, path):
        self.root, self.lock = Path(path) / "catalogue-pcb", threading.RLock()
        self.file, self.part = self.root / "catalogue.sqlite", self.root / "jlcpcb.partiel"

    def view(self):
        out = {"pret": False, "total": 0, "date": 0, "mo": MB, "commence": round(self.part.stat().st_size / 1e6) if self.part.is_file() else 0}
        try:
            with closing(self._open()) as db:
                total, day = db.execute("SELECT total, date FROM etat").fetchone()
            return {**out, "pret": True, "total": total, "date": day}
        except (sqlite3.Error, OSError, TypeError):
            return out

    def _open(self):
        if not self.file.is_file():
            raise FileNotFoundError(self.file)
        db = sqlite3.connect(self.file)
        db.row_factory = sqlite3.Row
        return db

    # ------------------------------------------------------------------ téléchargement
    def install(self, say):
        """Télécharge la dernière version, en reprenant un téléchargement coupé. ``say`` lève une exception si la personne arrête."""
        self.root.mkdir(parents=True, exist_ok=True)
        day = self._download(say)
        say("Rangement du catalogue…", 70)
        fresh = self.file.with_suffix(".nouveau")
        fresh.unlink(missing_ok=True)
        try:
            total = self._copy(fresh, day, say)
        except (sqlite3.Error, ValueError) as exc:
            fresh.unlink(missing_ok=True)
            self._forget()
            raise ValueError(f"Le catalogue reçu est abîmé ou a changé de forme : Atlas l'a supprimé, et garde l'ancien s'il y en avait un. (Détail : {str(exc)[:160]})") from exc
        except BaseException:
            fresh.unlink(missing_ok=True)
            raise
        fresh.replace(self.file)
        self._forget()
        return total

    def _forget(self):
        self.part.unlink(missing_ok=True)
        self.part.with_suffix(".json").unlink(missing_ok=True)

    def _download(self, say):
        note = self.part.with_suffix(".json")
        try:
            old = json.loads(note.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            old = {}
        done = self.part.stat().st_size if self.part.is_file() and old.get("etag") else 0
        if done and done == old.get("taille"):
            return old["date"]
        headers = {"User-Agent": "Atlas-IA", **({"Range": f"bytes={done}-", "If-Range": old["etag"]} if done else {})}      # une version plus récente repart de zéro
        try:
            with urllib.request.urlopen(urllib.request.Request(SOURCE, headers=headers), timeout=60) as r:
                if r.status != 206:
                    done = 0
                size = done + int(r.headers.get("Content-Length") or 0)
                if not done < size < MOST:
                    raise ValueError("Le site du catalogue n'annonce pas une taille normale. Réessaie plus tard.")
                if shutil.disk_usage(self.root).free < size * 2 - done + 10 ** 9:
                    raise ValueError(f"Il faut {(size * 2 - done) / 1e9 + 1:.1f} Go libres sur le disque pour préparer le catalogue.".replace(".", ",", 1))
                try:
                    day = parsedate_to_datetime(r.headers["Last-Modified"]).timestamp()
                except (TypeError, ValueError):
                    day = time.time()
                secure_write(note, json.dumps({"etag": r.headers.get("ETag") or "", "taille": size, "date": day}).encode())
                with open(self.part, "ab" if done else "wb") as out:
                    while done < size and (chunk := r.read(1 << 20)):
                        out.write(chunk)
                        done += len(chunk)
                        say(f"Téléchargement du catalogue : {done // 10 ** 6} sur {size // 10 ** 6} Mo", 70 * done / size)
        except (urllib.error.URLError, OSError) as exc:
            raise ValueError(f"Le téléchargement du catalogue est interrompu. Ce qui est reçu est gardé : recommence pour continuer. (Détail : {str(getattr(exc, 'reason', exc))[:160]})") from exc
        if done != size:
            raise ValueError("Le téléchargement du catalogue est interrompu. Ce qui est reçu est gardé : recommence pour continuer.")
        return day

    def _copy(self, fresh, day, say):
        """Recopie les colonnes utiles du fichier reçu. Rien n'y est exécuté : ni vue, ni déclencheur, ni table calculée."""
        with closing(sqlite3.connect(self.part.as_uri() + "?mode=ro&immutable=1", uri=True)) as source, closing(sqlite3.connect(fresh)) as db:
            source.execute("PRAGMA trusted_schema=OFF")
            source.execute("PRAGMA cell_size_check=ON")
            source.text_factory = lambda raw: raw.decode("utf-8", "replace")
            kind = source.execute("SELECT type, sql FROM sqlite_master WHERE name='jlc_components'").fetchone()
            if not kind or kind[0] != "table" or not re.match(r"(?i)CREATE TABLE\b", kind[1] or ""):
                raise ValueError("table des composants absente")
            many = max(1, source.execute("SELECT count(*) FROM jlc_components").fetchone()[0])
            db.execute("PRAGMA journal_mode=OFF")
            db.execute("CREATE TABLE etat(total, date)")
            db.execute("CREATE TABLE pieces(code INTEGER PRIMARY KEY, nom, cle, boitier, marque, famille, texte, notice, stock, prix, base, vu)")
            db.execute("CREATE VIRTUAL TABLE mots USING fts5(nom, texte, content='', detail=full)")
            total = 0
            for n, row in enumerate(source.execute(f"SELECT {','.join(COLUMNS)} FROM jlc_components")):
                if n % 20000 == 0:
                    say(f"Rangement du catalogue : {n:,} composants".replace(",", " "), 70 + 28 * n / many)
                if ready := self._row(row):
                    db.execute("INSERT INTO pieces VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", ready)
                    db.execute("INSERT INTO mots(rowid,nom,texte) VALUES(?,?,?)", (ready[0], plain(ready[1]), plain(" ".join((ready[3], ready[4], ready[5], ready[6])))))
                    total += 1
            if not total:
                raise ValueError("aucun composant lisible")
            db.execute("CREATE INDEX cles ON pieces(cle)")
            db.execute("INSERT INTO mots(mots) VALUES('optimize')")
            db.execute("INSERT INTO etat VALUES(?,?)", (total, day))
            db.commit()
        return total

    @staticmethod
    def _row(row):
        code, name, body, maker, family, text, sheet, stock, price, library, preferred, seen = row
        if not all(isinstance(x, int) for x in (code, stock, seen)) or not 0 < code < 10 ** 10 or not isinstance(name, str) or not name.strip():
            return None
        line = lambda x, size: " ".join(str(x or "").replace("插件", "Plugin").split())[:size]
        body, text, sheet = line(body, 60), line(text, 1000), line(sheet, 300)
        for extra in (" ROHS", " " + line(family, 80), " " + body):                                      # déjà rangés à part
            text = text.removesuffix(extra)
        name = line(name, 62)
        return (code, name, key_of(name), body, line(maker, 60), line(family, 80), text, sheet if re.match(r"https://[\w.-]+/\S*$", sheet) else "", max(0, stock), ",".join(m[0] for m in STEP.finditer(str(price)[:300])),
                2 if library == "base" else 1 if preferred else 0, seen)

    # ------------------------------------------------------------------ recherche
    @staticmethod
    def show(r):
        return {"code": f"C{r['code']}", "nom": r["nom"], "boitier": r["boitier"].replace("Plugin", "traversant"), "marque": r["marque"], "famille": r["famille"], "texte": r["texte"], "notice": r["notice"], "lien": f"{PAGE}{r['code']}",
                "stock": r["stock"], "prix": cost(r["prix"], 1), "paliers": r["prix"], "base": r["base"], "vu": r["vu"]}

    def search(self, text, limit=20, strict=False):
        """Pièces en stock : la référence exacte d'abord, puis le début de la référence, puis les mots. À égalité, la plus disponible.
        ``strict`` : tous les mots, ou rien."""
        text = str(text)[:80]
        with closing(self._open()) as db:
            if CODE.fullmatch(text.strip().upper()):
                return [self.show(r) for r in db.execute("SELECT * FROM pieces WHERE code=?", (int(text.strip()[1:]),))]
            key, rows = key_of(text), []
            if len(key) > 2:
                rows = db.execute("SELECT * FROM pieces WHERE cle>=? AND cle<? ORDER BY cle<>?, stock DESC LIMIT ?", (key, key + "~", key, limit)).fetchall()
            # « 4,7k » cherche « 4.7k » : les deux morceaux doivent se suivre.
            words = [w for w in re.findall(r"[^\W_]+(?:[.,/-][^\W_]+)*", plain(text)) if w not in SMALL][:8]
            words = [" ".join(re.findall(r"[^\W_]+", WORDS.get(w, w))) for w in words]
            while len(rows) < limit and words:
                seen = {r["code"] for r in rows}
                query = " ".join(f'"{w}"*' for w in words)
                more = db.execute("SELECT p.* FROM mots JOIN pieces p ON p.code=mots.rowid WHERE mots MATCH ? ORDER BY p.base DESC, p.stock DESC LIMIT ?", (query, limit + len(rows))).fetchall()
                rows += [r for r in more if r["code"] not in seen]
                if rows or strict or len(words) == 1:
                    break
                words.pop()                                                                              # le boîtier vient en dernier : sans lui, il y a peut-être une réponse
        return [self.show(r) for r in rows[:limit]]

    def get(self, code):
        """La pièce de ce code, ou None."""
        try:
            return next(iter(self.search(code)), None) if CODE.fullmatch(str(code)) else None
        except (sqlite3.Error, OSError):
            return None

    def delete(self):
        with self.lock:
            shutil.rmtree(self.root, ignore_errors=True)
