"""« Créations d'Atlas » (v0.63.0) : tout ce qu'Atlas a créé lui-même, en briques que l'on éteint, rallume ou supprime.

Une source par genre de brique, toujours avec les mêmes fonctions :
- ``rows()`` : les briques visibles {id, nom, créé, origine, effet, allumé (True, False, ou None sans interrupteur), détail} ;
- ``needs(clé)`` : phrases sur ce qui dépend de cette brique, montrées avant de supprimer ;
- ``set(clé, on)`` : éteindre la retire vraiment du fonctionnement, et Atlas ne la recrée pas ;
- ``trash(clé)`` : la met de côté et rend de quoi la reprendre ; ``restore(clé, gardé)`` la reprend ; ``purge(clé, gardé)`` l'efface pour de bon ;
- ``trashed(clé, gardé)`` : est-elle encore dans la corbeille ? (elle a pu être reprise depuis un autre écran).

Les documents, discussions, projets et souvenirs écrits par la personne ne passent jamais par ici.
"""
import json
import re
import shutil
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

from . import progres
from .evolutive import eteint, tasks_data
from .reflexes import TASKS as REFLEXES
from .worker import secure_write

READ = ("web automatique", "savoir-faire", "leçon en ligne", "experience projet")       # notes écrites par Atlas ; les autres viennent de la personne
SMALL = "Ce petit réseau travaille à côté de l'IA qui te parle : il ne change pas ses réponses."


def group(title, text, kind):
    """(clé, nom) du paquet d'une note : le site lu, ou le genre de travail."""
    if kind == "leçon en ligne":
        return "lecons", "Leçons apprises des IA en ligne"
    if kind == "experience projet":
        return "projets", "Méthodes tirées de projets réussis"
    if title.startswith("Exploration : "):
        return "explorations", "Synthèses de l'explorateur web"
    m = re.search(r"^Site appris : (\S+)", text, re.M) or re.match(r"Savoir-faire (\S+) :", title)
    host = m[1] if m else ""
    if not host:
        m = re.search(r"^Source : (\S+)", text, re.M)
        try:
            host = urlsplit(m[1]).hostname or "" if m else ""
        except ValueError:
            host = ""
    host = host.lower().removeprefix("www.")
    return (host, host) if host else ("autres", "Autres pages lues")


def many(n, one, more=None):
    return f"{n} {one if n < 2 else more or one + 's'}"


class Source:
    def needs(self, key):
        return []


