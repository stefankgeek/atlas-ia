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
STATIC = Path(__file__).parents[1] / "atlas" / "static"
CSS = (STATIC / "style.css").read_text(encoding="utf-8")
THEMES = (STATIC / "themes.css").read_text(encoding="utf-8")
PALETTES = {name: dict(re.findall(r"(--[\w-]+):(#[0-9a-f]{6})", body)) for name, body in re.findall(r"^\[data-palette=(\w+)\]\{([^}]+)\}", THEMES, re.M)}
# Les 29 entrées du menu avant la v0.30.0 : aucune ne doit disparaître.
OLD = ["guide", "manual", "direction", "installed", "catalogue", "rig", "brain", "skills", "studio", "explorer", "teacher", "exam", "lab", "learning",
       "managed", "storage", "cluster", "connectors", "online", "speech", "personal", "memory", "activity", "diag", "settings"]


def contrast(a, b):
    """Rapport de contraste WCAG : 4,5 au moins pour un texte."""
    def light(color):
        rgb = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        return sum(w * (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4) for w, c in zip((0.2126, 0.7152, 0.0722), rgb))
    high, low = sorted((light(a), light(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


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

    def test_chaque_theme_a_sa_carte_et_ses_couleurs(self):
        cards = re.findall(r'data-palette="(\w+)" data-theme="(\w+)"></i></span><span><input type="radio" name="theme" id="theme-(\w+)" value="(\w+)">', HTML)
        shown = {value: (mode, "" if palette == "classique" else palette) for palette, mode, ident, value in cards if ident == value != "auto"}
        self.assertEqual(shown, interface.ATTRIBUTES)
        self.assertEqual(set(PALETTES), {p for _, p in interface.ATTRIBUTES.values() if p})
        self.assertEqual(len({frozenset(p) for p in PALETTES.values()}), 1, "une couleur manque dans un thème")
        used = set(re.findall(r"var\((--t-[\w-]+)", "".join((STATIC / f).read_text(encoding="utf-8") for f in ("style.css", "atelier.css", "noyau.css"))))
        shared = set(re.findall(r"(--t-[\w-]+):(?:var|color-mix)", THEMES))
        self.assertEqual(used - shared - set(PALETTES["sable"]), set())

    def test_les_textes_restent_lisibles(self):
        pairs = [(t, b) for t in ("--ink", "--sub", "--accent-text") for b in ("--bg", "--paper", "--soft", "--t-field", "--t-tint", "--t-mine")]
        pairs += [(t, b) for t in ("--nav-text", "--t-nav-sub", "--t-nav-mark") for b in ("--nav", "--t-nav-raise")]
        pairs += [("--nav-text", "--t-nav-raise2")] + [("#ffffff", b) for b in ("--accent", "--accent-dark", "--t-nav-raise2", "--t-code-btn2")]
        pairs += [("#e1eeec", b) for b in ("--t-code", "--t-code-bar", "--t-code-btn")] + [("#93adb2", "--t-code")]
        for name, colors in PALETTES.items():
            for text, back in pairs:
                with self.subTest(name, texte=text, fond=back):
                    self.assertGreaterEqual(contrast(colors.get(text, text), colors[back]), 4.5)

    def test_neural_live_lisible_dans_chaque_theme(self):
        script = (STATIC / "neural.js").read_text(encoding="utf-8")
        regions = re.findall(r'(\w+):\{name:"[^"]+",c:\[\[([^\]]+)\],\[([^\]]+)\]\]', script)
        self.assertEqual(len(regions), 12)
        backs = {**{n: (interface.ATTRIBUTES[n][0], p["--bg"], p["--paper"]) for n, p in PALETTES.items()},
                 "clair": ("light", "#f4f6f7", "#ffffff"), "sombre": ("dark", "#101a1e", "#18262b")}
        for name, (mode, *colors) in backs.items():
            for region, dark, light in regions:
                text = "#" + "".join(f"{round(float(v) * 255):02x}" for v in (light if mode == "light" else dark).split(","))
                for back in colors:
                    with self.subTest(name, region=region, fond=back):
                        self.assertGreaterEqual(contrast(text, back), 4.5)
        self.assertIn('href="/themes.css"', (STATIC / "neural.html").read_text(encoding="utf-8"))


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
        self.post("/api/interface", {"theme": "lavande"})
        self.assertIn('<html lang="fr" data-theme="light" data-palette="lavande" data-expert="1">', self.page())

    def test_qualite_de_la_3d_est_gardee(self):
        self.post("/api/interface", {"neural": "low"})
        self.post("/api/interface", {"theme": "auto"})
        self.assertIn('data-neural="low"', self.page())
        self.post("/api/interface", {"neural": "énorme"}, 400)
        self.post("/api/interface", {"neural": "auto"})
        self.assertNotIn("data-neural", self.page())

    def test_signe_de_vie(self):
        self.assertIn('src="/pouls.js"', self.page())
        self.assertTrue(self.post("/api/pouls", {"id": "a", "seen": True})["ok"])
        self.assertIn("a", self.state.pulse.pages)
        self.post("/api/pouls", {"id": "a", "seen": False})
        self.assertEqual(self.state.pulse.pages, {})
        self.post("/api/pouls", {}, 400)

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
