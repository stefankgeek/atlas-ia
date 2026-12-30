"""v0.50.0 : Savoir technique. Fiches, choix des fiches, bibliothèques, discussion. Ni modèle, ni connexion."""
import hashlib
import http.server
import json
import re
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas import savoir
from atlas.savoir import bibliotheques, diagnostic, lecteur_zim
from tests.test_plus import Base

EXPECTED = {
    "ma ps5 ne s'allume plus": "ps5-morte", "ma switch ne charge plus": "switch-charge", "playstation 4 lumière bleue": "ps4-lumiere-bleue",
    "joycon qui dérive": "joycon-derive", "comment tester un mosfet": "mesure-mosfet", "quel équivalent pour un IRFZ44N": "remplacer-mosfet",
    "ma télé a du son mais pas d'image": "tele-noire", "le lave-linge fait disjoncter": "lave-linge-chauffe", "esp32 qui redémarre en boucle": "esp32-brownout",
    "comment trouver un court-circuit": "methode-court-circuit", "mon téléphone est tombé dans l'eau": "methode-liquide", "batterie gonflée que faire": "securite-batterie",
    "carte graphique avec des artefacts": "carte-graphique",
    "mon telephone ne charge plus": "iphone-charge", "le connecteur usb de mon téléphone est cassé": "iphone-charge", "comment souder un composant cms": "methode-soudure"}
OTHER = ("recette de gâteau au chocolat", "écris un poème sur la mer", "résume ce texte sur la guerre froide", "je cherche une photo de chat orange", "fais une page web pour une pizzeria",
         "crée un programme python qui lit un fichier", "quel jeu acheter sur switch", "programme de sport pour perdre du poids", "régler l'alimentation de mon chat", "bonjour", "", "???",
         # v0.58.0 : « connecté » n'est pas un connecteur, et un mot courant isolé ne prouve rien
         "vois tu les telephone connecté sur atlas", "quels appareils sont connectés", "comment se connecter à mon compte google", "comment connecter mon imprimante au wifi",
         "fais moi une alimentation saine et équilibrée", "quelle résistance ont les bactéries aux antibiotiques", "explique la composition d'un gouvernement", "la bobine de fil à coudre",
         "le relais 4x100 m aux jeux olympiques", "quelle est la puissance de ton moteur", "charge le fichier sur mon ordinateur")


class DiagnosticTests(unittest.TestCase):
    """v0.71.0 : chaque arbre mène toujours à une conclusion, et une mesure ne tombe jamais dans un trou."""

    def test_arbres_complets(self):
        trees = diagnostic.trees()
        self.assertGreaterEqual(len(trees), 11)
        for tid, tree in trees.items():
            with self.subTest(tid):
                steps, seen = tree["etapes"], set()
                self.assertTrue(tree["fiches"] and all(f in savoir.sheets() for f in tree["fiches"]))

                def visit(ident, path):
                    self.assertNotIn(ident, path, "boucle")
                    seen.add(ident)
                    s = steps[ident]
                    if s["fin"]:
                        self.assertIn(s["niveau"], diagnostic.LEVELS)
                        self.assertFalse(s["reponses"] or s["mesure"])
                        return
                    self.assertGreaterEqual(len(s["reponses"]), 2)
                    self.assertEqual(len({a["texte"] for a in s["reponses"]}), len(s["reponses"]))
                    ranges = [a for a in s["reponses"] if "min" in a]
                    self.assertEqual(bool(s["mesure"]), bool(ranges))
                    self.assertTrue(all(a["max"] == b["min"] for a, b in zip(ranges, ranges[1:])))
                    for a in s["reponses"]:
                        visit(a["vers"], [*path, ident])
                visit("debut", [])
                self.assertEqual(seen, set(steps), "étape jamais atteinte")

    def test_lien_avec_les_fiches(self):
        self.assertEqual(diagnostic.of("switch-charge"), "switch")
        self.assertEqual(diagnostic.of("securite-batterie"), "")
        for text in ("== a | A\n[debut] Q ?\n- Oui sans suite", "== a | A\n[debut] Q ?\n[debut] R ?"):
            with self.assertRaises(ValueError):
                diagnostic.read(text)


