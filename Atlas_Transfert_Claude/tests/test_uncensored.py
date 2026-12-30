"""v0.22.0 : niveaux « Non censuré » et « Extrême ». Aucun téléchargement réel, aucun modèle lancé."""
import json
import unittest
from unittest.mock import patch

from atlas import assistant, hub, ollama, uncensored
from atlas.ollama import OllamaError
from atlas.online import local_only
from atlas.resources import select_installed
from tests.test_online import ServerBase

F = uncensored.FAMILY
SMALL, BIG = F + "4b-v2-q4_K_M", F + "14b-v2-q4_K_M"
MACHINES = {
    "vieux PC 4 Go": ({"ram": 4}, "0.6B"),
    "PC 8 Go sans carte": ({"ram": 7.9}, "1.7B"),
    "PC 16 Go sans carte": ({"ram": 15.7}, "8B"),
    "Intel intégré 2 Go, 16 Go": ({"ram": 15.7, "gpu_other": [{"vram": 2, "vendor": "intel"}]}, "8B"),
    "NVIDIA 6 Go": ({"ram": 12, "gpu": [{"vram": 6, "free": 5}]}, "4B"),
    "NVIDIA 8 Go": ({"ram": 15.7, "gpu": [{"vram": 8, "free": 7}]}, "8B"),
    "RX 6800 XT 16 Go": ({"ram": 15.7, "gpu_other": [{"vram": 16, "vendor": "amd"}]}, "14B"),
    "NVIDIA 24 Go": ({"ram": 32, "gpu": [{"vram": 24, "free": 22}]}, "30B (MoE)"),
    "deux cartes": ({"ram": 15.7, "gpu": [{"vram": 8, "free": 8}, {"vram": 12, "free": 12}]}, "14B"),
    "matériel non détecté": ({}, "0.6B"),
}


class ChoiceTests(unittest.TestCase):
    def test_taille_selon_la_machine(self):
        for name, (hw, label) in MACHINES.items():
            with self.subTest(name):
                self.assertEqual(uncensored.choose(hw, set())["recommended"]["label"], label)

    def test_processeur_seul(self):
        hw = MACHINES["RX 6800 XT 16 Go"][0]
        self.assertEqual(uncensored.choose(hw, set(), cpu_only=True)["recommended"]["label"], "8B")

    def test_choix_stable_quand_la_carte_est_occupee(self):
        libre, prise = ({"ram": 16, "ram_free": f, "gpu": [{"vram": 16, "free": f}]} for f in (15, 1))
        self.assertEqual(uncensored.choose(libre, set()), uncensored.choose(prise, set()))

    def test_le_materiel_change(self):
        small, big = MACHINES["NVIDIA 6 Go"][0], MACHINES["RX 6800 XT 16 Go"][0]
        plus = uncensored.choose(big, {SMALL})        # nouvelle carte : l'ancien répond, le plus gros est proposé
        self.assertEqual((plus["model"]["name"], plus["recommended"]["name"]), (SMALL, BIG))
        moins = uncensored.choose(small, {BIG})       # carte retirée : le gros ne sert plus
        self.assertEqual((moins["model"], moins["recommended"]["name"], moins["too_big"]), (None, SMALL, True))
        self.assertEqual(uncensored.choose(small, {BIG, SMALL})["model"]["name"], SMALL)


class StrongerTests(unittest.TestCase):
    """v0.71.0 : une IA plus forte, au choix. La taille conseillée ne change pas."""
    MODELS = json.loads(hub.BUNDLED.read_text(encoding="utf-8"))["models"]

    def pick(self, machine, installed=(), **options):
        return uncensored.stronger(machine, self.MODELS, set(installed), **options)

    def test_carte_16_go(self):
        hw = {"ram": 32, "ram_free": 20, "gpu_other": [{"vram": 16, "vendor": "amd"}]}
        r = self.pick(hw)
        self.assertIn("Qwen3.8-27B", r["name"])
        self.assertTrue(uncensored.is_uncensored(r["name"]))
        self.assertFalse(r["installed"])
        self.assertIn("presque toute ta carte de 16 Go", r["warning"])
        self.assertNotIn("mémoire vive libre", r["warning"])
        self.assertEqual(uncensored.choose(hw, {BIG, r["name"]})["model"]["name"], BIG)       # la 14B reste par défaut
        self.assertEqual(uncensored.choose(hw, {BIG, r["name"]}, preferred=r["name"])["model"]["name"], r["name"])
        self.assertTrue(self.pick(hw, [r["name"]])["installed"])

    def test_memoire_juste(self):
        self.assertIn("2,5 Go de mémoire vive libre", self.pick({"ram": 32, "ram_free": 2.5, "gpu_other": [{"vram": 16}]})["warning"])

    def test_jamais_trop_grosse(self):
        self.assertIsNone(self.pick({"ram": 4}))
        self.assertIsNone(self.pick({}))
        for hw, _ in MACHINES.values():
            r = self.pick(hw)
            if r:
                self.assertNotEqual(hub.fit(hw, r["gb"])[0], "erreur")

    def test_processeur_seul(self):
        r = self.pick({"ram": 15.7, "gpu_other": [{"vram": 16}]}, cpu_only=True)
        self.assertNotIn("27B", (r or {}).get("name", ""))


