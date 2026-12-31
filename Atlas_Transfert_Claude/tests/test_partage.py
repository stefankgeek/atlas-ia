"""v0.75.0 : partager le savoir entre plusieurs PC. Cinq vrais Atlas, reliés par de vraies liaisons chiffrées sur 127.0.0.1."""
import contextlib
import json
import sqlite3
import time
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas.parc import Join, appareil, echange, porte
from atlas.sens import DIM, METHOD, MODEL, Sense
from atlas.skill_evolution import Evolver
from atlas.skills import Library
from tests.test_echange import PAGE, make_atlas

EVERYTHING = list(echange.TYPES)
OPEN = [t for t in EVERYTHING if t not in echange.PRIVATE]


class Engine:
    """Moteur dont le modèle de sens est installé, et qui compte ses calculs."""
    digest, asked = "abc123", 0

    def tags(self):
        return [MODEL]

    def model_items(self):
        return [{"name": MODEL, "digest": self.digest}]

    def embed(self, model, texts, timeout):
        self.asked += len(texts)
        return [[float((len(t) + k * 7) % 13 - 6) for k in range(DIM)] for t in texts]


def add_sense(parc):
    share = types.SimpleNamespace(engine=Engine(), halted=False, calm=None, lock=parc.state.chat_lock, pace=lambda *a: None)
    parc.state.sense = parc.state.memory.sense = s = Sense(parc.state.path, share, parc.state.memory)
    s.allowed = lambda: True
    return s


class Network(unittest.TestCase):
    """Un PC principal et ceux qui lui prêtent leur puissance."""
    COUNT = 2

    def setUp(self):
        p = patch.object(porte, "addresses", return_value=["127.0.0.1"])
        p.start()
        self.addCleanup(p.stop)
        self.main = make_atlas(self, "fixe")
        self.main.switch(True)
        self.others, self.ids = [], []
        for n in range(self.COUNT - 1):
            self.join(f"pc{n + 1}")
        for parc in (self.main, *self.others):
            parc.state.skills = Library(parc.state.path)
        self.a = self.others[0]

    def join(self, name):
        other = make_atlas(self, name)
        hosts, port, code, pin = appareil.parse_invite(self.main.invite(pin="0" * 64)["invitation"])
        d = appareil.Link(hosts, port, pin).call("/relier", {"code": code, "name": name, "info": {}})
        Join.home(other).mkdir(exist_ok=True)
        (Join.home(other) / "appareil.json").write_text(json.dumps({"hosts": hosts, "port": port, "fingerprint": pin, "id": d["id"], "token": d["token"], "name": name, "chez": "fixe", "savoir": 0}), encoding="utf-8")
        self.others.append(other)
        self.ids.append(d["id"])
        return other

    def choose(self, n, side, give, take, onward=()):
        """``side`` : « main » pour la réponse du PC principal, « other » pour celle du PC relié."""
        parc, link = (self.main, self.ids[n]) if side == "main" else (self.others[n], "chez")
        parc.post("savoir", {"id": link, "choix": {"donne": list(give), "recoit": list(take), "partout": list(onward)}})

    def accept(self, types=EVERYTHING, onward=()):
        for n in range(len(self.others)):
            self.choose(n, "main", types, types, onward)
            self.choose(n, "other", types, types, onward)

    def visit(self, times=2, who=None):
        for _ in range(times):
            for p in who or self.others:
                p.exchange.visit(p.lent())
                self.assertEqual(p.exchange.links["chez"].get("texte"), "")

    def notes(self, parc):
        with parc.state.memory.connect() as c:
            return sorted(r["title"] for r in c.execute("SELECT title FROM notes"))

    def text(self, parc, title):
        with parc.state.memory.connect() as c:
            return [r["text"] for r in c.execute("SELECT text FROM notes WHERE title=?", (title,))]


