"""v0.71.0 : mémoire de la carte pleine. Atlas recharge l'IA autrement au lieu d'afficher l'erreur 500 du moteur."""
import io
import json
import os
import threading
import types
import unittest
from unittest.mock import patch

from atlas import place
from atlas.ollama import Engine, OllamaError

# Erreur réelle d'une carte de 16 Go dont une autre application occupait 7 Go.
ERROR = ('Ollama : erreur HTTP 500. {"error":"llama-server reported out-of-memory during startup: ggml_vulkan: Failed to allocate pinned memory\\n'
         'ggml_backend_buft_alloc_buffer_n_default: failed to allocate Vulkan0 buffer of size 1073741824\\n'
         'llama_init_from_model: failed to initialize the context: failed to allocate buffer for kv cache"}')
MODEL = "atlas-dense:14b"


class Machine:
    """Faux Ollama : refuse de charger tant que ``fits(options)`` est faux."""

    def __init__(self, fits, ram=20.0, loaded=(), card=None):
        self.fits, self.loaded, self.asked, self.said = fits, list(loaded), [], []
        e = self.engine = Engine.__new__(Engine)
        e.generation_lock, e.tight, e.cancel_event = threading.Lock(), place.Tight(), threading.Event()
        e.tags, e.ready, e.tell = lambda: [MODEL], lambda: True, self.said.append
        e.model_items = lambda: [{"name": MODEL, "size": 9.3e9}]
        e.refresh_hardware = lambda force=False: {"ram_free": ram}
        if card is not None:
            e.card_space = lambda: {"free": card, "holders": [("strata.exe", 5.6), ("dwm.exe", .4)], "ram": [("vmmem", 4.2), ("python.exe", 9)]}

    def request(self, path, payload=None, timeout=0):
        if path == "/api/show":
            return io.BytesIO(json.dumps({"model_info": {"qwen3.block_count": 40}}).encode())
        if path == "/api/ps":
            return io.BytesIO(json.dumps({"models": [{"name": n} for n in self.loaded]}).encode())
        if path == "/api/generate":
            self.loaded.remove(payload["model"])
            return io.BytesIO(b"{}")
        self.asked.append({k: payload["options"].get(k) for k in ("num_ctx", "num_gpu")})
        if not self.fits(payload["options"], self.loaded):
            raise OllamaError(ERROR)
        return io.BytesIO(b'{"message":{"content":"Bonjour"},"done":true,"done_reason":"stop"}\n')

    def chat(self, text="Bonjour", **more):
        with patch("atlas.ollama.request", side_effect=self.request):
            return self.engine.chat(MODEL, [{"role": "user", "content": text}], num_ctx=16384, num_predict=1024, **more)


