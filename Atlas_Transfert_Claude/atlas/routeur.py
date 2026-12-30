"""Choix automatique de l'IA selon la demande (v0.31.0).

Atlas reconnaît le sujet avec des mots-clés, sans appeler d'IA, puis choisit parmi les IA installées sur ce PC. Il ne crée pas un « mélange
d'experts » : ce mécanisme-là se trouve à l'intérieur d'une IA (Qwen4 35B, Atlas-MoE). Ici, une IA entière répond à chaque demande.

Ordre des choix : l'IA que la personne a donnée au sujet, puis son IA par défaut, puis l'estimation d'Atlas.
"""
import re

from .brain_config import BRAINS
from .installation import read, write
from .resources import CATALOG, EXTRA, model_profile, only_meaning
from .skill_select import fold
from .uncensored import is_uncensored

FILE = "routeur.json"
MIN = 2                 # points nécessaires pour reconnaître un sujet
KEEP = 1                # avance de l'IA déjà en mémoire : en changer prend du temps
BONUS = 2               # avance d'une IA spécialisée sur une IA générale de même force

# clé : (nom affiché, spécialité recherchée, mots forts valant 2 points, mots faibles valant 1 point)
DOMAINS = {
    "arduino": ("Arduino", "code", "arduino esp32 esp8266 digitalwrite digitalread analogread pinmode platformio neopixel millis attiny atmega", "capteur servo broche croquis"),
    "pcb": ("Conception de PCB", "raisonnement", "pcb kicad altium eagle gerber easyeda circuit+imprime routage+de+pistes", "piste vias serigraphie empreinte"),
    "electronique": ("Électronique", "raisonnement", "resistance condensateur transistor mosfet diode ampli+op oscilloscope multimetre electronique pont+en+h",
                     "tension courant ampere volts ohms circuit schema led soudure"),
    "verification": ("Vérification de code", "code", "revue+de+code relis+ce+code relire+ce+code verifie+ce+code verifier+ce+code code+review audit+du+code", "bug erreur corrige"),
    "programmation": ("Programmation", "code", "python javascript typescript java c++ rust golang php sql html css regex algorithme debug traceback git+commit programme+en code+en script "
                      "api+rest json compilateur powershell unity unreal godot react", "fonction classe variable boucle code programme bug fichier compile"),
    "traduction": ("Traduction", "traduction", "traduis traduire traduction translate traduit+en en+anglais+cette comment+dit-on", "anglais espagnol allemand italien japonais chinois"),
    "maths": ("Mathématiques", "raisonnement", "equation integrale derivee matrice probabilite theoreme polynome trigonometrie logarithme factorise geometrie",
              "calcule resous demontre pourcentage fraction somme"),
    "sciences": ("Sciences", "raisonnement", "physique chimie biologie thermodynamique quantique molecule atome photosynthese relativite adn astronomie", "energie cellule reaction force gravite"),
    "planification": ("Planification", "raisonnement", "planifie planning organise+mon organiser+mon retroplanning feuille+de+route plan+d'action etapes+pour", "plan objectif semaine priorites calendrier"),
    "raisonnement": ("Raisonnement", "raisonnement", "raisonne enigme logique deduis pas+a+pas argumente paradoxe demonstration compare+les", "pourquoi analyse avantages inconvenients conclusion"),
    "documents": ("Analyse de documents", "", "resume+ce+document resume+ce+fichier ce+pdf ce+document ce+contrat cette+facture ce+tableau", "document pdf contrat rapport resume"),
    "internet": ("Recherche Internet", "", "cherche+sur+internet actualite dernieres+nouvelles meteo cherche+sur+le+web", "aujourd'hui prix recent recherche"),
}
IMAGES, GENERAL = "images", "general"
LABELS = {**{k: v[0] for k, v in DOMAINS.items()}, IMAGES: "Images", GENERAL: "Discussion générale"}