class QuestionTests(Network):
    def test_rien_avant_les_deux_accords(self):
        self.main.state.memory.add_note("Site exemple.fr : Moteur", PAGE, "web automatique")
        self.visit()
        self.assertEqual((len(self.main.exchange.pending()), len(self.a.exchange.pending())), (1, 1), "la question attend sur les deux PC")
        self.choose(0, "main", OPEN, OPEN)
        self.visit()
        self.assertEqual(self.notes(self.a), [], "l'autre PC n'a pas répondu")
        self.assertTrue(self.a.exchange.view()["liens"][0]["autre"]["repondu"], "il voit que le premier a répondu")
        self.choose(0, "other", [], OPEN)
        self.visit()
        self.assertEqual(self.notes(self.a), ["Site exemple.fr : Moteur"])
        self.assertEqual((self.main.exchange.pending(), self.a.exchange.pending()), ([], []))

    def test_un_sens_sans_l_autre(self):
        self.main.state.memory.add_note("Site exemple.fr : Moteur", PAGE, "web automatique")
        self.a.state.memory.add_note("Site exemple.fr : Pompe", PAGE.replace("moteur", "pompe"), "web automatique")
        self.choose(0, "main", ["fiches"], [])
        self.choose(0, "other", ["fiches"], ["fiches"])
        self.visit()
        self.assertEqual((len(self.notes(self.main)), len(self.notes(self.a))), (1, 2))

    def test_choix_inconnu(self):
        self.main.post("savoir", {"id": self.ids[0], "choix": {"donne": ["discussions", "fiches", 3], "recoit": "x", "partout": ["fiches", "notes"]}})
        self.assertEqual(self.main.exchange.choice(self.ids[0]), {"donne": ["fiches"], "recoit": [], "partout": ["notes"], "repondu": True})

    def test_ancien_atlas(self):
        """Un Atlas d'avant la 0.75.0 n'annonce qu'un niveau, et demande encore les discussions."""
        self.choose(0, "main", EVERYTHING, EVERYTHING)
        m = self.main.state
        m.memory.add_exchange(m.memory.new_chat(), "Privé", "Oui", {})
        m.memory.add_note("Ma note", "Texte.", "note")
        m.memory.add_note("Site exemple.fr : Moteur", PAGE, "web automatique")
        link = appareil.Link(*[self.a.lent()[k] for k in ("hosts", "port", "fingerprint", "id", "token")])
        d = link.call("/savoir", {"action": "comparer", "niveau": 3, "catalogue": {"a" * 32: ["chat", "x", 9e9, 0]}})
        self.assertEqual((d["niveau"], [x[0] for x in d["catalogue"].values()], d["veut"]), (3, ["page"], []))
        self.assertEqual(link.call("/savoir", {"action": "donner", "niveau": 3, "elements": [{"uid": "a" * 32, "genre": "chat", "empreinte": "x", "date": 1, "titre": "T", "messages": []}]}), {"recu": {}})


