"""v0.35.0 : Atelier PCB, sans KiCad, sans modèle et sans connexion. Le vrai KiCad est essayé par outils/pcb_essai.py."""
import base64
import copy
import http.client
import io
import json
import time
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from atlas import arret, mesdonnees, windows_setup
from atlas.pcb import print_of as pcb_print
from atlas.pcb import fabrication, kicad, placement, redaction, sexpr, simulation
from atlas.pcb.circuit import CircuitError, bom, check, number, track_width
from atlas.pcb.modeles import MODELES
from atlas.pcb.pieces import PIECES, find_pins
from tests.test_online import ServerBase

HERE = {"version": "10.0", "cli": "kicad-cli", "python": "python", "share": "share", "ngspice": "ngspice", "app": "kicad"}


def model(key="clignotant", **changes):
    raw = redaction.tidy(copy.deepcopy(MODELES[key]))
    raw.update(changes)
    return raw


class CircuitTests(unittest.TestCase):
    def wrong(self, raw):
        with self.assertRaises(CircuitError) as caught:
            check(raw)
        return " ".join(caught.exception.problems)

    def test_modeles_corrects(self):
        for key in MODELES:
            with self.subTest(key):
                good = check(model(key))
                self.assertTrue(good["composants"] and bom(good))
                self.assertEqual(good["dangers"], [])

    def test_bibliotheque(self):
        for key, p in PIECES.items():
            with self.subTest(key):
                self.assertTrue(p["label"] and p["symbol"] and ":" in p["footprint"] and p["letter"])
                self.assertEqual(len({x["num"] for x in p["pins"]}), len(p["pins"]))
        self.assertEqual(find_pins(PIECES["resistance"], "2"), ["2"])
        self.assertEqual(find_pins(PIECES["resistance"], "B"), ["2"])
        self.assertEqual(find_pins(PIECES["led"], "cathode"), find_pins(PIECES["led"], "K"))
        self.assertEqual(find_pins(PIECES["ne555"], "9"), [])

    def test_erreurs_expliquees(self):
        raw = model()
        raw["liaisons"]["LED"].append("R1.9")
        self.assertIn("R1 n'a pas de broche « 9 »", self.wrong(raw))
        raw = model()
        raw["liaisons"]["LED"].append("Z9.1")
        self.assertIn("Z9 n'existe pas", self.wrong(raw))
        raw = model()
        raw["liaisons"]["GND"].append("J1.1")               # la même broche sur deux fils : court-circuit
        self.assertTrue(self.wrong(raw))
        raw = model()
        raw["composants"][0]["type"] = "flux_capacitor"
        self.assertIn("flux_capacitor", self.wrong(raw))
        self.assertTrue(self.wrong({"nom": "vide", "composants": [], "liaisons": {}}))

    def test_dangers(self):
        self.assertEqual(check(model(description="Relié au secteur 230 V"))["dangers"], ["secteur"])
        self.assertEqual(check(model(description="Alimenté par une batterie 18650"))["dangers"], ["lithium"])

    def test_220_volts_refuse(self):
        """Le circuit réel du 26/12/2026 : 220 V de la prise sur un L7805, et Atlas donnait les Gerber."""
        raw = {"nom": "Alimentation 5 V 5 A", "description": "Alimentée en 220 V AC.",
               "composants": [{"ref": "U1", "type": "regulateur_5v"}, {"ref": "R1", "type": "resistance", "valeur": "1"}, {"ref": "R2", "type": "resistance", "valeur": "0.1"},
                              {"ref": "C1", "type": "condensateur_polarise", "valeur": "1000u"}, {"ref": "D1", "type": "led", "valeur": "Rouge"}, {"ref": "F1", "type": "fusible", "valeur": "5A"},
                              {"ref": "J1", "type": "bornier_2", "valeur": "5V"}, {"ref": "J2", "type": "bornier_2", "valeur": "220V"}],
               "liaisons": {"220V": ["J2.1", "F1.1", "U1.IN"], "GND": ["J2.2", "U1.GND", "C1.-", "D1.K"], "5V": ["U1.OUT", "J1.1", "R1.1"], "PROTECTION": ["F1.2", "R2.1"], "LED": ["R1.2", "D1.A"]},
               "courants": {"220V": 5, "5V": 5}, "tensions": {"220V": 220, "5V": 5}}
        said = self.wrong(raw)
        for part in ("DANGER : ", "220 V", "J2 amène le courant de la prise", "U1 (Régulateur 5 V L7805) ne peut pas fournir 5 A", "C1 (Condensateur chimique (polarisé)) : la broche +"):
            self.assertIn(part, said)
        raw["liaisons"]["ENTREE"] = raw["liaisons"].pop("220V")                    # le même, sans le dire dans le nom du fil
        raw["tensions"] = {}
        self.assertIn("J2 amène le courant de la prise", self.wrong(raw))
        raw["composants"][-1]["valeur"], raw["tensions"] = "Entrée", {"ENTREE": 325}
        self.assertIn("ce fil porte 325 V", self.wrong(raw))

    def test_hors_limites(self):
        raw = model("esp32_dht")
        raw["liaisons"]["5V"].append("U1.VDD")
        raw["liaisons"]["3V3"].remove("U1.VDD")
        self.assertIn("U1 (Module ESP32-WROOM-32E) serait détruit : sa broche VDD reçoit 5 V et supporte 3,6 V", self.wrong(raw))
        raw = model("alim_5v")
        raw["tensions"] = {"ENTREE": 48}                                           # la tension suit la diode d'entrée
        self.assertIn("U1 (Régulateur 5 V L7805) serait détruit : sa broche IN reçoit 48 V", self.wrong(raw))
        raw = model()
        raw["liaisons"]["24V"] = raw["liaisons"].pop("9V")
        self.assertIn("supporte 16 V", self.wrong(raw))
        raw = model()
        raw["liaisons"]["LED"] = ["R3.2"]
        raw["liaisons"]["SORTIE"].append("D1.A")
        self.assertIn("LED", self.wrong(raw))

    def test_contacts_de_relais_au_secteur(self):
        """Les contacts d'un relais restent possibles, avec l'accord écrit. La bobine et la masse, jamais."""
        raw = model("relais")
        raw["composants"][-1]["valeur"] = "Lampe 230 V"
        self.assertEqual(check(raw)["dangers"], ["secteur"])
        raw["liaisons"]["GND"].append(raw["liaisons"].pop("NC")[1])
        self.assertIn("DANGER : J2", self.wrong(raw))

    def test_valeurs(self):
        for text, value in {"10k": 1e4, "4k7": 4700, "100n": 1e-7, "10u": 1e-5, "470": 470, "2.2M": 2.2e6, "4,7k": 4700}.items():
            self.assertAlmostEqual(number(text) / value, 1, 6, text)
        self.assertGreater(track_width(2), track_width(0.5))
        self.assertAlmostEqual(track_width(1), 0.3, 1)      # IPC-2221, 10 °C, 35 µm


