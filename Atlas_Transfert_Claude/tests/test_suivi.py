"""v0.75.1 : suivi de la relecture et de l'index, travaux qui se laissent la place, doublons et index dans la sauvegarde."""
import contextlib
import http.client
import json
import re
import sqlite3
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from atlas import mesdonnees, ollama, protection, sens
from atlas.background import EngineShare
from atlas.memory import Memory
from tests import test_online, test_sens

STATIC = Path(__file__).parent.parent / "atlas" / "static"


def until(check, seconds=15):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if check():
            return True
        time.sleep(.02)
    return False


class Index(unittest.TestCase):
    setUp, open, tearDown, index, wait = (getattr(test_sens.Sens, n) for n in ("setUp", "open", "tearDown", "index", "wait"))

    def rows(self, note):
        with contextlib.closing(sqlite3.connect(self.s.db)) as c:
            return [r[0] for r in c.execute("SELECT v FROM vecteurs WHERE note=? ORDER BY piece", (note,))]

    def test_fiche_creee_indexee_seule(self):
        self.index()
        self.s.thread.start()
        new = self.m.add_note("Savoir-faire : pain", "Pétrir la farine puis cuire.", "savoir-faire")
        self.assertTrue(until(lambda: self.rows(new)), "la fiche doit être indexée sans appuyer sur un bouton")
        self.wait()
        self.assertEqual(self.s.progress()["state"], "terminee")

    def test_double_calcule_une_seule_fois(self):
        self.index()
        self.e.asked.clear()
        text = "Farine et beurre. Cuire au four, remplir le moule au maximum."
        copy = self.m.add_note("Autre/nom.txt", text, "document")
        other = self.m.add_note("Fiche avec un autre titre", text, "savoir-faire")     # le titre d'une fiche entre dans ses vecteurs
        self.s.tick()
        self.assertTrue(until(lambda: self.rows(copy) and self.rows(other) and not self.s.running))
        self.assertEqual(self.rows(copy), self.rows(self.tarte))
        self.assertEqual(len(self.e.asked), 1)
        self.assertIn("autre titre", self.e.asked[0])

    def test_tout_arreter_se_dit_et_reprend(self):
        self.share.power = SimpleNamespace(paused=True)
        self.assertEqual(self.s.progress()["blocked"], "arret")
        self.share.power.paused = False
        self.index()
        self.assertEqual(self.s.progress()["blocked"], "")

    def test_moteur_pas_pret_n_efface_rien(self):
        self.index()
        want = self.rows(self.tarte)
        self.s.close()
        real, self.e.tags = self.e.tags, lambda: (_ for _ in ()).throw(OSError("moteur pas encore prêt"))
        self.s = self.open()                        # Atlas rouvert : l'index part avant le moteur
        new = self.m.add_note("Fiche", "Un texte sur le givre.", "savoir-faire")
        self.assertFalse(self.s.tick())
        self.assertEqual(self.rows(self.tarte), want)
        self.e.tags = real
        self.e.asked.clear()
        time.sleep(2.1)
        self.assertTrue(self.s.tick())
        self.wait()
        self.assertEqual((len(self.e.asked), bool(self.rows(new))), (1, True), "seule la nouvelle fiche se calcule")
        self.e.names, self.s.ready_model = [], None         # modèle retiré : ce qui est calculé reste
        self.assertFalse(self.s.tick())
        self.assertEqual(self.rows(self.tarte), want)

    def test_disque_plein(self):
        with patch.object(self.s, "_read", side_effect=sqlite3.OperationalError("database or disk is full")):
            self.index()
        self.assertTrue(self.s.paused)
        self.assertIn("disque est plein", self.s.note)
        self.s.pause(False)
        self.wait()
        self.assertEqual(self.s.progress()["state"], "terminee")

    def test_reprise_d_une_sauvegarde_sans_recalcul(self):
        self.index()
        self.s.link("FiveM", "serveur", True)
        want = self.rows(self.tarte)
        root = Path(self.tmp.name) / "pc"
        for name in ("sens.sqlite3", "sens.json"):
            (root / "donnees").mkdir(parents=True, exist_ok=True)
            (root / "donnees" / name).write_bytes((Path(self.tmp.name) / name).read_bytes())
        (root / "neuf").mkdir()
        m = Memory(root / "neuf" / "a.db")
        m.add_note("Déjà là", "Un texte propre au nouveau PC.", "document")                # décale les numéros
        note = m.add_note("Downloads/Complete/code.txt", "Farine et beurre. Cuire au four, remplir le moule au maximum.", "document")
        (root / "neuf" / "sens.json").write_text(json.dumps({"actif": False, "pause": False, "note": "", "lexique": [
            {"a": "fivem", "b": "serveur", "lie": False, "date": 1, "origine": "personne"}]}))
        places = mesdonnees.Places(data=root / "neuf", home=root / "h", local=root / "l", app=root / "app")
        files = {"donnees/" + n: mesdonnees._hash(root / "donnees" / n) for n in ("sens.sqlite3", "sens.json")}
        (root / mesdonnees.MANIFEST).write_text(json.dumps({"format": mesdonnees.FORMAT, "id": "x", "version": "0", "date": 1, "types": ["souvenirs"], "files": files}))
        mesdonnees.restore(places, root, lambda _: None)
        self.assertTrue((root / "neuf" / mesdonnees.INDEX_BACK).is_file())
        self.e.asked.clear()
        s = sens.Sense(root / "neuf", EngineShare(self.e, threading.Lock()), m)
        try:
            self.assertFalse(s.fixes[("fivem", "serveur")]["lie"], "la correction faite ici reste")
            self.assertTrue(s.on)
            s.tick()
            self.assertTrue(until(lambda: "à jour" in s.note and not s.running), s.note)
            self.assertEqual(len(self.e.asked), 1, "seul le texte propre à ce PC se calcule")
            with contextlib.closing(sqlite3.connect(s.db)) as c:
                self.assertEqual([r[0] for r in c.execute("SELECT v FROM vecteurs WHERE note=?", (note,))], want)
            self.assertFalse(s.back.exists())
        finally:
            s.close()

    def test_sauvegarde_abimee_l_index_se_recalcule(self):
        self.s.back.write_bytes(b"pas une base" * 500)
        self.index()
        self.assertIn("Index à jour", self.s.note)
        self.assertTrue(self.rows(self.tarte))

    def test_index_dans_la_sauvegarde(self):
        from atlas import vault_pack
        self.assertNotIn("sens.sqlite3", mesdonnees.TECHNICAL)
        for name in ("sens.sqlite3", "sens.json"):
            self.assertTrue(vault_pack._allowed("donnees/" + name), name)
        self.index()
        out = Path(self.tmp.name) / "copie"
        self.assertTrue(vault_pack._copy_once(self.s.db, out, lambda: None, lambda: None)[2])
        with contextlib.closing(sqlite3.connect(out)) as c:
            self.assertEqual(c.execute("SELECT count(*) FROM textes").fetchone()[0], 6)


