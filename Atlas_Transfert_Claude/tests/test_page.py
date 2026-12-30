"""Pages web (v0.45.0) : styles, retouches, contrôle, sites de plusieurs pages, ambiance d'un site."""
import base64
import io
import json
import re
import tempfile
import unittest
import zipfile
from pathlib import Path

from atlas import artifacts, files, page
from atlas.page import blocs, couleurs, site, styles
from atlas.page.source import Tree
from atlas.web import WebError

SIMPLE = """<!DOCTYPE html><html lang="fr" data-atlas data-style="artisan"><head><title>Le Fournil</title></head><body>
<header><strong>Le Fournil</strong><nav><a href="#pains">Pains</a></nav></header><main>
<section class="hero"><div><h1>Du pain chaud</h1><p>Levain maison.</p><a class="btn" href="#pains">Voir</a></div><figure data-image="collines" data-icone="croissant"></figure></section>
<section id="pains"><h2>Nos pains</h2><div class="cartes"><article><i data-icone="heart"></i><h3>Miche</h3><p>Bonne.</p></article><article><h3>Baguette</h3><p>Dorée.</p></article></div></section>
</main><footer>Boulangerie</footer></body></html>"""


def number(text, tag, rank=0):
    return [n for n in Tree(page.normalise(text)).nodes if n.tag == tag][rank].n


PAIRS = [("ink", "bg", 4.5), ("cardink", "card", 4.5), ("bandink", "band", 4.5), ("on", "acc", 4.5), ("lien", "bg", 4.5)]


class Styles(unittest.TestCase):
    def test_textes_lisibles_dans_tous_les_styles(self):
        self.assertGreaterEqual(len(styles.STYLES), 15)
        for name in styles.STYLES:
            for accent, second in (("", ""), ("#ffe600", ""), ("#1e40ff", "#00c2a8"), ("#777777", "#ffffff"), ("#000000", "#ffffff"), ("#e11d48", "#111111")):
                light, dark, _ = styles.palettes(name, accent, second)
                for mode, p in (("clair", light), ("sombre", dark)):
                    for ink, ground, least in PAIRS:
                        with self.subTest(style=name, accent=accent, mode=mode, paire=ink + "/" + ground):
                            self.assertGreaterEqual(round(couleurs.contrast(p[ink], p[ground]), 2), least)

    def test_polices_presentes_et_sous_licence(self):
        for family, weights, *_ in styles.FONTS.values():
            for _, file in weights:
                self.assertEqual(page.font_file(file)[:4], b"wOF2", family)
        self.assertIn("Open Font License", (page.HERE / "polices/LICENCES.txt").read_text(encoding="utf-8"))
        self.assertIn("ISC", (page.HERE / "LICENCE_ICONES.txt").read_text(encoding="utf-8"))


class Demande(unittest.TestCase):
    def test_reconnait_une_page(self):
        for t in ("crée une page web pour ma boulangerie", "Fais-moi un site pour mon club de judo", "je voudrais un portfolio de photos", "Améliore cette page web : data-atlas"):
            self.assertTrue(page.wants_page(t), t)
        for t in ("crée un jeu snake en html", "résume cette page web", "fais un script python", "crée une page web avec ton propre CSS", "bonjour"):
            self.assertFalse(page.wants_page(t), t)

    def test_agent_design_et_skill_d_office(self):
        from atlas.skill_select import Selector
        from atlas.skills import Library
        with tempfile.TemporaryDirectory() as d:
            select = Selector(Path(d), Library(Path(d))).select
            agent, skills = select("crée une page web pour ma boulangerie")
            self.assertEqual((agent["id"], skills[0]["id"]), ("builtin:agent:design", "builtin:skill:belle-page-web"))
            self.assertLess(len(skills[0]["body"]), 2200)
            self.assertEqual(select("crée une page web", max_skills=0)[1], [])
            self.assertNotEqual((select("corrige ce bug python")[0] or {}).get("id"), "builtin:agent:design")

    def test_consigne_donnee_a_l_ia(self):
        from atlas import assistant

        class Engine:
            seen = None

            def tags(self):
                return {"m": {}}

            def chat(self, model, messages, **_):
                self.seen = messages
                return "ok"

        class Memory:
            past = []

            def messages(self, chat, *a, **k):
                return self.past

            def relevant(self, *a, **k):
                return []

            titled = relevant

        def ask(text, history=(), num_ctx=8192):
            e, m = Engine(), Memory()
            m.past = list(history)
            assistant.reply(e, m, 1, text, "m", web_mode="off", num_ctx=num_ctx)
            return e.seen
        self.assertIn("data-atlas", ask("crée une page web pour un café")[0]["content"])
        self.assertNotIn("data-atlas", ask("quelle heure est-il ?")[0]["content"])
        self.assertNotIn("data-atlas", ask("crée une page web pour un café", num_ctx=2048)[0]["content"])
        long = "```html\n" + SIMPLE + "x" * 3000 + "FIN\n```"
        seen = ask("ajoute des tarifs", [{"role": "user", "content": "une page"}, {"role": "assistant", "content": long}])
        self.assertIn("data-atlas", seen[0]["content"])
        self.assertIn("FIN", seen[2]["content"])