class Networks(Source):
    id, label, hint = "reseau", "Réseaux de neurones", "Petits réseaux créés, entraînés et agrandis par l'intelligence évolutive."

    def __init__(self, state):
        self.state, self.store = state, state.evolutive.store

    def _all(self, key):
        return self.store.rows("SELECT * FROM networks WHERE domain=? ORDER BY id", (key,))

    def rows(self):
        marks, out = eteint.marks(self.store), []
        nets = self.store.rows("SELECT id,domain,name,version,params,state,origin,created,metrics FROM networks WHERE state!='rejeté' ORDER BY id")
        for key in dict.fromkeys(n["domain"] for n in nets):
            mark, steps = marks.get("réseau:" + key), [n for n in nets if n["domain"] == key]
            now = next((n for n in reversed(steps) if n["state"] in ("actif", "éteint")), None)
            if not now or mark not in (None, "éteint"):
                continue
            metrics = json.loads(now["metrics"] or "{}")
            score = metrics.get("test_scellé")
            out.append({"id": key, "nom": progres.title(self.store, key), "créé": steps[0]["created"], "modifié": now["created"], "origine": f"Entraîné par {progres.machine({**now, 'metrics': metrics})}",
                        "effet": self.effect(key), "allumé": mark is None,
                        "détail": ", ".join(x for x in ("" if score is None else f"{round(score * 100)} % à son examen", f"{now['params']} paramètres", f"version {now['version']}") if x)})
        return out

    def effect(self, key):
        if key == "machines":
            return "Aide à choisir quelle machine reçoit quelle tâche."
        if key == "demandes":
            seen, n = self.store.get_meta("demandes_bilan", {}) or {}, int(self.store.get_meta("demandes_servi", 0) or 0)
            return f"Sert dans le chat : il reconnaît les calculs que tu demandes, une formule répond. {n} réponse{'s' if n > 1 else ''} jusqu'ici." if seen.get("utilisé") else "Pas encore assez sûr pour servir dans le chat : il doit d'abord ne faire aucune erreur à son examen."
        return SMALL

    def needs(self, key):
        return ["Dans le chat, l'IA fera de nouveau tous les calculs elle-même."] if key == "demandes" else ["Atlas n'inventera pas d'exercice plus difficile dans cette matière."] if key.startswith("inv-") else ["Le mini-datacenter reprendra sa règle simple pour choisir les machines."] if key == "machines" else []

    def set(self, key, on):
        if not self._all(key):
            raise ValueError("Réseau introuvable.")
        self._mark(key, None if on else "éteint")

    def _mark(self, key, value):
        eteint.mark(self.store, "réseau:" + key, value)        # d'abord la marque : un entraînement qui finit maintenant ne le rallume pas
        a, b = ("actif", "éteint") if value else ("éteint", "actif")
        with self.store.connect() as c:
            c.execute("UPDATE networks SET state=? WHERE domain=? AND state=?", (b, key, a))
        self.state.evolutive._table = (0, {})
        self.store.log("dnge", f"Réseau « {key} » : {value or 'rallumé'}, demandé dans « Créations d'Atlas ».")

    def trash(self, key):
        self._mark(key, "corbeille")

    def restore(self, key, kept):
        self._mark(key, None)

    def trashed(self, key, kept):
        return eteint.marks(self.store).get("réseau:" + key) == "corbeille"

    def purge(self, key, kept):
        root = (self.state.evolutive.dir).resolve()
        for n in self._all(key):
            folder = Path(n["path"]).resolve()
            if root in folder.parents:                  # jamais un dossier hors des données de l'intelligence évolutive
                shutil.rmtree(folder, ignore_errors=True)
        self.store.execute("DELETE FROM networks WHERE domain=?", (key,))
        eteint.mark(self.store, "réseau:" + key, "effacé")

    def banned(self):
        return [(k[7:], progres.title(self.store, k[7:])) for k, v in eteint.marks(self.store).items() if v == "effacé" and k.startswith("réseau:")]

    def allow(self, key):
        eteint.mark(self.store, "réseau:" + key)


class Exercises(Source):
    id, label, hint = "exercice", "Exercices inventés", "Exercices qu'Atlas s'est fabriqués pour progresser. Les réponses viennent d'un calcul."

    def __init__(self, state):
        self.store = state.evolutive.store

    def _known(self):
        from .evolutive import inventer
        return inventer.known(self.store)

    def rows(self):
        marks = eteint.marks(self.store)
        born = {json.loads(r["result"] or "{}").get("tâche"): r["ts"] for r in self.store.rows("SELECT ts,result FROM experiments WHERE engine='atlas' AND verdict='créé'")}
        return [{"id": r["name"], "nom": progres.title(self.store, r["name"]), "créé": born.get(r["name"]), "origine": "Choisi parce que c'était " + r["pourquoi"] if r["pourquoi"].startswith("une ") else "Inventé après : " + r["pourquoi"],
                 "effet": "Sert à entraîner un petit réseau.", "allumé": marks.get("exercice:" + r["name"]) is None, "détail": f"Niveau {r['niveau']}"}
                for r in self._known() if marks.get("exercice:" + r["name"]) in (None, "éteint")]

    def needs(self, key):
        has = self.store.one("SELECT 1 FROM networks WHERE domain=? AND state='actif'", (key,))
        return ["Le réseau né de cet exercice reste en service, mais il ne s'entraînera plus."] if has else []

    def _mark(self, key, value):
        if key not in {r["name"] for r in self._known()}:
            raise ValueError("Exercice introuvable.")
        eteint.mark(self.store, "exercice:" + key, value)
        if value:
            tasks_data.INVENTED.pop(key, None)

    def set(self, key, on):
        self._mark(key, None if on else "éteint")

    def trash(self, key):
        self._mark(key, "corbeille")

    def restore(self, key, kept):
        self._mark(key, None)

    def trashed(self, key, kept):
        return eteint.marks(self.store).get("exercice:" + key) == "corbeille"

    def purge(self, key, kept):
        self._mark(key, "effacé")           # le nom reste noté : sinon Atlas réinventerait le même

    def banned(self):
        return [(k[9:], progres.title(self.store, k[9:])) for k, v in eteint.marks(self.store).items() if v == "effacé" and k.startswith("exercice:")]

    def allow(self, key):
        eteint.mark(self.store, "exercice:" + key)


