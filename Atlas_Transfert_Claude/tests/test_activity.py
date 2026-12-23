"""v0.22.0 : activité en direct (écran, fenêtre noire, console)."""
import ast
import http.client
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas import activity
from atlas.activity import Activity, Watcher, follow
from tests.test_online import ServerBase

APP = Path(__file__).resolve().parents[1]


class JournalTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.a = Activity(self.path)

    def test_secrets_masques_et_ligne_unique(self):
        for secret in ("sk-abcdefghijklmnop1234", "gsk_abcdefghijklmnop1234", "ghp_abcdefghijklmnop1234", "mot de passe: soleil", "Bearer abc.def", "moi@exemple.fr", "x" * 50):
            self.a.say("erreur", f"Échec avec {secret}\n\x1b[2Jfin")
        text = (self.path / activity.FILE).read_text(encoding="utf-8")
        for secret in ("sk-abc", "gsk_abc", "ghp_abc", "soleil", "abc.def", "exemple.fr", "xxxxx", "\x1b"):
            self.assertNotIn(secret, text)
        self.assertEqual(len(text.splitlines()), len(self.a.since()))

    def test_repetition_reprise_et_taille(self):
        self.a.say("ia", "Pareil")
        self.a.say("ia", "Pareil")
        self.a.say("ia", "Autre")
        self.assertEqual([r["text"] for r in self.a.since(1)], ["Autre"])
        with patch.object(activity, "MAX_FILE", 5):
            self.a.say("ia", "Nouveau départ")
        self.assertEqual(len((self.path / activity.FILE).read_text(encoding="utf-8").splitlines()), 1)

    def test_ecriture_impossible_sans_effet(self):
        with patch.object(Path, "open", side_effect=OSError("disque plein")):
            self.a.say("ia", "Toujours affiché")
        self.assertEqual(self.a.since()[0]["text"], "Toujours affiché")

    def test_reglage_garde(self):
        self.assertTrue(self.a.at_start)
        self.a.configure({"at_start": False})
        self.assertFalse(Activity(self.path).at_start)

    def test_la_fenetre_suit_le_fichier(self):
        file, seen, steps = self.path / "a.log", [], iter(["un\ndeux\n", "deux\ntrois é", "deux\ntrois é\n", "neuf\n"])
        turns = iter([True] * 4 + [False])
        file.write_bytes(b"un\n")     # comme Atlas : pas de retour chariot, même sous Windows

        def wait():
            file.write_bytes(next(steps).encode())
        # 2e contenu : même début, ligne incomplète ; dernier : fichier reparti de zéro.
        follow(file, seen.append, lambda: next(turns), wait)
        self.assertEqual((seen[0], seen[1], seen[-1]), ("un", "deux", "neuf"))
        self.assertTrue(all("\ufffd" not in x for x in seen))

    def test_vraie_fenetre(self):
        """Processus réel : il affiche les lignes et s'arrête avec Atlas."""
        parent = subprocess.Popen([sys.executable, "-c", "input()"], stdin=subprocess.PIPE)
        self.a.say("memoire", "modèle chargé é")
        p = subprocess.Popen([sys.executable, "-m", "atlas.activity", "--data-dir", str(self.path), "--pid", str(parent.pid)], cwd=APP, stdout=subprocess.PIPE)
        out = []
        reader = threading.Thread(target=lambda: out.extend(p.stdout), daemon=True)
        reader.start()
        try:
            for _ in range(200):
                if any("modèle chargé é" in x.decode("utf-8") for x in out):
                    break
                time.sleep(0.1)
            else:
                self.fail(out)
        finally:
            parent.communicate(b"\n", timeout=10)
        self.assertEqual(p.wait(timeout=15), 0)
        reader.join(5)
        p.stdout.close()

    @unittest.skipUnless(os.name == "nt", "fenêtre Windows")
    def test_fenetre_windows(self):
        self.a.open_window(focus=False)
        self.addCleanup(self.a.close)
        time.sleep(2)
        self.assertTrue(self.a.window_open())
        first = self.a.window
        self.a.open_window()
        self.assertIs(self.a.window, first)
        self.a.close()
        self.assertIsNotNone(first.wait(timeout=10))

    def test_aucune_console_involontaire(self):
        """Lancé par Atlas-IA.exe, un programme démarré sans « creationflags » ouvre une fenêtre noire vide."""
        console = {"gguf.py", "mobile.py", "rpc_worker.py"}      # outils lancés à la main dans une console
        allowed = ('"lspci"', '[exe,"pull",image])')             # Linux seulement ; PREPARER_TESTS.bat
        missing = []
        for file in (APP / "atlas").rglob("*.py"):
            source = file.read_text(encoding="utf-8")
            for node in ast.walk(ast.parse(source)):
                if (file.name not in console and isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name)
                        and node.func.value.id == "subprocess" and node.func.attr in ("run", "Popen", "check_output", "call")
                        and not any(k.arg in ("creationflags", None) for k in node.keywords)
                        and not any(a in ast.get_source_segment(source, node) for a in allowed)):
                    missing.append(f"{file.name}:{node.lineno}")
        self.assertEqual(missing, [])


