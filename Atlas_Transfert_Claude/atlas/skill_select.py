"""Sélection automatique des skills et de l'agent utiles à une demande (lot 2).

Le modèle local ne voit jamais toute la bibliothèque : seuls les noms et descriptions sont
indexés, et seuls les 2 ou 3 meilleurs skills (plus un agent) sont injectés dans la conversation.

Classement :
1. BM25 sur nom, description et catégorie, avec un petit dictionnaire français → anglais
   (beaucoup de skills publics sont rédigés en anglais) ;
2. si un modèle d'embeddings local est configuré (par exemple ``nomic-embed-text`` dans Ollama),
   reclassement par similarité de sens, et fiches proches par le sens même sans mot commun. En cas d'erreur,
   les mots-clés suffisent ;
3. les avis de la personne sur une demande proche passent devant, et un petit réseau qui en a appris peut écarter une fiche
   (``skill_index``). Une fiche éteinte n'est jamais choisie.
"""
import difflib
import functools
import json
import math
import os
import re
import threading
import unicodedata
from collections import Counter
from pathlib import Path

from .skill_index import MODEL, Choices, Index, card_text
from .skills import slug

CROWD, COVER, SENSE, REST, LONE = 150, 0.34, 0.5, 0.5, 0.15      # grande bibliothèque ; part de la demande à couvrir ; proximité de sens minimale ; traductions secondaires ; part minimale d'un mot commun isolé

STOP = set("""a au aux avec ce ces dans de des du elle en et eux il je la le les leur lui ma mais me même mes moi mon ne nos
notre nous on si etre ou par pas pour qu que qui sa se ses son sur ta te tes toi ton tu un une vos votre vous est sont fait faire
peux peut veux veut comment quoi quel quelle quels quelles cette cet plus moins tres tout tous toutes bien aussi alors
the and for with you your this that from are was use when using into have has how what which can will should not any all
its their them they then than also only more most such each other these those our out about over agent skill skills""".split())