class MapTests(Network):
    """v0.78.0 : la 3D d'un PC chez l'autre. Des nombres, et seulement pour ce qui est partagé."""

    def setUp(self):
        super().setUp()
        for parc in (self.main, self.a):
            add_sense(parc)
            state = parc.state
            state.evolutive = types.SimpleNamespace(store=types.SimpleNamespace(rows=lambda q, *a: [], get_meta=lambda key, default=None: default))
            state.reviewer = types.SimpleNamespace(running=False)
            state.load = types.SimpleNamespace(read=lambda: {"cpu": {"percent": 31, "threads": 8}, "ram": {"percent": 52, "total": 32, "used": 16}, "gpus": [{"percent": 64, "vram_percent": 70}]})
            parc.exchange.study = lambda: None
        self.a.state.memory.add_note("Zorglub", "le code du coffre est zorglub", "savoir-faire")
        self.a.state.memory.add_note("Privée", "mot privé", "note")

    def test_des_nombres_et_rien_d_autre(self):
        self.accept({"fiches"})
        self.visit(1)
        sent = []
        real = appareil.Link.call
        with patch.object(appareil.Link, "call", lambda link, path, data=None, timeout=20, raw=None: (sent.append(data), real(link, path, data, timeout, raw))[1]):
            self.a.exchange.show(self.a.lent())
        text = json.dumps(sent, ensure_ascii=False)
        self.assertNotIn("orglub", text)
        self.assertNotIn("rivé", text)
        card = self.main.exchange.maps[self.ids[0]][1]
        self.assertEqual((card["cpu"], card["gpu"], card["vram"], card["nombres"]), (31, 64, 70, {"fiches": 1}))    # les notes privées ne sont pas partagées : même leur nombre reste ici
        self.assertIn("chez", self.a.exchange.maps)
        self.assertEqual(self.main.exchange.links[self.ids[0]]["carte"]["nombres"], {"fiches": 1})      # gardée pour le PC éteint
        self.assertNotIn("carte", json.dumps(self.main.exchange.rows()))

    def test_rien_de_partage_rien_de_dit(self):
        self.accept({"fiches"})
        self.visit(1)
        self.a.exchange.show(self.a.lent())
        self.choose(0, "main", (), ())
        self.choose(0, "other", (), ())
        self.visit(1)
        self.a.exchange.show(self.a.lent())
        self.assertNotIn(self.ids[0], self.main.exchange.maps)
        self.assertNotIn("chez", self.a.exchange.maps)

    def test_un_pc_avec_batterie_a_aussi_sa_3d(self):
        """v0.79.2 : un portable, ou un PC fixe avec onduleur, n'était dessiné que comme un simple appareil."""
        from atlas.neural_live import carte
        self.accept({"fiches"})
        self.visit(1)
        self.a.exchange.show(self.a.lent())
        self.main.state.parc = self.main
        i, live = self.ids[0], carte.Live(self.main.state)
        row = {"id": i, "name": "salon", "via": "parc", "cpu": None, "gpu": None, "ram": None, "vram": None, "connected": True, "state": "pret", "label": "Connecté", "work": "", "facts": []}
        for kind in ("pc", "portable"):
            m = carte.Sketch()
            live._others(m, [{**row, "kind": kind}])
            self.assertTrue({"dev:" + i, f"dev:{i}/mem"} <= set(m.index), kind)
            self.assertEqual(live.empty, {})
        self.main.exchange.maps.clear()
        m = carte.Sketch()
        live._others(m, [{**row, "kind": "portable"}, {**row, "id": "tel-1", "kind": "telephone"}])
        self.assertNotIn("dev:tel-1", m.index)
        self.assertIn("0.78", live.empty["dev:" + i])

    def test_pourquoi_la_3d_est_vide(self):
        x, i = self.main.exchange, self.ids[0]
        x.links.pop(i, None)
        self.assertIn("Réponds d'abord ici", x.why_empty(i))
        self.choose(0, "main", {"fiches"}, {"fiches"})
        self.assertIn("n'a pas encore donné son choix", x.why_empty(i))
        x.note(i, choix={"donne": [], "recoit": [], "partout": [], "repondu": False})
        self.assertIn("Réponds aussi sur ce PC", x.why_empty(i))
        x.note(i, choix={"donne": ["skills"], "recoit": ["fiches"], "partout": [], "repondu": True})
        self.assertIn("Rien n'est partagé", x.why_empty(i))
        x.note(i, choix={"donne": ["fiches"], "recoit": [], "partout": [], "repondu": True})
        self.assertIn("0.78", x.why_empty(i))

    def test_carte_piegee(self):
        from atlas.neural_live import branches
        card = branches.clean({"cpu": "80", "gpu": 1e99, "ram": -4, "vram": True, "coeurs": [10, "x", None], "titre": "secret", "nombres": {"fiches": 12, "notes": "secret", "inconnu": 5, "neurones": [16, "secret"], "skills": {"code": 3, "secret": 9, "web": 4}}, "index": [9, 4]})
        self.assertNotIn("secret", json.dumps(card))
        self.assertEqual((card["cpu"], card["ram"], card["vram"], card["coeurs"]), (None, None, None, [10, None, None]))
        self.assertEqual(card["nombres"]["fiches"], 12)
        self.assertEqual(card["index"], [4, 4])
        self.assertEqual(branches.clean("texte"), {})

    def test_l_autre_pc_regarde(self):
        self.accept({"fiches"})
        self.visit(1)
        self.assertFalse(self.main.exchange.watched())
        self.main.state.neural_live = types.SimpleNamespace(looked=time.monotonic())
        self.a.exchange.show(self.a.lent())
        self.assertLess(time.monotonic() - self.a.exchange.asked, 5)       # les cartes suivantes partent toutes les cinq secondes

    def test_la_vue_ne_se_montre_pas(self):
        from atlas.neural_live.paquets import BUS
        self.accept({"fiches"})
        self.visit(1)
        before = BUS.count
        self.a.exchange.show(self.a.lent())
        time.sleep(.1)
        self.assertEqual(BUS.count, before)