class SheetTests(unittest.TestCase):
    def test_fiches_bien_ecrites(self):
        rows = savoir.sheets()
        self.assertGreaterEqual(len([s for s in rows.values() if s["domaine"] == "depannage"]), 72)
        for sid, s in rows.items():
            with self.subTest(sid):
                self.assertRegex(sid, r"^[a-z0-9-]+$")
                self.assertTrue(s["titre"] and s["texte"] and s["mots"] and s["domaine"] and s["chapitre"])
                self.assertLess(len(s["texte"]), 1300, "trop longue pour une petite IA")
                if s["domaine"] == "depannage":
                    self.assertTrue(s["sources"])
                for x in s["sources"]:
                    self.assertTrue(x["nom"])
                    self.assertRegex(x["lien"], r"^https://[^\s|]+$")

    def test_les_dangers_sont_ecrits(self):
        for sid in ("ps5-morte", "securite-batterie", "securite-condensateur", "tele-noire"):
            self.assertTrue(savoir.sheets()[sid]["danger"], sid)

    def test_bonne_fiche(self):
        for q, sid in EXPECTED.items():
            with self.subTest(q):
                self.assertIn(sid, [s["id"] for s in savoir.find(q)][:2])

    def test_hors_sujet(self):
        for q in OTHER:
            with self.subTest(q):
                self.assertEqual(savoir.find(q), [])

    def test_batterie_gonflee_sans_conseil_de_charge(self):
        """Une fiche de charge à côté ferait dire à une petite IA d'essayer un autre chargeur."""
        self.assertEqual([s["id"] for s in savoir.find("mon telephone ne charge plus, la batterie est gonflée")], ["securite-batterie"])

    def test_texte_donne_a_l_ia(self):
        found = savoir.find("ps5 qui ne s'allume plus et pas d'image hdmi")
        text = savoir.block(found, 900)
        self.assertLess(len(text), 1300)
        self.assertLess(text.index("DANGER"), 250)
        lines = {line for s in found for line in s["texte"].split("\n")}
        for line in text.split("\n")[1:]:
            if line and not line.startswith(("[", "DANGER")):
                self.assertIn(line, lines)                          # jamais coupée au milieu
        self.assertEqual(savoir.block([]), "")


class ReaderTests(unittest.TestCase):
    def test_texte_d_une_page(self):
        html = "<html><nav>Menu</nav><p>Mesure la <b>bobine</b>.<br>Puis le fusible.</p><div class='step-comments'><p>What size?</p></div><script>x()</script><p>Fin<img src=a></p></html>"
        self.assertEqual([x for x in lecteur_zim.read(html).split("\n") if x], ["Mesure la bobine.", "Puis le fusible.", "Fin"])

    def test_seulement_les_reponses(self):
        html = "<div>Accueil</div><div class='s-prose js-post-body'><p>Question</p></div><div class='comment'>bof</div><div class='s-prose'><p>Réponse</p></div>"
        self.assertEqual(lecteur_zim.read(html, "s-prose").split(), ["Question", "Réponse"])

    def test_passages_utiles(self):
        text = "Introduction du guide.\n\n" + "\n\n".join("Texte sans rapport numéro %d, %s" % (i, "bla " * 40) for i in range(20)) + "\n\nLe fusible F1 est coupé."
        out = lecteur_zim.excerpt(text, ["fusible"], 400)
        self.assertTrue(out.startswith("Introduction"))
        self.assertIn("F1", out)
        self.assertLessEqual(len(out), 400)

    def test_nom_de_console(self):
        self.assertTrue(lecteur_zim.speaks("PS5", "La PlayStation 5 Slim"))
        self.assertTrue(lecteur_zim.speaks("PlayStation 5", "une PS5"))
        self.assertFalse(lecteur_zim.speaks("PS5", "une PS4"))


class Mirror(http.server.BaseHTTPRequestHandler):
    body, resume = b"", True

    def do_GET(self):
        start = int(re.sub(r"\D", "", self.headers.get("Range", "0"))) if self.resume else 0
        part = self.body[start:]
        self.server.asked.append(start)
        self.send_response(206 if start else 200)
        self.send_header("Content-Length", str(len(part)))
        self.end_headers()
        self.wfile.write(part)

    def log_message(self, *a):
        pass


class DownloadTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Mirror)
        self.server.asked = []
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.lib = bibliotheques.Libraries(self.tmp.name)
        self.body = bytes(range(256)) * 9000
        base = f"http://127.0.0.1:{self.server.server_port}/"
        latest = {"chemin": "a/objets_2026-10.zim", "nom": "objets_2026-10", "date": "2026-10", "taille": len(self.body), "sha256": hashlib.sha256(self.body).hexdigest()}
        for p in (patch.object(Mirror, "body", self.body), patch.object(Mirror, "resume", True), patch.object(bibliotheques, "MAIN", "http://127.0.0.1:9/"), patch.object(bibliotheques, "MIRROR", base),
                  patch.object(self.lib, "_latest", lambda lid: latest), patch.object(self.lib, "_reader", lambda: None), patch.object(self.lib, "_ask", lambda ask, timeout=0: {"articles": 5, "recherche": True})):
            p.start()
            self.addCleanup(p.stop)

    def run_install(self):
        self.lib.install("objets")
        self.lib.worker.join(30)
        return self.lib.view()

    def test_miroir_puis_reprise(self):
        self.lib.root.mkdir(parents=True)
        self.lib.part("objets").write_bytes(self.body[:1000])
        self.lib.part("objets").with_suffix(".json").write_text(json.dumps({"sha256": hashlib.sha256(self.body).hexdigest()}))
        d = self.run_install()                                      # l'adresse principale ne répond pas : le miroir continue le fichier
        self.assertEqual(d["job"]["error"], "")
        self.assertEqual(self.server.asked, [1000])
        self.assertEqual(self.lib.file("objets").read_bytes(), self.body)
        self.assertEqual(self.lib.ready(), ["objets"])
        self.assertEqual(bibliotheques.Libraries(self.tmp.name).ready(), ["objets"])
        self.assertIn("déjà à jour", self.run_install()["job"]["text"])
        self.assertFalse(any(b["installee"] for b in self.lib.delete("objets")["bibliotheques"]))
        self.assertEqual([p.name for p in self.lib.root.iterdir()], ["bibliotheques.json"])

    def test_fichier_modifie_refuse(self):
        with patch.object(Mirror, "body", self.body[:-1] + b"x"):
            d = self.run_install()
        self.assertIn("abîmé ou modifié", d["job"]["error"])
        self.assertEqual(self.lib.ready(), [])
        self.assertFalse(self.lib.part("objets").exists())

    def test_pause(self):
        with patch.object(self.lib, "_latest", side_effect=lambda lid: self.lib.halt.set() or {"chemin": "a", "nom": "a", "date": "", "taille": 5, "sha256": "0" * 64}):
            d = self.run_install()
        self.assertEqual((d["job"]["active"], d["job"]["error"]), (False, ""))
        self.assertIn("pause", d["job"]["text"])

    def test_refus(self):
        self.assertRaises(ValueError, self.lib.install, "../x")
        self.assertRaises(ValueError, self.lib.delete, "../x")
        with patch("shutil.disk_usage") as disk:
            disk.return_value.free = 10
            self.assertIn("place", self.run_install()["job"]["error"])


class SearchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.lib = bibliotheques.Libraries(self.tmp.name)
        self.lib.root.mkdir(parents=True)
        self.lib.data["installed"] = {"electronique": {}, "ifixit-fr": {}}
        for k in self.lib.data["installed"]:
            self.lib.file(k).write_bytes(b"x")

    class Engine:
        def __init__(self, answer):
            self.answer = answer

        def chat(self, *a, **k):
            return self.answer

    def test_mots_traduits(self):
        t = self.lib.terms("mon régulateur LM7805 chauffe", self.Engine('{"francais":"régulateur, chauffe","anglais":"LM7805 overheating"}'), "m")
        self.assertEqual(t, {"français": ["régulateur", "chauffe"], "anglais": ["LM7805", "overheating"]})
        for bad in ("pas du json", "[]", '{"anglais":3}', "{}"):
            t = self.lib.terms("mon régulateur LM7805 chauffe", self.Engine(bad), "m")
            self.assertIn("LM7805", t["français"])

    def test_pages_et_liens(self):
        pages = [{"titre": "PS4", "chemin": "Tutoriel/Réparer+une+PS4/12", "texte": "…", "note": 2, "bibliotheque": "ifixit-fr"}, {"titre": "Why", "chemin": "questions/1/why", "texte": "…", "note": 1, "bibliotheque": "electronique"}]
        with patch.object(self.lib, "_ask", return_value={"pages": pages[::-1], "erreurs": [{"id": "electronique", "erreur": "x"}]}) as ask:
            found, notes = self.lib.search({"français": ["PS4"], "anglais": ["PS4", "x"]})
            text, meta = self.lib.consult("ma PS4 affiche une lumière bleue")
        self.assertEqual({j["id"] for j in ask.call_args[0][0]["recherches"]}, {"electronique", "ifixit-fr"})
        self.assertEqual([p["lien"] for p in found], ["https://fr.ifixit.com/Tutoriel/R%C3%A9parer+une+PS4/12", "https://electronics.stackexchange.com/questions/1/why"])
        self.assertIn("Electronics Stack Exchange", notes[0])
        self.assertIn("[B1] PS4", text)
        self.assertEqual(meta["fiches"][0]["id"], "ps4-lumiere-bleue")

    def test_bibliotheque_en_panne(self):
        with patch.object(self.lib, "_ask", side_effect=RuntimeError("arrêt")):
            text, meta = self.lib.consult("ma PS4 affiche une lumière bleue")
        self.assertIn("FICHES D'ATLAS", text)
        self.assertTrue(meta["notes"])

    def test_petit_modele_et_hors_sujet(self):
        with patch.object(self.lib, "_ask", side_effect=AssertionError):
            text, meta = self.lib.consult("ma PS4 affiche une lumière bleue", num_ctx=2048)
            self.assertEqual(len(meta["fiches"]), 1)
            self.assertLess(len(text), 1200)
            self.assertEqual(self.lib.consult("écris un poème sur la mer"), ("", {}))
            self.lib.configure(False)
            self.assertEqual(self.lib.consult("ma PS4 affiche une lumière bleue"), ("", {}))