# Mots français fréquents → mots-clés anglais des skills publics.
SYNONYMS = {
    "securite": "security secure owasp vulnerability", "faille": "vulnerability security", "piratage": "security attack",
    "test": "test testing tdd", "tests": "test testing tdd", "tester": "test testing", "bug": "bug debug debugging fix",
    "bogue": "bug debug", "debogage": "debug debugging", "deboguer": "debug debugging", "erreur": "error debug",
    "jeu": "game gamedev", "jeux": "game gamedev", "video": "video", "joueur": "player game",
    "base": "database", "donnees": "data database sql", "sql": "sql database", "requete": "query sql",
    "referencement": "seo search", "seo": "seo", "marketing": "marketing copywriting", "vente": "sales conversion copywriting",
    "publicite": "ads advertising", "texte": "copywriting writing", "redaction": "writing copywriting content",
    "sauvegarde": "backup git", "sauvegarder": "backup git", "historique": "git history",
    "design": "design ui ux", "interface": "ui interface frontend design", "graphique": "design visual ui",
    "couleur": "color design palette", "maquette": "mockup design wireframe", "ergonomie": "ux usability",
    "mobile": "mobile android ios", "telephone": "mobile android ios", "application": "app application",
    "documentation": "documentation docs readme", "doc": "documentation docs", "guide": "documentation guide",
    "commentaire": "comments documentation", "deployer": "deploy deployment", "deploiement": "deploy deployment devops",
    "serveur": "server backend", "site": "website web frontend", "web": "web website frontend",
    "planifier": "plan planning", "plan": "plan planning", "projet": "project", "taches": "tasks todo planning",
    "tache": "task todo", "liste": "list todo", "revue": "review", "relire": "review", "relecture": "review code-review",
    "cle": "key secret env", "secret": "secret env security", "variable": "env environment variable",
    "performance": "performance optimization", "optimiser": "optimize optimization performance", "rapide": "performance fast",
    "formulaire": "form validation security", "connexion": "login authentication auth", "authentification": "authentication auth",
    "pdf": "pdf", "word": "docx word", "excel": "xlsx excel spreadsheet", "tableur": "xlsx spreadsheet", "presentation": "pptx slides presentation",
    "image": "image visual", "dessin": "art drawing canvas", "animation": "animation", "son": "audio sound",
    "physique": "physics", "clavier": "input keyboard", "manette": "input gamepad controller", "tactile": "touch input mobile",
    "creer": "create build", "construire": "build", "ameliorer": "improve refactor", "refactoriser": "refactor refactoring",
    "unitaire": "unit testing tdd", "traduire": "translation translate localization i18n", "traduction": "translation translate localization i18n",
    "traduis": "translation translate localization i18n", "resumer": "summary summarize", "resume": "summary summarize", "contrat": "contract legal", "juridique": "legal law",
    "rediger": "writing content", "redige": "writing content", "ecrire": "writing", "accessibilite": "accessibility a11y wcag", "audit": "audit review",
    "conteneur": "docker container", "automatiser": "automation automate workflow", "musique": "music audio", "voix": "voice speech audio", "photo": "photo image photography",
    "courriel": "email", "mail": "email", "lettre": "letter writing", "facture": "invoice billing", "comptabilite": "accounting finance", "budget": "budget finance",
    "depense": "expense budget finance", "graphe": "chart visualization", "statistique": "statistics data analysis", "analyser": "analysis analyze", "recherche": "research search",
    "reseau": "network networking", "materiel": "hardware", "electronique": "electronics hardware embedded", "carte": "map board", "capteur": "sensor iot embedded",
    "robot": "robotics robot", "impression": "print printing", "modele": "model", "chiffrement": "encryption cryptography", "motdepasse": "password authentication",
    "recrutement": "recruiting hiring", "entretien": "interview", "formation": "training course teaching", "cours": "course teaching education", "voyage": "travel itinerary",
    "entreprise": "business company", "boutique": "ecommerce shop store", "paiement": "payment billing checkout", "abonnement": "subscription billing",
    "calendrier": "calendar scheduling", "reunion": "meeting", "vocal": "voice speech", "sous-titre": "subtitles captions", "montage": "editing video",
    "personnage": "character", "niveau": "level", "scene": "scene", "decor": "environment scene art", "moteur": "engine", "navigateur": "browser", "extension": "extension plugin",
    "memoire": "memory", "cache": "cache caching", "fuite": "leak", "journal": "logging log", "surveillance": "monitoring observability", "nuage": "cloud",
    "brevet": "patent", "scientifique": "scientific research", "article": "article writing", "blog": "blog article content", "reseaux-sociaux": "social media",
    "nettoyer": "cleanup refactor", "architecture": "architecture design system", "api": "api rest backend",
}
# v0.63.0 : mots présents dans presque toutes les demandes ou toutes les fiches. Seuls, ils ne choisissent rien : « crée-moi trois LED »
# ne doit pas appeler un skill dont le seul point commun est « créer ».
WEAK = set("""creer cree crees create build faire fais donne donner donnes donnee donnees information informations infos info utiliser utilise utilisant utilisez
utilisateur utilisateurs demande demander demandes demandee complet complete puissant puissante modulable dedie dedies document documents fournis fourni fichier file
app application code permet generer genere fournir exemple exemples lors lorsque souhaite souhaiter details detail base fonction fonctions fonctionnalite avancee developper
tout toute pc ordinateur moderne simple rapidement super phrase bonne bon bons bonnes meilleur meilleure petit petite grand grande prepare preparer aide aider besoin connecte connecter liste list todo guide chose choses nouveau nouvelle new marche fonctionnement option options atlas
road rouge vert bleu jour jours nom numero data system project projet page web website frontend plus premier dernier
termine terminer termines commence commencer commences contient contenir seul seule seulement uniquement reponse reponses reponds repondre ligne lignes court courte courts possible
connu connue connus connaitre ecris ecrit ecrire ecrivez mot mots article clair claire phrases""".split())      # v0.71.0 : la façon de répondre n'est pas un sujet
MARKERS = [  # (fichier ou dossier, mots-clés de recherche, libellé)
    ("package.json", "javascript typescript web frontend node", "Projet JavaScript / web"),
    ("tsconfig.json", "typescript", "TypeScript"),
    ("index.html", "web frontend html css design seo", "Site web"),
    ("requirements.txt", "python testing", "Python"),
    ("pyproject.toml", "python testing", "Python"),
    ("Cargo.toml", "rust", "Rust"),
    ("go.mod", "golang go", "Go"),
    ("pom.xml", "java", "Java"),
    ("build.gradle", "java kotlin android", "Java / Kotlin"),
    ("composer.json", "php", "PHP"),
    ("Gemfile", "ruby", "Ruby"),
    ("pubspec.yaml", "flutter dart mobile", "Flutter"),
    ("android", "android mobile", "Android"),
    ("ios", "ios mobile swift", "iOS"),
    ("project.godot", "godot gdscript game", "Jeu Godot"),
    ("Assets", "unity game", "Jeu Unity"),
    ("Dockerfile", "docker devops deployment", "Docker"),
    (".env", "env secret security", "Secrets (.env)"),
    ("migrations", "database sql migration", "Base de données"),
    ("schema.sql", "database sql", "Base de données"),
    (".git", "git github", "Dépôt git"),
    ("README.md", "documentation", "Documentation"),
]
ALWAYS = ["builtin:agent:cto", "builtin:agent:project-manager", "builtin:agent:backup",
          "builtin:skill:plan-avant-action", "builtin:skill:sauvegarde-backups", "builtin:skill:git-github", "builtin:skill:todo-projet"]