class TalkTests(Network):
    """Les discussions sont privées : ni elles, ni ce qui en est tiré."""

    def test_aucun_extrait_ne_part(self):
        s, secret = self.main.state, "ZEBULON"
        s.memory.add_exchange(s.memory.new_chat(), f"Question {secret}", f"Réponse {secret}", {})
        for source in ("chat", "recherche", "studio"):
            s.lessons.add(f"Question {source} {secret} ?", "Réponse.", source=source, provider="x", model="y")
        s.evolution.experience.add(f"Pourquoi {secret} ?", "Parce que.")
        s.memory.add_note(f"Réponse gardée {secret}", "Texte.", "response")
        s.memory.add_note(f"Erreur corrigée : {secret}", "Texte.", "erreur corrigée")
        evolver = Evolver(s.path, s.skills, None)
        for kind in ("conversation", "demande"):
            evolver.log("brouillon", "skill", f"skill-{kind}", "atlas", f"{kind} · 80 %")
            s.skills.save({"kind": "skill", "name": f"skill-{kind}", "description": "Un skill pour essayer le partage.", "body": f"Méthode {secret if kind == 'conversation' else ''}."})
        self.accept()
        sent, real = [], self.main.exchange.items
        with patch.object(self.main.exchange, "items", lambda *a: sent.extend(out := real(*a)) or out):
            self.visit()
        self.assertEqual([x["fiche"]["name"] for x in sent], ["skill-demande"])
        self.assertNotIn(secret, json.dumps([sent, self.main.exchange.catalogue(self.ids[0], set(EVERYTHING))], ensure_ascii=False))
        self.assertFalse(hasattr(self.main, "title"), "le début d'une discussion n'est plus confié à un autre appareil")

    def test_ce_qui_est_cache_n_est_pas_vu_comme_supprime(self):
        """Avant la 0.75.0, une leçon tirée du chat a pu partir. La garder ici ne doit pas l'effacer là-bas."""
        for p in (self.main, self.a):
            p.state.lessons.add("Qu'est-ce qu'un stator ?", "La partie fixe.", source="chat", provider="x", model="y")
            with p.state.memory.connect() as c:
                key = c.execute("SELECT key FROM lessons").fetchone()[0]
                c.execute("INSERT INTO echange(uid,genre,local,digest,updated) VALUES(?,?,?,?,?)", (echange.digest("lecon", key), "lecon", 1, "x", 1))
        self.accept()
        self.visit(3)
        self.assertEqual([p.state.lessons.list()["total"] for p in (self.main, self.a)], [1, 1])