class ChatTests(Base):
    def test_fiche_dans_la_discussion(self):
        chat = self.post("/api/chats/new")["id"]
        r = self.ask("Ma PS5 ne s'allume plus", chat)
        self.assertEqual(r["metadata"]["savoir"]["fiches"][0]["id"], "ps5-morte")
        self.assertTrue(r["metadata"]["savoir"]["fiches"][0]["sources"][0]["lien"].startswith("https://"))
        self.assertIn("FICHES D'ATLAS", self.local.seen[-1][0][-1]["content"])
        r = self.ask("Et si ça ne change rien ?", chat)             # la suite garde la même panne
        self.assertEqual(r["metadata"]["savoir"]["fiches"][0]["id"], "ps5-morte")
        r = self.ask("Et avec un multimètre, je mesure quoi ?", chat)
        self.assertIn("savoir", r["metadata"])
        r = self.ask("Écris un poème sur la mer", chat)             # v0.58.0 : autre sujet dans la même conversation
        self.assertNotIn("savoir", r["metadata"])
        r = self.ask("Écris un poème sur la mer")
        self.assertNotIn("savoir", r["metadata"])
        self.assertNotIn("FICHES D'ATLAS", self.local.seen[-1][0][-1]["content"])

    def test_appareils_connectes_sans_hors_sujet(self):
        """v0.58.0 : la phrase exacte qui donnait une fiche de batterie et des pages sur l'ESP32."""
        note = "Le téléphone se connecte à l'ESP32. Une fois connecté, l'application DIYables affiche les appareils connectés."
        self.post("/api/notes/add", {"title": "ESP32 et téléphone connecté", "text": note})
        r = self.ask("vois tu les telephone connecté sur atlas")
        self.assertFalse(r["metadata"].get("savoir") or r["metadata"].get("memory"))
        for word in ("ESP32", "Batterie gonflée"):
            self.assertNotIn(word, r["answer"])
        r = self.ask("comment relier un téléphone à un ESP32 en bluetooth")
        self.assertEqual(len(r["metadata"]["memory"]), 1)

    def test_ecran(self):
        d = self.get("/api/plus/savoir")
        self.assertIn("ps5", [t["id"] for t in d["diagnostics"]["arbres"]])
        self.assertGreaterEqual(len(d["fiches"]), 72)
        self.assertEqual({i for c in d["chapitres"] for i in c["fiches"]}, set(d["fiches"]))
        self.assertTrue(all(s["lien"].startswith("https://") for s in d["sites"]))
        self.assertEqual(self.post("/api/plus/savoir/chercher", {"text": "ps4 bleue"})["fiches"][0], "ps4-lumiere-bleue")
        self.post("/api/plus/savoir/chercher", {"text": " "}, 400)
        self.post("/api/plus/savoir/installer", {"id": "x"}, 400)
        self.assertFalse(self.post("/api/plus/savoir/reglage", {"chat": False})["chat"])
        self.assertNotIn("savoir", self.ask("Ma PS5 ne s'allume plus")["metadata"])


class CleanTests(unittest.TestCase):
    def test_ni_exportees_ni_oubliees(self):
        from atlas import mesdonnees
        self.assertIn("bibliotheques", mesdonnees.TECHNICAL)
        self.assertTrue(all((Path(savoir.__file__).parent / n).is_file() for n in ("lecteur_zim.py", "bibliotheques.py")))


if __name__ == "__main__":
    unittest.main()