class Habillage(unittest.TestCase):
    def test_page_autonome(self):
        out = page.finish(SIMPLE)
        self.assertIn("@font-face", out)
        self.assertIn("<svg", out)
        self.assertNotRegex(out, r"""(?:src|href)=["']https?://""")
        self.assertNotIn("data-a=", out)
        self.assertNotIn("ATELIER", out)
        self.assertIn("ATELIER", page.preview(SIMPLE))

    def test_fichier_html_du_chat(self):
        self.assertTrue(b"@font-face" in files.build("page.html", SIMPLE)[1])
        plain = "<!DOCTYPE html><html><body><p>Rien à changer</p></body></html>"
        self.assertEqual(page.finish(plain), plain)

    def test_ecritures_des_petites_ia(self):
        """Relevé dans de vraies réponses de Qwen3 1.7B et 4B."""
        self.assertEqual([page.find_icon(*a) for a in (("pain",), ("gâteau",), ("heart",), ("zzz", "Nos livraisons"), ("zzz",), ("",))],
                         ["wheat", "cake-slice", "heart", "truck", "sparkles", ""])
        one = SIMPLE.replace("<main>", '<main data-page="Accueil" id="accueil">').replace('data-style="artisan"', 'data-style="artiste"').replace("</head>", '<link rel="stylesheet" href="style.css"></head>')
        out = page.finish(one)
        self.assertIn(">Pains</a>", out)                        # une seule page : son menu reste
        self.assertNotIn('href="style.css"', out)
        self.assertIn(page.describe(one)["style"], styles.STYLES)
        long = SIMPLE.replace("</main>", "<section><h2>A</h2><p>a</p></section><section><h2>H</h2><dl class='horaires'><dt>Lundi</dt><dd>9 h</dd></dl></section></main>")
        self.assertRegex(page.finish(long), r'<section class="bande"[^>]*><h2>H</h2>')
        self.assertNotIn('class="bande"', page.finish(SIMPLE))

    def test_page_d_ailleurs_puis_retour(self):
        old = '<!DOCTYPE html><html><head><title>V</title><style>body{color:red}</style></head><body><h1 style="color:pink">V</h1></body></html>'
        self.assertNotIn("@font-face", page.preview(old))
        worked = page.change(old, {"do": "reglage", "valeurs": {"style": "ocean"}})
        self.assertIn("color:red", worked)                      # rien n'est perdu dans le code
        self.assertNotIn("color:red", page.finish(worked))
        self.assertNotIn("color:pink", page.finish(worked))