class ContentTests(Network):
    def test_notes_et_documents(self):
        m, a = self.main.state.memory, self.a.state.memory
        m.add_note("Ma note", "Écrite par moi", "note")
        m.add_note("dossier/contrat.txt", "Le contrat commun aux deux PC", "document")
        a.add_note("contrat.txt", "Le contrat commun aux deux PC", "document")
        self.accept(OPEN)
        self.visit()
        self.assertEqual(self.notes(self.a), ["contrat.txt"], "privé : rien sans le cocher")
        self.accept()
        self.visit(3)
        self.assertEqual((len(self.notes(self.main)), len(self.notes(self.a))), (2, 2), "le même texte n'est pas copié deux fois")
        self.assertIn(self.main.my_name(), self.a.exchange.origins().values())
        nid = next(n["id"] for n in a.list_notes() if n["title"] == "Ma note")
        a.update_note(nid, "Ma note", "Corrigée sur l'autre PC")
        self.visit()
        self.assertEqual(self.text(self.main, "Ma note"), ["Corrigée sur l'autre PC"], "le plus récent gagne")
        a.delete_note(nid)
        self.visit()
        self.assertEqual((len(self.notes(self.main)), self.text(self.a, "Ma note")), (2, []), "supprimer ici ne supprime pas là-bas, et rien ne revient")
        with patch.object(appareil.Link, "call", autospec=True, side_effect=appareil.Link.call) as call:
            self.visit(1)
        self.assertEqual(call.call_count, 1, "rien de neuf : une seule question")

    def test_note_copiee_puis_modifiee(self):
        m = self.main.state.memory
        first = m.add_note("Liste", "pain", "note")
        self.accept()
        self.visit()
        m.update_note(first, "Liste", "pain, lait")
        m.add_note("Liste", "pain", "note")
        m.add_note("Liste", "pain", "note")
        self.visit(3)
        self.assertEqual(sorted(self.text(self.a, "Liste")), ["pain", "pain, lait"])

    def test_version_remplacee_puis_reprise(self):
        m = self.main.state.memory
        nid = m.add_note("Recette", "Avec du sucre", "note")
        self.accept()
        self.visit()
        m.update_note(nid, "Recette", "Avec du miel")
        self.visit()
        old = self.a.get("versions", {})["versions"]
        self.assertEqual([(v["titre"], v["de"], v["type"]) for v in old], [("Recette", "fixe", "Notes et projets")])
        self.a.post("version-reprendre", {"version": old[0]["id"]})
        self.assertEqual(self.text(self.a, "Recette"), ["Avec du sucre"])
        self.visit()
        self.assertEqual(self.text(self.main, "Recette"), ["Avec du sucre"], "la version reprise redevient la plus récente partout")
        self.assertEqual(len(self.main.get("versions", {})["versions"]), 1)
        with self.assertRaises(ValueError):
            self.a.post("version-reprendre", {"version": old[0]["id"]})

    def test_page_modifiee_ici_jamais_remplacee(self):
        m, a = self.main.state.memory, self.a.state.memory
        nid = m.add_note("Site exemple.fr : Moteur", PAGE, "web automatique")
        self.accept(OPEN)
        self.visit()
        a.update_note(a.list_notes()[0]["id"], "Site exemple.fr : Moteur", PAGE + "\nMa correction.")
        m.update_note(nid, "Site exemple.fr : Moteur", PAGE + "\nNouvelle lecture.")
        self.visit(3)
        self.assertIn("Ma correction.", self.text(self.a, "Site exemple.fr : Moteur")[0])

    def test_retirer_ce_qui_vient_d_un_pc(self):
        m, a = self.main.state, self.a.state
        m.memory.add_note("Site exemple.fr : Moteur", PAGE, "web automatique")
        for k in range(3):
            m.memory.add_note(f"Savoir-faire exemple.fr : {k}", f"Site appris : exemple.fr\nRègle {k}.", "savoir-faire")
        m.memory.add_note("Reçue puis changée", "Texte", "note")
        m.personal.add("L'utilisateur aime le bleu.")
        m.skills.save({"kind": "skill", "name": "souder-propre", "description": "Souder proprement un composant.", "body": "Chauffe la pastille."})
        a.memory.add_note("À moi", "Texte d'ici", "note")
        self.accept()
        self.visit()
        self.assertEqual(len(self.notes(self.a)), 6)
        nid = next(n["id"] for n in a.memory.list_notes() if n["title"] == "Reçue puis changée")
        a.memory.update_note(nid, "Reçue puis changée", "Mon texte")
        self.assertEqual(self.a.exchange.view()["liens"][0]["ici"], 5)
        self.a.post("savoir-retirer", {"id": "chez"})
        self.assertEqual((self.notes(self.a), a.personal.list()), (["Reçue puis changée", "À moi"], []))
        self.assertNotIn("user:skill:souder-propre", a.skills._all())
        self.visit(3)
        self.assertEqual(self.notes(self.a), ["Reçue puis changée", "À moi"], "rien ne revient")
        self.assertEqual((len(self.notes(self.main)), len(m.personal.list())), (6, 1), "rien n'est supprimé chez les autres")
        self.choose(0, "other", EVERYTHING, EVERYTHING)
        self.visit()
        self.assertEqual((len(self.notes(self.a)), len(a.personal.list())), (6, 1), "demandé de nouveau : il revient")