class Tuning(Source):
    id, label, hint = "reglage", "Réglages trouvés", "Ce qu'Atlas a mesuré sur ce PC pour s'entraîner plus vite."
    NAME = "Façon d'entraîner la plus rapide sur ce PC"

    def __init__(self, state):
        self.store = state.evolutive.store

    def rows(self):
        row, mark = self.store.get_meta("réglage"), eteint.marks(self.store).get("réglage")
        if not row or mark not in (None, "éteint"):
            return []
        way = "Carte graphique" if row["appareil"] == "cuda" else many(row["threads"], "fil") + " du processeur"
        speed = f"{row['pas_par_seconde']:g}".replace(".", ",")
        return [{"id": "entrainement", "nom": self.NAME, "créé": row["ts"], "origine": f"{many(len(row.get('essais') or []), 'façon essayée', 'façons essayées')} sur ce PC",
                 "effet": "Règle la vitesse d'entraînement des petits réseaux.", "allumé": mark is None, "détail": f"{way}, {speed} pas par seconde"}]

    def set(self, key, on):
        eteint.mark(self.store, "réglage", None if on else "éteint")

    def trash(self, key):
        eteint.mark(self.store, "réglage", "corbeille")

    def restore(self, key, kept):
        self.set(key, True)

    def trashed(self, key, kept):
        return eteint.marks(self.store).get("réglage") == "corbeille"

    def purge(self, key, kept):
        eteint.mark(self.store, "réglage", "effacé")
        self.store.execute("DELETE FROM meta WHERE key='réglage'")

    def banned(self):
        return [("entrainement", self.NAME)] if eteint.marks(self.store).get("réglage") == "effacé" else []

    def allow(self, key):
        self.set(key, True)


class Reflexes(Source):
    id, label, hint = "reflexe", "Réflexes", "Réseaux de poche créés à partir de tes corrections. Ils aident Atlas à choisir."

    def __init__(self, state):
        self.r = state.plus.reflexes

    def rows(self):
        out = []
        for t, (name, usual, _) in REFLEXES.items():
            s = self.r.state["tasks"][t]
            if s.get("off") in ("corbeille", "effacé") or not (s["active"] or s["trial"]):
                continue
            net = self.r.net(t, s["active"] or s["trial"])
            at = next((h["at"] for h in s["history"]), None)
            out.append({"id": t, "nom": name, "créé": at, "origine": f"Appris sur {many(len(self.r.data[t]), 'exemple')} venus de toi", "effet": f"Remplace {usual}." if s["active"] else "En essai, il ne décide encore rien.",
                        "allumé": not s.get("off"), "détail": (many(net.size, "poids", "poids") + ", " if net else "") + f"version {s['active'] or s['trial']}"})
        return out

    def needs(self, key):
        return [f"Atlas reprendra sa méthode habituelle : {REFLEXES[key][1]}."] if key in REFLEXES else []

    def set(self, key, on):
        self.r.switch(key, None if on else "éteint")

    def trash(self, key):
        self.r.switch(key, "corbeille")

    def restore(self, key, kept):
        self.r.switch(key)

    def trashed(self, key, kept):
        return self.r.state["tasks"].get(key, {}).get("off") == "corbeille"

    def purge(self, key, kept):
        self.r.switch(key, "effacé")

    def banned(self):
        return [(t, REFLEXES[t][0]) for t in REFLEXES if self.r.state["tasks"][t].get("off") == "effacé"]

    def allow(self, key):
        self.r.switch(key)