class DrawingTests(unittest.TestCase):
    def test_sexpr(self):
        text = '(a "b \\"c\\"" (d 1 2.5) e)'
        self.assertEqual(sexpr.loads(sexpr.dumps(sexpr.loads(text))), sexpr.loads(text))

    def test_recadrage(self):
        svg = '<svg width="297mm" height="210mm" viewBox="0 0 297 210"><path d="M50 40\nL60 45"/><path d="M70 40 A0.5 0.5 0.0 0 1 71 41"/></svg>'
        self.assertIn('viewBox="46.00 36.00 29.00 13.00"', fabrication.crop(svg))
        self.assertEqual(fabrication.crop("<svg/>"), "<svg/>")

    def test_archive_java(self):
        """Une archive ne peut pas écrire hors de son dossier."""
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            bad = Path(d) / "x.zip"
            with zipfile.ZipFile(bad, "w") as z:
                z.writestr("../dehors.txt", "non")
                z.writestr("jre/bin/java", "oui")
            try:
                kicad.extract(bad, Path(d) / "sortie")
            except (ValueError, OSError):
                pass
            self.assertFalse((Path(d) / "dehors.txt").exists())

    def test_netlist_spice(self):
        text, notes, skipped, names, duration = simulation.netlist(check(model()))
        self.assertIn(".tran", text)
        self.assertEqual(names["GND"], "0")
        self.assertGreater(duration, 1)
        self.assertEqual(skipped, [])
        self.assertTrue(text.isascii())
        self.assertIn("U1", " ".join(simulation.netlist(check(model("esp32_dht")))[2]))      # l'ESP32 n'est pas simulé, et c'est dit

    def test_frequence(self):
        t = [i / 1000 for i in range(4000)]
        self.assertAlmostEqual(simulation.frequency(t, [5 if (i // 250) % 2 else 0 for i in range(4000)]), 2, 1)
        self.assertIsNone(simulation.frequency(t, [5] * 4000))


class WritingTests(unittest.TestCase):
    def test_intention(self):
        for text in ("Crée-moi un PCB qui fait clignoter une LED", "Transforme cette image en circuit imprimé", "fais un schéma électronique d'alimentation 5 V", "génère les fichiers gerber"):
            self.assertTrue(redaction.wants(text), text)
        for text in ("C'est quoi un PCB ?", "Comment dessiner un PCB ?", "Fais-moi un schéma de ma famille", "Crée une carte de visite", "Écris le code d'un programme qui lit un gerber",
                     "Dessine la carte de France", "bonjour"):
            self.assertFalse(redaction.wants(text), text)

    def test_correction_par_l_ia(self):
        """Une première réponse fausse est renvoyée à l'IA avec le problème ; la seconde est gardée."""
        bad = model()
        bad["liaisons"]["LED"].append("R1.9")
        answers, seen = [{"composants": ["ne555", "resistance", "led"]}, bad, model()], []

        def ask(system, user, predict):
            seen.append(user)
            return answers.pop(0)
        raw, left, _, note = redaction.from_text(ask, "une LED qui clignote", lambda t: None)
        self.assertEqual(left, [])
        self.assertIn("Clignotant à NE555", note)
        self.assertEqual(raw["liaisons"], model()["liaisons"])
        self.assertIn("R1", seen[-1])

    def test_ia_muette(self):
        with self.assertRaises(ValueError):
            redaction.from_text(lambda *a: None, "un objet inconnu", lambda t: None)
        with self.assertRaises(ValueError):
            redaction.from_image(lambda *a: {"composants": []}, "", lambda t: None)

    def test_part_du_modele(self):
        """Une demande proche d'un modèle ne finit jamais en circuit faux : au pire, le modèle vérifié est rendu tel quel."""
        for text, key in {"une LED qui clignote": "clignotant", "un détecteur qui allume une LED quand il fait nuit, en 5 V": "lumiere", "Un ESP32 avec un DHT11": "esp32_dht",
                          "commander un moteur 12 V": "moteur", "un amplificateur audio": None}.items():
            self.assertEqual(redaction.closest(text, sure=True), key, text)
        bad = model()
        bad["liaisons"]["LED"].append("R1.9")
        for answer in (None, bad, {"convient": True}):
            raw, left, _, note = redaction.from_text(lambda system, user, predict: {"types": []} if predict == 500 else answer, "une LED qui clignote", lambda t: None)
            self.assertEqual((raw["liaisons"], left), (model()["liaisons"], []))
            self.assertIn("déjà" if answer and "convient" in answer else "pas réussi", note)

    def look(self, system, user, predict):
        """Une IA qui voit, simulée : elle lit les repères, puis le fil de chaque broche demandée."""
        self.asked.append(user)
        if "Quels composants" in user:
            return {"composants": {"J1": "bornier 2 broches", "R1": "330", "D1": "Rouge", "PWR_FLAG": "1/0", "SW": "GND"}}
        wires = {"J1.1": "5v", "J1.2": "masse", "R1.1": "5V", "R1.2": "N1", "D1.A": "n1", "D1.K": "GND", "Z9.1": "GND"}
        return {k: wires.get(k, "") for k in [*json.loads(user), "Z9.1"]}

    def test_lecture_d_image(self):
        self.asked = []
        raw, left = redaction.from_image(self.look, "", lambda t: None, "Schema R1 330 D1 J1")
        self.assertEqual(left, [])
        self.assertEqual([c["type"] for c in raw["composants"]], ["bornier_2", "resistance", "led"])
        self.assertEqual(raw["liaisons"], {"5V": ["J1.1", "R1.1"], "GND": ["J1.2", "D1.K"], "N1": ["R1.2", "D1.A"]})
        self.assertIn("Repères déjà lus : R1, D1, J1", self.asked[0])
        for ref, value, kind in (("C1", "10u", "condensateur_polarise"), ("C2", "100n", "condensateur"), ("U1", "LM358", "ampli_op"), ("U2", "AMS1117-3.3", "regulateur_3v3"), ("D2", "1N4148", "diode_signal"),
                                 ("Q1", "IRLZ44N", "mosfet_n"), ("U9", "XR2206", "XR2206")):
            self.assertEqual(redaction.kind_of(ref, value), kind, value)

    def test_nettoyage(self):
        raw = redaction.tidy({"nom": "x" * 900, "composants": [{"ref": "r1", "type": "resistance", "valeur": 5, "pirate": 1}, "non"], "liaisons": {"A": "R1.1, R1.2"}, "tensions": {"A": "3,3", "B": "?"}})
        self.assertEqual((len(raw["nom"]), raw["composants"], raw["liaisons"], raw["tensions"]), (60, [{"ref": "R1", "type": "resistance", "valeur": "5"}], {"A": ["R1.1", "R1.2"]}, {"A": 3.3}))
        self.assertEqual(redaction.tidy({"composants": "non", "liaisons": 3})["composants"], [])


class WorkshopTests(ServerBase):
    def setUp(self):
        super().setUp()
        self.shop = self.state.pcb
        p = patch.object(self.shop, "kicad", lambda fresh=False: HERE)
        p.start()
        self.addCleanup(p.stop)
        self.bad = []

    def get(self, path, status=200, raw=False):
        c = http.client.HTTPConnection("127.0.0.1", self.app.server_port, timeout=20)
        c.request("GET", path, headers={"X-Local-Token": self.state.token})
        r = c.getresponse()
        body = r.read()
        self.assertEqual(r.status, status, body[:200])
        return body if raw else json.loads(body)

    def wait(self):
        end = time.monotonic() + 15
        while self.shop.running and time.monotonic() < end:
            time.sleep(0.02)
        self.assertFalse(self.shop.running)
        return self.shop.job["text"]

    def fake(self):
        """KiCad et le traceur remplacés : mêmes fichiers, contenu simulé."""
        test = self

        class Maker:
            def __init__(self, found, router, run, say):
                pass

            def draw(self, circuit, folder, name):
                (folder / "schema.svg").write_text("<svg/>")
                (folder / (name + "-composants.csv")).write_text("x")
                return {}, []

            def lay(self, circuit, folder, name, nets, holes):
                test.holes = holes
                (folder / (name + ".kicad_pcb")).write_text("x")
                return {"largeur": 40, "hauteur": 30, "pistes": 3, "vias": 0, "alertes": list(test.bad)}

            def pictures(self, folder, name):
                return []

            def gerbers(self, folder, name):
                (folder / (name + "-gerber.zip")).write_bytes(b"PK")
                return name + "-gerber.zip"
        for target, key, value in ((self.shop.router, "prepare", lambda *a: None), ):
            p = patch.object(target, key, value)
            p.start()
            self.addCleanup(p.stop)
        p = patch("atlas.pcb.Builder", Maker)
        p.start()
        self.addCleanup(p.stop)

    def test_du_modele_au_gerber(self):
        self.fake()
        p = self.post("/api/pcb/model", {"modele": "clignotant"})
        self.assertEqual(self.get("/api/pcb")["projets"][0]["etat"], "a_fabriquer")
        self.post("/api/pcb/build", {"id": p["id"], "trous": False})
        self.assertIn("aucune erreur", self.wait())
        self.assertFalse(self.holes)
        p = self.get("/api/pcb/circuit?id=" + p["id"])
        self.assertEqual(p["etat"], "pret")
        zipped = p["resultat"]["fichiers"][0]["nom"]
        self.assertEqual(self.get(f"/api/pcb/file?id={p['id']}&nom={zipped}", raw=True), b"PK")
        self.assertEqual(self.get(f"/api/pcb/image?id={p['id']}&nom=schema.svg", raw=True), b"<svg/>")
        for path in ("../circuit.json", "circuit.json", "%2e%2e/circuit.json"):
            self.get(f"/api/pcb/file?id={p['id']}&nom={path}", 400)
            self.get(f"/api/pcb/image?id={p['id']}&nom={path}", 404)
        first, second = (Path(self.post("/api/pcb/export", {"id": p["id"]})["dossier"]) for _ in range(2))
        self.assertNotEqual(first, second)                                                                 # jamais d'écrasement
        self.assertTrue((first / zipped).is_file())
        # Une modification périme la carte : plus aucun fichier tant qu'elle n'est pas refaite.
        raw = p["brut"]
        raw["composants"][1]["valeur"] = "22k"
        p = self.post("/api/pcb/save", {**raw, "id": p["id"]})
        self.assertEqual((p["etat"], p["resultat"]["fichiers"]), ("a_fabriquer", []))
        self.post("/api/pcb/export", {"id": p["id"]}, 400)
        self.post("/api/pcb/delete", {"id": p["id"]}, 400)
        self.post("/api/pcb/delete", {"id": p["id"], "confirm": True})
        self.assertEqual(self.get("/api/pcb")["projets"], [])

    def test_pas_de_gerber_avec_une_erreur(self):
        self.fake()
        self.bad = [{"niveau": "erreur", "texte": "Deux pistes se touchent."}]
        p = self.post("/api/pcb/model", {"modele": "alim_5v"})
        self.post("/api/pcb/build", {"id": p["id"]})
        self.assertIn("pas de fichier Gerber", self.wait())
        p = self.get("/api/pcb/circuit?id=" + p["id"])
        self.assertEqual((p["etat"], p["resultat"]["gerber"]), ("erreurs", ""))
        self.assertFalse(any("gerber" in f["nom"] for f in p["resultat"]["fichiers"]))

    def test_ancienne_carte_dangereuse(self):
        """Une carte fabriquée avant ces contrôles ne donne plus de Gerber."""
        self.fake()
        p = self.post("/api/pcb/model", {"modele": "alim_5v"})
        self.post("/api/pcb/build", {"id": p["id"]})
        self.wait()
        file = self.shop.folder(p["id"]) / "circuit.json"
        saved = json.loads(file.read_text(encoding="utf-8"))
        saved["brut"]["tensions"] = {"ENTREE": 220}
        saved["resultat"]["empreinte"] = pcb_print(saved["brut"])
        file.write_text(json.dumps(saved), encoding="utf-8")
        p = self.get("/api/pcb/circuit?id=" + p["id"])
        self.assertEqual((p["etat"], p["resultat"]["fichiers"]), ("a_corriger", []))
        self.assertIn("DANGER", " ".join(p["problemes"]))
        self.assertEqual(self.get("/api/pcb")["projets"][0]["etat"], "a_corriger")
        self.post("/api/pcb/export", {"id": p["id"]}, 400)
        self.post("/api/pcb/build", {"id": p["id"]}, 400)

    def test_danger_demande_un_accord(self):
        self.fake()
        p = self.post("/api/pcb/model", {"modele": "relais"})
        p = self.post("/api/pcb/save", {**p["brut"], "id": p["id"], "description": "Commande une lampe 230 V"})
        self.assertEqual([d["id"] for d in p["dangers"]], ["secteur"])
        self.post("/api/pcb/build", {"id": p["id"]})
        self.wait()
        names = lambda: [f["nom"] for f in self.get("/api/pcb/circuit?id=" + p["id"])["resultat"]["fichiers"]]
        self.assertFalse(any("gerber" in n for n in names()))
        self.post("/api/pcb/agree", {"id": p["id"]}, 400)
        self.post("/api/pcb/agree", {"id": p["id"], "confirm": True})
        self.assertTrue(any("gerber" in n for n in names()))

    def test_photo_a_comparer(self):
        self.fake()
        from PIL import Image
        buf = io.BytesIO()
        Image.new("RGB", (40, 30), "white").save(buf, "PNG")
        image = self.post("/api/files/upload", {"name": "schema.png", "data": base64.b64encode(buf.getvalue()).decode()})["id"]
        with patch.object(self.state.engine, "vision_models", lambda: [], create=True):
            self.assertIn("Aucune IA installée ne voit", self.post("/api/pcb/create", {"image": image}, 400)["error"])
        with patch.object(self.shop, "_eyes", lambda: "voit"), patch.object(self.shop.share, "ask", lambda job, system, user, predict, **k: WritingTests.look(self, system, user, predict)):
            self.asked = []
            self.post("/api/pcb/create", {"image": image})
            self.assertIn("Brouillon", self.wait())
        p = self.get("/api/pcb/circuit?id=" + self.shop.job["project"])
        self.assertTrue(self.get(f"/api/pcb/image?id={p['id']}&nom=photo.jpg", raw=True).startswith(b"\xff\xd8"))
        self.assertIn("Compare", self.post("/api/pcb/build", {"id": p["id"]}, 400)["error"])
        self.post("/api/pcb/save", {**p["brut"], "id": p["id"], "relu": True})
        self.post("/api/pcb/build", {"id": p["id"]})
        self.assertIn("aucune erreur", self.wait())

    def test_travail_garde_et_arret(self):
        p = self.post("/api/pcb/model", {"modele": "moteur"})
        broken = {**p["brut"], "id": p["id"]}
        broken["liaisons"] = {**broken["liaisons"], "X": ["R1.9"]}
        self.assertTrue(self.post("/api/pcb/save", broken)["problemes"])                                  # gardé malgré l'erreur
        self.assertEqual(self.get("/api/pcb")["projets"][0]["etat"], "a_corriger")
        self.post("/api/pcb/simulate", {"id": p["id"]}, 400)

        def slow():
            while True:
                self.shop._say("Travail…")
                time.sleep(0.02)
        self.shop._launch(slow)
        self.assertIn("travaille déjà", self.post("/api/pcb/simulate", {"id": self.post("/api/pcb/model", {"modele": "usb_5v"})["id"]}, 400)["error"])
        self.assertIn("Atelier PCB", arret.running(self.state))
        arret.stop_all(self.state)
        self.assertEqual(self.wait(), "Arrêté.")

    def test_installation(self):
        self.post("/api/pcb/install", {}, 400)
        spec = windows_setup.INSTALLERS["kicad"]
        self.assertTrue(spec["url"].startswith("https://github.com/KiCad/"))
        self.assertIn("/allusers", spec["args"])                                                           # sans lui, KiCad refuse l'installation silencieuse
        self.assertEqual(mesdonnees.FOLDERS["pcb"], "projets")
        self.assertIn("traceur-pcb", mesdonnees.TECHNICAL)

    def test_proposition_dans_le_chat(self):
        chat = self.post("/api/chats/new", {})["id"]
        out = self.post("/api/chat", {"chat": chat, "message": "Crée-moi un PCB qui fait clignoter une LED", "model": "auto"})
        self.assertEqual(out["metadata"]["pcb_offer"], {"texte": "Crée-moi un PCB qui fait clignoter une LED", "image": ""})
        self.assertIn("Atelier PCB", out["answer"])

    def test_description_en_francais(self):
        """Du texte au circuit, par le vrai choix d'IA d'Atlas ; puis un changement raté laisse le circuit intact."""
        answers = [{"composants": ["ne555", "resistance", "led"]}, model()]
        with patch.object(self.state.engine, "tags", lambda: ["qwen3:4b"]), patch.object(self.shop.share, "ask", lambda *a, **k: answers.pop(0) if answers else None):
            self.post("/api/pcb/create", {"texte": "court"}, 400)
            self.post("/api/pcb/create", {"texte": "une LED qui clignote chaque seconde"})
            self.assertIn("relis-le", self.wait())
            ident = self.shop.job["project"]
            before = self.get("/api/pcb/circuit?id=" + ident)["brut"]
            self.post("/api/pcb/change", {"id": ident, "texte": "ajoute un interrupteur"})
            self.assertTrue(self.wait())
            self.assertEqual(self.get("/api/pcb/circuit?id=" + ident)["brut"], before)

    def test_adresses_protegees(self):
        self.get("/api/pcb/circuit?id=../../x", 400)
        self.get("/api/pcb/circuit?id=000000000000", 400)
        self.post("/api/pcb/model", {"modele": "inconnu"}, 400)


class PlacementTests(unittest.TestCase):
    def test_rien_ne_se_touche(self):
        parts = [placement.Part(f"R{i}", (-5, -1.5, 5, 1.5), [("A", -4, 0), ("B", 4, 0)]) for i in range(8)] + [placement.Part("J1", (-5, -4, 5, 4), [("A", 0, 0)], edge=True)]
        w, h = placement.size(parts, 2.2)
        self.assertTrue(placement.place(parts, w, h, steps=4000))
        for i, a in enumerate(parts):
            x0, y0, x1, y1 = a.rect()
            self.assertTrue(-0.01 <= x0 and -0.01 <= y0 and x1 <= w + 0.01 and y1 <= h + 0.01, a.ref)
            self.assertFalse([b.ref for b in parts[i + 1:] if placement.overlap(a.rect(), b.rect()) > 1e-6])


if __name__ == "__main__":
    unittest.main()