class ServerTests(ServerBase):
    def setUp(self):
        super().setUp()
        self.w = Watcher(self.state, self.state.activity)

    def texts(self):
        return [r["text"] for r in self.state.activity.since()]

    def test_memoire_souvenirs_et_telechargement(self):
        s, loaded = self.state, {"models": [{"name": "qwen3:8b", "size": 6e9, "size_vram": 4e9}]}
        load = {"cpu": {"percent": 12}, "ram": {"percent": 40, "used": 12.8, "total": 32.0}, "gpus": [{"vram_used": 4.1, "vram_total": 8.0}]}

        with patch.object(s.engine, "ready", return_value=True), patch("atlas.ollama.request", lambda *a, **k: Response(loaded)), patch.object(s.load, "read", return_value=load):
            self.w.look()
            s.personal.add("J'aime le café noir")
            loaded["models"] = []
            s.engine.download = {"active": True, "text": "x", "progress": 31}
            s.engine.last_metrics = {"model": "qwen3:8b", "tokens": 120, "tokens_per_sec": 30.5}
            self.w.turn = 3
            self.w.look()
            s.engine.download = {"active": False, "text": "Échec : coupure", "progress": 0}
            self.w.look()
        text = "\n".join(self.texts())
        for wanted in ("Le moteur local est démarré.", "qwen3:8b chargé en mémoire : 4,0 Go sur la carte graphique, 2,0 Go en mémoire vive.", "qwen3:8b retiré de la mémoire",
                       "mémoire vive 12,8 / 32,0 Go, carte graphique 4,1 / 8,0 Go, processeur 12 %", "1 souvenir personnel enregistré (1 en tout).",
                       "Téléchargement de l'IA : 30 %.", "Échec : coupure", "a écrit 120 tokens, 30,5 par seconde."):
            self.assertIn(wanted, text)
        self.assertNotIn("café", text)

    def test_evolutive_sans_texte_des_conversations(self):
        self.w.evolutive()
        self.state.evolutive.store.log("acee", "Désaccord avec l'assistant sur « ma question privée » : ACEE trouve 4.")
        self.state.evolutive.store.log("système", "Moteurs démarrés")
        self.w.evolutive()
        self.assertEqual(len(self.texts()), 2)
        self.assertNotIn("privée", "".join(self.texts()))

    def test_une_panne_n_arrete_pas_le_reste(self):
        with patch.object(self.w, "engine", side_effect=RuntimeError), patch.object(self.state.load, "read", side_effect=OSError):
            self.w.look()

    def test_api(self):
        self.state.activity.say("ia", "Bonjour")
        r = self.get("/api/activity?after=0")
        self.assertEqual((r["rows"][-1]["text"], self.get(f"/api/activity?after={r['last']}")["rows"]), ("Bonjour", []))
        self.assertFalse(self.post("/api/activity/config", {"at_start": False})["window"]["at_start"])
        if os.name != "nt":
            self.assertIn("Windows", self.post("/api/activity/window", {}, 400)["error"])

    def test_question_du_chat(self):
        self.ask("Ma question très privée")
        text = "\n".join(self.texts())
        self.assertIn("Question reçue (23 caractères).", text)
        self.assertIn("Réponse envoyée en", text)
        self.assertNotIn("privée", text)

    def get(self, path):
        c = http.client.HTTPConnection("127.0.0.1", self.app.server_port, timeout=20)
        c.request("GET", path, headers={"X-Local-Token": self.state.token})
        data = json.loads(c.getresponse().read())
        c.close()
        return data


class Response:
    def __init__(self, data):
        self.data = json.dumps(data).encode()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass

    def read(self, *a):
        return self.data


if __name__ == "__main__":
    unittest.main()