class Fiches(Source):
    """Skills et agents écrits par Atlas, d'après son journal. Ceux de la personne restent dans « Skills et agents »."""
    WHY = {"demande": "À ta demande", "conversation": "Tiré d'une discussion", "studio": "Tiré d'un projet du Studio", "web": "Tiré de pages web, avec ses sources"}

    def __init__(self, state, kind):
        self.state, self.kind, self.id = state, kind, kind
        self.label, self.hint = ("Skills écrits par Atlas", "Des méthodes qu'Atlas suit quand ta demande s'y prête.") if kind == "skill" else ("Agents écrits par Atlas", "Des spécialistes qu'Atlas peut prendre pour un travail.")

    def _born(self):
        out = {}
        for r in reversed(self.state.evolver.journal(100000)):
            if r.get("kind") == self.kind and r.get("action") in ("création", "brouillon"):
                out[r["name"]] = (r["time"], self.WHY.get(r["detail"].split(" · ")[0], "À ta demande"))
        return out

    def rows(self):
        born, out = self._born(), []
        for i in self.state.skills._all().values():
            file = Path(i["file"])
            name = file.parent.name if self.kind == "skill" else file.stem
            if i["kind"] == self.kind and i["origin"] == "user" and name in born:
                out.append({"id": i["id"], "nom": i["name"], "créé": born[name][0], "origine": born[name][1], "effet": i["description"][:300], "allumé": self.state.skills.enabled(i), "détail": ""})
        return out

    def _item(self, key):
        i = self.state.skills._all().get(key)
        if not i or i["origin"] != "user" or i["kind"] != self.kind:
            raise ValueError("Skill ou agent introuvable.")
        return i

    def needs(self, key):
        me, out = self._item(key), []
        if self.kind == "skill":
            users = [i["name"] for i in self.state.skills.active("agent") if {me["id"], me["name"]} & set(i.get("skills") or [])]
            out += [f"L'agent « {n} » s'en sert : il travaillera sans lui." for n in users]
        else:
            out += [f"La tâche programmée « {t['name']} » lui est confiée : elle ne partira plus." for t in self.state.plus.tasks.rows if t.get("agent") == key and t.get("enabled")]
        return out

    def set(self, key, on):
        self._item(key)
        self.state.skills.set_enabled(key, on)

    def trash(self, key):
        on = self.state.skills.enabled(self._item(key))
        return {"copie": self.state.skills.delete(key)["copie"], "allumé": on}

    def _copy(self, kept):
        copy = Path(kept["copie"])
        if self.state.skills.trash.resolve() not in copy.resolve().parents:
            raise ValueError("Copie introuvable.")
        return copy

    def restore(self, key, kept):
        lib, copy = self.state.skills, self._copy(kept)
        target = lib._target(self.kind, copy.name if self.kind == "skill" else copy.stem)
        if target.exists():
            raise ValueError("Une autre fiche porte déjà ce nom. Renomme-la ou supprime-la d'abord.")
        if self.kind == "skill":
            shutil.copytree(copy, target.parent)
        else:
            shutil.copy2(copy, target)
        lib.reload()
        lib.set_enabled(key, kept.get("allumé", True))

    def trashed(self, key, kept):
        return Path(kept["copie"]).exists()

    def purge(self, key, kept):
        copy = self._copy(kept)
        if copy.is_dir():
            shutil.rmtree(copy)
        else:
            copy.unlink(missing_ok=True)