AUTONOMY_ROLES = [('architecture neuronale|architecture de reseau|neuroevolution|architecture mo[eé]', 'atlas-architect'), ('recherche documentaire|revue de litterature|sources scientifiques', 'atlas-researcher'), ('exercices adaptatifs|programme pedagogique|cours progressifs', 'atlas-teacher'), ('evaluation independante|benchmark independant|test scelle', 'atlas-evaluator'), ('optimisation de calcul|profilage neuronal|latence de calcul', 'atlas-optimizer'), ('memoire associative|graphe de connaissances|consolidation de memoire', 'atlas-memory-manager'), ('diagnostic technique|auto diagnostic|auto reparation', 'atlas-doctor'), ('classement documentaire|catalogage documentaire|bibliotheque documentaire', 'atlas-librarian'), ('calcul distribue|cluster intelligent|repartition des calculs', 'atlas-cluster-manager'), ('efficacite energetique|consommation electrique|budget energetique', 'atlas-energy-manager')]

CODE = re.compile(r"\b(?:python|javascript|typescript|java|php|rust|kotlin|swift|sql|bash|html|css|go|ruby|c\+\+|c#|code|tests? unitaires?)(?!\w)")


def fold(text):
    t = unicodedata.normalize("NFKD", str(text).lower())
    return "".join(c for c in t if not unicodedata.combining(c))


# Mots français qui ont un autre sens en anglais, ou trop courants : ils ne choisissent rien dans une phrase française.
FALSE_FRIENDS = set("""font temps tete lex noir chat main pain four coin location resume but son comment sale hier demain fois combien ca
quand pourquoi parce depuis encore donc alors juste dit dire dis raconte connais sais savoir gagne merci bonjour salut""".split())
FRENCH = re.compile(r"\b(?:le|la|les|des|du|une|un|est|et|mon|ma|mes|moi|je|tu|ce|ca|cette|pour|dans|sur|avec|qui|que|quel|quelle|combien|pourquoi)\b")
ELISION = re.compile(r"\b(?:j|l|d|n|s|c|t|m|qu|jusqu|lorsqu|puisqu)['’](?:ai\b|as\b|a\b|est\b)?")


REAL = {"montagne", "personne", "personnes", "montagnes", "courses", "secondaire", "publique", "physicien", "formulation"}      # vrais mots, pas des fautes


@functools.lru_cache(maxsize=4096)
def meaning(word):
    """Mot du dictionnaire le plus proche : singulier, verbe conjugué ou faute de frappe. Rien si le doute est trop grand."""
    for w in (word, word[:-1] if word.endswith("s") else word):
        if w in SYNONYMS:
            return w
    if len(word) < 6 or not word.isalpha() or word in REAL:
        return ""
    close = [k for k in SYNONYMS if k[0] == word[0] and len(k) >= 5]
    for k in close:                                             # « déploie », « déployer » ; « automatise », « automatiser »
        stem = len(os.path.commonprefix((k, word)))
        if k.endswith("er") and stem >= 5 and max(len(k), len(word)) - stem <= 3:
            return k
    found = difflib.get_close_matches(word, close, 1, 0.86)
    return found[0] if found else ""


def query_words(text):
    """[(mot utile de la demande, mots cherchés dans les fiches)], sans doublon."""
    text = fold(text)
    french = bool(FRENCH.search(text))
    out = {}
    for w in re.findall(r"[a-z0-9][a-z0-9+#.-]*", ELISION.sub(" ", text)):
        w = w.strip(".-")
        if len(w) < 2 or w in STOP or w in out:
            continue
        key = meaning(w)
        terms = set() if french and {w, w[:-1]} & FALSE_FRIENDS else set(tokens(w))
        terms.update(SYNONYMS.get(key, "").split())
        if key and not (french and key in FALSE_FRIENDS):
            terms.add(key)
        if terms and not (w.isdigit()):
            out[w] = terms
    return list(out.items())