class ReservedForChatTests(unittest.TestCase):
    hw = {"ram": 64, "ram_free": 60, "gpu": [], "gpu_other": []}

    def test_jamais_choisi_d_office(self):
        items = [{"name": BIG, "size": 9e9}, {"name": "dolphin-uncensored:8b", "size": 5e9}, {"name": "qwen3:0.6b", "size": 5e8}]
        self.assertEqual(select_installed(items, self.hw)[0], "qwen3:0.6b")
        with self.assertRaises(ValueError):
            select_installed(items[:2], self.hw)

    def test_taches_de_fond(self):
        self.assertEqual([local_only(m) for m in (BIG, "qwen3:4b", "auto")], ["auto", "qwen3:4b", "auto"])

    def test_connecteurs_demandent_toujours(self):
        tools = {"a": {"policy": "auto", "label": "A"}, "b": {"policy": "ask", "label": "B"}}
        self.assertEqual({t["policy"] for t in uncensored.ask_first(tools).values()}, {"ask"})
        self.assertEqual(tools["a"]["policy"], "auto")          # le réglage enregistré ne change pas
        self.assertIsNone(uncensored.ask_first(None))

    def test_consigne(self):
        self.assertIn(uncensored.NORMAL_RULE, assistant.SYSTEM)
        for level in ("libre", "extreme"):        # les limites restent, même en « Extrême »
            for word in ("tort grave", "armes", "virus", "piratage", "mineur"):
                self.assertIn(word, uncensored.LEVELS[level])


class ServerTests(ServerBase):
    def setUp(self):
        super().setUp()
        self.addCleanup(self.state.engine.close)
        self.names = ["qwen3:4b", SMALL]
        self.hw = {"ram": 32, "ram_free": 20, "gpu": [], "gpu_other": [{"name": "Radeon", "vram": 16, "vendor": "amd"}], "cores": 8}
        e = self.state.engine
        self.calls = []

        def chat(model, messages, **kw):
            self.calls.append((model, messages))
            e.last_metrics = {}
            return "réponse"
        for p in (patch.object(e, "model_items", lambda: [{"name": n, "size": 3e9} for n in self.names]),
                  patch.object(e, "refresh_hardware", lambda force=False: self.hw), patch.object(e, "chat", chat),
                  patch.object(e, "capabilities", lambda m: []), patch.object(e, "ready", lambda: True), patch.object(e, "close", lambda: None)):
            p.start()
            self.addCleanup(p.stop)

    def ask(self, status=200, **kw):
        return super().ask("Bonjour", status, **{"model": "auto", "skills_mode": "off", **kw})

    def test_plus_forte_proposee_sans_etre_imposee(self):
        self.names = ["qwen3:4b", BIG]
        view = self.state.uncensored_view()
        self.assertEqual((view["model"]["name"], view["stronger"]["installed"]), (BIG, False))
        self.names.append(view["stronger"]["name"])
        self.assertEqual(self.state.uncensored_view()["model"]["name"], BIG)
        self.state.hub.use_free(view["stronger"]["name"])
        self.assertEqual(self.state.uncensored_view()["model"]["name"], view["stronger"]["name"])

    def test_chat(self):
        with patch.object(self.state.evolutive, "observe") as observe:
            r = self.ask(level="libre")
            self.assertEqual((self.calls[-1][0], r["metadata"]["uncensored"]), (SMALL, True))
            system = self.calls[-1][1][0]["content"]
            self.assertIn(uncensored.FREE_RULE, system)
            self.assertNotIn(uncensored.NORMAL_RULE, system)
            observe.assert_not_called()
            r = self.ask()
            self.assertEqual(self.calls[-1][0], "qwen3:4b")
            self.assertNotIn("uncensored", r["metadata"])
            self.assertIn(uncensored.NORMAL_RULE, self.calls[-1][1][0]["content"])
            observe.assert_called_once()

    def test_extreme(self):
        r = self.ask(level="extreme")
        self.assertEqual((self.calls[-1][0], r["metadata"]["level"]), (SMALL, "extreme"))
        self.assertIn(uncensored.EXTREME_RULE, self.calls[-1][1][0]["content"])
        self.ask(400, level="total")

    def test_passe_avant_une_ia_en_ligne(self):
        self.ask(level="libre", model="en-ligne:auto")
        self.assertEqual(self.calls[-1][0], SMALL)
        self.assertEqual(self.srv.posts, [])

    def test_modele_absent(self):
        self.names.remove(SMALL)
        r = self.ask(400, level="libre")
        self.assertEqual(self.calls, [])
        self.assertIn("pas installé", r["error"])

    def test_installation(self):
        with patch.object(self.state.engine, "pull") as pull, patch("atlas.model_catalog.disk_free", return_value=100):
            self.post("/api/uncensored/install", {}, 400)      # sans accord
            pull.assert_not_called()
            self.post("/api/uncensored/install", {"confirm": True})
            pull.assert_called_once_with(BIG)
        with patch.object(self.state.engine, "pull") as pull, patch("atlas.model_catalog.disk_free", return_value=5):
            r = self.post("/api/uncensored/install", {"confirm": True}, 400)
            self.assertIn("Place insuffisante", r["error"])
            pull.assert_not_called()

    def test_seulement_un_modele_sans_refus(self):
        self.names[:] = [SMALL]
        with self.assertRaises(OllamaError):
            self.state.engine.resolve("auto")
        self.assertEqual(self.state.engine.resolve(SMALL)[0], SMALL)

    def test_telechargement_limite_a_la_liste(self):
        with self.assertRaises(OllamaError):
            ollama.Engine.pull(self.state.engine, "huihui_ai/autre:latest")


if __name__ == "__main__":
    unittest.main()