class Notes(Source):
    """Un paquet par site ou par genre. ``off`` : 0 en service, 1 éteinte, 2 et 3 dans la corbeille (2 : elle était en service)."""
    id, label, hint = "notes", "Fiches et notes de lecture", "Ce qu'Atlas a écrit en lisant des pages. Il les relit pour te répondre."

    def __init__(self, state, box):
        self.state, self.memory, self.box = state, state.memory, box
        self.memory.muted = lambda title, text, kind: kind in READ and group(title, text, kind)[0] in self.box.data["muets"]

    def _notes(self, trash=False):
        with self.memory.connect() as c:
            rows = [dict(r) for r in c.execute(f"SELECT id,title,substr(text,1,700) AS text,kind,updated,off FROM notes WHERE kind IN ({','.join('?' * len(READ))}) AND off{'>=' if trash else '<'}2 ORDER BY updated DESC", READ)]
        for r in rows:
            r["group"] = group(r["title"], r["text"], r["kind"])
        return rows

    def rows(self):
        packs = {}
        for n in self._notes():
            p = packs.setdefault(n["group"][0], {"nom": n["group"][1], "n": 0, "on": 0, "first": n["updated"], "sheets": 0})
            p["n"], p["on"], p["first"], p["sheets"] = p["n"] + 1, p["on"] + (not n["off"]), min(p["first"], n["updated"]), p["sheets"] + (n["kind"] == "savoir-faire")
        return [{"id": k, "nom": p["nom"], "créé": p["first"], "origine": "Écrit par Atlas pendant ses lectures", "effet": "Peut être cité dans une réponse quand ta question en parle.", "allumé": p["on"] > 0, "contenu": p["n"],
                 "détail": many(p["n"], "note") + (f", dont {many(p['sheets'], 'fiche')} de savoir-faire" if p["sheets"] else "") + (f", {many(p['n'] - p['on'], 'éteinte')}" if 0 < p["on"] < p["n"] else "")}
                for k, p in sorted(packs.items(), key=lambda x: -x[1]["n"])]

    def inside(self, key, query="", offset=0, limit=50):
        """Les notes d'un paquet, une par une."""
        found = [n for n in self._notes() if n["group"][0] == key and str(query).lower() in n["title"].lower()]
        return {"total": len(found), "notes": [{"id": n["id"], "nom": n["title"], "créé": n["updated"], "allumé": not n["off"]} for n in found[offset:offset + limit]]}

    def _write(self, ids, value):
        with self.memory.connect() as c:
            c.executemany(f"UPDATE notes SET off={value} WHERE id=?", ((i,) for i in ids))

    def _ids(self, key):
        if str(key).startswith("#"):
            found = [n["id"] for n in self._notes() if str(n["id"]) == key[1:]]
        else:
            found = [n["id"] for n in self._notes() if n["group"][0] == key]
        if not found:
            raise ValueError("Notes introuvables.")
        return found

    def name(self, key):
        ids = self._ids(key)
        return self.memory.get_note(ids[0])["title"] if key.startswith("#") else next(n["group"][1] for n in self._notes() if n["group"][0] == key)

    def needs(self, key):
        if key.startswith("#"):
            return []
        busy = any(s.get("state") == "en_cours" and str(s.get("host", "")).removeprefix("www.") == key for s in [*self.state.sites.sites(), *self.state.topics.sites()])
        return [many(len(self._ids(key)), "note partira", "notes partiront") + " dans la corbeille."] + (["Atlas lit encore ce site : ses prochaines notes arriveront éteintes."] if busy else [])

    def set(self, key, on):
        ids = self._ids(key)
        if not key.startswith("#"):
            self.box.mute(key, not on)          # avant d'écrire : une note qui arrive maintenant suit déjà l'interrupteur
        elif on:                                # une seule note rallumée : le paquet vit de nouveau
            self.box.mute(next(n["group"][0] for n in self._notes() if n["id"] == ids[0]), False)
        self._write(ids, 0 if on else 1)

    def trash(self, key):
        ids, was = self._ids(key), None
        if not key.startswith("#"):
            was = key in self.box.data["muets"]
            self.box.mute(key, True)
        self._write(ids, "off+2")
        return {"ids": ids, "muet": was}

    def _kept(self, kept):
        wanted = set(kept["ids"])
        return [n["id"] for n in self._notes(True) if n["id"] in wanted]

    def restore(self, key, kept):
        self._write(self._kept(kept), "off-2")
        if not key.startswith("#"):
            self.box.mute(key, bool(kept.get("muet")))

    def trashed(self, key, kept):
        return bool(self._kept(kept))

    def purge(self, key, kept):
        with self.memory.connect() as c:
            c.executemany("DELETE FROM notes WHERE id=? AND off>=2", ((i,) for i in kept["ids"]))

    def banned(self):
        seen = {n["group"][0] for n in [*self._notes(), *self._notes(True)]}
        return [(k, "Notes de " + k) for k in self.box.data["muets"] if k not in seen]

    def allow(self, key):
        self.box.mute(key, False)


