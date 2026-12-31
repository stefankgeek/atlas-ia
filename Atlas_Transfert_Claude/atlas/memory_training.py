"""v0.10.0 : transformer la mémoire locale d'Atlas en jeu d'entraînement LoRA.

Avant cette version, seules les « corrections approuvées » pouvaient entraîner les poids. Ici, l'utilisateur
choisit aussi ses souvenirs personnels, ses notes, ses documents, et s'il le veut les extraits web et les
expériences de projets. Chaque élément devient une ou plusieurs paires question/réponse :

- souvenir : « Que sais-tu de moi à propos de … ? » → le souvenir ; plus une question de synthèse ;
- note, document, extrait web, projet : « Que contient ma note « titre » (partie i/n) ? » → le passage ;
- direction d'Atlas (v0.13.0) : mission, règles et objectifs choisis par l'utilisateur ;
- correction approuvée : la paire telle quelle (prioritaire) ;
- leçon d'une IA en ligne (v0.11.0) : la paire telle quelle, si la question se comprend seule.

Garde-fous : aucun texte qui ressemble à un secret (mot de passe, clé, carte, IBAN…), questions du jeu de
régression interdites, doublons retirés, séparation entraînement/validation stable (hachage de la question),
au plus 256 + 64 exemples (réglable jusqu'à 2 000 depuis la v0.16.0), questions d'examen jamais incluses. Les extraits web et les projets sont décochés par défaut (contenus non vérifiés).
Le coffre-fort (vault) n'est jamais lu : il n'est pas dans la base de notes.
"""
import hashlib
import json
import re

from .experience import BENCH_HASHES, MIN_TRAIN, MIN_VALID, digest_question, exam_keys, split_for, valid_pair
from .memory import PENDING
from .personal import SECRET

MAX_TRAIN = 256
MAX_VALID = 64
PASSAGE = 1400

# Ordre = priorité quand le plafond est atteint.
SOURCES = {
    "direction": {"label": "Direction d'Atlas (mission, règles, objectifs)", "default": True},
    "corrections": {"label": "Corrections approuvées", "default": True},
    "lecons": {"label": "Leçons des IA en ligne", "default": True},
    "souvenirs": {"label": "Souvenirs personnels", "default": True},
    "notes": {"label": "Notes", "default": True},
    "documents": {"label": "Documents importés", "default": True},
    "projets": {"label": "Expériences de projets", "default": False},
    "web_libre": {"label": "Pages sous licence libre lues par l'explorateur", "default": True},
    "web": {"label": "Extraits web (non vérifiés)", "default": False},
}
KIND_SOURCE = {"document": "documents", "web automatique": "web", "savoir-faire": "web", "experience projet": "projets",
               PENDING: None,                 # v0.80.0 : une fiche non vérifiée n'entraîne rien
               "erreur corrigée": None,       # v0.69.0 : seulement après « C'est vérifié », par la table experience
               "correction approuvée": None,  # les corrections viennent de la table experience
               "leçon en ligne": None}        # v0.11.0 : les leçons viennent de la table lessons
STOP = set("le la les un une des de du d l à au aux et ou en sur pour par avec dans que qui il elle est sont a ont "
           "son sa ses leur leurs ce cet cette ces utilisateur l'utilisateur ne pas plus très aussi".split())


def default_selection():
    return {"sources": {k: v["default"] for k, v in SOURCES.items()}, "exclude_notes": [], "exclude_facts": []}


def clean_selection(data):
    """Valide une sélection venant de l'interface ; ignore les clés inconnues."""
    base = default_selection()
    data = data if isinstance(data, dict) else {}
    src = data.get("sources") if isinstance(data.get("sources"), dict) else {}
    for k in SOURCES:
        if k in src:
            base["sources"][k] = src[k] is True
    for key in ("exclude_notes", "exclude_facts"):
        values = data.get(key) if isinstance(data.get(key), list) else []
        base[key] = sorted({int(x) for x in values if isinstance(x, (int, str)) and str(x).isdigit()})[:5000]
    return base