class SkillTests(Network):
    def skill(self, parc, body, name="souder-propre", **more):
        return parc.state.skills.save({"kind": "skill", "name": name, "description": "Souder proprement un composant.", "body": body, **more}, overwrite=True)

    def body(self, parc, name="souder-propre", kind="skill"):
        return parc.state.skills.get(f"user:{kind}:{name}")["body"].strip()

    def test_recu_eteint_puis_mis_a_jour(self):
        self.skill(self.main, "Chauffe la pastille.", category="atelier")
        self.accept(OPEN)
        self.visit()
        got = self.a.state.skills.get("user:skill:souder-propre")
        self.assertEqual((got["enabled"], got["source"], got["category"], got["body"].strip()), (False, "Reçu de fixe", "atelier", "Chauffe la pastille."))
        self.a.state.skills.set_enabled("user:skill:souder-propre", True)
        time.sleep(0.02)
        self.skill(self.main, "Chauffe la pastille, puis l'étain.")
        self.visit()
        self.assertEqual((self.body(self.a), self.a.state.skills.get("user:skill:souder-propre")["enabled"]), ("Chauffe la pastille, puis l'étain.", True))
        with patch.object(appareil.Link, "call", autospec=True, side_effect=appareil.Link.call) as call:
            self.visit(1)
        self.assertEqual(call.call_count, 1, "la fiche rangée a la même empreinte des deux côtés")

    def test_meme_nom_deux_skills(self):
        self.skill(self.a, "Ma méthode à moi.")
        self.skill(self.main, "Une autre méthode.")
        self.accept(OPEN)
        self.visit(3)
        self.assertEqual((self.body(self.main), self.body(self.a)), ("Une autre méthode.", "Ma méthode à moi."))

    def test_agent_dont_les_droits_changent(self):
        lib = self.main.state.skills
        lib.save({"kind": "agent", "name": "aide-atelier", "description": "Aide pour les réparations.", "body": "Aide.", "droits": []})
        self.accept(OPEN)
        self.visit()
        ident = "user:agent:aide-atelier"
        self.a.state.skills.set_enabled(ident, True)
        time.sleep(0.02)
        from atlas.agent_outils import GROUPS
        lib.save({"kind": "agent", "name": "aide-atelier", "description": "Aide pour les réparations.", "body": "Aide.", "droits": list(GROUPS)}, overwrite=True)
        self.visit()
        got = self.a.state.skills.get(ident)
        self.assertEqual((got["droits"], got["enabled"]), (list(GROUPS), False), "plus de droits : la personne doit l'allumer elle-même")

    def test_une_cle_ne_part_pas(self):
        self.skill(self.main, "Utilise la clé sk-abcdefghijklmnopqrstuvwx pour appeler.")
        self.accept(OPEN)
        self.visit()
        self.assertNotIn("user:skill:souder-propre", self.a.state.skills._all())

    def test_faux_skill(self):
        f = echange.skill_fields("skill", "bon-nom", {"description": "Une description correcte."}, "Texte.")
        good = {"uid": echange.digest("skill", "skill", "bon-nom"), "genre": "skill", "empreinte": echange.digest(f), "date": time.time(), "fiche": f}
        for bad in ({**good, "uid": "0" * 32}, {**good, "fiche": {**f, "body": "Autre."}}, {**good, "fiche": {**f, "name": "../../x"}}, {**good, "fiche": None}):
            self.assertFalse(self.main.exchange.take(bad, "x"))
        self.assertTrue(self.main.exchange.take(good, "x"))