class Facts(Source):
    id, label, hint = "souvenir", "Souvenirs retenus seul", "Ce qu'Atlas a retenu sur toi en relisant vos échanges, sans que tu le demandes."

    def __init__(self, state):
        self.memory, self.personal = state.memory, state.personal

    def rows(self):
        return [{"id": str(f["id"]), "nom": f["text"], "créé": f["created"], "origine": "Retenu après une discussion", "effet": "Rappelé à ton IA à chaque réponse, sur ce PC.", "allumé": not f["off"], "détail": ""}
                for f in self.personal.list() if f["source"] == "auto"]

    def _write(self, key, value, where="off<2"):
        with self.memory.connect() as c:
            if not c.execute(f"UPDATE personal_facts SET off={value} WHERE id=? AND source='auto' AND {where}", (int(key),)).rowcount:
                raise ValueError("Souvenir introuvable.")

    def set(self, key, on):
        self._write(key, 0 if on else 1)

    def trash(self, key):
        self._write(key, "off+2")

    def restore(self, key, kept):
        self._write(key, "off-2", "off>=2")

    def trashed(self, key, kept):
        with self.memory.connect() as c:
            return bool(c.execute("SELECT 1 FROM personal_facts WHERE id=? AND off>=2", (int(key),)).fetchone())

    def purge(self, key, kept):
        self.personal.drop(int(key))


class Versions(Source):
    id, label, hint = "version", "Versions entraînées de l'IA", "Ton IA locale après un entraînement. Une seule peut être en service ; l'IA d'origine n'est jamais modifiée."

    def __init__(self, state):
        self.e = state.evolution
        self.side = self.e.root / "corbeille"

    def rows(self):
        out = []
        for r in self.e.revisions():
            if r.get("state") not in ("accepted", "rejected"):
                continue
            good = r["state"] == "accepted"
            on = r["id"] in (self.e.active, self.e.trial)
            out.append({"id": r["id"], "nom": r.get("name") or f"Version {r['id'][:8]}", "créé": r["created"], "origine": f"Entraînée à partir de {r['base']}", "allumé": on if good or on else None,
                        "effet": "C'est elle qui te répond." if on else "Prête, mais elle ne sert pas." if good else "Refusée à l'examen : elle n'a jamais servi.", "détail": ""})
        return out

    def _find(self, key):
        if key not in {r["id"] for r in self.e.revisions()}:
            raise ValueError("Version introuvable.")

    def needs(self, key):
        return ["Elle te répond en ce moment : Atlas reviendra à l'IA d'origine."] if key in (self.e.active, self.e.trial) else []

    def set(self, key, on):
        self._find(key)
        if on:
            self.e.activate(key)
        elif key == self.e.trial:
            self.e.try_version(None)
        elif key == self.e.active:
            self.e.activate(None)

    def trash(self, key):
        with self.e.lock:
            if self.e.running:
                raise ValueError("Un entraînement est en cours : attends sa fin ou arrête-le.")
            on = key == self.e.active
            self.set(key, False)
            self.side.mkdir(exist_ok=True)
            shutil.move(str(self.e._folder(key)), str(self.side / key))
        return {"allumé": on}

    def _folder(self, key):
        self.e._folder(key)                     # vérifie la forme de l'identifiant
        return self.side / key

    def restore(self, key, kept):
        shutil.move(str(self._folder(key)), str(self.e._folder(key)))       # éteinte : la remettre en service reste un choix à part

    def trashed(self, key, kept):
        return self._folder(key).is_dir()

    def purge(self, key, kept):
        from . import greffe
        folder = self._folder(key)
        try:
            name = json.loads((folder / "report.json").read_text(encoding="utf-8")).get("name") or ""
        except (OSError, ValueError):
            name = ""
        if ":rev-" in name:                     # le modèle fabriqué dans Ollama, jamais celui d'origine
            try:
                if name in greffe.names():
                    greffe.remove(name)
            except (OSError, RuntimeError) as exc:
                raise ValueError("Le moteur local ne répond pas : démarre-le pour effacer aussi cette version chez lui.") from exc
        shutil.rmtree(folder)