# Spécialité annoncée par le nom de l'IA. C'est une estimation : « Comparer deux IA » donne une vraie réponse.
FAMILIES = {
    "code": re.compile(r"coder|codestral|devstral|codegemma|codellama|starcoder|deepcoder", re.I),
    "raisonnement": re.compile(r"gpt-oss|deepseek-r1|qwq|magistral|reasoning|thinking|mathstral|qwen3\.8|qwen4", re.I),
    "traduction": re.compile(r"translate|\baya\b|aya-expanse|gemma|hunyuan-mt|eurollm", re.I),
}


def _score(text, words):
    total = 0
    for word in words.split():
        w = fold(word).replace("+", " ") if word != "c++" else word
        if re.search(rf"(?<![a-z0-9]){re.escape(w)}(?:s|es|x)?(?![a-z0-9+])", text):
            total += 1
    return total


def detect(text, files=False):
    """Sujet d'une demande, ou « general » quand rien n'est net."""
    text = fold(text)[:6000].replace("’", "'")
    code = bool(re.search(r"```|(?m:^\s*(?:def|class|import|#include|function|const|public|void)\b)", text))
    best, points = GENERAL, MIN - 1
    for key, (_, _, strong, weak) in DOMAINS.items():
        n = 2 * _score(text, strong) + _score(text, weak)
        if code and (key == "programmation" or key == "verification" and n):
            n += 2
        if files and key == "documents":
            n += 2
        if n > points:              # à égalité, le premier sujet de la liste, le plus précis, l'emporte
            best, points = key, n
    return best


def specialties(name):
    found = {k for k, rule in FAMILIES.items() if rule.search(name)}
    alias = next((b for b in BRAINS.values() if b["alias"] == name), None)
    return found | (specialties(alias["ollama"]) if alias else set())


def strength(row):
    """Force estimée d'une IA : son rang dans le catalogue, sinon d'après sa taille."""
    name = row["name"]
    alias = next((b for b in BRAINS.values() if b["alias"] == name), None)
    info = CATALOG.get(alias["ollama"] if alias else name) or EXTRA.get(name, {})
    return info.get("rank", min(8, max(1, float(row.get("size", 0) or 0) / 2e9)))