class Place(unittest.TestCase):
    def setUp(self):
        self.share = EngineShare(SimpleNamespace(), threading.Lock())
        self.busy = {False: False, True: False}
        self.share.index = SimpleNamespace(busy=lambda always=False: self.busy[always])

    def test_qui_attend_l_index(self):
        web, review, chat = SimpleNamespace(patient=True), SimpleNamespace(patient=True, WITHOUT_INDEX=True), SimpleNamespace(patient=False, KIND="")
        self.busy[True] = True                      # quelques textes seulement
        self.assertEqual([self.share.yields(x) for x in (web, review, chat)], ["", self.share.AFTER, ""])
        self.busy[False] = True                     # un gros index
        self.assertEqual([self.share.yields(x) for x in (web, chat, self.share.index)], [self.share.AFTER, "", ""])

    def test_memoire_basse(self):
        self.share.short = True
        self.assertEqual(self.share.yields(SimpleNamespace(patient=True)), self.share.LOW)
        self.assertEqual(self.share.yields(SimpleNamespace(patient=False, KIND="")), "")

    def test_ia_pas_gardee_en_double(self):
        ask = {"model": "x", "options": {"num_ctx": 4096}}
        with patch.dict(ollama.MAPPED, {"off": True}):
            self.assertEqual(ollama.unmapped("/api/chat", ask)["options"], {"use_mmap": False, "num_ctx": 4096})
            self.assertNotIn("options", ollama.unmapped("/api/generate", {"model": "x", "keep_alive": 0}))
            self.assertEqual(ollama.unmapped("/api/embed", ask), ask)
            self.assertEqual(ollama.unmapped("/api/chat", {"options": {"num_gpu": 0}}), {"options": {"num_gpu": 0}})
        with patch.dict(ollama.MAPPED, {"off": False}):
            self.assertIs(ollama.unmapped("/api/chat", ask), ask)

    def test_controle_avant_depart(self):
        disk = lambda gb: patch("shutil.disk_usage", return_value=SimpleNamespace(free=gb * 1e9))
        ram = lambda gb: patch("atlas.resources.memory_info", return_value=(32, gb))
        with ram(20), disk(100):
            self.assertEqual(protection.before(".", "relecture"), "")
        with ram(1.5), disk(1):
            text = protection.before(".", "index")
        self.assertIn("1,5 Go de mémoire", text)
        self.assertIn("1,0 Go sur le disque", text)
        self.assertIn("démarre quand même", text)
        with ram(1.5), patch("shutil.disk_usage", side_effect=OSError):
            self.assertIn("mémoire vive", protection.before(".", "relecture"))