class Retouches(unittest.TestCase):
    def test_reglages(self):
        t = page.change(SIMPLE, {"do": "reglage", "valeurs": {"style": "luxe", "mode": "sombre", "accent": "#123456", "anim": False}})
        d = page.describe(t)
        self.assertEqual((d["style"], d["mode"], d["accent"], d["anim"]), ("luxe", "sombre", "#123456", False))
        for bad in ({"style": "inconnu"}, {"accent": "red;}body{display:none"}, {"mode": "x"}):
            try:
                out = page.change(SIMPLE, {"do": "reglage", "valeurs": bad})
            except ValueError:
                continue
            self.assertNotIn("display:none", page.finish(out))
            self.assertEqual(page.describe(out)["style"], "artisan")

    def test_texte_nettoye(self):
        n = number(SIMPLE, "h1")
        out = page.change(SIMPLE, {"do": "texte", "n": n, "valeur": 'Bon <b>pain</b><script>alert(1)</script><img src=x onerror=alert(1)><a href="javascript:alert(1)">x</a>'})
        self.assertIn("Bon <b>pain</b>", out)
        for bad in ("alert(1)</script>", "onerror", "javascript:"):
            self.assertNotIn(bad, out.split("</h1>")[0])

    def test_lien_couleur_image_refuses(self):
        a, h, f = number(SIMPLE, "a", 1), number(SIMPLE, "h1"), number(SIMPLE, "figure")
        for op in ({"do": "lien", "n": a, "valeur": "javascript:alert(1)"}, {"do": "couleur", "n": h, "valeur": "red;background:url(x)"},
                   {"do": "image", "n": f, "valeur": "https://espion.example/x.png"}, {"do": "texte", "n": 99999, "valeur": "x"}, {"do": "inconnu", "n": 1},
                   {"do": "bloc", "nom": "../x"}, {"do": "mail", "valeur": 'a@b"><script>'}):
            with self.subTest(op=op), self.assertRaises(ValueError):
                page.change(SIMPLE, op)
        self.assertIn('href="https://exemple.fr"', page.change(SIMPLE, {"do": "lien", "n": a, "valeur": "https://exemple.fr"}))

    def test_deplacer_dupliquer_supprimer(self):
        n = number(SIMPLE, "article")
        names = lambda t: re.findall(r"<h3>(.*?)</h3>", t)
        self.assertEqual(names(page.change(SIMPLE, {"do": "descendre", "n": n})), ["Baguette", "Miche"])
        self.assertEqual(names(page.change(SIMPLE, {"do": "dupliquer", "n": n})), ["Miche", "Miche", "Baguette"])
        self.assertEqual(names(page.change(SIMPLE, {"do": "supprimer", "n": n})), ["Baguette"])

    def test_tous_les_blocs(self):
        for name in blocs.BLOCS:
            out = page.change(SIMPLE, {"do": "bloc", "nom": name, "page": None})
            self.assertGreater(len(out), len(SIMPLE) + 80, name)
            self.assertIn("</html>", page.finish(out))

    def test_corriger(self):
        old = '<!DOCTYPE html><html><head></head><body><p style="color:#ccc">Pâle</p></body></html>'
        n = number(old, "p")
        out = page.change(old, {"do": "corriger", "problemes": [{"genre": "contraste", "n": n, "fond": "#dddddd", "texte": "#cccccc"}, {"genre": "deborde", "n": n}]})
        ink = re.search(r"color:\s*(#[0-9a-f]{6})", out)[1]
        self.assertGreaterEqual(couleurs.contrast(ink, "#dddddd"), 4.5)
        self.assertIn("data-repare-large", out)
        restyled = page.change(out, {"do": "reglage", "valeurs": {"style": "net"}})
        self.assertNotIn(ink, re.search(r"<p[^>]*>", page.finish(restyled))[0])      # une correction ne suit pas un nouveau style

    def test_trois_versions(self):
        v = page.versions(SIMPLE)
        self.assertEqual(len({x["valeurs"]["style"] for x in v}), 3)