def tokens(text, expand=False):
    out = []
    for w in re.findall(r"[a-z0-9][a-z0-9+#.-]*", fold(text)):
        w = w.strip(".-")
        if len(w) < 2 or w in STOP:
            continue
        out.append(w)
        if w.endswith("s") and len(w) > 4:
            out.append(w[:-1])
        if expand and w in SYNONYMS:
            out.extend(SYNONYMS[w].split())
        for part in re.split(r"[-.]", w):
            if part and part != w and len(part) > 2 and part not in STOP:
                out.append(part)
    return out


def budget_for(num_ctx):
    """Caractères accordés aux skills selon la taille du contexte."""
    if num_ctx <= 2048:
        return 0
    if num_ctx <= 4096:
        return 1800
    if num_ctx <= 8192:
        return 6000
    return 12000


class Selector:
    def __init__(self, path, library, engine=None):
        self.path = Path(path)
        self.library = library
        self.engine = engine
        self.lock = threading.RLock()
        self.config_path = self.path / "skills_select.json"
        self.config = {"embed_model": "", "max_skills": 3, "min_score": 1.5}
        try:
            self.config.update(json.loads(self.config_path.read_text(encoding="utf-8")))
        except (OSError, ValueError, TypeError):
            pass
        self.choices = Choices(self.path)
        self.index = Index(self.path, library, engine, lambda: self.config.get("embed_model") or "")
        self._built, self._counted, self._query = {}, {}, ("", "", None)

    # ----- réglages -----
    def configure(self, data):
        with self.lock:
            if "embed_model" in data:
                m = str(data["embed_model"]).strip()
                if m and not re.fullmatch(r"[A-Za-z0-9._:/-]{1,100}", m):
                    raise ValueError("Nom de modèle d'embeddings invalide.")
                self.config["embed_model"] = m
            if "max_skills" in data:
                n = int(data["max_skills"])
                if not 0 <= n <= 6:
                    raise ValueError("Entre 0 et 6 skills par demande.")
                self.config["max_skills"] = n
            tmp = self.config_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.config, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self.config_path)
            return dict(self.config)

    # ----- « Indexer les skills et agents » -----
    def start_index(self, rebuild=False, disabled=None, download=False):
        """Lance l'indexation. Sans IA du sens installée, dit laquelle il faut ; ``download`` la télécharge puis enchaîne."""
        tags = self.engine.tags() if self.engine else []
        has = lambda m: bool(m) and (m in tags or m + ":latest" in tags)
        if not has(self.config.get("embed_model")):
            if has(MODEL):
                self.configure({"embed_model": MODEL})
            elif not download:
                return {**self.index_status(), "need": MODEL, "size": "563 Mo"}
            else:
                self.engine.ensure()
                self.engine.launch({"kind": "modele", "name": MODEL}, f"Téléchargement de {MODEL}…")
                self.index.message = "Téléchargement de l'IA du sens. L'indexation suivra toute seule."
                threading.Thread(target=self._after_download, args=(rebuild, disabled), daemon=True).start()
                return self.index_status()
        return {**self.index.start(rebuild, disabled), "choices": self.choices.status()}

    def _after_download(self, rebuild, disabled):
        while self.engine.download["active"]:
            if self.index.closed.wait(1):
                return
        try:
            if MODEL not in self.engine.tags() and MODEL + ":latest" not in self.engine.tags():
                raise ValueError("Le téléchargement ne s'est pas terminé. Appuie de nouveau sur « Indexer ».")
            self.configure({"embed_model": MODEL})
            self.index.start(rebuild, disabled)
        except Exception as exc:
            self.index.message = str(exc)[:300]

    def with_record(self, page):
        for i in page["items"]:
            i["bilan"] = self.choices.record(i["id"])
        return page

    def index_status(self):
        return {**self.index.status(), "choices": self.choices.status()}

    # ----- index par mots -----
    def _count(self, item):
        """Mots d'une fiche, comptés une seule fois tant qu'elle ne change pas."""
        key = (item["name"], item["description"], item.get("category", ""))
        row = self._counted.get(item["id"])
        if row is None or row[0] != key:
            row = self._counted[item["id"]] = (key, Counter(tokens(" ".join([key[0].replace("-", " ")] * 3 + [key[1], key[2]]))))
        return row[1]

    def _build(self, items):
        docs = {it["id"]: self._count(it) for it in items}
        where = {}
        for ident, c in docs.items():
            for term, f in c.items():
                where.setdefault(term, []).append((ident, f))
        length = {i: sum(c.values()) for i, c in docs.items()}
        return {"docs": docs, "where": where, "n": len(docs), "length": length, "avg": sum(length.values()) / max(1, len(docs)) or 1}

    def _index_for(self, kind, items):
        key = hash(tuple((i["id"], i["name"], i["description"], i.get("category", "")) for i in items))
        if self._built.get(kind, (None,))[0] != key:
            self._built[kind] = (key, self._build(items))
            if len(self._counted) > 3 * len(self.library._all()) + 100:
                self._counted.clear()
        return self._built[kind][1]

    @staticmethod
    def _bm25(index, words):
        """{identifiant: (score, part de la demande couverte, mots communs)}. Pour chaque mot, la meilleure traduction compte surtout."""
        k1, b, n = 1.4, 0.7, index["n"]
        rare = lambda term: math.log(1 + (n - len(index["where"].get(term, ())) + 0.5) / (len(index["where"].get(term, ())) + 0.5))
        scores, weight = {}, 0.0
        for word, terms in words:
            strong = word not in WEAK
            value = max((rare(t) for t in terms if t in index["where"]), default=rare("")) if strong else 0.0
            weight += value
            found = {}
            for term in terms:
                idf = rare(term)
                for ident, f in index["where"].get(term, ()):
                    s = idf * f * (k1 + 1) / (f + k1 * (1 - b + b * index["length"][ident] / index["avg"]))
                    top, rest = found.get(ident, (0.0, 0.0))
                    found[ident] = (max(top, s), rest + min(top, s))
            for ident, (top, rest) in found.items():
                row = scores.setdefault(ident, [0.0, 0.0, []])
                row[0] += top + REST * rest
                if strong and any(t in index["docs"][ident] and t not in WEAK for t in terms):
                    row[1] += value
                    row[2].append(word)
        return {i: (s, cover / (weight or 1), shared) for i, (s, cover, shared) in scores.items() if shared}

    # ----- index par le sens (facultatif) -----
    def _embed(self, texts):
        model = self.config.get("embed_model")
        if not model or not self.engine or not hasattr(self.engine, "embed"):
            return None
        try:
            return self.engine.embed(model, texts)
        except Exception:
            return None

    def _closeness(self, text, items, ranked):
        """Proximité de sens avec les fiches indexées. Les quelques meilleures fiches pas encore indexées le sont au passage."""
        model = self.config.get("embed_model")
        if not model:
            return {}
        by_id = {i["id"]: i for i in items}
        missing = [] if self.index.running else self.index.missing([by_id[i] for i, _ in ranked[:12]])
        if missing:
            vectors = self._embed([card_text(i) for i in missing])
            if not vectors or len(vectors) != len(missing):
                return {}
            self.index.put(model, missing, vectors)
            if not self.index.info["built"]:
                try:
                    self.index.save()
                except OSError:
                    pass
        elif not self.index.load():
            return {}
        if self._query[:2] != (model, text):
            q = self._embed([text[:2000]])
            if not q:
                return {}
            self._query = (model, text, q[0])
        return self.index.closeness(self._query[2], items)

    # ----- sélection -----
    @staticmethod
    def _once(rows):
        """Une seule fiche par nom et par texte : les bibliothèques publiques se recopient entre elles."""
        out, names, texts = [], set(), set()
        for r in sorted(rows, key=lambda r: -r["score"]):
            name, text = slug(r["item"]["name"]), fold(r["item"]["description"])[:160]
            if name in names or text in texts:
                continue
            names.add(name)
            texts.add(text)
            out.append(r)
        return out

    def _rank(self, text, kind, only_enabled=True, limit=10, exclude_conversation=False):
        """Lignes {item, score, facts, why}, la meilleure d'abord."""
        items = [i for i in self.library._all().values() if i["kind"] == kind and (not only_enabled or self.library.enabled(i))
                 and not (exclude_conversation and i.get("category") in ("coherence-conversation", "autonomie-atlas"))]
        if not items:
            return []
        items.sort(key=lambda i: ("user", "builtin", "lib").index(i["origin"]))
        by_id, words = {i["id"]: i for i in items}, query_words(text)
        with self.lock:
            index = self._index_for((kind, only_enabled, exclude_conversation), items)
            found = self._bm25(index, words)
        ranked = sorted(((i, r[0]) for i, r in found.items() if r[0] >= self.config["min_score"]), key=lambda r: -r[1])
        strong = [w for w, _ in words if w not in WEAK]
        if only_enabled and len(items) > CROWD:
            # Grande bibliothèque : un seul mot en commun y arrive par hasard. Il faut couvrir une vraie part de la demande.
            ranked = [r for r in ranked if found[r[0]][1] >= COVER]
        elif only_enabled:
            # v0.71.0 : un seul mot commun, perdu dans la demande et absent du nom, est un hasard (« puis », « passé », « reçoit »).
            alone = lambda i: len(found[i][2]) == 1 and found[i][1] < LONE and not next(t for w, t in words if w == found[i][2][0]) & set(tokens(by_id[i]["name"]))
            ranked = [r for r in ranked if not alone(r[0])]
        close = self._closeness(text, items, ranked) if only_enabled and strong else {}
        if len(items) > CROWD:
            ranked = [r for r in ranked if close.get(r[0], 1) >= 0.2]      # même mot, sens sans rapport
        top = ranked[0][1] if ranked else 1
        rows, place = [], {i: k for k, (i, _) in enumerate(ranked)}
        kept = [r for r in ranked if r[1] >= 0.55 * top] if only_enabled else ranked
        for ident, s in kept[:60]:
            c = close.get(ident)
            rows.append({"item": by_id[ident], "score": s if c is None or not close else 0.4 * s / top + 0.6 * max(0.0, c), "bm25": s,
                         "facts": self._facts(ident, by_id, words, found, top, place, close), "why": "Mots communs : " + ", ".join(found[ident][2][:4])})
        if close:
            if any(close.get(r["item"]["id"]) is None for r in rows):       # index incomplet : même échelle pour tous
                for r in rows:
                    r["score"] = 0.4 * r["bm25"] / top + 0.6 * max(0.0, close.get(r["item"]["id"], 0.45))
            have = {r["item"]["id"] for r in rows}
            values = list(close.values())
            mean = sum(values) / len(values)
            spread = math.sqrt(sum((v - mean) ** 2 for v in values) / len(values)) or 1
            for ident, c in sorted(close.items(), key=lambda r: -r[1])[:6]:
                if ident not in have and len(values) >= 30 and c >= SENSE and (c - mean) / spread >= 2.5:
                    rows.append({"item": by_id[ident], "score": 0.6 * c + 0.4 * found.get(ident, (0,))[0] / top, "bm25": 0,
                                 "facts": self._facts(ident, by_id, words, found, top, place, close), "why": "Proche par le sens"})
        return self._once(rows)[:limit]

    @staticmethod
    def _facts(ident, by_id, words, found, top, place, close):
        """Six mesures d'une fiche face à une demande, seules entrées du petit réseau avec les avis."""
        score, cover, _ = found.get(ident, (0.0, 0.0, []))
        name = set(tokens(by_id[ident]["name"]))
        named = sum(bool(t & name) for w, t in words if w not in WEAK) / max(1, sum(w not in WEAK for w, _ in words))
        c = close.get(ident)
        return [min(1.0, score / top) if ident in place else 0.0, cover, named, c or 0.0, float(c is not None), 1 / (1 + place[ident]) if ident in place else 0.0]

    def rank(self, text, kind, only_enabled=True, limit=10, *, exclude_conversation=False):
        return [dict(self.library.public(r["item"]), score=round(r["score"], 3), why=r["why"])
                for r in self._rank(text, kind, only_enabled, limit, exclude_conversation)]

    # ----- avis de la personne -----
    @staticmethod
    def _key(text):
        """Mots utiles d'une demande : c'est tout ce qui est gardé avec un avis."""
        return sorted({meaning(w) or w for w, _ in query_words(text) if w not in WEAK})

    def vote(self, text, ident, value):
        item = self.library._all().get(str(ident))
        if not item:
            raise ValueError("Skill ou agent introuvable.")
        words = query_words(str(text)[:5000])
        with self.lock:
            index = self._index_for((item["kind"], True, True), items) if (items := [i for i in self.library._all().values() if i["kind"] == item["kind"] and self.library.enabled(i)]) else self._build([])
            found = self._bm25(index, words)
            order = sorted(found, key=lambda i: -found[i][0])
            place = {i: k for k, i in enumerate(order) if found[i][0] >= self.config["min_score"]}
            close = self.index.closeness(self._query[2], items) if self._query[2] is not None and self._query[:2] == (self.config.get("embed_model"), text) else {}
        facts = self._facts(item["id"], {item["id"]: item}, words, found, found[order[0]][0] if order else 1, place, close)
        return self.choices.vote(self._key(text), item["id"], value, facts)

    def _sorted_by_experience(self, text, rows, opinions):
        """Retire ce que la personne a refusé pour une demande proche, puis ce que le petit réseau écarte nettement."""
        rows = [r for r in rows if opinions.get(r["item"]["id"]) is not False]
        odds = self.choices.judge(self._key(text), [(r["item"]["id"], r["facts"]) for r in rows])
        if odds:
            rows = [r for r, p in sorted(zip(rows, odds), key=lambda z: -z[1]) if p >= 0.3]
        return rows

    def select(self, text, agent="auto", max_skills=None, num_ctx=8192, history=()):
        """Renvoie (agent ou None, [skills]) avec leur corps, prêts à injecter."""
        n = self.config["max_skills"] if max_skills is None else max_skills
        from .page import wants_page
        page = wants_page(text)                                 # v0.45.0 : une page web prend le designer et son skill
        from .comprehension import about_atlas
        from .conversation import contextual_query, roles
        query = contextual_query(text, history)
        role, methods = roles(text, history) if num_ctx > 2048 else ("", [])
        own = re.sub(r"(?i)\bcette (?:fonction|application|appli)\b", " ", text) if CODE.search(fold(text)) else text
        chosen_agent, found, why = None, not about_atlas(own), {}
        page = page and not {"audit", "referencement", "seo", "accessibilite", "securite"} & {meaning(w) for w, _ in query_words(text)}   # travailler sur un site n'est pas en dessiner un
        if not found and not history:role,methods="",[]       # v0.63.0 : sur Atlas lui-même, le manuel répond, pas un skill
        opinions = {i: ok for i, ok in self.choices.opinions(self._key(query)).items() if i in self.library._all() and self.library.enabled(self.library._all()[i])}
        liked = {k: [i for i, ok in opinions.items() if ok and self.library._all()[i]["kind"] == k] for k in ("agent", "skill")}
        ranked = lambda kind, limit: self._sorted_by_experience(query, self._rank(query, kind, limit=limit, exclude_conversation=True), opinions)[:limit] if found else []
        if agent not in ("auto", "none", "", None):
            chosen_agent = self.library.get(agent)
            why[chosen_agent["id"]] = "Choisi par toi"
        elif agent == "auto":
            specialist = next((slug for pattern, slug in AUTONOMY_ROLES if re.search(r"\b(?:" + pattern + r")\b", fold(query))), None) if found and num_ctx > 2048 and not page else None
            for ident, reason in [*((i, "Ton avis sur une demande proche") for i in liked["agent"][:1]), *([("builtin:agent:design", "Page web à dessiner")] if page else []),
                                  *([("builtin:agent:" + specialist, "Spécialiste de ce sujet")] if specialist else [])]:
                if self._usable(ident, opinions):
                    chosen_agent, why[ident] = self.library.get(ident), reason
                    break
            if not chosen_agent:
                best = ranked("agent", 3)
                ident = best[0]["item"]["id"] if best else "builtin:agent:" + role if role else ""
                if ident and self._usable(ident, opinions):
                    chosen_agent, why[ident] = self.library.get(ident), best[0]["why"] if best else "Suite de la discussion"
        skills = []

        def add(ident, reason):
            if len(skills) < n and ident not in {s["id"] for s in skills} and self._usable(ident, opinions):
                skills.append(self.library.get(ident))
                why.setdefault(ident, reason)
        for ident in liked["skill"]:
            add(ident, "Ton avis sur une demande proche")
        if page:
            add("builtin:skill:belle-page-web", "Page web à dessiner")
        for s in self.library.linked(chosen_agent) if chosen_agent and n else []:
            add(s["id"], f"Skill de l'agent « {chosen_agent['name']} »")
        for name in methods[:3]:
            add("builtin:skill:" + name, "Méthode pour ce genre de demande")
        for r in ranked("skill", n + 3) if len(skills) < n else []:
            add(r["item"]["id"], r["why"])
        for it in [chosen_agent, *skills] if chosen_agent else skills:
            it["pourquoi"] = why.get(it["id"], "")
        return chosen_agent, skills

    def _usable(self, ident, opinions):
        it = self.library._all().get(ident)
        return bool(it) and self.library.enabled(it) and opinions.get(ident) is not False

    def preview(self, text, agent="auto"):
        """Ce qu'Atlas choisirait, pourquoi, et les fiches suivantes, pour corriger un mauvais choix."""
        chosen, skills = self.select(text, agent)
        used = ([chosen] if chosen else []) + skills
        have = {i["id"] for i in used}
        words = self._key(text)
        mine = {i: e["votes"][i]["ok"] for e in self.choices.data["examples"] if e["words"] == words for i in e["votes"]}
        short = lambda i, reason: {"id": i["id"], "kind": i["kind"], "name": i["name"], "description": i["description"][:300], "pourquoi": reason, "avis": mine.get(i["id"]), "bilan": self.choices.record(i["id"])}
        others = [r for k in ("agent", "skill") for r in self._rank(text, k, limit=6, exclude_conversation=True) if r["item"]["id"] not in have]
        refused = [self.library._all()[i] for i, ok in mine.items() if not ok and i in self.library._all() and i not in have and i not in {r["item"]["id"] for r in others}]
        return {"agent": short(chosen, chosen["pourquoi"]) if chosen else None, "skills": [short(s, s["pourquoi"]) for s in skills],
                "others": [short(r["item"], r["why"]) for r in others] + [short(i, "Écartée par ton avis") for i in refused]}

    def suggest_for_folder(self, folder, limit=6):
        """Analyse un dossier de projet et propose des skills et agents (activés ou non)."""
        root = Path(os.path.expanduser(str(folder))).resolve()
        if not root.is_dir():
            raise ValueError("Dossier introuvable sur ce PC.")
        names = set()
        try:
            for p in root.iterdir():
                names.add(p.name)
                if p.is_dir() and not p.name.startswith(".") and p.name not in ("node_modules", ".venv", "venv"):
                    for q in list(p.iterdir())[:200]:
                        names.add(q.name)
        except OSError as exc:
            raise ValueError(f"Lecture du dossier impossible : {exc}")
        found, terms = [], []
        for marker, words, label in MARKERS:
            if marker in names:
                found.append(label)
                terms.extend(words.split())
        # Indices dans package.json (frameworks courants)
        pkg = root / "package.json"
        if pkg.is_file():
            try:
                deps = json.loads(pkg.read_text(encoding="utf-8")[:200000])
                deps = {**deps.get("dependencies", {}), **deps.get("devDependencies", {})}
                for lib, word in (("react", "react"), ("next", "nextjs next"), ("vue", "vue"), ("svelte", "svelte"),
                                  ("phaser", "phaser game"), ("three", "threejs 3d"), ("express", "express api backend"),
                                  ("react-native", "react-native mobile"), ("expo", "expo mobile"), ("electron", "electron desktop")):
                    if lib in deps:
                        found.append(lib)
                        terms.extend(word.split())
            except (OSError, ValueError, AttributeError):
                pass
        found = list(dict.fromkeys(found))
        out = {"folder": str(root), "detected": found, "skills": [], "agents": []}
        items = self.library._all()
        seen = set()
        for ident in ALWAYS:
            if ident in items:
                it = self.library.public(items[ident])
                out["agents" if it["kind"] == "agent" else "skills"].append(dict(it, reason="Toujours utile"))
                seen.add(ident)
        if terms:
            query = " ".join(terms)
            for kind, key in (("skill", "skills"), ("agent", "agents")):
                for it in self.rank(query, kind, only_enabled=False, limit=limit):
                    if it["id"] not in seen:
                        seen.add(it["id"])
                        out[key].append(dict(it, reason="Adapté à : " + ", ".join(found[:4])))
        return out


def context_block(agent, skills, num_ctx):
    """Texte à ajouter au message système, borné par la taille du contexte."""
    budget = budget_for(num_ctx)
    if not budget or (not agent and not skills):
        return ""
    parts = []
    if agent:
        share = budget // 3 if skills else budget
        parts.append(f"RÔLE ACTIF (agent « {agent['name']} ») :\n{agent['body'][:share]}")
        budget -= min(share, len(agent["body"]))
    if skills:
        each = max(400, budget // len(skills))
        parts.append("COMPÉTENCES DISPONIBLES (skills) : applique celles qui correspondent à la demande, ignore les autres.")
        for s in skills:
            body = s["body"]
            cut = body[:each] + ("\n[… suite du skill tronquée]" if len(body) > each else "")
            parts.append(f"### Skill « {s['name']} » — {s['description'][:300]}\n{cut}")
    text = "\n\n".join(parts)
    return text[:budget_for(num_ctx) + 600]