def note_source(kind):
    return KIND_SOURCE.get(kind, "notes")


def passages(text, size=PASSAGE):
    text = str(text).strip()
    if not text:
        return []
    out, start = [], 0
    while start < len(text):
        end = min(len(text), start + size)
        if end < len(text):
            cut = max(text.rfind("\n", start + size // 2, end), text.rfind(". ", start + size // 2, end))
            if cut > start:
                end = cut + 1
        part = text[start:end].strip()
        if part:
            out.append(part)
        start = end
    return out


def keywords(fact, n=6):
    words = [w for w in re.findall(r"[\wÀ-ÿ'’-]+", fact) if w.lower().strip("'’") not in STOP and len(w) > 2]
    return " ".join(words[:n]) or fact[:60]


def secret(text):
    return bool(SECRET.search(text))


def _items(memory, selection):
    """Éléments candidats : (source, ref, titre, [(question, réponse)]), dans l'ordre de priorité."""
    items = []
    with memory.connect() as c:
        tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        goals = set()
        if "direction" in tables:
            from .direction import current, objective_words, training_pairs
            d = current(c)
            goals = objective_words(d)
            for i, (question, answer) in enumerate(training_pairs(d), 1):
                items.append(("direction", i, question, [(question, answer)]))
        if "experience" in tables:
            for r in c.execute("SELECT key,question,answer,updated FROM experience ORDER BY updated DESC"):
                items.append(("corrections", r["key"], r["question"][:120], [(r["question"], r["answer"])]))
        if "lessons" in tables:
            from .lessons import training_rows
            from .direction import words
            # Les leçons proches des objectifs passent en premier (tri stable).
            for note, question, answer in sorted(training_rows(c), key=lambda r: -len(goals & words(r[1]))):
                items.append(("lecons", note, question[:120], [(question, answer)]))
        if "personal_facts" in tables:
            facts = [dict(r) for r in c.execute("SELECT id,text FROM personal_facts WHERE off=0 ORDER BY updated DESC, id DESC")]
            kept = [f for f in facts if f["id"] not in selection["exclude_facts"]]
            for f in facts:
                items.append(("souvenirs", f["id"], f["text"][:120],
                              [(f"Que sais-tu de moi à propos de « {keywords(f['text'])} » ?", f["text"])]))
            if len(kept) >= 3:
                summary = "\n".join("- " + f["text"] for f in kept[:40])[:6000]
                items.append(("souvenirs", 0, "Synthèse de tes souvenirs", [("Que sais-tu de moi ?", summary)]))
        free = set()
        if "explorer_visits" in tables and "learned" in tables:
            # v0.14.0 : licence libre déclarée par la page elle-même (CC BY, CC BY-SA, domaine public).
            free = {r[0] for r in c.execute("SELECT l.note FROM learned l JOIN explorer_visits v ON v.url=l.url WHERE v.license<>''")}
        if "site_pages" in tables:             # v0.37.0 : pages d'un site appris, avec la même règle
            free |= {r[0] for r in c.execute("SELECT note FROM site_pages WHERE license<>'' AND note IS NOT NULL")}
        for r in c.execute("SELECT id,title,text,kind FROM notes WHERE off=0 ORDER BY updated DESC"):
            src = note_source(r["kind"])
            if src == "web" and r["id"] in free:
                src = "web_libre"
            if src is None:
                continue
            parts = passages(r["text"])
            title = r["title"].strip()[:150]
            label = {"documents": "mon document", "web": "ce que tu as appris de la page", "web_libre": "ce que tu as appris de la page", "projets": "l'expérience de projet"}.get(src, "ma note")
            pairs = [(f"Que contient {label} « {title} »" + (f" (partie {i}/{len(parts)})" if len(parts) > 1 else "") + " ?", p)
                     for i, p in enumerate(parts, 1)]
            items.append((src, r["id"], title, pairs))
    return items


def valid_limit(limit):
    return max(MAX_VALID, limit // 4)


def build(memory, selection=None, limit=MAX_TRAIN):
    """Jeu prêt pour l'entraînement : {"train","valid","digest","counts","excluded"}."""
    selection = clean_selection(selection) if selection is not None else default_selection()
    sel = selection["sources"]
    reserved = exam_keys(memory)
    rows, seen, excluded = [], set(), {"secret": 0, "invalid": 0, "duplicate": 0, "user": 0, "cap": 0}
    counts = {k: 0 for k in SOURCES}
    for src, ref, _title, pairs in _items(memory, selection):
        if not sel.get(src):
            continue
        if (src == "souvenirs" and ref and ref in selection["exclude_facts"]) or (
                src not in ("corrections", "souvenirs", "direction") and ref in selection["exclude_notes"]):
            excluded["user"] += len(pairs)
            continue
        for q, a in pairs:
            if secret(q) or secret(a):
                excluded["secret"] += 1
                continue
            try:
                q, a = valid_pair(q, a[:6000])
            except ValueError:
                excluded["invalid"] += 1
                continue
            key = digest_question(q)
            if key in seen or key in BENCH_HASHES or key in reserved:
                excluded["duplicate"] += 1
                continue
            seen.add(key)
            rows.append({"key": key, "question": q, "answer": a, "split": split_for(q), "origin": src})
    train = [r for r in rows if r["split"] == "train"]
    valid = [r for r in rows if r["split"] == "valid"]
    # Petit jeu : complète la validation de façon déterministe pour atteindre le minimum.
    if len(valid) < MIN_VALID and len(rows) >= MIN_TRAIN + MIN_VALID:
        move = sorted(train, key=lambda r: r["key"])[:MIN_VALID - len(valid)]
        keys = {r["key"] for r in move}
        for r in move:
            r["split"] = "valid"
        train = [r for r in train if r["key"] not in keys]
        valid += move
    excluded["cap"] = max(0, len(train) - limit) + max(0, len(valid) - valid_limit(limit))
    train, valid = train[:limit], valid[:valid_limit(limit)]
    for r in train + valid:
        counts[r["origin"]] += 1
    serial = json.dumps([(r["key"], r["answer"]) for r in sorted(train + valid, key=lambda r: r["key"])],
                        ensure_ascii=False, separators=(",", ":"))
    return {"train": train, "valid": valid, "digest": hashlib.sha256(("memoire:" + serial).encode()).hexdigest(),
            "counts": counts, "excluded": excluded,
            "ready": len(train) >= MIN_TRAIN and len(valid) >= MIN_VALID}


def preview(memory, selection=None, limit=MAX_TRAIN):
    """Ce que l'utilisateur voit avant de lancer : titres seulement, jamais le texte complet."""
    selection = clean_selection(selection) if selection is not None else default_selection()
    data = build(memory, selection, limit)
    items = []
    for src, ref, title, pairs in _items(memory, selection):
        if src in ("corrections", "direction") or (src == "souvenirs" and not ref):
            continue
        off = ref in (selection["exclude_facts"] if src == "souvenirs" else selection["exclude_notes"])
        items.append({"source": src, "id": ref, "title": title, "examples": len(pairs), "excluded": off})
        if len(items) >= 400:
            break
    total = len(data["train"]) + len(data["valid"])
    reasons = [] if data["ready"] else [
        f"Il faut au moins {MIN_TRAIN} exemples d'entraînement et {MIN_VALID} de validation "
        f"(actuellement {len(data['train'])} et {len(data['valid'])}). Ajoute des notes ou des souvenirs, ou coche d'autres sources."]
    return {"selection": selection, "sources": {k: {**v, "enabled": selection["sources"][k], "examples": data["counts"][k]}
                                                 for k, v in SOURCES.items()},
            "items": items, "train": len(data["train"]), "valid": len(data["valid"]), "total": total,
            "excluded": data["excluded"], "ready": data["ready"], "reasons": reasons, "digest": data["digest"]}