class IndexTests(Network):
    def setUp(self):
        super().setUp()
        self.sm, self.sa = add_sense(self.main), add_sense(self.a)

    def index(self, s):
        s._work()
        self.assertIn("à jour", s.note)

    def fill(self):
        m = self.main.state.memory
        m.add_note("Site exemple.fr : Moteur", PAGE, "web automatique")
        m.add_note("long.txt", "Ligne de texte. " * 900, "document")
        self.sm.on = self.sa.on = True
        self.index(self.sm)
        self.index(self.sa)

    def table(self, parc):
        with contextlib.closing(sqlite3.connect(Path(parc.state.path) / "sens.sqlite3")) as c:
            return sorted(r[0] for r in c.execute("SELECT v FROM vecteurs"))

    def test_vecteurs_repris_sans_calcul(self):
        self.fill()
        self.accept()
        before = self.sa.share.engine.asked
        self.visit(1)
        self.assertEqual(self.table(self.a), self.table(self.main))
        self.assertEqual((self.sa.share.engine.asked - before, self.sa._todo(9)), (0, []), "rien à recalculer")

    def test_vers_le_pc_principal(self):
        self.a.state.memory.add_note("Site exemple.fr : Moteur", PAGE, "web automatique")
        self.sm.on = self.sa.on = True
        self.index(self.sa)
        self.index(self.sm)
        self.accept(OPEN)
        self.visit(1)
        self.assertTrue(self.table(self.main))
        self.assertEqual(self.table(self.main), self.table(self.a))

    def test_autre_modele_ou_texte_non_partage(self):
        self.fill()
        self.choose(0, "main", ["fiches"], [])
        self.choose(0, "other", [], EVERYTHING)
        self.a.state.memory.add_note("long.txt", "Ligne de texte. " * 900, "document")
        self.visit()
        self.assertEqual(len(self.table(self.a)), 1, "le document n'est pas partagé : son index non plus")
        with self.sa._db() as c:
            c.execute("UPDATE reglages SET valeur='autre' WHERE cle='empreinte'")
            c.execute("DELETE FROM vecteurs")
            c.execute("DELETE FROM textes")
        self.visit()
        self.assertEqual(self.table(self.a), [], "un autre modèle : rien n'est repris")

    def test_faux_vecteurs(self):
        self.fill()
        self.a.state.memory.add_note("Site exemple.fr : Moteur", PAGE, "web automatique")
        key = next(iter(self.sa.prints([1])))
        for bad in ([], ["!"], ["AAAA"], None, [5], ["AAAA"] * 9):
            self.assertEqual(self.sa.adopt({key: bad}), 0)
        self.assertEqual(self.sa.adopt({"inconnu": ["AAAA"]}), 0)

    def test_lexique(self):
        self.sm.link("argent", "money", True)
        self.sm.link("pompe", "chaussure", False)
        self.sa.link("pompe", "chaussure", True)
        self.accept(OPEN)
        self.visit(3)
        self.assertEqual({k: (v["lie"], v["origine"]) for k, v in self.sa.fixes.items()}, {("argent", "money"): (True, "fixe"), ("chaussure", "pompe"): (True, "personne")}, "une correction faite ici n'est jamais remplacée")
        self.assertEqual(self.sa.related("argent"), [{"mot": "money", "a_toi": False}])
        self.sm.link("argent", "money", False)
        self.visit()
        self.assertFalse(self.sa.fixes[("argent", "money")]["lie"])
        self.a.post("savoir-retirer", {"id": "chez"})
        self.assertEqual(list(self.sa.fixes), [("chaussure", "pompe")])


