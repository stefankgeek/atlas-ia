"""Mémoire personnelle et styles de réponse (v0.9.2), comme dans Claude.

- Souvenirs : courtes phrases durables sur l'utilisateur (préférences, contexte, projets en cours),
  ajoutés à toutes les conversations. L'utilisateur peut les lire, corriger, désactiver et effacer.
  Ils s'ajoutent à la main, par « retiens que … » dans le chat, ou automatiquement (Atlas relit les
  derniers échanges quand le moteur est libre). Jamais de secret : mots de passe, clés, numéros de
  carte ou d'identité sont refusés.
- Styles : manière de répondre (concis, détaillé, pédagogue, formel) ou style personnalisé.
Tout reste dans la base SQLite locale d'Atlas."""
import hashlib
import json
import re
import time

from .vision import about_image

MAX_FACTS = 120
MAX_FACT = 300
CONTEXT_CHARS = 2200

STYLES = {
    "normal": ("Normal", ""),
    "concis": ("Concis", "STYLE DE RÉPONSE : concis. Va droit au but, phrases courtes, pas d'introduction ni de résumé final, "
                         "listes seulement si elles aident. Garde tout de même les informations indispensables."),
    "detaille": ("Détaillé", "STYLE DE RÉPONSE : détaillé. Explique en profondeur avec le contexte, les étapes, des exemples, "
                             "les cas particuliers et les limites. Structure avec des titres."),
    "pedagogue": ("Pédagogue", "STYLE DE RÉPONSE : pédagogue. Explique comme à un débutant motivé : vocabulaire simple, analogies, "
                               "une idée à la fois, un exemple concret, puis une petite question pour vérifier la compréhension."),
    "formel": ("Formel", "STYLE DE RÉPONSE : formel et professionnel, vouvoiement, ton neutre, adapté à un courrier ou un rapport."),
}

SECRET = re.compile(r"(mot de passe|password|passwd|\bmdp\b|code pin|\bpin\b|clé d'api|api[ _-]?key|token|"
                    r"sk-[\w-]{10,}|ghp_\w{10,}|AKIA[A-Z0-9]{10,}|\b(?:\d[ -]?){13,19}\b|\biban\b|FR\d{2}[ \d]{10,})", re.I)
REMEMBER = re.compile(r"^\s*(?:atlas[ ,:]+)?(?:retiens|souviens[- ]toi|mémorise|n'oublie pas|rappelle[- ]toi)\s+(?:bien\s+)?(?:que|qu'|de\s+)?\s*(.{3,300}?)\s*[.!]?\s*$", re.I | re.S)

LEARN_PROMPT = """Tu tiens la mémoire personnelle d'un assistant. À partir des derniers échanges, propose les
informations DURABLES et UTILES sur l'utilisateur pour de futures conversations : préférences (langue, ton,
outils, langages), contexte (métier, matériel, projets en cours, objectifs), choix qu'il a explicitement faits.
N'invente rien. Ignore les questions ponctuelles, les faits généraux, les opinions d'Atlas, et tout secret
(mot de passe, clé, numéro de carte, adresse précise, santé, données d'un tiers).
Ne répète pas un souvenir déjà présent. Chaque souvenir : une phrase courte à la 3e personne, en français,
qui commence par « L'utilisateur » ou « Il/Elle ». Réponds UNIQUEMENT en JSON : {"souvenirs": ["…"]}
(liste vide si rien de nouveau, 5 au maximum)."""


def clean(text):
    text = " ".join(str(text).split())[:MAX_FACT].strip(" -•")
    return text


def norm(text):
    return re.sub(r"[^\w]+", " ", text.lower()).strip()