class Sites(unittest.TestCase):
    def test_zip(self):
        t = page.change(SIMPLE, {"do": "page", "titre": "Contact", "modele": "contact"})
        t = page.change(t, {"do": "mail", "valeur": "nom@exemple.fr"})
        d = page.describe(t)
        self.assertEqual([p["titre"] for p in d["pages"]], ["Accueil", "Contact"])
        shown = page.preview(t)
        self.assertRegex(re.search(r"<nav.*?</nav>", shown, re.S)[0], "Accueil.*Contact")
        self.assertRegex(re.search(r"<nav.*?</nav>", page.finish(t), re.S)[0], "Accueil.*Contact")
        name, data = site.export(t)
        z = zipfile.ZipFile(io.BytesIO(data))
        names = set(z.namelist())
        self.assertIn("index.html", {Path(n).name for n in names})
        for n in (n for n in names if n.endswith(".html")):
            code = z.read(n).decode()
            for link in re.findall(r'(?:href|src)="([^"#:]+)(?:#[^"]*)?"', code):
                self.assertIn((Path(n).parent / link).as_posix(), names, link)
            self.assertNotIn("data:font", code)
        self.assertTrue(any(n.endswith(".woff2") for n in names))
        self.assertTrue(any("LICENCE" in n.upper() for n in names))
        self.assertEqual(len(page.describe(page.change(t, {"do": "retirer-page", "id": d["pages"][1]["id"]}))["pages"]), 1)

    def test_ambiance(self):
        html = '<html><head><style>body{background:#0b0b10;color:#fff;font-family:Georgia,serif}a.btn{background:#ff4d00;border-radius:30px}h1{color:#ff4d00}</style></head><body><h1>Secret à ne pas copier</h1></body></html>'
        mood = site.mood("https://exemple.fr", lambda url, **k: (url, "text/html", html.encode()))
        self.assertNotIn("Secret", json.dumps(mood))
        out = page.change(SIMPLE, {"do": "reglage", "valeurs": mood})
        self.assertIn(page.describe(out)["style"], styles.STYLES)
        for bad in ("http://127.0.0.1/", "http://192.168.1.1/", "http://[::1]/"):
            with self.subTest(url=bad), self.assertRaises(WebError):
                site.mood(bad)


class Magasin(unittest.TestCase):
    def setUp(self):
        from atlas.memory import Memory
        self.dir = tempfile.TemporaryDirectory()
        self.memory = Memory(Path(self.dir.name) / "a.db")
        self.store = page.Store(self.memory)
        self.state = type("S", (), {"pages": self.store, "memory": self.memory, "artifacts": artifacts.Artifacts()})()

    def tearDown(self):
        self.dir.cleanup()

    def ask(self, action, **data):
        return page.post(self.state, action, data)

    def test_garde_puis_oublie_avec_la_discussion(self):
        chat = self.memory.new_chat()
        r = self.ask("changer", contenu=SIMPLE, original=SIMPLE, chat=chat, ops=[{"do": "reglage", "valeurs": {"style": "pop"}}])
        self.assertEqual(r["style"], "pop")
        again = self.ask("ouvrir", original=SIMPLE, chat=chat)
        self.assertTrue(again["retouchee"])
        self.assertEqual(again["contenu"], r["contenu"])
        self.assertEqual(self.ask("garder", contenu="", original=SIMPLE, chat=chat, origine=True)["style"], "artisan")
        self.assertFalse(self.ask("ouvrir", original=SIMPLE, chat=chat).get("retouchee"))
        self.ask("changer", contenu=SIMPLE, original=SIMPLE, chat=chat, ops=[{"do": "reglage", "valeurs": {"style": "pop"}}])
        self.memory.delete_chat(chat)
        self.assertFalse(self.ask("ouvrir", original=SIMPLE, chat=chat).get("retouchee"))

    def test_apercu_isole(self):
        r = self.ask("ouvrir", original=SIMPLE, chat=0)
        self.assertRegex(r["url"], r"^/|^http://127\.0\.0\.1")

    def test_actions(self):
        self.assertEqual(len(self.ask("versions", contenu=SIMPLE)["versions"]), 3)
        self.assertIn("@font-face", self.ask("finie", contenu=SIMPLE)["contenu"])
        self.assertEqual(base64.b64decode(self.ask("site", contenu=SIMPLE)["data"])[:2], b"PK")
        with self.assertRaises((ValueError, KeyError)):
            self.ask("inconnue")


if __name__ == "__main__":
    unittest.main()