class PlaceTests(unittest.TestCase):
    def test_contexte_reduit_puis_garde(self):
        m = Machine(lambda o, _: o["num_ctx"] <= 4096)
        self.assertEqual(m.chat(), "Bonjour")
        self.assertEqual([a["num_ctx"] for a in m.asked], [16384, 4096])
        self.assertIn("contexte réduit de 16384 à 4096", m.engine.memory_note)
        self.assertTrue(m.said)
        m.chat()                                               # pas de nouveau chargement raté
        self.assertEqual(m.asked[-1]["num_ctx"], 4096)
        self.assertEqual(len(m.asked), 3)
        self.assertEqual(m.engine.memory_note, "")
        self.assertEqual(m.engine.tight.cap(MODEL, 16384), 4096)

    def test_longue_demande_jamais_coupee(self):
        m = Machine(lambda o, _: "num_gpu" in o)
        m.chat("mot " * 6000)                                  # environ 8 600 tokens : 4096 et 8192 ne suffisent pas
        self.assertEqual(m.asked, [{"num_ctx": 16384, "num_gpu": None}, {"num_ctx": 16384, "num_gpu": 20}])
        m = Machine(lambda o, _: o["num_ctx"] <= 4096 or "num_gpu" in o)
        m.chat()
        m.chat("mot " * 6000)
        self.assertEqual(m.asked[-1], {"num_ctx": 16384, "num_gpu": 20})

    def test_partage_puis_processeur(self):
        m = Machine(lambda o, _: o.get("num_gpu") == 0)
        m.chat()
        self.assertEqual([a["num_gpu"] for a in m.asked], [None, None, 20, 0])
        self.assertIn("processeur", m.engine.memory_note)

    def test_autre_ia_liberee_dabord(self):
        m = Machine(lambda o, loaded: not loaded, loaded=["llama3:8b"])
        m.chat()
        self.assertEqual([a["num_ctx"] for a in m.asked], [16384, 16384])
        self.assertEqual(m.engine.memory_note, "")

    def test_message_clair_et_memoire_vive_protegee(self):
        m = Machine(lambda o, _: False, ram=5.0)
        with self.assertRaises(OllamaError) as caught:
            m.chat()
        self.assertIn("Il reste 5,0 Go de mémoire vive", str(caught.exception))
        self.assertNotIn("ggml", str(caught.exception))
        self.assertEqual([a["num_gpu"] for a in m.asked], [None, None])      # rien sur le processeur : il figerait le PC

    def test_arret_pendant_les_essais(self):
        m = Machine(lambda o, _: False)
        m.engine.tell = lambda _: m.engine.cancel_event.set()
        self.assertEqual(m.chat(), Engine.STOPPED)
        self.assertEqual(len(m.asked), 1)

    def test_carte_occupee_par_un_autre_programme(self):
        m = Machine(lambda o, _: o.get("num_gpu", 40) < 40, card=8.5)               # journal du 30/12 : 7,5 Go pris hors d'Ollama
        m.chat()
        self.assertEqual(len(m.asked), 1)                                          # aucun chargement raté
        self.assertEqual(m.asked[0]["num_ctx"], 4096)
        self.assertTrue(20 <= m.asked[0]["num_gpu"] < 40)
        self.assertIn("strata.exe (5,6 Go)", m.engine.memory_note)
        self.assertIn("vmmem (4,2 Go)", m.engine.memory_note)
        self.assertNotIn("python", m.engine.memory_note)
        m.chat()
        self.assertEqual(m.asked[1], m.asked[0])

    def test_carte_libre_rien_ne_change(self):
        m = Machine(lambda *_: True, card=14.0)
        m.chat()
        self.assertEqual(m.asked, [{"num_ctx": 16384, "num_gpu": None}])
        m = Machine(lambda *_: True, card=2.0, loaded=[MODEL])                     # déjà chargée : c'est elle qui occupe la carte
        m.chat()
        self.assertEqual(m.asked, [{"num_ctx": 16384, "num_gpu": None}])
        m = Machine(lambda *_: True, card=10.5)
        m.chat()
        self.assertEqual(m.asked, [{"num_ctx": 4096, "num_gpu": None}])

    def test_aucune_place_nulle_part(self):
        m = Machine(lambda *_: True, card=1.0, ram=6.0)
        with self.assertRaisesRegex(OllamaError, "strata.exe"):
            m.chat()
        self.assertEqual(m.asked, [])

    def test_protection_coupe_un_chargement(self):
        e, seen = Engine.__new__(Engine), []
        e.ready, e.restart, e.child = lambda: True, lambda: seen.append("relance"), types.SimpleNamespace(pid=42)
        with patch("atlas.ollama._kill", side_effect=seen.append):
            self.assertFalse(e.abort_load())                   # rien ne se charge : le moteur n'est pas touché
            e.loading = True
            self.assertTrue(e.abort_load())
        self.assertEqual(seen, [42, "relance"])
        m = Machine(lambda *_: True)

        def cut(path, *a, **k):
            m.engine.cancel_event.set()
            raise OllamaError("connexion coupée")
        m.request = cut
        self.assertEqual(m.chat(), Engine.STOPPED)

    def test_autre_erreur_inchangee(self):
        m = Machine(lambda o, _: True)
        m.request = lambda path, *a, **k: (_ for _ in ()).throw(OllamaError("Ollama : erreur HTTP 500. autre"))
        with self.assertRaisesRegex(OllamaError, "autre"):
            m.chat()
        self.assertFalse(place.is_full("request (4096 tokens) exceeds the available context size"))

    def test_place_mesuree_sous_windows(self):
        from atlas import load
        gpu = load.WindowsGpu.__new__(load.WindowsGpu)
        gpu.held, gpu._rows = "held", lambda _: [(f"pid_{os.getpid()}_luid_0x0_0x1_phys_0", 3 * 2 ** 30), ("pid_999999999_luid_0x0_0x1_phys_0", 2 ** 30)]
        monitor = load.LoadMonitor()
        monitor.gpu = gpu
        monitor.read = lambda: {"gpus": [{"vram_total": 15.9, "vram_used": 7.5}]}
        space = monitor.card_space()
        self.assertAlmostEqual(space["free"], 8.4)
        self.assertEqual([round(g) for _, g in space["holders"]], [3, 1])
        self.assertTrue(space["ram"])


if __name__ == "__main__":
    unittest.main()
