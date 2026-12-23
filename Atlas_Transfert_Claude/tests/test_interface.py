"""v0.30.0 : menu, thème, Mode expert, IA par défaut, comparaison et « Tout arrêter »."""
import re
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from atlas import arret, interface
from tests.test_online import ServerBase

HTML = (Path(__file__).parents[1] / "atlas" / "static" / "index.html").read_text(encoding="utf-8")
CSS = (Path(__file__).parents[1] / "atlas" / "static" / "style.css").read_text(encoding="utf-8")
# Les 29 entrées du menu avant la v0.30.0 : aucune ne doit disparaître.
OLD = ["guide", "manual", "direction", "installed", "catalogue", "rig", "brain", "skills", "studio", "explorer", "teacher", "exam", "lab", "learning",
       "managed", "storage", "cluster", "connectors", "online", "speech", "personal", "memory", "activity", "diag", "settings"]


class PageTests(unittest.TestCase):
    def test_sept_entrees_et_aucun_outil_perdu(self):
        nav = HTML[HTML.index('<nav class="nav-group"'):HTML.index("</nav>")]
        self.assertEqual(len(re.findall("<details ", nav)) + 1, 7)         # « Catalogue IA » est un bouton direct
        for key in OLD:
            self.assertEqual(nav.count(f'id="{key}-open"'), 1, key)
        for tab in ("acee", "dnge", "anre", "guardian"):
            self.assertIn(f'data-evotab="{tab}"', nav)
        self.assertIn('id="ev8-toggle"', nav)

    def test_pas_de_fond_blanc_fixe(self):
        self.assertEqual(re.findall(r"background(?:-color)?:(?:white|#fff(?:fff)?)\b[^}]*color:var\(--ink\)", CSS), [])


class InterfaceTests(ServerBase):
    def setUp(self):
        super().setUp()
        self.engine = self.state.engine
        for name, value in {"installed_all": lambda: [{"name": "qwen3:8b", "size": 5e9}, {"name": "huihui_ai/qwen3-abliterated:4b-v2-q4_K_M", "size": 2e9}],
                            "ensure": lambda *a, **k: None}.items():
            p = patch.object(self.engine, name, value)
            p.start()
            self.addCleanup(p.stop)

    def page(self):
        import http.client
        c = http.client.HTTPConnection("127.0.0.1", self.app.server_port)
        c.request("GET", "/")
        return c.getresponse().read().decode()

    def test_theme_et_mode_expert_sont_gardes_et_poses_avant_l_affichage(self):
        self.assertIn('<html lang="fr">', self.page())
        self.assertEqual(self.post("/api/interface", {"theme": "sombre", "expert": True})["theme"], "sombre")
        self.assertIn('<html lang="fr" data-theme="dark" data-expert="1">', self.page())
        self.assertIn("error", self.post("/api/interface", {"theme": "rose"}, 400))
        self.assertEqual(interface.load(self.state.path)["theme"], "sombre")

    def test_ia_par_defaut(self):
        self.post("/api/models/default", {"name": "absente"}, 400)
        self.post("/api/models/default", {"name": "huihui_ai/qwen3-abliterated:4b-v2-q4_K_M"}, 400)
        self.assertEqual(self.post("/api/models/default", {"name": "qwen3:8b"})["default_model"], "qwen3:8b")
        self.post("/api/interface", {"theme": "clair"})                    # changer le thème ne l'oublie pas
        self.assertEqual(interface.load(self.state.path)["default_model"], "qwen3:8b")
        self.assertEqual(self.post("/api/models/default", {"name": ""})["default_model"], "")

    def test_comparer_ne_touche_pas_aux_conversations(self):
        before = self.state.memory.list_chats()
        self.engine.last_metrics = {"tokens_per_sec": 12.5, "total_sec": 5, "load_sec": 2}
        with patch.object(self.engine, "chat", return_value="Bleu.") as chat:
            r = self.post("/api/models/ask", {"name": "qwen3:8b", "question": "Pourquoi ?"})
        self.assertEqual((r["answer"], r["speed"], r["seconds"]), ("Bleu.", 12.5, 3.0))
        self.assertEqual(chat.call_args[0][1], [{"role": "user", "content": "Pourquoi ?"}])
        self.assertFalse(self.state.chat_lock.locked())
        self.post("/api/models/ask", {"name": "qwen3:8b", "question": " "}, 400)
        self.assertEqual(self.state.memory.list_chats(), before)

    def test_demarrer_et_decharger(self):
        with patch.object(self.engine, "warm") as warm, patch.object(self.state.installed, "_loaded", return_value={"qwen3:8b": "100 % GPU"}), \
                patch.object(self.state.installed, "_unload") as drop:
            self.assertEqual(self.post("/api/models/load", {"name": "qwen3:8b"})["loaded"], "100 % GPU")
            self.post("/api/models/unload", {"name": "qwen3:8b"})
        warm.assert_called_once_with("qwen3:8b")
        drop.assert_called_once_with("qwen3:8b")

    def test_tout_arreter_coupe_le_chat_et_les_taches(self):
        done = threading.Event()

        def answer():
            with self.state.chat_lock:
                self.engine.cancel_event.wait(5)
            done.set()
        self.engine.cancel_event.clear()
        worker = threading.Thread(target=answer)
        worker.start()
        with patch.object(self.engine, "unload") as unload:
            r = self.post("/api/stop-all", {})
            worker.join(5)
        self.assertEqual((r["stopped"], r["left"], done.is_set()), (["Réponse en cours"], [], True))
        unload.assert_called_once()

    def test_tout_arreter_sans_travail(self):
        with patch.object(self.engine, "unload"):
            self.assertEqual(self.post("/api/stop-all", {}), {"stopped": [], "left": [], "notes": []})

    def test_ce_qui_ne_s_arrete_pas_est_dit(self):
        job = SimpleNamespace(running=True, halt=lambda: None, last_run=0)
        with patch.object(self.state, "exam", job), patch.object(self.engine, "unload"):
            r = arret.stop_all(self.state, wait=0.2)
        self.assertEqual((r["stopped"], r["left"]), ([], ["Examen"]))
        self.assertGreater(job.last_run, 0)


if __name__ == "__main__":
    unittest.main()
