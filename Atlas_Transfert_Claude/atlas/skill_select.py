"""Sélection automatique des skills et de l'agent utiles à une demande (lot 2).

Le modèle local ne voit jamais toute la bibliothèque : seuls les noms et descriptions sont
indexés, et seuls les 2 ou 3 meilleurs skills (plus un agent) sont injectés dans la conversation.

Classement :
1. BM25 sur nom, description et catégorie, avec un petit dictionnaire français → anglais
   (beaucoup de skills publics sont rédigés en anglais) ;
2. si un modèle d'embeddings local est configuré (par exemple ``nomic-embed-text`` dans Ollama),
   reclassement par similarité de sens. En cas d'erreur, le classement par mots-clés suffit.
"""
import hashlib
import json
import math
import os
import re
import threading
import unicodedata
from collections import Counter
from pathlib import Path

STOP = set("""a au aux avec ce ces dans de des du elle en et eux il je la le les leur lui ma mais me même mes moi mon ne nos
notre nous on ou par pas pour qu que qui sa se ses son sur ta te tes toi ton tu un une vos votre vous est sont fait faire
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
    "nettoyer": "cleanup refactor", "architecture": "architecture design system", "api": "api rest backend",
}
# v0.63.0 : mots présents dans presque toutes les demandes ou toutes les fiches. Seuls, ils ne choisissent rien : « crée-moi trois LED »
# ne doit pas appeler un skill dont le seul point commun est « créer ».
WEAK = set("""creer cree crees create build faire fais donne donner donnes donnee donnees information informations infos info utiliser utilise utilisant utilisez
utilisateur utilisateurs demande demander demandes demandee complet complete puissant puissante modulable dedie dedies document documents fournis fourni fichier file
app application code permet generer genere fournir exemple exemples lors lorsque souhaite souhaiter details detail base fonction fonctions fonctionnalite avancee developper
tout toute pc ordinateur aide aider besoin connecte connecter liste list todo guide chose choses nouveau nouvelle new marche fonctionnement option options atlas
road rouge vert bleu jour jours nom numero data system project projet page web website frontend plus premier dernier""".split())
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

def fold(text):
    t = unicodedata.normalize("NFKD", str(text).lower())
    return "".join(c for c in t if not unicodedata.combining(c))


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
        self.vectors_path = self.path / "skills_vectors.json"
        self.vectors = None
        self._index_key = None
        self._index = None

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

    # ----- index BM25 -----
    def _build(self, items):
        docs = {}
        for it in items:
            text = " ".join([it["name"].replace("-", " ")] * 3 + [it["description"], it.get("category", "")])
            docs[it["id"]] = Counter(tokens(text))
        df = Counter()
        for c in docs.values():
            df.update(c.keys())
        avg = sum(sum(c.values()) for c in docs.values()) / max(1, len(docs))
        return {"docs": docs, "df": df, "n": len(docs), "avg": avg or 1}

    def _bm25(self, index, query_terms, ids):
        k1, b = 1.4, 0.7
        scores = {}
        n = index["n"]
        q = Counter(query_terms)
        for ident in ids:
            doc = index["docs"].get(ident)
            if not doc:
                continue
            length = sum(doc.values())
            s = 0.0
            for term, qf in q.items():
                f = doc.get(term)
                if not f:
                    continue
                idf = math.log(1 + (n - index["df"][term] + 0.5) / (index["df"][term] + 0.5))
                s += idf * f * (k1 + 1) / (f + k1 * (1 - b + b * length / index["avg"])) * min(qf, 2)
            if s > 0 and any(t in doc and t not in WEAK for t in q):
                scores[ident] = s
        return scores

    def _index_for(self, items):
        key = hashlib.sha1("|".join(sorted(i["id"] + str(len(i["description"])) for i in items)).encode()).hexdigest()
        if key != self._index_key:
            self._index, self._index_key = self._build(items), key
        return self._index

    # ----- embeddings (optionnels) -----
    def _embed(self, texts):
        model = self.config.get("embed_model")
        if not model or not self.engine or not hasattr(self.engine, "embed"):
            return None
        try:
            return self.engine.embed(model, texts)
        except Exception:
            return None

    def _rerank(self, query, ranked, items_by_id):
        if not self.config.get("embed_model") or not ranked:
            return ranked
        if self.vectors is None:
            try:
                self.vectors = json.loads(self.vectors_path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                self.vectors = {}
        model = self.config["embed_model"]
        store = self.vectors.setdefault(model, {})
        missing = []
        for ident, _ in ranked:
            it = items_by_id[ident]
            h = hashlib.sha1((it["name"] + it["description"]).encode()).hexdigest()[:16]
            if store.get(ident, {}).get("h") != h:
                missing.append((ident, h, f"{it['name']}: {it['description']}"))
        if missing:
            vecs = self._embed([m[2] for m in missing])
            if not vecs or len(vecs) != len(missing):
                return ranked
            for (ident, h, _), v in zip(missing, vecs):
                store[ident] = {"h": h, "v": [round(x, 5) for x in v]}
            try:
                self.vectors_path.write_text(json.dumps(self.vectors), encoding="utf-8")
            except OSError:
                pass
        qv = self._embed([query[:2000]])
        if not qv:
            return ranked
        qv = qv[0]
        qn = math.sqrt(sum(x * x for x in qv)) or 1
        top = max(s for _, s in ranked) or 1
        out = []
        for ident, s in ranked:
            v = store[ident]["v"]
            cos = sum(a * b for a, b in zip(qv, v)) / (qn * (math.sqrt(sum(x * x for x in v)) or 1))
            out.append((ident, 0.4 * s / top + 0.6 * max(0.0, cos)))
        out.sort(key=lambda r: -r[1])
        return out

    # ----- sélection -----
    def rank(self, text, kind, only_enabled=True, limit=10, *, exclude_conversation=False):
        items = [i for i in self.library.active(kind)] if only_enabled else \
            [self.library.public(i) for i in self.library._all().values() if i["kind"] == kind]
        if exclude_conversation:
            items = [i for i in items if i.get("category") not in ("coherence-conversation", "autonomie-atlas")]
        if not items:
            return []
        by_id = {i["id"]: i for i in items}
        with self.lock:
            index = self._index_for(items) if only_enabled else self._build(items)
            scores = self._bm25(index, tokens(text, expand=True), by_id.keys())
        ranked = sorted(scores.items(), key=lambda r: -r[1])[:max(limit, 12)]
        ranked = [r for r in ranked if r[1] >= self.config["min_score"]]
        if ranked and only_enabled:
            # Seuil relatif : on n'injecte pas un skill nettement moins pertinent que le meilleur.
            ranked = [r for r in ranked if r[1] >= 0.55 * ranked[0][1]]
        if only_enabled:
            ranked = self._rerank(text, ranked, by_id)
        return [dict(by_id[i], score=round(s, 3)) for i, s in ranked[:limit]]

    def select(self, text, agent="auto", max_skills=None, num_ctx=8192, history=()):
        """Renvoie (agent ou None, [skills]) avec leur corps, prêts à injecter."""
        n = self.config["max_skills"] if max_skills is None else max_skills
        from .page import wants_page
        page = wants_page(text)                                 # v0.45.0 : une page web prend le designer et son skill
        from .comprehension import about_atlas
        from .conversation import contextual_query, roles
        query = contextual_query(text, history)
        role, methods = roles(text, history) if num_ctx > 2048 else ("", [])
        chosen_agent, found = None, not about_atlas(text)
        if not found and not history:role,methods="",[]       # v0.63.0 : sur Atlas lui-même, le manuel répond, pas un skill
        if agent not in ("auto", "none", "", None):
            chosen_agent = self.library.get(agent)
        elif agent == "auto":
            best = [i for i in self.library.active("agent") if page and i["id"] == "builtin:agent:design"] or (self.rank(query, "agent", limit=1, exclude_conversation=True) if found else [])
            specialist = next((slug for pattern, slug in AUTONOMY_ROLES if re.search(r"\b(?:" + pattern + r")\b", fold(query))), None) if found and num_ctx > 2048 and not page else None
            ident = "builtin:agent:" + specialist if specialist else ""
            if ident and any(a["id"] == ident for a in self.library.active("agent")):
                chosen_agent = self.library.get(ident)
            elif best:
                chosen_agent = self.library.get(best[0]["id"])
            elif role:
                ident = "builtin:agent:" + role
                if any(a["id"] == ident for a in self.library.active("agent")):
                    chosen_agent = self.library.get(ident)
        skills = [self.library.get(i["id"]) for i in self.library.active("skill") if page and n and i["id"] == "builtin:skill:belle-page-web"]
        skills += [s for s in (self.library.linked(chosen_agent) if chosen_agent and n else []) if s["id"] not in {k["id"] for k in skills}][:n - len(skills)]   # puis ceux de l'agent
        have = {s["id"] for s in skills}
        active = {i["id"] for i in self.library.active("skill")}
        for name in methods[:3]:
            ident = "builtin:skill:" + name
            if len(skills) >= n: break
            if ident in active and ident not in have:
                skills.append(self.library.get(ident)); have.add(ident)
        skills += [self.library.get(s["id"]) for s in (self.rank(query, "skill", limit=n, exclude_conversation=True) if len(skills) < n and found else []) if s["id"] not in have][:n - len(skills)]
        return chosen_agent, skills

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
