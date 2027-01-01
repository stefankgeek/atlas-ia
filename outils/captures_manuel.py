"""Refait les captures du manuel intégré : python outils/captures_manuel.py [fiche ...]

Atlas est lancé dans un dossier temporaire, avec un PC, un moteur et des données fictives : aucune information
personnelle ne peut apparaître. Il faut Node.js, Playwright (Chromium) et Pillow. À relancer si un écran change.
"""
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "Atlas_Transfert_Claude"))
WIDTH = 1400                # largeur maximale d'une image enregistrée

HW = {"ram": 31.9, "ram_free": 22.4, "cores": 16, "cpu": "AMD Ryzen 7", "system": "Windows", "recommended": "qwen3:8b", "gpu_other": [],
      "gpu": [{"index": 0, "name": "NVIDIA GeForce RTX 4060", "vram": 8.0, "free": 7.1}]}
MODELS = [{"name": "qwen3:8b", "size": 5.2e9}, {"name": "qwen2.5-coder:7b", "size": 4.7e9}, {"name": "qwen3-vl:4b-instruct", "size": 3.3e9}]
LOAD = {"cpu": {"percent": 23, "threads": 16}, "ram": {"percent": 41, "used": 13.1, "total": 31.9},
        "gpus": [{"name": "NVIDIA GeForce RTX 4060", "percent": 64, "vram_used": 6.2, "vram_total": 8.0, "vram_percent": 78}]}
CARD = {"key": "cuda0", "description": "NVIDIA GeForce RTX 4060", "library": "CUDA", "filter_id": "0", "total": "8.0 GiB"}
GPU = {"config": {"device": "auto", "amd_backend": "auto", "memory_saver": False}, "devices": [CARD], "active": [CARD], "running": True,
       "loaded": [{"name": "qwen3:8b", "text": "100 % GPU"}], "amd": [], "torch_profile": "cuda"}


def check(cid, label, status, detail, repair=None):
    return {"id": cid, "label": label, "status": status, "detail": detail, "repair": repair}


CHECKS = [
    check("libs", "Modules Python (web, PDF, Word, Excel, PowerPoint, images)", "ok", "Tous présents."),
    check("ollama", "Moteur Ollama", "ok", "Démarré."),
    check("model", "IA locale", "ok", "Installées : qwen3:8b, qwen2.5-coder:7b"),
    check("vision", "IA de vision (regarder les images)", "ok", "Installée : qwen3-vl:4b-instruct"),
    check("docker", "Bac à sable Docker (exécuter et tester du code)", "attention", "Docker est absent. Réparer installe Docker Desktop.", "docker"),
    check("voice", "Dictée vocale locale (Whisper)", "ok", "faster-whisper présent : bouton micro actif."),
    check("tools", "Navigateur d'Atlas et contrôle du PC", "ok", "Modules présents. Les accès se donnent dans « Accès d'Atlas »."),
    check("archives", "7-Zip (archives RAR et 7z)", "ok", "C:\\Users\\moi\\AppData\\Local\\Atlas IA Local\\7zip\\7z.exe"),
    check("kicad", "KiCad et traceur de pistes (Atelier PCB)", "info", "Absent : pas de schéma ni de carte électronique. « Installer » l'ajoute (1 Go à télécharger, 10 Go sur le disque).", "kicad"),
    check("tailscale", "Tailscale (Atlas depuis ton téléphone)", "ok", "Installé. Connecte-toi à ton compte Tailscale pour relier ton téléphone."),
]

HF_REPO = {"id": "unsloth/Qwen3.5-9B-GGUF", "gated": False, "downloads": 3993877, "lastModified": "2026-03-02T00:00:00Z", "gguf": {"total": 9e9}, "tags": [],
           "cardData": {"license": "apache-2.0"}, "siblings": [{"rfilename": f"Qwen3.5-9B-{q}.gguf", "size": s} for q, s in (("Q4_K_M", 5.7e9), ("Q6_K", 7.5e9), ("UD-IQ2_M", 3.6e9))]}
ENGINE = [("Programme Ollama", "ok", "C:\\Users\\moi\\AppData\\Local\\Programs\\Ollama\\ollama.exe"),
          ("Moteur d'Atlas", "ok", "Il répond en 3 ms sur le port 11435, version 0.40.25."),
          ("Dossier des IA", "ok", "C:\\Users\\moi\\.ollama\\models · 219 Go libres."),
          ("Internet", "ok", "Le serveur des IA répond."), ("Journal du moteur", "ok", "Aucune erreur depuis son démarrage.")]