class Programme(Source):
    """Lecture seule : retirer un changement prépare une copie testée, dans son propre panneau."""
    id, label, hint = "programme", "Son propre programme", "Changements qu'Atlas a faits à son code. Les retirer passe par une copie testée, puis un redémarrage."
    STATES = {"applique": "En service", "attente": "Sera posé au prochain démarrage", "retire": "Retiré", "melange": "En partie remplacé par une mise à jour", "illisible": "Sa sauvegarde ne se lit plus"}
    panel = "programme"

    def __init__(self, state):
        self.p = state.plus.programme

    def rows(self):
        return [{"id": c["id"], "nom": c["title"], "créé": c["at"], "origine": many(len(c["files"]), "fichier modifié", "fichiers modifiés"), "effet": self.STATES.get(c["state"], c["state"]) + ".", "allumé": None, "détail": str(c.get("tests") or "")}
                for c in self.p.history()]


class Briques:
    def __init__(self, state):
        self.file, self.lock = Path(state.path) / "briques.json", threading.RLock()
        self.data = {"muets": [], "corbeille": []}
        try:
            self.data.update(json.loads(self.file.read_text(encoding="utf-8")))
        except (OSError, ValueError, TypeError):
            pass
        self.say = lambda text: state.activity.say("atlas", text)
        self.sources = {s.id: s for s in (Networks(state), Reflexes(state), Exercises(state), Tuning(state), Fiches(state, "skill"), Fiches(state, "agent"), Notes(state, self), Facts(state), Versions(state), Programme(state))}

    def save(self):
        secure_write(self.file, json.dumps(self.data, ensure_ascii=False).encode())

    def mute(self, key, on):
        with self.lock:
            self.data["muets"] = [k for k in self.data["muets"] if k != key] + ([key] if on else [])
            self.save()

    def _find(self, ident):
        kind, _, key = str(ident).partition(":")
        source = self.sources.get(kind)
        if not source or not key or not hasattr(source, "set"):
            raise ValueError("Brique inconnue.")
        return source, key

    def _name(self, source, key):
        if isinstance(source, Notes):
            return source.name(key)
        row = next((r for r in source.rows() if r["id"] == key), None)
        if not row:
            raise ValueError("Cette brique n'existe plus.")
        return row["nom"]

    @staticmethod
    def _was_off(source, key):
        return not isinstance(source, Notes) and any(r["id"] == key and r["allumé"] is False for r in source.rows())

    def _clean(self):
        """Une brique reprise ou effacée depuis un autre écran quitte la corbeille."""
        kept = []
        for r in self.data["corbeille"]:
            source, key = self._find(r["id"])
            if source.trashed(key, r["gardé"]):
                kept.append(r)
        if len(kept) != len(self.data["corbeille"]):
            self.data["corbeille"] = kept
            self.save()

    # ------------------------------------------------------------------ lecture
    def view(self):
        with self.lock:
            self._clean()
            groups, banned = [], []
            for s in self.sources.values():
                row = {"id": s.id, "nom": s.label, "aide": s.hint, "panneau": getattr(s, "panel", ""), "erreur": "", "briques": []}
                try:                            # une source en panne ne cache pas les autres
                    row["briques"] = [{**b, "id": f"{s.id}:{b['id']}"} for b in s.rows()]
                    banned += [{"id": f"{s.id}:{k}", "nom": n} for k, n in (s.banned() if hasattr(s, "banned") else [])]
                except Exception as exc:
                    row["erreur"] = str(exc)[:200] or type(exc).__name__
                groups.append(row)
            rows = [b for g in groups for b in g["briques"]]
            return {"groupes": groups, "corbeille": [{"n": r["n"], "nom": r["nom"], "genre": self.sources[r["id"].partition(":")[0]].label, "quand": r["quand"]} for r in reversed(self.data["corbeille"])], "écartées": banned,
                    "total": len(rows), "allumées": sum(b["allumé"] is True for b in rows), "éteintes": sum(b["allumé"] is False for b in rows)}

    def inside(self, ident, query="", offset=0):
        source, key = self._find(ident)
        if not isinstance(source, Notes):
            raise ValueError("Cette brique ne s'ouvre pas.")
        return source.inside(key, query, max(0, int(offset)))

    def needs(self, ident):
        source, key = self._find(ident)
        return {"nom": self._name(source, key), "besoins": source.needs(key)}

    # ------------------------------------------------------------------ décisions de la personne
    def set(self, ident, on):
        with self.lock:
            source, key = self._find(ident)
            name = self._name(source, key)
            source.set(key, on is True)
            self.say(f"« {name} » {'rallumé' if on is True else 'éteint'} dans « Créations d'Atlas ».")

    def delete(self, ident):
        with self.lock:
            source, key = self._find(ident)
            name, off = self._name(source, key), self._was_off(source, key)
            kept = {**(source.trash(key) or {}), "éteinte": off}
            number = max([r["n"] for r in self.data["corbeille"]], default=0) + 1
            self.data["corbeille"].append({"n": number, "id": f"{source.id}:{key}", "nom": name, "quand": time.time(), "gardé": kept})
            self.save()
            self.say(f"« {name} » mis dans la corbeille de « Créations d'Atlas ».")

    def _out(self, n, act):
        row = next((r for r in self.data["corbeille"] if r["n"] == int(n)), None)
        if not row:
            raise ValueError("Cette brique n'est plus dans la corbeille.")
        source, key = self._find(row["id"])
        getattr(source, act)(key, row["gardé"])
        if act == "restore" and row["gardé"].get("éteinte"):      # elle revient comme elle était
            source.set(key, False)
        self.data["corbeille"].remove(row)
        self.save()

    def restore(self, n):
        with self.lock:
            self._out(n, "restore")

    def purge(self, n=None):
        """Efface pour de bon une brique de la corbeille, ou toutes."""
        with self.lock:
            for r in list(self.data["corbeille"]) if n is None else [{"n": n}]:
                self._out(r["n"], "purge")

    def allow(self, ident):
        with self.lock:
            source, key = self._find(ident)
            if not hasattr(source, "allow"):
                raise ValueError("Brique inconnue.")
            source.allow(key)

    # ------------------------------------------------------------------ interface
    def get(self, act, q):
        if act == "":
            return self.view()
        if act == "notes":
            return self.inside(q.get("id", ""), q.get("q", ""), q.get("offset", 0))
        if act == "besoins":
            return self.needs(q.get("id", ""))
        raise ValueError("Adresse inconnue.")

    def post(self, act, data):
        if act == "set":
            self.set(data["id"], data.get("on"))
        elif act == "delete":
            self.delete(data["id"])
        elif act == "restore":
            self.restore(data["n"])
        elif act == "purge":
            if data.get("all") is not True and "n" not in data:
                raise ValueError("Choisis une brique.")
            self.purge(None if data.get("all") is True else data["n"])
        elif act == "allow":
            self.allow(data["id"])
        else:
            raise ValueError("Action inconnue.")
        return self.view()