class Serveur(test_online.ServerBase):
    def setUp(self):
        super().setUp()
        self.p = self.state.protection
        self.p.stop.set()
        self.ram = 20.0
        self.p.sensors = SimpleNamespace(read=lambda: {"gpu_c": 60, "cpu_c": None, "ram_gb": self.ram})

    def get(self, path):
        c = http.client.HTTPConnection("127.0.0.1", self.app.server_port, timeout=20)
        c.request("GET", path, headers={"X-Local-Token": self.state.token})
        r = c.getresponse()
        self.assertEqual(r.status, 200)
        data = json.loads(r.read())
        c.close()
        return data

    def test_adresses(self):
        r = self.get("/api/suivi")
        self.assertEqual({"relecture", "index"}, set(r))
        for x in r.values():
            self.assertEqual((x["state"], x["blocked"]), ("", ""))
        self.assertTrue(self.state.sense.thread.is_alive() and self.state.reviewer.thread.is_alive(), "sans minuterie, rien ne reprend seul")
        self.assertIn("texte", self.get("/api/suivi/controle?quoi=index"))
        with patch.object(self.state.share, "power", SimpleNamespace(paused=True)):
            self.assertEqual(self.get("/api/suivi")["relecture"]["blocked"], "arret")

    def test_memoire_basse_attend_puis_reprend_puis_dernier_recours(self):
        self.ram = 0.6
        job = SimpleNamespace(running=True, patient=True, KIND="x")
        with patch("atlas.arret.running", return_value={"x": 1}), patch("atlas.arret.stop_all", return_value={"stopped": []}) as stop, \
                patch.object(self.state, "reviewer", job), patch.object(self.state.engine, "unload") as unload:
            self.assertEqual([self.p.check() for _ in range(2)], [False, False])
            self.assertTrue(self.state.share.short)
            unload.assert_called_once()
            self.ram, self.p.after = 20.0, 0
            self.p.check()
            self.assertFalse(self.state.share.short, "le travail de fond reprend seul")
            stop.assert_not_called()
            self.ram = 0.3                          # presque plus rien : tout s'arrête
            self.assertEqual([self.p.check() for _ in range(3)], [False, False, True])
            stop.assert_called_once()

    def test_fenetre_noire(self):
        from atlas.activity import Watcher
        said = []
        idle = {"state": "", "blocked": "", "message": "", "done": 0, "total": 0, "left": 0, "eta": 0}
        now = {"relecture": dict(idle), "index": dict(idle)}
        w = Watcher.__new__(Watcher)
        w.old, w.say = {}, lambda kind, text, **_: said.append(text)
        w.state = SimpleNamespace(reviewer=SimpleNamespace(status=lambda: now["relecture"]), sense=SimpleNamespace(progress=lambda: now["index"]))
        w.readings()
        now["relecture"] = {**idle, "state": "travail", "done": 1, "total": 50, "left": 49, "current": "Titre privé"}
        now["index"] = {**idle, "state": "travail", "total": 3, "left": 3}
        w.readings()
        w.readings()
        self.assertEqual(len(said), 1, said)
        self.assertIn("1 / 50", said[0])
        now["relecture"] = {**now["relecture"], "state": "bloquee", "blocked": "arret"}
        w.readings()
        self.assertIn("Reprendre", said[-1])
        self.assertNotIn("Titre privé", " ".join(said))


class Ecran(unittest.TestCase):
    def test_elements_presents(self):
        page = (STATIC / "index.html").read_text(encoding="utf-8")
        for name in ("reread", "sense", "review"):
            for part in ("job", "title", "bar", "blocked", "warn"):
                self.assertEqual(page.count(f'id="{name}-{part}"'), 1, (name, part))
        for name in ("reread", "sense"):
            for part in ("banner", "title", "text", "bar", "open", "hide"):
                self.assertEqual(page.count(f'id="{name}-chat-{part}"'), 1, (name, part))

    def test_le_controle_ne_fait_pas_attendre(self):
        for name in ("app.js", "relire.js", "sens.js"):
            self.assertIsNone(re.search(r"await suivi\.check", (STATIC / name).read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()