def essai(ident, kind, recipe, second, good, kind_of, gb, speed, **more):
    topics = lambda n: {t: [min(8, n // 6 + (i < n % 6)), 8] for i, t in enumerate(("Calcul", "Logique", "Connaissances", "Français", "Code", "Consignes"))}
    note = lambda n, s, r: {"topics": topics(n), "good": n, "asked": 48, "speed": s, "refused": r}
    return {"id": ident, "created": 1798000000, "kind": kind, "source": "qwen3:8b", "second": second, "recipe": recipe, "state": "termine", "note": "", "name": "x-" + ident,
            "before": note(39, 38.5, 1), "after": note(good, speed, 1), "verdict": {"kind": kind_of}, "gb": gb, "source_gb": 5.2, "there": True, "best": False, "adopted": False, **more}


NEURO_MODELS = [{"name": n, "gb": g, "ok": True, "why": "", "arch": "qwen3", "tensors": "a", "blocks": 36} for n, g in (("qwen3:8b", 5.2), ("hf.co/editeur/Qwen3-8B-Code-GGUF:Q6_K", 6.7))]
NEURO_ROWS = [essai("a", "melanger", "25 % de la seconde IA, arc", "hf.co/editeur/Qwen3-8B-Code-GGUF:Q6_K", 41, "equivalent", 5.2, 38.1, best=True), essai("b", "couches", "2 couches en moins", "", 31, "regression", 4.9, 40.7)]
PLACES = [{"id": i, "label": label, "path": path, "note": note, "there": bool(path), "kind": "local" if path else "", "used_gb": used, "free_gb": free} for i, label, path, note, used, free in (
    ("models", "IA d'Ollama", "D:\\IA\\modeles-ollama", "Les poids des IA. C'est le plus gros dossier.", 13.2, 640.0),
    ("originals", "IA du second moteur et fichiers d'origine", "D:\\IA", "Se change dans « Mes IA installées ».", 32.9, 640.0),
    ("training", "Entraînement et variantes d'Atlas", "C:\\Users\\moi\\AppData\\Local\\Atlas IA Local\\neuronal", "Bases d'entraînement, exercices et versions.", 8.7, 219.0),
    ("vault", "Archives et sauvegardes", "", "Se règle plus bas : disque externe ou NAS.", None, None),
    ("work", "Fichiers créés par Atlas", "C:\\Users\\moi\\Documents\\Atlas", "Documents, code et images.", None, 219.0),
    ("data", "Conversations, souvenirs, réglages et journaux", "C:\\Users\\moi\\AppData\\Local\\Atlas IA Local", "Restent sur ce PC : une base ouverte sur un NAS s'abîme à la moindre coupure.", 0.2, 219.0))]


NOW = 1798000000.0
STEPS = [("lister", {}, "14 fichiers : facture_edf.pdf, facture_box.pdf…", ""), ("lire_fichier", {"chemin": "facture_edf.pdf"}, "EDF · 12/03/2026 · 84,20 €", "facture_edf.pdf"),
         ("deplacer", {"source": "facture_edf.pdf", "destination": "2026/facture_edf.pdf"}, "Déplacé.", "2026/facture_edf.pdf"),
         ("ecrire_fichier", {"chemin": "factures.xlsx", "contenu": "Date;Fournisseur;Montant"}, "14 lignes écrites.", "factures.xlsx")]


def travail(ident, goal, state, **more):
    steps = [{"n": i, "at": NOW, "tool": t, "arguments": a, "result": r, "state": "faite", "target": x, "etape": min(i, 3), "why": ""} for i, (t, a, r, x) in enumerate(STEPS, 1)]
    return {"id": ident, "goal": goal, "folder": "D:\\Factures", "rights": ["dossier", "ecriture"], "state": state, "created": NOW, "updated": NOW, "steps": steps, "notes": [], "seen": [], "pending": None, "summary": "", "error": "",
            "plan": ["Lire chaque facture", "Ranger par année", "Faire le tableau"], "ops": [{"op": "deplace", "path": "facture_edf.pdf", "to": "2026/facture_edf.pdf"}, {"op": "cree", "path": "factures.xlsx", "backup": None, "sha": ""}],
            "verdict": None, "note": "", "source": "toi", "remarks": "", "ask_plan": True, "unattended": False, "resumes": 0, "seconds": 0, "checks": 1, "verified": True, **more}


def plugins(state):
    """Trois plugins fictifs, sans rien télécharger."""
    p = state.plus.plugins
    for ident, title, version, on, uses, fr in (("excel", "Excel", "2.6.6", True, 12, "Lit et modifie tes classeurs."), ("heure", "Heure et fuseaux horaires", "2026.12.25", True, 4, "Donne l'heure dans une autre ville."), ("home-assistant", "Home Assistant", "7.0.0", False, 0, "Commande ta maison connectée.")):
        p.data["items"][ident] = {"id": ident, "title": title, "version": version, "dir": "C:/plugins/" + ident, "plans": [], "connectors": [ident], "skills": 0, "agents": 0, "on": on, "ready": True, "uses": uses, "recent": [], "added": NOW, "origin": "catalogue", "check": "complet" if on else "", "origins": ["atlas"], "fr": fr}
        state.connectors.cfg["servers"].append({"id": ident, "name": title, "command": "x", "args": [], "env": {}, "enabled": on, "policies": {}, "plugin": ident})


def agent(state):
    """Travaux, tâches, réflexes et accès fictifs."""
    from atlas.agent import Run
    plus = state.plus
    plus.agent.config["resume"] = False
    for d in (travail("a" * 12, "Range les factures par année et fais un tableau des montants", "termine", summary="Les 14 factures sont rangées dans **2025** et **2026**. Le tableau **factures.xlsx** contient la date, le fournisseur et le montant. Total : 1 284,60 €."),
              travail("b" * 12, "Prépare la liste des garanties qui se terminent cette année", "accord", created=NOW + 60, steps=[], ops=[], plan=[],
                      pending={"id": "p1", "kind": "plan", "at": NOW, "plan": ["Lire les bons de garantie du dossier", "Garder ceux qui se terminent en 2026", "Écrire la liste dans garanties.xlsx"]})):
        plus.agent.runs[d["id"]] = Run(plus.agent, d)
    shop = {"folder": "D:\\Projets\\boutique", "rights": ["dossier", "ecriture", "commandes"], "plan": ["Trouver l'erreur", "La corriger", "Lancer les tests"]}
    code = [{"n": i, "at": NOW, "tool": t, "arguments": a, "result": r, "state": "faite", "etape": i, "why": w} for i, (t, a, r, w) in enumerate((
        ("chercher_code", {"texte": "def total"}, "panier.py:12: def total(articles):", "trouver le calcul"), ("remplacer_lignes", {"chemin": "panier.py", "debut": 13, "fin": 13}, "Modifié : panier.py", "le panier vide n'était pas prévu"),
        ("lancer_commande", {"commande": "python -m unittest"}, "Réussie (code 0), 0.4 s", "vérifier")), 1)]
    for d in (travail("c" * 12, "Corrige l'erreur quand le panier est vide", "termine", **{**shop, "created": NOW - 60}, steps=code, ops=[{"op": "modifie", "path": "panier.py", "backup": "x", "sha": ""}, {"op": "cree", "path": "test_vide.py", "backup": None, "sha": ""}],
                      summary="La page des commandes utilise maintenant le même calcul. Les **8 tests** réussissent.",
                      talk=[{"who": "atlas", "at": NOW, "text": "Un panier vide donne **0,00 €**. J'ai ajouté un test, et les 7 tests réussissent."}, {"who": "toi", "at": NOW, "text": "Maintenant, fais la même chose pour la page des commandes."},
                            {"who": "atlas", "at": NOW, "text": "La page des commandes utilise maintenant le même calcul. Les **8 tests** réussissent."}]),
              travail("d" * 12, "Ajoute un test pour les remises", "accord", **{**shop, "created": NOW - 90}, steps=code[:2], ops=[], pending={"id": "p2", "kind": "accord", "at": NOW, "tool": "lancer_commande", "label": "Lancer une commande", "key": "x",
                      "text": "Atlas veut lancer cette commande dans le dossier. Elle tourne avec tes droits sur ce PC : lis-la avant d'accepter.", "why": "vérifier le nouveau test", "arguments": {"commande": "python -m unittest test_remises"}})):
        plus.agent.runs[d["id"]] = Run(plus.agent, d)
    plus.agent.diff = lambda rid: {"files": [
        {"path": "panier.py", "from": "panier.py", "state": "modifié", "more": 3, "less": 1, "text": "@@ -10,5 +10,7 @@\n \n \n def total(articles):\n-    return max(a.prix for a in articles) + port(articles)\n+    if not articles:\n+        return 0\n+    return sum(a.prix for a in articles) + port(articles)"},
        {"path": "test_vide.py", "from": "test_vide.py", "state": "nouveau", "more": 2, "less": 0, "text": "@@ -0,0 +1,2 @@\n+def test_panier_vide():\n+    assert total([]) == 0"}]}
    plus.programme.view = lambda: {
        "version": "", "app": "", "pending": {}, "job": {"active": False, "id": "", "text": "", "error": ""}, "trial": None, "custom": {"at": NOW}, "official": True,
        "repairs": [{"id": "r1", "run": "a" * 12, "title": "TypeError : images.py, ligne 84", "at": NOW - 3600, "state": "prête", "said": "1 231 tests réussis."}],
        "copies": [{"id": "c1", "path": "C:\\Users\\moi\\Documents\\Atlas - copie de travail", "exists": True, "count": 3, "files": [], "digest": "x", "outdated": False, "screen": True, "tried": True, "block": "", "conflicts": [],
                    "tested": {"ok": True, "current": True, "text": "1 230 tests réussis.", "detail": ""}}],
        "changes": [{"id": "g1", "title": "Ajoute un bouton pour effacer le texte de ma question", "at": NOW - 86400, "files": ["atlas/static/app.js", "atlas/static/index.html"], "tests": "1 229 tests réussis.", "state": "applique", "applied": True}]}
    plus.methods.rows = [{"id": "m1", "goal": "Range les photos de vacances par mois", "good": True, "note": "Garde les noms d'origine", "path": [], "at": NOW, "words": []}]
    plus.tasks.rows = [{"id": "t1", "created": NOW, "name": "Veille solaire", "goal": "Cherche les nouveautés sur les panneaux solaires et résume-les", "kind": "semaine", "time": "08:30", "days": [0], "every": 0, "at": 0, "folder": "", "rights": ["web"], "remind": False,
                        "catch_up": True, "enabled": True, "next": NOW + 86400, "tries": 0, "late": [], "remarks": ["Cinq lignes au plus"], "history": [{"at": NOW - 600000, "run": "a" * 12}]},
                       {"id": "t2", "created": NOW, "name": "Sortir les poubelles", "goal": "Sortir les poubelles", "kind": "semaine", "time": "19:00", "days": [3], "every": 0, "at": 0, "folder": "", "rights": [], "remind": True,
                        "catch_up": False, "enabled": True, "next": NOW + 200000, "tries": 0, "late": [], "remarks": [], "history": []}]
    from atlas.routes import NEED
    routes = plus.state.routes
    routes.times = [{"at": 0, "m": "x", "f": True, "s": {"recherches": 1.2, "decision": 1.8, "lecture": 9, "ecriture": 21}} for _ in range(12)]
    for kind, state_, mine, usual in (("debut", "active", 3, 9), ("groupe", "essai", .7, 1.2)):
        routes.open(kind, "qwen3:8b", "qwen3:8b" if kind == "debut" else "", state=state_, why="Plus rapide que le chemin habituel." if state_ == "active" else "")
        list(routes.routes.values())[-1].update({"with": [mine] * (NEED if state_ == "active" else 3), "without": [usual] * (NEED if state_ == "active" else 3), "uses": 14 if state_ == "active" else 3})
    row = {"state": "travaille", "why": "", "detail": "", "guess": "", "left": "", "amount": "", "done": None, "total": None}
    plus.state.conscience.view = lambda: {"on": True, "alerts": True, "repair": True, "paused": False, "cures": [], "today": [{"name": "Relecture des fiches", "text": "terminé, après 42 minutes, 180 de plus"}],
        "works": [{**row, "name": "Index de la mémoire", "done": 1240, "total": 3100, "amount": "1240 sur 3100 textes (40 %)", "left": "25 minutes"},
                  {**row, "name": "Apprendre un site", "state": "attend", "why": "L'index de la mémoire se termine d'abord"}],
        "nets": [{"id": "duree", "what": "prévoir la durée de ses travaux", "examples": 34, "needed": 26, "state": "récolte", "weights": 0, "score": [0, 0, 0]}]}
    reflex = plus.reflexes.status
    shown = {"sujet": {"examples": 124, "needed": 12, "state": "prêt", "ready": True, "trial": 15, "score": [13, 10, 15]}, "outil": {"examples": 41, "needed": 19}, "risque": {"examples": 9, "needed": 51}}
    plus.reflexes.status = lambda: (lambda r: {**r, "tasks": [{**t, **shown.get(t["id"], {})} for t in r["tasks"]]})(reflex())
    tools = plus.tools_view
    plus.tools_view = lambda: {**tools(), "google": {"app": True, "client": "", "connected": True, "account": "moi@exemple.fr", "waiting": False, "error": "",
                                                     "services": [{"id": i, "name": n, "read": True, "write": i == "agenda"} for i, n in (("gmail", "Gmail"), ("agenda", "Agenda"), ("drive", "Drive"))]},
                               "browser": {"ready": True, "sites": ["leboncoin.fr", "sncf-connect.com"]}, "pc": {"windows": True, "ready": True, "on": True, "apps": [{"key": "notepad", "name": "Bloc-notes"}]}}
    from atlas.qr import matrix
    phone = {"on": True, "running": True, "url": "https://mon-pc.exemple.ts.net:8443/", "error": "", "installed": True, "code": None, "devices": [{"id": "1", "name": "Mon téléphone", "created": NOW, "seen": NOW}]}
    plus.phone.status = lambda: phone
    plus.phone.new_code = lambda: {**phone, "code": {"text": "00000000", "until": NOW + 9e9}, "qr": matrix("https://exemple.fr")}


def datacenter(state):
    """Quatre appareils fictifs, dont un absent."""
    from atlas.parc import MODES
    from atlas.parc.echange import TYPES
    from atlas.qr import matrix
    from atlas.parc.apprentissage import HOWS
    from atlas.parc.appareil import MODELS as SMALL
    battery = {"present": True, "percent": 86, "plugged": True, "temp": 31}

    def device(i, name, kind, cpu, cores, power, nn, ram, free, watts, what, gpus=(), live=None, net=None, **more):
        return {"id": i, "name": name, "online": what != "absent", "state": what, "blocked": "", "info": {"kind": kind, "cpu": cpu, "cores": cores, "model": "", "system": "windows" if i == "pc" else "linux", "machine": "x64" if kind == "pc" else "arm64", "gpus": list(gpus), "npus": [], "engine": True},
                "bench": {"reseau_pc": net} if net else {}, "live": {"cpu": 38, "ram": ram, "ram_free": free, "temp": 54, "gpus": list(gpus), "battery": {}, **(live or {})}, "limits": {}, "effective": {}, "watts": watts, "watts_measured": i == "pi", "power": power, "nn_power": nn, "created": NOW, **more}
    card = {"name": "NVIDIA GeForce RTX 4060", "vram": 8.0, "vram_free": 1.8, "load": 64}
    rows = [device("pc", "Ce PC", "pc", "AMD Ryzen 7", 16, 100, 185000, 31.9, 18.8, 200, "principal", [card]),
            device("fixe", "PC du salon", "pc", "Intel Core i5", 6, 41, 92000, 16.0, 11.2, 200, "prête sa mémoire", net={"latence": 0.6, "envoi": 870, "reception": 910}),
            device("tel", "Mon téléphone", "telephone", "Snapdragon 8 Gen 2", 8, 34, 61000, 11.0, 4.1, 5, "calcule", [{"name": "Adreno", "vram": 0}], {"battery": battery, "temp": None}, {"latence": 6.2, "envoi": 240, "reception": 310}),
            device("pi", "Raspberry du garage", "mini", "Cortex-A76", 4, 9, 14000, 7.8, 6.3, 6.4, "en veille", net={"latence": 0.9, "envoi": 610, "reception": 640})]
    trial = lambda i, label, w, r, first, watts, *d: {"id": i, "label": label, "devices": list(d), "ecriture": w, "lecture": r, "attente_ms": first, "watts": watts, "watts_measured": False}
    name = "qwen3-moe:30b"
    active = {"name": "llama.cpp/reparti/x", "source": name, "label": "Couches réparties avec PC du salon", "devices": ["fixe"], "ecriture": 7.9, "lecture": 96, "attente_ms": 1240, "loaded": True, "degraded": False, "gib": 17.3,
              "parts": [{"device": "", "label": "Carte de ce PC", "weights": 6100, "cache": 410}, {"device": "", "label": "Processeur de ce PC", "weights": 6900, "cache": 460}, {"device": "fixe", "label": "PC du salon", "weights": 4700, "cache": 310}]}
    work = [{"name": n, "taches": t, "exemples": e, "secondes": s} for n, t, e, s in (("Ce PC", 6, 384000, 9.2), ("Mon téléphone", 4, 230400, 14.8), ("Raspberry du garage", 4, 153600, 21.5))]
    learning = {"running": False, "message": "", "progress": 0, "error": "", "hows": HOWS, "tasks": {"inversion": "Inverser une suite de 5 chiffres", "addition": "Addition de deux nombres écrits en octets"},
                "report": {"title": "Inverser une suite de 5 chiffres", "sealed": 0.996, "verdict": "Intégré à l'usine neuronale.", "network": "octets 12, 128 puis 64, relu", "params": 22386, "seconds": 24, "work": work}}
    view = {"on": True, "running": True, "error": "", "mode": "auto", "modes": MODES, "petites": False, "devices": rows, "phones": [{"id": "9", "name": "Téléphone de Léa", "open": True, "asked": False, "seen": NOW, "url": ""}], "journal": [], "invited": "", "nodes": [], "joined": None, "speed": {"tokens_per_sec": 7.8},
            "tasks": {"rows": [{"id": "1", "kind": "reseau", "label": "Manche 2 : octets 12, 128 puis 64, relu", "state": "encours", "device": "tel", "progress": 0.6, "error": ""}], "done": []},
            "sum": {"count": 4, "power": 184, "unmeasured": 0, "ram": 66.7, "ram_free": 40.4, "vram": 8.0, "vram_free": 1.8, "watts": 411, "watts_measured": False},
            "strategy": {"running": False, "message": "", "progress": 0, "error": "", "active": active}, "learning": learning, "models": [{"name": name, "gb": 18.6}], "ai": [{"name": m[0], "gb": round(m[3] / 1e9, 1), "ram": m[5]} for m in SMALL],
            "results": {name: {"at": NOW, "rows": [trial("local", "Ce PC seul", 5.1, 88, 1390, 200), trial("couches", active["label"], 7.9, 96, 1240, 400, "fixe"), trial("experts", "Experts de 14 couches sur PC du salon", 4.2, 71, 1610, 400, "fixe")]}}}
    pcs = [{"name": "PC-salon", "ip": "100.64.0.20", "system": "Windows", "online": True, "via": "Tailscale", "state": "atlas", "version": "0.64.0", "device": "", "helps": False},
           {"name": "portable", "ip": "100.64.0.21", "system": "Linux", "online": False, "via": "Tailscale", "device": "", "helps": False}]
    bell = {"on": True, "home": False, "error": "", "tailscale": True, "incoming": None, "outgoing": None, "machines": pcs, "hours": [1, 4, 12, 24],
            "joined": {"host": "100.64.0.10", "to": "PC-bureau", "name": "PC-exemple", "running": True, "limits": {"puissance": 60, "rythme": "malin"}, "end": 0, "enabled": True, "relay": {"on": True, "active": False, "text": ""}}, "partages": []}
    kinds = [{"id": k, "nom": v[0], "aide": v[1], "prive": v[3]} for k, v in TYPES.items()]
    open_kinds = [k for k, v in TYPES.items() if not v[3]]
    choice = lambda done=True: {"donne": open_kinds if done else [], "recoit": open_kinds if done else [], "partout": [], "repondu": done}
    link = lambda i, name, active, here, got, given, left, mine, done=True: {"id": i, "nom": name, "active": active, "present": here, "fin": 0, "types": list(TYPES), "choix": choice(done), "autre": choice(),
                                                                       "recu": got, "donne": given, "quand": NOW, "texte": "", "reste": left, "ici": mine}
    view["savoir"] = bell["savoir"] = {"types": kinds, "remplacees": 2, "pytorch": True, "liens": [
        link("fixe", "PC du salon", True, True, {"reseau": 3, "page": 42}, {"reseau": 2, "page": 118, "fiche": 6}, 84, 45),
        link("atelier", "PC de l'atelier", False, False, {}, {}, 0, 0, False)]}
    bell["types"] = kinds
    old = {"versions": [{"id": 1, "titre": "Réglages de l'imprimante", "type": "Notes et projets", "de": "PC du salon", "quand": NOW}, {"id": 2, "titre": "Liste des câbles", "type": "Notes et projets", "de": "PC du salon", "quand": NOW - 86400}]}
    copies = {"libre": 219.0, "pause": False, "copies": [{"nom": "gemma3:4b", "de": "PC-SALON", "etat": "copie", "texte": "", "go": 3.3, "fait": 46.0}],
              "liens": [{"id": "s", "nom": "PC-SALON", "active": True, "present": True, "fin": 0, "partage": True, "autre": True, "texte": "", "ia": [
                  {"nom": "gemma3:4b", "go": 3.3, "ici": False, "avis": ["ok", "Tient sur ta carte graphique."]}, {"nom": "mistral-small3.2:24b", "go": 15.2, "ici": False, "avis": ["attention", "Une partie tournera sur le processeur : réponses plus lentes."]},
                  {"nom": "phi4:14b", "go": 9.1, "ici": False, "avis": ["attention", "Une partie tournera sur le processeur : réponses plus lentes."]}, {"nom": "qwen3:8b", "go": 5.2, "ici": True, "avis": ["ok", ""]}]}]}
    far = {"liens": [{"id": "s", "nom": "PC du salon", "active": True, "present": True, "fin": 0, "ici": True, "permis": True, "lieux": ["D:\\"], "logiciels": True, "texte": ""},
                     {"id": "a", "nom": "PC de l'atelier", "active": True, "present": True, "fin": 0, "ici": False, "permis": False, "lieux": [], "logiciels": False, "texte": ""}], "travaux": []}
    state.parc.get = lambda path, query: copies if path == "copies" else far if path == "travaux" else bell if path == "sonnette" else old if path == "versions" else view
    state.parc.post = lambda path, data: {"invitation": "atlas:192.168.1.20:47814:12345678:…", "command": "curl -kfsS --pinnedpubkey sha256//… https://192.168.1.20:47814/a/12345678|sh", "until": NOW + 9e9, "hosts": [], "qr": matrix("https://exemple.fr")} if path == "inviter" else view


def core(state):
    """Le noyau, avec un appareil fictif dans chaque état."""
    from atlas.noyau import LABELS, ONLINE

    def row(i, name, kind, what, cpu=None, gpu=None, ram=None, work="", progress=None, **more):
        return {"id": i, "name": name, "kind": kind, "state": what, "label": LABELS[what], "connected": what in ONLINE, "cpu": cpu, "gpu": gpu, "ram": ram, "work": work, "progress": progress, "seen": None, "via": "parc", **more}
    rows = [row("fixe", "PC du salon", "pc", "calcule", 58, 71, 46, "Prête sa mémoire à ton IA"), row("pi", "Raspberry du garage", "mini", "pret", 6, None, 19), row("tel-1", "Mon téléphone", "telephone", "pret", via="telephone", seen=NOW, atlas=0, facts=["9 cœurs", "8 Go de mémoire", "Mali-G715", "20 900 exemples par seconde", "batterie 86 %, en charge"]), row("tel-2", "Tablette", "tablette", "telecommande", via="telephone", seen=NOW),
            row("nas", "NAS du bureau", "nas", "absent"), row("ts-tablette", "tablette-salon", "telephone", "a_relier", via="tailscale", system="Android", online=True)]
    view = {"pc": {"name": "Ce PC", "cpu": 23, "ram": 41, "gpu": 64, "vram": 78, "busy": True}, "devices": rows, "last": None, "connected": 4, "computing": 1, "sharing": True,
            "work": [{"what": "Réponse en cours", "agent": "Rédacteur", "skills": ["Écrire clairement"], "model": "qwen3:8b"}]}
    state.core.view = lambda: view


def networks(state):
    """De petits réseaux fictifs dans la base évolutive : un ancien qui vient de grandir et cinq nés aujourd'hui."""
    store, now = state.evolutive.store, time.time()
    dense = lambda *dims: {"nom": "dense", "couches": [{"op": "embed_octets", "dim": 8}, {"op": "aplatir"}, *[x for d in dims for x in ({"op": "dense", "dim": d}, {"op": "activation", "f": "gelu"})]]}

    def add(domain, spec, params, score, ago, version=1, state="actif", origin="usine", parent=None, **more):
        return store.execute("INSERT INTO networks(name,domain,hash,version,spec,params,state,metrics,path,parent,origin,created) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                             (spec["nom"], domain, "x", version, json.dumps(spec), params, state, json.dumps({"test_scellé": score, "avant": None, **more}), "", parent, origin, now - ago))
    old = add("addition", dense(128, 128), 52382, .953, 6 * 86400, state="archivé")
    add("addition", dense(128, 256), 85278, .97, 2400, 2, origin="croissance : élargir", parent=old, avant=.953, neurones_ajoutés=128)
    for i, (domain, dims, params, score) in enumerate((("parenthèses", (64,), 19970, .985), ("résistances", (96,), 6760, 1.0), ("ohm", (128, 128), 53672, .146), ("inv-code-1", (128,), 22676, .976), ("hexadécimal", (64,), 7272, .083))):
        add(domain, dense(*dims), params, score, 1900 - 300 * i)
    # L'électronique de niveau 1 s'appuie sur ce que la loi d'Ohm a appris.
    joined = dense(96)
    joined["couches"].append({"op": "résiduel", "corps": [{"op": "liaison", "domaine": "ohm", "réseau": 1, "longueur": 8, "fenêtres": 1, "couches": dense(128, 128)["couches"]}, {"op": "dense", "dim": 32}, {"op": "activation", "f": "gelu"}, {"op": "dense", "dim": 96}]})
    add("inv-electronique-1", joined, 76000, .904, 240, 2, origin="croissance : relier", neurones_ajoutés=128)
    # Familles d'architectures (v0.87.0) : trois familles d'exemple, dont un croisement.
    from atlas.evolutive import adl
    from atlas.evolutive.dnge import templates
    first = templates({"length": 8, "positions": 1, "classes": 2})
    child = {**first[3], "nom": "g3-croisement", "couches": [*first[1]["couches"], *first[3]["couches"][2:]]}
    for spec, gen, score, mix in [(first[0], 0, .51, None), (first[1], 0, .62, None), (first[3], 0, .93, None), *[({**first[0], "couches": [*first[0]["couches"][:2], {"op": "dense", "dim": 64 * g}, *first[0]["couches"][3:]]}, g, .5, None) for g in (1, 3, 4, 5)], (child, 5, .97, (1, 3))]:
        store.execute("INSERT INTO archs(hash,spec,parent,generation,run,mutation,fitness,status,created) VALUES(?,?,?,?,?,?,?,?,?)",
                      (adl.digest(spec), json.dumps(spec), adl.digest(first[mix[0]]) if mix else None, gen, gen, "croisement" if mix else "largeur", json.dumps({"tâche": "parité", "validation": score, "paramètres": 9000, "durée_s": 2, **({"parent2": adl.digest(first[mix[1]])} if mix else {})}), "évaluée", now - 9000 + gen))
    state.evolutive.config["active"] = True


def neural(state):
    """Atlas Neural Live sans les disques, cartes réseau et programmes du PC qui fait les captures."""
    from atlas.neural_live import systeme
    systeme.interfaces = lambda: {"Ethernet": (0, 0, 1000)}
    systeme.connections = lambda pids: []
    systeme.disks = lambda: [{"id": "C:\\", "total": 1 << 40, "used": 805 << 30, "percent": 78.6}]
    # Une IA à experts fictive, et les échanges d'une réponse : leurs octets passent par le vrai masque.
    name = "qwen3-moe:30b"
    state.neural_live._models = lambda: {"installed": [{"name": name, "size": 18.6e9, "digest": "x"}], "loaded": {name: {"engine": "ollama", "size": 19.5e9, "vram": 6.2e9, "ctx": 8192}},
                                         "info": {name: {"layers": 48, "experts": 16, "used": 8, "width": 2048, "heads": 32, "file": ""}}}

    # Un moteur fictif qui calcule sur le processeur et sur la carte, avec les compteurs tels que Windows les donne.
    real, luid = systeme.Processes.read, "luid_0x00000000_0x0000ABCD_phys_0"
    shares = ((9999, 0, "3D", 6.0), (9999, 1, "Copy", 18.0), (9999, 2, "Compute 0", 64.0))

    def family(self, root):
        rows = real(self, root)
        return rows and [*rows, {"pid": 9999, "parent": root, "name": "ollama.exe", "ram": 9 << 30, "private": 9 << 30, "created": 1.0, "cpu": 4.2, "io": 0.0, "threads": []}]
    systeme.Processes.read = family
    state.load.detail = lambda: ([{"luid": (0, 0xABCD), "name": LOAD["gpus"][0]["name"], "total": 8 << 30}],
                                 [(f"pid_{pid}_{luid}_eng_{n}_engtype_{kind}", load) for pid, n, kind, load in shares], [(f"pid_9999_{luid}", 6.2 * 2 ** 30)])

    # Lexique, index à moitié fait et second PC : fictifs aussi.
    from atlas.neural_live import branches
    groups = {"alimentation": "tension condensateur fusible diode régulateur panne multimètre", "python": "fonction boucle fichier module erreur test", "recette": "four farine beurre cuisson", "jardin": "semis arrosage compost taille", "réseau": "port adresse routeur"}
    rows = [(head, None, len(words.split()), head == "alimentation") for head, words in groups.items()] + [(w, head, 2, False) for head, words in groups.items() for w in words.split()]
    branches.lexicon = lambda sense, limit: {"total": 1840, "rows": rows, "links": [("diode", "tension"), ("fichier", "module"), ("farine", "four"), ("erreur", "panne")]}
    done = {**state.sense.progress(), "on": True, "running": True, "state": "travail", "total": 1280, "left": 470, "done": 810, "message": ""}
    state.sense.progress = lambda: done
    linked, exchange = state.parc.exchange.linked, state.parc.exchange
    exchange.linked = lambda: [*linked(), ("chez", "PC-salon", True, True, 0)]
    card = {"cpu": 34, "ram": 58, "gpu": 71, "vram": 64, "coeurs": [31, 40, 22, 55, 28, 35, 19, 42], "travaille": True, "index": [610, 900],
            "nombres": {"fiches": 640, "lecons": 120, "documents": 140, "lexique": 930, "neurones": [160, 128, 96], "skills": {"code": 90, "ecriture": 60, "autre": 40}}}

    class Maps(dict):
        def get(self, link, default=None):
            return (time.time(), branches.clean(card)) if link == "chez" else default
    exchange.maps = Maps()

    def talk():
        from atlas.neural_live.paquets import BUS, emit
        ask = b'{"model":"qwen3-moe:30b","messages":[{"role":"user","content":"Explique les trous noirs"}],"stream":true}'
        bit = b'{"model":"qwen3-moe:30b","message":{"role":"assistant","content":" noir"},"done":false}\n'
        emit("MEM", "db:atlas", "s:memoire", "Souvenirs relus pour une réponse", None, 1840, 6)
        emit("INF", "s:moteur", "ollama", "Question envoyée au modèle", ask, len(ask), None, "envoi")
        with state.memory.connect() as c:
            notes = [r[0] for r in c.execute("SELECT id FROM notes ORDER BY id LIMIT 3")]
        skill = next(iter(state.skills._all()))
        BUS.trail(["s:interface", "skill:" + skill, "s:savoir", *(f"note:{n}" for n in notes), "s:moteur", "m:" + name])
        while True:
            BUS.path["t"] = time.time() - 8
            emit("INF", "m:" + name, "s:moteur", "Morceau de réponse", bit, len(bit), 250, "flux")
            time.sleep(1)
    threading.Thread(target=talk, daemon=True).start()


def site(ident, host, state, pages, **more):
    return {"id": ident, "url": f"https://www.{host}/", "host": host, "prefix": "", "state": state, "created": NOW, "goal": "", "max": 1000, "images": True, "summary": "", "skills": [], "gaps": [],
            "error": "", "limit": False, "pages": pages, "pictures": {"vue": 38, "a_voir": 12}, "sheets": [], "recent": [], "eta": 0, "step": "lecture", **more}


def sites():
    """Lecture de deux sites fictifs."""
    seen = [{"url": "https://www.forum-exemple.fr/sujet-12", "title": "Alimentation 12 V qui ne démarre plus", "state": "lue", "result": "apprise", "license": ""},
            {"url": "https://www.forum-exemple.fr/prive", "title": "Salon des membres", "state": "ecartee", "result": "réservée aux membres", "license": ""}]
    return {"config": {"enabled": True, "every_hours": 1, "images": True, "max_pages": 1000, "start_hour": 23, "end_hour": 7}, "running": True, "current": 2, "hours": True, "eyes": "qwen3-vl:4b-instruct",
            "message": "forum-exemple.fr : page 313, /electronique/alimentation-12v-en-panne", "sites": [
                site(2, "forum-exemple.fr", "en_cours", {"lue": 312, "rubrique": 41, "double": 26, "ecartee": 58, "a_lire": 1240}, eta=27000, recent=seen),
                site(1, "cours-exemple.fr", "terminee", {"lue": 86, "rubrique": 9, "ecartee": 4}, pictures={"vue": 61}, recent=seen[:1],
                     sheets=[{"title": "conclusion", "last": True}, *({"title": t, "last": False} for t in ("Alimentations", "Transistors", "Mesures"))],
                     summary="Le site explique comment lire un schéma, mesurer sans danger et dépanner une alimentation simple, étape par étape.",
                     skills=["Tester un pont de diodes au multimètre", "Reconnaître un condensateur usé"], gaps=["Les alimentations à découpage sont à peine abordées"])]}


def visits():
    """Apprentissage web approfondi, avec des sites fictifs."""
    recent = [{"url": "https://www.forum-exemple.fr/sujet-12", "title": "Alimentation 12 V qui ne démarre plus", "state": "lue", "result": "apprise", "license": ""},
              {"url": "https://www.forum-exemple.fr/recettes", "title": "Le coin des recettes", "state": "ecartee", "result": "hors de ton thème", "license": ""}]
    topic = "Dépanner une alimentation"
    return {**sites(), "running": True, "current": 4, "message": "forum-exemple.fr : page 8, /electronique/alimentation-12v-en-panne", "behind": False,
            "totals": {"visits": 2, "pages": 27, "pictures": 9, "sheets": 5, "waiting": 1}, "sites": [
                site(4, "forum-exemple.fr", "en_cours", {"lue": 7, "rubrique": 2, "ecartee": 5, "a_lire": 31}, topic=topic, max=10, recent=recent, pictures={"vue": 3}),
                site(3, "cours-exemple.fr", "terminee", {"lue": 20, "ecartee": 6}, topic=topic, pictures={"vue": 6}, recent=recent[:1],
                     sheets=[{"title": topic + ", conclusion", "last": True}, {"title": topic, "last": False}, {"title": topic + " (2)", "last": False}],
                     summary="Une panne d'alimentation se cherche dans l'ordre : fusible, pont de diodes, condensateur, puis régulateur.",
                     skills=["Tester un pont de diodes au multimètre"], gaps=[])]}


def progress(state):
    """« Ses progrès » : une usine neuronale qui a déjà travaillé quelques jours (données fictives)."""
    from atlas import progres
    net = lambda name, a, b, n0, n, steps, where, own=False: {"id": 1, "matière": name, "titre": name, "avant": a, "après": b, "neurones_avant": n0, "neurones": n, "étapes": steps, "né_le": NOW, "changé_le": NOW, "machine": where, "inventé": own}
    hw = {"ram": 31.9, "ram_free": 22.4, "gpu": HW["gpu"], "gpu_other": []}
    training = {"eligible": True, "base": "qwen3:8b", "reasons": [], "estimated_minutes": 74}
    steps = [("Nombres hexadécimaux : 64 neurones de plus", "gardé", "La note passe de 81 % à 95 %."), ("Exercice inventé : code, niveau 2", "créé", "Le niveau 1 est réussi à 98 %."), ("Additions : une couche de plus", "revenu en arrière", "La note baissait : l'ancien réseau reste en service.")]
    progres.view = lambda s: {"actif": True, "réseaux": [net("Nombres hexadécimaux", .08, .95, 96, 160, 3, "ce PC"), net("Additions", .88, .976, 128, 192, 4, "PC-salon, ce PC"), net("Code, inventé par Atlas, niveau 2", .91, .98, 96, 96, 1, "ce PC", True)],
                              "inventés": 4, "étapes": [{"ts": NOW, "engine": "dnge", "title": a, "verdict": b, "explanation": c} for a, b, c in steps], "réglage": None, "machines": {"réseau": .91, "règle": .84, "utilisé": True}, "mesures": 212, "à_vide": 0,
                              "compréhension": [{"semaine": w, "réponses": n, "à_côté": m, "réflexions": r, "manuel": k} for w, n, m, r, k in (("2025-12-01", 61, 9, 14, 6), ("2025-12-08", 74, 5, 19, 8))],
                              "corrections": {"total": 31, "besoin": 25, "prêt": True}, "versions": 1, "paliers": progres.levels(hw, 2, ("qwen3:8b", 5.2, "Q4_K_M"), training, 1), "ts": NOW}


def scoreboard(state):
    """« Tableau de notes » : quatre passages fictifs, sans le nom d'une vraie IA."""
    from unittest.mock import patch
    from atlas import __version__
    from atlas.tableau_questions import QUESTIONS
    board = state.tableau
    right = lambda missed: [{"n": n, "verdict": missed.get(n, "juste"), "answer": q[3] if n not in missed else "", "text": "", "seconds": 6.4, "model": "ia-exemple:8b"} for n, q in enumerate(QUESTIONS)]
    miss = lambda wrong, unsure: {**dict.fromkeys(wrong, "faux"), **dict.fromkeys(unsure, "sans")}
    old = right(miss((1, 4, 7, 9, 13, 21, 24, 27, 32, 35, 39), (28, 29)))
    new = right(miss((4, 7, 9, 24, 32), (28, 29)))
    with patch("atlas.tableau.time.time", lambda: NOW):
        board._new("atlas", "Atlas 0.68.0-exp", "atlas", "0.68.0-exp", "termine", old)
        board._new("atlas", "Atlas " + __version__, "atlas", __version__, "termine", new)
        board._new("ia-exemple:8b", "ia-exemple:8b", "locale", "", "termine", right(miss((1, 3, 4, 7, 9, 13, 24, 32, 39), (28,))))
        board._new("collé:ia d'exemple en ligne", "IA d'exemple en ligne", "collée", "", "termine", [{**x, "seconds": 0, "model": ""} for x in right(miss((13, 24), ()))])


def creations(state):
    """« Créations d'Atlas » : quelques briques fictives de chaque genre."""
    brick = lambda ident, name, about, origin, on=True, detail="", **more: {"id": ident, "nom": name, "effet": about, "origine": origin, "créé": NOW - 86400 * len(name), "allumé": on, "détail": detail, **more}
    shown = {"reseau": [brick("reseau:hex", "Nombres hexadécimaux", "Petit réseau qui convertit les nombres hexadécimaux.", "Entraîné par ce PC", detail="160 neurones, 95 % à l'examen")],
             "skill": [brick("skill:devis", "Relire un devis", "Refait les calculs d'un devis et signale les écarts.", "Écrit par Atlas à ta demande"), brick("skill:recette", "Adapter une recette", "Change les quantités selon le nombre de personnes.", "Écrit par Atlas à ta demande", False)],
             "notes": [brick("notes:forum", "forum-exemple.fr", "Relues avant de répondre quand ta question en parle.", "Pages lues sur le web", detail="312 notes", contenu=True), brick("notes:cours", "cours-exemple.fr", "Relues avant de répondre quand ta question en parle.", "Pages lues sur le web", detail="86 notes, 2 éteintes", contenu=True)],
             "souvenir": [brick("souvenir:1", "Possède une imprimante 3D", "Ajouté à ta question quand il aide à répondre.", "Retenu pendant une discussion")]}
    view = state.briques.view

    def fake():
        groups = [{**g, "erreur": "", "briques": shown.get(g["id"], [])} for g in view()["groupes"]]
        rows = [b for g in groups for b in g["briques"]]
        return {"groupes": groups, "total": len(rows), "allumées": sum(b["allumé"] is True for b in rows), "éteintes": sum(b["allumé"] is False for b in rows),
                "corbeille": [{"n": 1, "nom": "recettes-exemple.fr", "genre": "Notes et fiches", "quand": NOW}], "écartées": [{"id": "reseau:tri", "nom": "Trier une suite de lettres"}]}
    state.briques.view = fake


def server(folder):
    from atlas import engine_report, hub
    from atlas.puissance import PROFILES
    from atlas.server import AppServer, Handler, State
    state = State(folder)
    engine = state.engine
    engine.hw = HW
    engine.refresh_hardware = lambda force=False: HW
    engine.model_items = lambda: MODELS
    engine.ready = lambda: True
    engine.gpu_status = lambda: GPU
    engine.installed_ollama = lambda: MODELS
    engine.tests = lambda: {"qwen3:8b": {"ok": True, "detail": "", "speed": 38.5}, "qwen2.5-coder:7b": {"ok": True, "detail": "", "speed": 41.2}}
    qwen4 = "llama.cpp/unsloth/Qwen4-35B-A3B-GGUF:UD-IQ4_XS"
    state.llama.items = lambda *a: [{"name": qwen4, "size": 21.4e9, "disk": 32.9e9, "digest": "q", "atlas_llama": True}]
    state.llama.paths = lambda name: ["D:\\IA\\unsloth\\Qwen4-35B-A3B-GGUF\\UD-IQ4_XS\\Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf"]
    engine_report.report = lambda e: {"ok": True, "rows": [{"label": a, "status": s, "detail": d} for a, s, d in ENGINE]}
    state.installed._detail = lambda item: ("", ["completion"], "")
    state.installed._loaded = lambda: {"qwen3:8b": "100 % GPU"}
    state.load.read = lambda: LOAD
    core(state)
    networks(state)
    neural(state)
    progress(state)
    creations(state)
    scoreboard(state)
    hub.disk_free = lambda path: 219.0
    hub.Hub.refresh_selection = lambda self: None
    hub.fetch = lambda url, **_: HF_REPO if "blobs=true" in url else [] if "author=unsloth" not in url else [HF_REPO, {**HF_REPO, "id": "unsloth/Qwen3.5-4B-GGUF", "downloads": 2235915, "gguf": {"total": 4.2e9}}]
    hub.write(folder, hub.UPDATES, {"at": 1798000000, "rows": [{"name": "qwen2.5-coder:7b", "digest": "", "kind": "version", "gb": 4.7, "key": "maj:qwen2.5-coder:7b:1"}]})
    state.downloads.view = lambda: {"folder": "C:\\Users\\moi\\Downloads", "default": "C:\\Users\\moi\\Downloads", "compress": True, "ask": True, "format": ".7z", "formats": [".7z", ".zip", ".rar"], "winzip": False}
    state.files.listing = lambda folder=None: {"workspace": "C:\\Users\\moi\\Documents\\Atlas", "files": [
        {"name": n, "size": s, "modified": NOW} for n, s in (("budget.xlsx", 18400), ("lettre au syndic.docx", 32100), ("rapport.pdf", 214000))]}
    state.protection.stop.set()
    state.fluidity.idle, state.fluidity.screen = lambda: 3, lambda: False       # quelqu'un se sert du PC
    power = state.power.view
    state.power.view = lambda: {**(v := power()), "config": {**v["config"], **PROFILES["equilibre"], "profile": "equilibre", "learning": {"web": {"idle": True, "intensity": 50}, "site": {"idle": True, "intensity": 100}},
                                                             "schedule": {"on": True, "start_hour": 22, "end_hour": 7, "profile": "puissant"}}, "source": "equilibre", "measured": True, "ready": {"web": True, "site": True},
                                "works": [{"name": "Apprendre un site", "detail": "forum-exemple.fr : page 313, /electronique/alimentation-12v-en-panne"}]}
    state.protection.sensors = type("S", (), {"read": lambda _: {"gpu_c": 64.0, "cpu_c": None, "ram_gb": 18.8}})()
    state.storage.view = lambda: {"places": PLACES, "job": {"active": False, "text": "", "progress": 0}, "missing": "", "old": None, "fast": []}
    lab = state.neurolab.view
    state.neurolab.view = lambda: {**lab(), "models": NEURO_MODELS, "rows": NEURO_ROWS, "possible": True}
    # Atelier PCB : un circuit modèle fabriqué pour de vrai par outils/pcb_essai.py (KiCad n'est pas sur ce PC).
    state.pcb.kicad = lambda fresh=False: {"version": "10.0", "app": "", "cli": "", "python": "", "share": "", "ngspice": ""}
    type(state.pcb.router).ready = True
    shop_view, sold = state.pcb.catalogue.view, [
        {"code": code, "nom": name, "boitier": body, "marque": brand, "famille": "", "texte": about, "notice": "https://jlcpcb.com/x", "lien": "https://jlcpcb.com/partdetail/" + code, "stock": stock, "prix": price, "paliers": f"1-:{price}", "base": 0, "vu": 0, "va": True}
        for code, name, body, brand, about, stock, price in (("C92489", "BME280", "LGA-8(2.5x2.5)", "Bosch Sensortec", "-40℃~+85℃ 0%RH~100%RH 1.71V~3.6V 16bit I2C、SPI ±0.5℃ ±3%RH", 10703, 8.048),
                                                             ("C46749", "NE555P", "DIP-8", "Texas Instruments", "0℃~+70℃ 100kHz 10mA 4.5V~16V", 38148, 0.2669), ("C2903232", "MF1/4W-10K±1%-ST52", "traversant,D2.7xL6.2mm", "", "10kΩ", 174357, 0.0094),
                                                             ("C88726", "50YXF10MEFC5X11", "traversant,D5xL11mm", "", "10uF", 284224, 0.0512), ("C254085", "CC1H104MC1FD3F6C10MF", "traversant,P=5.08mm", "", "100nF", 262864, 0.0261),
                                                             ("C263209", "CC3A103MC1IEF48C30MF", "traversant,P=5.08mm", "", "10nF", 21000, 0.0392))]
    state.pcb.catalogue.view = lambda: {**shop_view(), "pret": True, "total": 611631, "date": 1798264538}
    state.pcb.catalogue.search = lambda text, limit=20, strict=False: [r for r in sold if r["code"] == text or text.split()[0] in (r["texte"], r["nom"], r["nom"][:-1])]
    state.pcb.parts = lambda text: {"total": 21870, "resultats": [
        {"type": f"kicad:{family}:{name}", "nom": name, "famille": family.replace("_", " "), "texte": about, "broches": 8, "notice": f"https://www.bosch-sensortec.com/{name.lower()}", "empreinte": "LGA-8", "lettre": "U"} for family, name, about in (
            ("Sensor", "BME280", "3-in-1 sensor, humidity, pressure, temperature, I2C and SPI interface, 1.71-3.6V, LGA-8"), ("Sensor_Pressure", "BMP280", "Absolute Barometric Pressure Sensor, LGA-8"))]}
    with zipfile.ZipFile(Path(__file__).with_name("captures_pcb.zip")) as z:
        z.extractall(state.pcb.root / json.loads(z.read("circuit.json"))["id"])
    # Le même atelier avec un vrai programme Arduino, déjà traduit et essayé dans l'écran d'Atlas.
    lamp = json.loads(Path(__file__).with_name("captures_programme.json").read_text(encoding="utf-8"))
    (state.pcb.root / lamp["id"]).mkdir(parents=True, exist_ok=True)
    (state.pcb.root / lamp["id"] / "circuit.json").write_text(json.dumps({**lamp, "modifie": 1}), encoding="utf-8")
    type(state.pcb.tools["avr"]).ready = True
    state.originals.view = lambda: {"folder": "D:\\IA", "auto": True, "job": {"active": False, "text": "", "progress": 0}, "files": {}}
    state.speech.config = {"engine": "qwen", "voice": "claire"}      # une belle voix installée

    def diagnose():
        state.setup.last = CHECKS
        return CHECKS
    state.setup.diagnose = diagnose
    agent(state)
    plugins(state)
    datacenter(state)
    state.sites.status = sites
    explorer = state.explorer.status
    state.explorer.status = lambda: {**explorer(), "trips": [{"id": 1, "topic": "Régler la carburation d'une tondeuse", "state": "terminee", "created": NOW, "why": "", "queries": ["régler carburateur tondeuse", "vis de richesse ralenti tondeuse"],
        "summary": "On règle à chaud : la vis de richesse d'abord, le ralenti ensuite.", "questions": [], "error": "",
        "made": {"fiche": {"etat": "ecrite", "points": 9, "sources": 4, "confirmes": 6, "retires": 2}, "skill": {"etat": "active", "nom": "savoir-regler-la-carburation-d-une-tondeuse"}},
        "pages": [{"url": f"https://{h}/", "title": t, "result": "note gardée", "license": ""} for h, t in (("atelier-exemple.fr", "Régler le carburateur d'une tondeuse"), ("jardin-exemple.org", "Tondeuse qui cale : les réglages"), ("moteur-exemple.net", "Vis de richesse et vis de ralenti"), ("motoculture-exemple.fr", "Le carburateur expliqué"))]}]}
    state.topics.status = visits
    # Relecture des fiches : avis fictifs, relecture en pause.
    state.reviewer.closing.set()
    words = (("conseillee", "Aide à bien faire ce travail.", "Étapes claires et faciles à suivre."), ("verifier", "Aide à préparer ce travail.", "Demande un outil qui n'est peut-être pas installé."),
             ("deconseillee", "Donne quelques conseils généraux.", "Trop vague pour guider une IA."))
    for i, card in enumerate(state.skills._matching("skill", "", "all")[:3]):
        state.reviewer.reviews[card["mark"]] = {"avis": words[i][0], "resume": words[i][1], "raison": words[i][2], "alertes": [], "partiel": False, "ia": "qwen3:8b", "date": NOW}
    state.reviewer.todo, state.reviewer.done, state.reviewer.paused = {str(i): False for i in range(152)}, 48, True
    # Erreurs corrigées : deux fiches fictives, l'une déjà révisée.
    state.mistakes.closing.set()
    done = state.mistakes.learn("Quelle est la tension d'alimentation d'un ESP32 ?", "c'est 3,3 V, pas 5 V", "Un ESP32 s'alimente en 5 V.")
    state.mistakes.learn("Quelle est la capitale de l'Australie ?", "Canberra, pas Sydney", "Sydney.")
    with state.memory.connect() as c:
        c.execute("UPDATE mistakes SET result='fiche',answer='Un ESP32 s''alimente en 3,3 V.',tries=2,step=2,used=3,tried=?,due=? WHERE key=?", (NOW, time.time() + 3 * 86400, done))
    state.memory.add_note("Conventions de mes projets Python", "Noms de variables en français.")
    # Relecture de la mémoire : avis fictifs.
    for title, kind, avis, about, why in (("Savoir-faire atelier-exemple.fr : Régler un carburateur", "savoir-faire", "bonne", "Réglage d'un carburateur de tondeuse.", "Étapes claires et cohérentes."),
                                          ("Web : Accueil de la boutique", "web automatique", "hors_sujet", "Menu d'un site marchand.", "Que des liens et un avis de cookies."), ("Notices/chaudiere.pdf", "document", "", "", "")):
        ident = state.memory.add_note(title, about or "Notice de la chaudière.", kind)
        if avis:
            state.reviewer.notes.store(state.reviewer.notes.get(f"note:0:{ident}"), set(), {"avis": avis, "resume": about, "raison": why, "alertes": [], "partiel": False, "ia": "qwen3:8b"}, NOW)
    state.personal.add("Je préfère des exemples courts")
    project = state.projects.create({"name": "Mon jeu vidéo", "description": "Un jeu de plateforme en pixel art."})
    state.projects.update(project["id"], {"memory": "Moteur choisi : Unity. Style : pixel art."})
    for kind, text in (("atlas", "Atlas démarre."), ("ia", "Le moteur local est démarré."), ("memoire", "PC : mémoire vive 13,1 / 31,9 Go, carte graphique 1,0 / 8,0 Go, processeur 9 %."),
                       ("question", "Question reçue (64 caractères)."), ("question", "Génération par le modèle local…"),
                       ("memoire", "qwen3:8b chargé en mémoire : 5,2 Go sur la carte graphique, 0,0 Go en mémoire vive."), ("ia", "qwen3:8b a écrit 412 tokens, 38,5 par seconde."),
                       ("question", "Réponse envoyée en 12 s."), ("souvenir", "1 souvenir personnel enregistré (2 en tout)."), ("apprentissage", "Professeur : séance en cours."),
                       ("memoire", "qwen3:8b retiré de la mémoire : la place est libérée.")):
        state.activity.say(kind, text)
    # Accès au PC (v0.76.0) : deux disques et un NAS fictifs.
    tools = state.plus.tools_view
    state.plus.tools_view = lambda: {**tools(), "pc": {"windows": True, "ready": True, "on": True, "all": False, "eyes": True, "seer": "qwen3-vl:4b-instruct", "apps": [{"key": "notepad", "name": "Bloc-notes", "game": False}, {"key": "paint", "name": "Paint", "game": False}, {"key": "monjeu", "name": "Mon jeu", "game": True}]}}
    access = state.plus.access_view
    guards = state.access.view()["protections"]
    row = lambda name, folder, why="": {"from": name, "to": f"{folder}/{name}", "why": why}
    state.plus.access_view = lambda: {**access(), "on": True, "protections": guards, "drives": [{"path": "C:\\", "name": "Disque C:", "kind": "local", "free": 219 * 1024 ** 3, "total": 953 * 1024 ** 3}, {"path": "D:\\", "name": "Disque D:", "kind": "local", "free": 640 * 1024 ** 3, "total": 1863 * 1024 ** 3}],
        "places": [{"path": "D:\\", "learn": True, "there": True}, {"path": "\\\\NAS\\Documents", "learn": True, "there": True}],
        "learner": {"state": "travail", "text": "Lecture des documents", "current": "Contrat chaudière.pdf", "config": {"code": False, "images": False, "fiches": True, "max": 5000}, "learned": 1240, "skipped": 86, "left": 2310, "total": 3636, "done": 1326, "sheets": 0, "sheets_left": 0,
                    "why": [{"motif": "semble contenir un mot de passe ou une clé", "count": 4}], "files": [{"path": "D:\\Divers\\comptes.txt", "motif": "semble contenir un mot de passe ou une clé"}], "eta": None},
        "sorter": {"running": False, "message": "", "error": "", "plan": {"id": "demo", "folder": "D:\\Téléchargements", "state": "propose", "result": "", "deep": False, "undo": 0,
                   "rows": [row("edf_mars.pdf", "Factures/2024"), row("edf_avril.pdf", "Factures/2024"), row("plage.jpg", "Photos"), row("plage (1).jpg", "Doublons à vérifier", "Même contenu que plage.jpg")]}}}
    for who, ident, action, what, result in (("travail", "a", "lire_fichier", "Factures/edf_mars.pdf", "faite"), ("rangement", "b", "deplacer", "edf_mars.pdf vers Factures/2024/edf_mars.pdf", "faite"), ("travail", "a", "supprimer", "vieux.txt", "refusee")):
        state.plus.journal.add(who, ident, action, what, result)
    # Variantes d'un skill (v0.87.0)
    body = "1. Lis tout le devis.\n2. Refais chaque calcul.\n3. Liste les erreurs."
    state.skills.save({"kind": "skill", "name": "relecture-de-devis", "description": "Relit un devis et signale les erreurs.", "body": body})
    for text, score, hidden, tried in ((body, .55, .5, 2), (body + "\n4. Contrôle le taux de TVA.", .7, .5, 1), (body + "\n4. Contrôle la TVA, les remises et la date.", .9, .75, 0)):
        v = state.evolver.variants.add("relecture-de-devis", "Relit un devis et signale les erreurs.", text, {"score": score, "details": []}, "exemple")
        state.evolver.variants.graded("relecture-de-devis", {v["id"]: hidden})
        for _ in range(tried):
            state.evolver.variants.tried("relecture-de-devis", v["id"])
    # Mes ajouts (v0.89.0)
    from atlas.ajouts import SAMPLE, mark
    for i, (name, about, kind) in enumerate((("Minuteur", "Compte à rebours avec trois durées et un son à la fin.", "pret"), ("Liste de courses", "Articles à cocher, gardés d'une fois sur l'autre.", ""))):
        page = SAMPLE.replace("Compteur</title><!-- Compte des objets, un par un ou par paquets.", f"{name}</title><!-- {about}")
        row = {"id": f"{i:012x}", "goal": about, "ask": "", "name": name, "about": about, "created": time.time() - i * 86400, "tries": 1, "installed": not kind, "on": not kind, "digest": mark(page), "model": "", "state": kind, "said": "Essai réussi. À toi de l'essayer." if kind else ""}
        state.plus.ajouts.rows[row["id"]] = row
        state.plus.ajouts._write(row, "brouillon.html" if kind else "page.html", page)
        state.plus.ajouts._save(row)
    # Journaux (v0.86.0) : des erreurs d'exemple, d'âges différents.
    j = state.journaux
    for ago, kind, title, why, detail in ((4 * 86400, "travail", "Téléchargement n'a pas abouti", "La connexion a été coupée.", ""), (7200, "fige", "La fenêtre d'Atlas ne répond plus depuis 15 secondes", "La 3D était ouverte, en qualité « Maximale ».", ""),
                                          (600, "interne", "Plugins : OSError", "Windows a signalé un problème de fichier, de disque ou de réseau.", "lecture impossible (plugins.py:210)")):
        j.clock = lambda ago=ago: time.time() - ago
        j.add(kind, title, why, detail)
    j.clock = time.time
    view = state.activity.view
    state.activity.view = lambda after=0: {**view(after), "window": {"available": True, "open": False, "at_start": True}}
    http = AppServer(("127.0.0.1", 0), Handler)
    http.state = state
    threading.Thread(target=http.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{http.server_port}/"


def main():
    from PIL import Image
    from atlas.manual import IMAGES, manual
    sheets = [s for s in manual().sheets.values() if s["montre"] and (not sys.argv[1:] or s["id"] in sys.argv[1:])]
    IMAGES.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        home, shots = Path(tmp) / "moi", Path(tmp) / "captures"
        home.mkdir()
        shots.mkdir()
        os.environ.update(HOME=str(home), USERPROFILE=str(home), LOCALAPPDATA=str(home / "AppData"))
        url = server(home / "donnees")
        (Path(tmp) / "fiches.json").write_text(json.dumps(sheets), encoding="utf-8")
        code = subprocess.run(["node", str(Path(__file__).with_name("captures_manuel.js")), url, str(Path(tmp) / "fiches.json"), str(shots)]).returncode
        for s in sheets:
            source = shots / f"{s['id']}.png"
            if source.is_file():
                image = Image.open(io.BytesIO(source.read_bytes())).convert("RGB")
                if image.width > WIDTH:
                    image = image.resize((WIDTH, round(image.height * WIDTH / image.width)), Image.LANCZOS)
                image.save(IMAGES / f"{s['id']}.webp", quality=72, method=6)
        sys.stdout.flush()
        os._exit(code)          # sans attendre les tâches de fond du serveur d'essai


if __name__ == "__main__":
    main()