class FiveTests(Network):
    """Cinq PC : tout passe par le PC principal."""
    COUNT = 5

    def test_cinq_pc(self):
        for n, p in enumerate((self.main, *self.others)):
            p.state.memory.add_note(f"Page {n}", f"Source : https://exemple.fr/{n}\nTexte {n}", "web automatique")
            p.state.memory.add_note("Page commune", "Source : https://exemple.fr/commune\nLa même partout", "web automatique")
        self.accept(OPEN)
        self.visit(3)
        want = sorted([f"Page {n}" for n in range(5)] + ["Page commune"])
        for p in (self.main, *self.others):
            self.assertEqual(self.notes(p), want)
        with patch.object(appareil.Link, "call", autospec=True, side_effect=appareil.Link.call) as call:
            self.visit(1)
        self.assertEqual(call.call_count, 4, "plus rien ne tourne en rond")

    def test_pc_eteint_puis_rallume(self):
        self.accept(OPEN)
        self.a.state.memory.add_note("Page A", "Source : https://exemple.fr/a\nTexte", "web automatique")
        awake = self.others[:3]
        self.visit(2, awake)
        self.assertEqual((self.notes(self.others[2]), self.notes(self.others[3])), (["Page A"], []))
        self.visit(1, self.others[3:])
        self.assertEqual(self.notes(self.others[3]), ["Page A"])

    def test_prive_retransmis_seulement_avec_l_accord(self):
        memory = self.a.state.memory
        nid = memory.add_note("Carnet", "Privé", "note")
        self.accept()
        self.visit(2)
        self.assertEqual([self.notes(p) for p in (self.main, *self.others[1:])], [["Carnet"], [], [], []], "« seulement ce PC »")
        chez = next(n["id"] for n in self.main.state.memory.list_notes())
        self.main.state.memory.update_note(chez, "Carnet", "Privé, annoté sur le PC principal")
        self.visit(2)
        self.assertEqual([self.notes(p) for p in self.others[1:]], [[], [], []], "le modifier ne donne pas le droit de le retransmettre")
        self.assertEqual(memory.get_note(nid)["text"], "Privé, annoté sur le PC principal", "mais le PC d'origine reçoit la suite")
        self.choose(0, "other", EVERYTHING, EVERYTHING, ["notes"])
        self.visit(2)
        self.assertEqual([self.notes(p) for p in self.others[1:]], [["Carnet"]] * 3, "« tous mes PC reliés »")

    def test_pc_retire_ses_textes_prives_ne_partent_plus(self):
        self.a.state.memory.add_note("Carnet", "Privé", "note")
        self.accept()
        self.visit(1, [self.a])
        self.main.remove(self.ids[0])
        self.visit(2, self.others[1:])
        self.assertEqual([self.notes(p) for p in (self.main, *self.others[1:])], [["Carnet"], [], [], []])

    def test_arreter_pendant_un_long_envoi(self):
        for k in range(12):
            self.main.state.memory.add_note(f"Page {k}", f"Source : https://exemple.fr/{k}\n" + "x" * 500, "web automatique")
        self.accept(OPEN)
        real, seen = appareil.Link.call, []

        def stop(link, path, data=None, *a, **k):
            seen.append(data["action"])
            if seen.count("prendre") == 2:
                self.choose(0, "other", [], [])
            return real(link, path, data, *a, **k)
        with patch.object(echange, "BATCH", 900), patch.object(appareil.Link, "call", stop):
            self.visit(1, [self.a])
        self.assertLess(len(self.notes(self.a)), 5)
        self.visit(1, [self.a])
        self.assertLess(len(self.notes(self.a)), 5)


if __name__ == "__main__":
    unittest.main()