class Router:
    def __init__(self, path, engine):
        self.path, self.engine = path, engine
        self.hint = lambda text: None       # v0.36.0 : sujet reconnu par un réseau créé par Atlas, quand il est sûr de lui

    def config(self):
        c = read(self.path, FILE)
        choices = c.get("choices") if isinstance(c.get("choices"), dict) else {}
        return {"enabled": c.get("enabled") is not False,
                "choices": {k: v for k, v in choices.items() if k in LABELS and isinstance(v, str) and v}}

    def configure(self, data):
        c = self.config()
        if "enabled" in data:
            if not isinstance(data["enabled"], bool):
                raise ValueError("Réglage invalide.")
            c["enabled"] = data["enabled"]
        if "domain" in data:
            domain, model = str(data["domain"]), str(data.get("model") or "")
            if domain not in LABELS:
                raise ValueError("Sujet inconnu.")
            if model and model not in {r["name"] for r in self.rows()}:
                raise ValueError("Cette IA n'est pas installée, ou elle est sans refus : elle ne peut pas être choisie d'office.")
            if model and domain == IMAGES and "vision" not in self.engine.capabilities(model):
                raise ValueError("Cette IA ne voit pas les images.")
            c["choices"].pop(domain, None)
            if model:
                c["choices"][domain] = model
        write(self.path, FILE, c)
        return self.view()

    def rows(self):
        """IA qui peuvent être choisies d'office : jamais une IA sans refus, en ligne, ou qui ne sait pas discuter."""
        known = set(self.engine.tags())
        return [r for r in self.engine.model_items() if r["name"] in known and not is_uncensored(r["name"])
                and not r.get("atlas_shared") and not r.get("atlas_external") and not only_meaning(r["name"])]

    def _loaded(self):
        try:
            return set(self.engine.loaded_names())
        except (AttributeError, OSError, ValueError):
            return set()

    def ranking(self, domain, rows=None):
        """[(points, nom)] des IA qui tiennent dans ce PC, la meilleure en premier."""
        hw, wanted, loaded, out = self.engine.refresh_hardware(), DOMAINS.get(domain, ("", ""))[1], self._loaded(), []
        for row in self.rows() if rows is None else rows:
            name = row["name"]
            if CATALOG.get(name, {}).get("vision"):
                continue
            if name not in loaded and not model_profile(hw, float(row.get("size", 0) or 0) / 1e9)["fit"]:
                continue
            skills = specialties(name)
            points = strength(row) + (BONUS if wanted and wanted in skills else 0) + (KEEP if name in loaded else 0)
            if "code" in skills and wanted != "code":
                points -= BONUS         # une IA de code discute moins bien
            out.append((points, name))
        return sorted(out, key=lambda r: (-r[0], r[1]))

    def route(self, text, files=False, previous=None, domain=None):
        """{domain, label, model, why} ; ``model`` vaut « auto » quand le choix habituel d'Atlas suffit."""
        from . import interface
        config, learned = self.config(), None
        if not domain:
            learned = None if files else self.hint(text)
            domain = learned if learned in LABELS else detect(text, files)
        if domain == GENERAL and previous and previous.get("domain") in DOMAINS and len(text) < 200:
            domain = previous["domain"]             # « et en rouge ? » continue le même sujet
        out = {"domain": domain, "label": LABELS[domain], "model": "auto", "why": "choix habituel", **({"learned": True} if learned else {})}
        if not config["enabled"]:
            return out
        try:
            rows = self.rows()
        except (ValueError, OSError, RuntimeError):
            return out                      # moteur arrêté : le chat dira lui-même pourquoi
        names = {r["name"] for r in rows}
        chosen = config["choices"].get(domain)
        if chosen in names:
            return {**out, "model": chosen, "why": "tu l'as choisie pour ce sujet"}
        if interface.load(self.path)["default_model"] in names:
            return {**out, "why": "ton IA par défaut"}
        if domain == GENERAL:
            return out
        ranking = self.ranking(domain, rows)
        if ranking:
            usual = self._usual()
            best = ranking[0]
            if best[1] != usual and best[0] > dict((n, p) for p, n in ranking).get(usual, 0):
                return {**out, "model": best[1], "why": "la mieux placée pour ce sujet"}
        return out

    def _usual(self):
        try:
            return self.engine.resolve("auto")[0]
        except (ValueError, OSError, RuntimeError):
            return ""

    def eyes(self, seeing):
        """IA choisie par la personne pour les images, si elle est encore là."""
        chosen = self.config()["choices"].get(IMAGES)
        return chosen if chosen in seeing else None

    def reviewer(self, author, domain):
        """IA qui relit : une autre que l'auteur si possible, et pas trop faible pour juger."""
        rows = self.rows()
        chosen = self.config()["choices"].get("verification")
        if chosen and chosen in {r["name"] for r in rows}:
            return chosen
        force = {r["name"]: strength(r) for r in rows}
        for _, name in self.ranking(domain if domain in DOMAINS else "raisonnement", rows):
            if name != author and force[name] >= max(3, force.get(author, 0) - 3):
                return name
        return author

    def view(self):
        config = self.config()
        try:
            rows = self.rows()
        except (ValueError, OSError, RuntimeError):
            rows = []
        domains = []
        for key, label in LABELS.items():
            row = {"id": key, "label": label, "choice": config["choices"].get(key, "")}
            if key == IMAGES:
                row["models"] = [r["name"] for r in rows if "vision" in self.engine.capabilities(r["name"])]
                row["auto"] = ""
            else:
                row["models"] = [r["name"] for r in rows]
                row["auto"] = self._auto(key, rows)
            domains.append(row)
        return {"enabled": config["enabled"], "domains": domains}

    def _auto(self, domain, rows):
        usual = self._usual()
        ranking = self.ranking(domain, rows) if domain != GENERAL else []
        points = {n: p for p, n in ranking}
        return ranking[0][1] if ranking and ranking[0][0] > points.get(usual, 0) else usual