class PersonalMemory:
    def __init__(self, memory):
        self.memory = memory
        with memory.connect() as c:
            c.executescript("""
                CREATE TABLE IF NOT EXISTS personal_facts(id INTEGER PRIMARY KEY, text TEXT NOT NULL,
                    source TEXT NOT NULL DEFAULT 'manuel', created REAL NOT NULL, updated REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS personal_settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
            """)
            if "off" not in [r[1] for r in c.execute("PRAGMA table_info(personal_facts)")]:
                c.execute("ALTER TABLE personal_facts ADD COLUMN off INTEGER NOT NULL DEFAULT 0")       # v0.63.0 : comme les notes, voir memory.py

    # ------------------------------------------------------------------ réglages
    def settings(self):
        out = {"enabled": True, "auto": True, "style": "normal", "custom_style": "", "learned_at": 0.0}
        with self.memory.connect() as c:
            for r in c.execute("SELECT key,value FROM personal_settings"):
                try:
                    out[r["key"]] = json.loads(r["value"])
                except ValueError:
                    pass
        out.pop("écartés", None)
        return out

    # Un souvenir effacé pour de bon ne doit pas revenir à la prochaine relecture. Atlas n'en garde qu'une empreinte, pas le texte.
    @staticmethod
    def mark(key):
        return hashlib.sha256(key.encode()).hexdigest()[:16]

    def dropped(self):
        with self.memory.connect() as c:
            r = c.execute("SELECT value FROM personal_settings WHERE key='écartés'").fetchone()
        return json.loads(r["value"]) if r else []

    def drop(self, fid):
        """Efface pour de bon et retient de ne plus le reprendre tout seul."""
        with self.memory.connect() as c:
            r = c.execute("SELECT text FROM personal_facts WHERE id=?", (int(fid),)).fetchone()
        if r:
            self._set("écartés", (self.dropped() + [self.mark(norm(r["text"]))])[-500:])
            self.delete(fid)

    def configure(self, data):
        cur = self.settings()
        new = {}
        for k in ("enabled", "auto"):
            if k in data:
                new[k] = bool(data[k])
        if "style" in data:
            st = str(data["style"])
            if st not in STYLES and st != "perso":
                raise ValueError("Style inconnu.")
            new["style"] = st
        if "custom_style" in data:
            new["custom_style"] = str(data["custom_style"]).strip()[:6000]
        with self.memory.connect() as c:
            for k, v in new.items():
                c.execute("INSERT INTO personal_settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                          (k, json.dumps(v, ensure_ascii=False)))
        cur.update(new)
        return cur

    def _set(self, key, value):
        with self.memory.connect() as c:
            c.execute("INSERT INTO personal_settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                      (key, json.dumps(value)))

    # ------------------------------------------------------------------ souvenirs
    def list(self):
        with self.memory.connect() as c:
            return [dict(r) for r in c.execute("SELECT * FROM personal_facts WHERE off<2 ORDER BY updated DESC, id DESC")]

    def add(self, text, source="manuel"):
        text = clean(text)
        if len(text) < 3:
            raise ValueError("Souvenir trop court.")
        if SECRET.search(text):
            raise ValueError("Atlas ne garde pas de secret (mot de passe, clé, numéro de carte…) dans sa mémoire personnelle.")
        key = norm(text)
        if source == "auto" and self.mark(key) in self.dropped():
            raise ValueError("Souvenir supprimé par la personne : Atlas ne le reprend pas tout seul.")
        with self.memory.connect() as c:
            for r in c.execute("SELECT id,text,off FROM personal_facts").fetchall():
                if norm(r["text"]) == key:
                    if source == "auto" and r["off"]:
                        raise ValueError("Souvenir éteint par la personne.")
                    c.execute("UPDATE personal_facts SET updated=?,off=0 WHERE id=?", (time.time(), r["id"]))
                    return r["id"]
            n = c.execute("SELECT COUNT(*) FROM personal_facts").fetchone()[0]
            if n >= MAX_FACTS:
                if source != "manuel":
                    raise ValueError("Mémoire personnelle pleine.")
                c.execute("DELETE FROM personal_facts WHERE id=(SELECT id FROM personal_facts WHERE source!='manuel' ORDER BY updated LIMIT 1)")
                if c.execute("SELECT COUNT(*) FROM personal_facts").fetchone()[0] >= MAX_FACTS:
                    raise ValueError(f"Mémoire personnelle pleine ({MAX_FACTS} souvenirs) : supprimes-en quelques-uns.")
            now = time.time()
            return c.execute("INSERT INTO personal_facts(text,source,created,updated) VALUES(?,?,?,?)",
                             (text, source[:20], now, now)).lastrowid

    def update(self, fid, text):
        text = clean(text)
        if len(text) < 3:
            raise ValueError("Souvenir trop court.")
        if SECRET.search(text):
            raise ValueError("Atlas ne garde pas de secret dans sa mémoire personnelle.")
        with self.memory.connect() as c:
            if not c.execute("UPDATE personal_facts SET text=?,updated=? WHERE id=?", (text, time.time(), int(fid))).rowcount:
                raise ValueError("Souvenir introuvable.")

    def delete(self, fid=None, everything=False):
        with self.memory.connect() as c:
            if everything:
                return c.execute("DELETE FROM personal_facts").rowcount
            return c.execute("DELETE FROM personal_facts WHERE id=?", (int(fid),)).rowcount

    # ------------------------------------------------------------------ chat
    def remember_command(self, user):
        """« Retiens que je travaille sous Windows » : souvenir ajouté tout de suite. Renvoie le texte ou None."""
        m = REMEMBER.match(user or "")
        if not m:
            return None
        fact = m.group(1).strip()
        fact = re.sub(r"^je\s+", "L'utilisateur ", fact, flags=re.I)
        fact = re.sub(r"^j'", "L'utilisateur ", fact, flags=re.I)
        fact = re.sub(r"^mon\s", "Son ", fact, flags=re.I)
        fact = re.sub(r"^ma\s", "Sa ", fact, flags=re.I)
        fact = re.sub(r"^mes\s", "Ses ", fact, flags=re.I)
        fact = fact[0].upper() + fact[1:]
        try:
            self.add(fact, "chat")
            return fact
        except ValueError:
            return None

    def context(self, private=True):
        """Bloc ajouté aux consignes du modèle : souvenirs + style. Chaîne vide si rien à ajouter.
        private=False (IA en ligne) : seulement le style prédéfini, ni souvenirs ni texte personnel."""
        s = self.settings()
        parts = []
        if private and s["enabled"]:
            facts, size = [], 0
            for f in self.list():
                if f["off"]:                        # éteint dans « Créations d'Atlas »
                    continue
                line = "- " + f["text"]
                if size + len(line) > CONTEXT_CHARS:
                    break
                facts.append(line); size += len(line)
            if facts:
                parts.append("MÉMOIRE PERSONNELLE (ce que l'utilisateur t'a appris sur lui ; utilise-la quand c'est pertinent, "
                             "sans la réciter ; s'il te contredit, c'est lui qui a raison) :\n" + "\n".join(facts))
        style = s["style"]
        if style == "perso" and s["custom_style"] and private:
            parts.append("STYLE DE RÉPONSE DEMANDÉ PAR L'UTILISATEUR : " + s["custom_style"])
        elif style in STYLES and STYLES[style][1]:
            parts.append(STYLES[style][1])
        return "\n\n".join(parts)

    def learn_due(self):
        s = self.settings()
        if not (s["enabled"] and s["auto"]):
            return False
        with self.memory.connect() as c:
            n = c.execute("SELECT COUNT(*) FROM messages WHERE role='user' AND id>?", (int(s.get("learned_msg", 0) or 0),)).fetchone()[0]
        return n >= 4

    def learn(self, engine, model, excluded=()):
        """Relit les derniers échanges (8 messages) et ajoute les nouveaux souvenirs proposés par le modèle. ``excluded`` : discussions à ne jamais relire."""
        with self.memory.connect() as c:
            rows = [dict(r) for r in c.execute(f"SELECT id,role,content,metadata FROM messages WHERE chat NOT IN ({','.join('?' * len(excluded))}) ORDER BY id DESC LIMIT 8", tuple(excluded))][::-1]
        if not rows:
            return []
        last = rows[-1]["id"]
        rows = [r for r in rows if not about_image(r["role"], r["metadata"])]
        known = "\n".join("- " + f["text"] for f in self.list()[:60]) or "(aucun)"
        talk = "\n".join(("Utilisateur" if r["role"] == "user" else "Atlas") + " : " + r["content"][:600] for r in rows)
        raw = engine.chat(model, [{"role": "system", "content": LEARN_PROMPT},
                                  {"role": "user", "content": f"Souvenirs existants :\n{known}\n\nDerniers échanges :\n{talk[:9000]}"}],
                          json_mode=True, num_ctx=8192, num_predict=400)
        if (getattr(engine, "last_metrics", None) or {}).get("cancelled"):
            return []                                       # v0.72.0 : coupée pour laisser passer une question, la relecture sera refaite
        self._set("learned_msg", last)
        try:
            items = json.loads(raw).get("souvenirs", [])
        except (ValueError, AttributeError):
            return []
        added = []
        for it in items[:5] if isinstance(items, list) else []:
            try:
                before = len(self.list())
                self.add(str(it), "auto")
                if len(self.list()) > before:
                    added.append(clean(it))
            except ValueError:
                pass
        return added
