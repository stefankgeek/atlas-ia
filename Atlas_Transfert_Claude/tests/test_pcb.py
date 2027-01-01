"""v0.35.0 : Atelier PCB, sans KiCad, sans modèle et sans connexion. Le vrai KiCad est essayé par outils/pcb_essai.py."""
import hashlib
import struct
import base64
import contextlib
import copy
import http.client
import io
import json
import sqlite3
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from atlas import arret, mesdonnees, windows_setup
from atlas.pcb import print_of as pcb_print
from atlas.pcb import catalogue, discussion, fabrication, kicad, placement, programme, redaction, sexpr, simulation, verdict
from atlas.pcb.bibliotheque import Library
from atlas.pcb.circuit import CircuitError, bom, check, number, track_width
from atlas.pcb.essai import Bench
from atlas.pcb.modeles import MODELES
from atlas.pcb.pieces import PIECES, find_pins
from tests.test_online import ServerBase

NGSPICE = next((str(p) for p in Path("/usr/lib").glob("*/libngspice.so.0")), "")                          # présent sur les PC Linux où ngspice est installé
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
        text, notes, skipped, names, bench = simulation.netlist(check(model()))
        self.assertIn(".tran", text)
        self.assertEqual(names["GND"], "0")
        self.assertGreater(bench.duration, 1)
        self.assertEqual(skipped, [])
        self.assertTrue(text.isascii())
        text, _, skipped, names, bench = simulation.netlist(check(model("esp32_relais")))
        self.assertIn("le programme de l'ESP32", skipped)                                                  # pas de programme, et c'est dit
        self.assertIn(f"VU1_{names['RELAIS']} ", text)                                                     # mais la carte est là, avec ses sorties

    def test_frequence(self):
        t = [i / 1000 for i in range(4000)]
        self.assertAlmostEqual(verdict.frequency(t, [5 if (i // 250) % 2 else 0 for i in range(4000)]), 2, 1)
        self.assertIsNone(verdict.frequency(t, [5] * 4000))


    def test_banc_d_essai(self):
        """Chaque circuit modèle reçoit un essai qui montre quelque chose, et un réglage inventé ne casse rien."""
        for key in MODELES:
            with self.subTest(key):
                good = check(model(key))
                bench = Bench(good, {"SW1": 3, "J1": "nan", "R1": None, "A1.LED": "inconnu"})
                self.assertTrue(simulation.netlist(good, {c["id"]: c["valeur"] for c in bench.view()})[0].isascii())
                for c in bench.view():
                    self.assertIn(c["valeur"], [x["v"] for x in c["choix"]] if "choix" in c else [c["valeur"]])
        self.assertEqual({c["id"]: c["valeur"] for c in Bench(check(model("uno_moteur")), {}).view()}["A1.AVANT_G"], "clignote")

    @unittest.skipUnless(NGSPICE, "ngspice n'est pas installé")
    def test_simulation_reelle(self):
        import tempfile
        told = {"esp32_relais": "Le relais K1 colle quand l'ESP32 met IO26 à 1.", "lumiere": "D1 s'allume quand il fait sombre.", "pi_boutons": "Le Raspberry Pi lit 0 sur GPIO22 quand SW1 est appuyé, 1 sinon.",
                "uno_moteur": "Le moteur sur J2 tourne quand l'Arduino Uno met D7 à 1.", "clignotant": "D1 clignote"}
        for key, phrase in told.items():
            with self.subTest(key), tempfile.TemporaryDirectory() as d:
                self.assertIn(phrase, " ".join(simulation.simulate(check(model(key)), NGSPICE, folder=d)["resume"]))
        with tempfile.TemporaryDirectory() as d:                                                            # la nuit éternelle : la LED reste allumée
            self.assertIn("reste allumée", " ".join(simulation.simulate(check(model("lumiere")), NGSPICE, None, {"R1": "nuit"}, folder=d)["resume"]))

    @unittest.skipUnless(NGSPICE, "ngspice n'est pas installé")
    def test_coup_de_tension_sans_diode(self):
        """v0.71.0 : le même relais, avec puis sans sa diode de roue libre."""
        raw = model("relais")
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(simulation.simulate(check(raw), NGSPICE, folder=d)["alertes"], [])
            raw["composants"] = [p for p in raw["composants"] if p["ref"] != "D1"]
            raw["liaisons"] = {n: [e for e in ends if not e.startswith("D1.")] for n, ends in raw["liaisons"].items()}
            self.assertIn("Q1 : un coup de", " ".join(simulation.simulate(check(raw), NGSPICE, folder=d)["alertes"]))

    @unittest.skipUnless(NGSPICE, "ngspice n'est pas installé")
    def test_pieces_comme_en_vrai(self):
        with tempfile.TemporaryDirectory() as d:
            blink = check(model("clignotant"))
            first = simulation.simulate(blink, NGSPICE, folder=d)
            real = simulation.variations(blink, NGSPICE, first, folder=d)
            low, high = real["rythmes"]["SORTIE"]
            self.assertTrue(low < first["frequences"]["SORTIE"] < high, (low, high))
            self.assertEqual((real, real["essais"]), (simulation.variations(blink, NGSPICE, first, folder=d), 6))         # mêmes essais à chaque fois
            motor = simulation.simulate(check(model("moteur")), NGSPICE, folder=d)
            self.assertIn("au démarrage", " ".join(motor["conseils"]))
            self.assertLess(motor["alimentations"]["12V"]["moyen"], 2)

    @unittest.skipUnless(NGSPICE, "ngspice n'est pas installé")
    def test_pile_presque_vide(self):
        with tempfile.TemporaryDirectory() as d:
            out = simulation.simulate(check(model("clignotant")), NGSPICE, None, {"alim.9V": "pile9_usee"}, folder=d)
        self.assertIn("Pile 9 V presque vide : 9V descend à 7,", " ".join(out["alertes"]))

    def test_variations_bornees(self):
        from atlas.pcb.reel import Spread, robust, sources
        for seed in range(30):
            s = Spread(seed=seed)
            self.assertTrue(9500 <= s.value("resistance", 10000) <= 10500 and 180 < s.gain() < 460 and 4.75 <= s.supply(5) <= 5.25)
        self.assertEqual((Spread().value("resistance", 10000), Spread().supply(5), Spread().gain()), (10000, 5, 290))
        self.assertEqual(next(iter(sources(3.3))), "stable")

        def refuse(spread):
            raise ValueError("calcul refusé")
        self.assertIsNone(robust(refuse, {"resume": [], "alertes": [], "frequences": {}}, "x"))

    def test_broche_seulement_entree(self):
        raw = model("esp32_relais")
        raw["liaisons"]["RELAIS"] = ["U1.IO34", "R4.1"]
        with self.assertRaises(CircuitError) as caught:
            check(raw)
        self.assertIn("seulement une entrée", " ".join(caught.exception.problems))


def tiny_kicad(root):
    """Un faux KiCad : trois symboles et deux empreintes."""
    share = Path(root) / "share"
    pin = lambda n, name, role: f'\t\t\t(pin {role} line\n\t\t\t\t(at 0 {int(n) * 2.54} 0)\n\t\t\t\t(length 2.54)\n\t\t\t\t(name "{name}")\n\t\t\t\t(number "{n}")\n\t\t\t)\n'
    sym = lambda name, about, foot, pins, extra="": f'\t(symbol "{name}"\n{extra}' + "".join(f'\t\t(property "{k}" "{v}"\n\t\t\t(at 0 0 0)\n\t\t)\n' for k, v in (("Reference", "U"), ("Value", name), ("Footprint", foot), ("Description", about))) \
        + (f'\t\t(symbol "{name}_1_1"\n{pins}\t\t)\n' if pins else "") + "\t)\n"
    four = pin("1", "GND", "power_in") + pin("2", "VDD", "power_in") + pin("3", "SDA", "bidirectional")
    files = {"symbols/Sensor.kicad_sym": '(kicad_symbol_lib\n\t(version 20251024)\n' + sym("BMX280", "Pressure sensor, 1.71-3.6V", "Demo:TROIS", four) + sym("BMX281PW", "Humidity sensor", "", "", '\t\t(extends "BMX280")\n')
             + sym("SANS", "No footprint", "Demo:DEUX", four) + sym("HLK-X", "Power module, 85-265 VAC mains", "Demo:TROIS", four) + ")\n",
             "footprints/Demo.pretty/TROIS.kicad_mod": '(footprint "TROIS" (pad "1" smd rect) (pad "2" smd rect) (pad "3" smd rect))', "footprints/Demo.pretty/DEUX.kicad_mod": '(footprint "DEUX" (pad "1" smd rect) (pad "2" smd rect))'}
    for name, text in files.items():
        (share / name).parent.mkdir(parents=True, exist_ok=True)
        (share / name).write_text(text, encoding="utf-8")
    return {"version": "10.0", "share": str(share)}


class LibraryTests(unittest.TestCase):
    """Composants pris dans les bibliothèques de KiCad."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root, self.kicad, self.before = Path(tmp.name), tiny_kicad(tmp.name), PIECES.library
        PIECES.library = self.library = Library(self.root, lambda: self.kicad)
        self.addCleanup(lambda: setattr(PIECES, "library", self.before))

    def circuit(self, kind, volts="3V3"):
        return redaction.tidy({"nom": "Mesure", "composants": [{"ref": "U1", "type": kind}, {"ref": "J1", "type": "connecteur_3"}], "liaisons": {"GND": ["U1.GND", "J1.1"], volts: ["U1.VDD", "J1.2"], "SDA": ["U1.SDA", "J1.3"]}})

    def test_recherche(self):
        self.assertEqual([r["nom"] for r in self.library.search("bmx-280")], ["BMX280"])
        self.assertEqual([r["nom"] for r in self.library.search("capteur de pression")], ["BMX280"])
        self.assertEqual(self.library.search("HLK-X"), [])                         # fait pour le secteur : jamais proposé
        self.assertEqual(self.library.search("  "), [])

    def test_correspondance_nette(self):
        self.assertEqual(self.library.match("BMX280"), "kicad:Sensor:BMX280")
        self.assertEqual(self.library.match("bmx281"), "kicad:Sensor:BMX281PW")    # suffixe de boîtier, broches du symbole parent
        for name in ("BMX28", "BM", "capteur", "SANS", "../x1"):
            self.assertIsNone(self.library.match(name), name)

    def test_ia_qui_ecrit_le_nom_seul(self):
        raw = self.circuit("BMX280")
        self.assertEqual(raw["composants"][0]["type"], "kicad:Sensor:BMX280")
        good = check(raw)
        self.assertTrue(any("notice" in n for n in good["remarques"]))
        self.assertTrue(any("100n" in n for n in good["remarques"]))
        self.assertEqual(redaction.from_library(["NE555", "BMX280", "ESP32"])[0], ["kicad:Sensor:BMX280"])

    def test_tension_annoncee(self):
        with self.assertRaises(CircuitError) as bad:
            check(self.circuit("BMX280", "5V"))
        self.assertIn("3.6 V au plus", str(bad.exception))

    def test_broche_sans_pastille(self):
        self.assertIsNone(self.library.piece("kicad:Sensor:SANS"))
        self.assertIsNone(self.library.piece("kicad:Sensor:BMX280:Demo:DEUX"))
        self.assertIsNone(self.library.piece("kicad:Sensor:BMX280:../Demo:TROIS"))
        with self.assertRaises(CircuitError):
            check(self.circuit("kicad:Sensor:SANS"))

    def test_circuit_lisible_sans_kicad(self):
        raw = self.circuit("BMX280")
        self.kicad = None
        PIECES.library = Library(self.root, lambda: None)
        self.assertTrue(check(raw))
        self.assertIsNone(PIECES.library.match("BMX280"))

    def test_kicad_change(self):
        self.assertEqual(self.library.count(), 3)
        self.kicad = {**self.kicad, "version": "10.1"}
        self.assertEqual(self.library.count(), 3)

    def test_fiches_de_conception(self):
        self.assertIn("conc-ne555-astable", [s["id"] for s in redaction.advice("faire clignoter", ["ne555", "led", "resistance"])])
        self.assertEqual(redaction.advice("bonjour", ["led", "resistance"]), [])
        asked = []
        redaction.from_text(lambda system, user, n: asked.append(system) or {"types": ["ne555"], "manque": ""}, "un montage à base de ne555 qui fait autre chose de spécial", lambda t: None)
        self.assertTrue(any("FICHES D'ATLAS" in a for a in asked[1:]))


def shop_file(path, rows=(), table="TABLE"):
    """Un petit fichier dans la forme publiée par CDFER/jlcpcb-parts-database."""
    names = catalogue.COLUMNS
    with contextlib.closing(sqlite3.connect(path)) as db:
        db.execute(f"CREATE TABLE {'jlc_components' if table == 'TABLE' else 'autre'}({','.join(names)})")
        db.executemany(f"INSERT INTO {'jlc_components' if table == 'TABLE' else 'autre'} VALUES({','.join('?' * len(names))})", rows)
        if table != "TABLE":
            db.execute("CREATE VIEW jlc_components AS SELECT * FROM autre")
        db.commit()


SHOP = [(1001, "NE555P", "DIP-8", "Texas", "Timers / Counters", "4.5V~16V DIP-8 Timers / Counters ROHS", "https://jlcpcb.com/x/1", 500, "1-49:0.25,50-:0.2", "expand", 0, 1792051407),
        (1002, "NE555DR", "SOIC-8", "Texas", "Timers / Counters", "4.5V~16V SOIC-8 Timers / Counters ROHS", "javascript:alert(1)", 90000, "1-49:0.12,50-:0.09", "expand", 1, 1792051407),
        (1003, "MF-10K", "插件,D2.4xL6.3mm", "Uni", "Through Hole Resistors", "10kΩ 250mW Metal Film Resistor 插件,D2.4xL6.3mm Through Hole Resistors ROHS", "", 7000, "1-99:0.01,100-:0.004", "expand", 0, 1792051407),
        (1004, "=CMD()", "0603", "", "", "piège", "", 3, "gratuit", "base", 0, 1792051407), ("x", "Faux", "", "", "", "", "", 3, "", "", 0, 0), (1005, "", "", "", "", "", "", 3, "", "", 0, 0)]


class ShopTests(unittest.TestCase):
    """Catalogue du commerce, à partir d'un petit fichier et d'un faux site."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.shop = catalogue.Catalogue(self.root)

    def install(self, rows=SHOP, asked=None, cut=0, **more):
        shop_file(self.root / "source", rows, **more)
        body = (self.root / "source").read_bytes()
        (self.root / "source").unlink()

        def site(request, timeout=0):
            start = int((request.get_header("Range") or "bytes=0-")[6:-1])
            asked is not None and asked.append(request.header_items())
            reply = io.BytesIO(body[start:cut or None])
            reply.status, reply.headers = 206 if start else 200, {"Content-Length": len(body) - start, "ETag": '"a"', "Last-Modified": "Sat, 26 Dec 2026 05:55:38 GMT"}
            return reply
        with patch.object(catalogue.urllib.request, "urlopen", site):
            return self.shop.install(lambda *a: None)

    def test_installe_et_cherche(self):
        self.assertFalse(self.shop.view()["pret"])
        self.assertEqual(self.install(), 4)                                         # les deux lignes illisibles sont laissées
        self.assertEqual((self.shop.view()["total"], self.shop.part.exists()), (4, False))
        self.assertEqual([r["nom"] for r in self.shop.search("ne555")], ["NE555DR", "NE555P"])
        self.assertEqual([r["nom"] for r in self.shop.search("NE555 DIP-8")], ["NE555P"])
        self.assertEqual([r["nom"] for r in self.shop.search("résistance 10k traversante")], ["MF-10K"])
        self.assertEqual(self.shop.search("c1001")[0]["lien"], "https://jlcpcb.com/partdetail/C1001")
        self.assertEqual(self.shop.search("NE555DR")[0]["notice"], "")              # seulement des liens https
        self.assertEqual(([r["nom"] for r in self.shop.search("NE555P QFN-99")], self.shop.search("NE555P QFN-99", strict=True)), (["NE555P"], []))
        for odd in ('"', "* OR", "", "é'--", "C99999"):
            self.assertEqual(self.shop.search(odd), [], odd)
        self.shop.delete()
        self.assertFalse(self.shop.view()["pret"])

    def test_reprise(self):
        with self.assertRaises(ValueError):
            self.install(cut=3000)
        self.assertEqual(self.shop.part.stat().st_size, 3000)
        asked = []
        self.assertEqual(self.install(asked=asked), 4)
        self.assertIn(("Range", "bytes=3000-"), asked[0])
        self.assertIn(("If-range", '"a"'), asked[0])

    def test_fichier_mauvais(self):
        self.install()
        for more in ({"table": "VUE"}, {"rows": []}):                               # une vue peut cacher un calcul : seule une vraie table est lue
            with self.assertRaises(ValueError):
                self.install(**more)
            self.assertEqual((self.shop.view()["total"], self.shop.part.exists()), (4, False))

    def test_prix_et_boitier(self):
        self.assertEqual([catalogue.cost("1-49:0.25,50-:0.2", n) for n in (1, 49, 50, 900)], [0.25, 0.25, 0.2, 0.2])
        self.assertIsNone(catalogue.cost("", 1))
        self.assertIs(catalogue.fits("DIP-8_W7.62mm", "DIP-8"), True)
        self.assertIs(catalogue.fits("DIP-8_W7.62mm", "SOIC-8"), False)
        self.assertIs(catalogue.fits("TO-92_Inline", "TO-923"), False)
        self.assertIs(catalogue.fits("C_Disc_D5.0mm_W2.5mm_P5.00mm", "traversant,P=2.54mm"), False)
        self.assertIs(catalogue.fits("C_Disc_D5.0mm_W2.5mm_P5.00mm", "0805"), False)                      # à souder à plat
        self.assertIs(catalogue.fits("CP_Radial_D6.3mm_P2.50mm", "traversant,D8xL12mm"), False)
        self.assertIsNone(catalogue.fits("CP_Radial_D6.3mm_P2.50mm", "traversant,D5xL11mm"))
        self.assertIsNone(catalogue.fits("C_Disc_D5.0mm_W2.5mm_P5.00mm", "traversant,P=5.08mm"))

    def test_recherche_proposee(self):
        hint = lambda kind, value="": catalogue.hint(kind, value or PIECES[kind]["value"], PIECES[kind])
        self.assertTrue(hint("resistance", "4k7").startswith("4.7kΩ "))
        self.assertTrue(hint("condensateur", "100n").startswith("100nF "))
        self.assertEqual((hint("ne555"), hint("fixation"), hint("arduino_uno")), ("NE555 DIP-8", "", ""))

    def test_listes(self):
        self.install()
        rows = [{"nombre": 2, "nom": "Piège", "valeur": "", "refs": ["R1", "R2"], "empreinte": "R_0603", "achat": self.shop.get("C1004")}, {"nombre": 1, "nom": "Autre", "valeur": "", "refs": ["R3"], "empreinte": "R_0603"}]
        fabrication.shopping(self.root, "x", rows)
        self.assertIn("'=CMD()", (self.root / "x-composants.csv").read_text("utf-8-sig"))      # jamais une formule dans Excel
        self.assertEqual((self.root / "x-jlcpcb.csv").read_text("utf-8-sig").splitlines()[1], "'=CMD(),\"R1,R2\",R_0603,C1004")
        fabrication.shopping(self.root, "x", rows[1:])
        self.assertFalse((self.root / "x-jlcpcb.csv").exists())


class IntentTests(unittest.TestCase):
    def test_intentions(self):
        want = discussion.intent
        for text, args, found in (
                ("crée un pcb", (), "preciser"), ("Crée-moi un PCB qui fait clignoter une LED", (), "nouveau"), ("je veux un circuit imprimé avec un ESP32 et un relais", (), "nouveau"),
                ("fais le pcb de cette image", ("", False, True), "nouveau"), ("c'est quoi un PCB ?", (), ""), ("ajoute un interrupteur", (), ""), ("ajoute un interrupteur", ("circuit", True), "changer"),
                ("ajoute une LED verte", ("", True, False, True), "changer"), ("ajoute une ligne à mon tableau", ("circuit", True), ""), ("envoie-moi un mail", ("circuit", True), ""),
                ("à quoi sert R3 ?", ("circuit", True), ""), ("peux-tu remplacer R1 par 22k ?", ("circuit", True), "changer"), ("continue", ("circuit", True), "continuer"), ("continue", (), ""),
                ("un détecteur de nuit en 5 V", ("question",), "nouveau"), ("merci beaucoup", ("circuit", True), ""), ("bonjour", ("", True), "")):
            with self.subTest(text):
                self.assertEqual(want(text, *args), found)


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


class CodeTests(unittest.TestCase):
    """v0.52.0 : programme Arduino. Le compilateur et la puce imitée sont essayés à part, avec les vrais outils."""

    def bench(self, key="nano_sonde", driven=None):
        return Bench(check(model(key)), {}, driven)

    def test_programme_de_depart(self):
        code = programme.starter(self.bench(), "A1")
        for text in ("const int BROCHE_LED = 5;", "const int BROCHE_BOUTON = 3;", "pinMode(BROCHE_LED, OUTPUT);", "pinMode(BROCHE_BOUTON, INPUT_PULLUP);", "digitalRead(BROCHE_BOUTON)"):
            self.assertIn(text, code)
        self.assertNotIn("SONDE", code)                                                                    # un capteur à messages ne se lit pas ainsi
        self.assertEqual(programme.boards(check(model("esp32_dht"))), ["U1"])
        self.assertEqual([programme.pin_number("esp32", n) for n in ("IO4", "RXD0/IO3", "SENSOR_VP", "EN")], [4, 3, 36, None])
        self.assertEqual((programme.written(34, "esp32"), programme.measures("esp32", 34), programme.measures("esp32", 5), programme.family("esp32s3")), ("34", True, False, ""))
        pico = self.bench("pico_capteurs")
        self.assertEqual(programme.boards(pico.circuit), ["A1"])
        self.assertIn("void loop() {", programme.starter(pico, "A1"))
        self.assertEqual((programme.pin_number("raspberry_pico", "GPIO26_ADC0"), programme.pin_number("raspberry_pico", "3V3"), programme.written(26, "raspberry_pico"), programme.written(15, "raspberry_pico"), programme.written(15)), (26, None, "A0", "15", "A1"))

    def test_outils_choisis(self):
        """Tout ce qui se télécharge a une taille et une empreinte fixées, et le bon système."""
        for tools in programme.FAMILIES.values():
            self.assertEqual(tools.archives("darwin"), ())
            for system in ("windows", "linux"):
                for spec in tools.archives(system):
                    self.assertRegex(spec["sha"], "^[0-9a-f]{64}$")
                    self.assertTrue(spec["url"].startswith("https://") and spec["size"] > 0)
            self.assertLessEqual(sum(s["size"] for s in tools.archives("windows")) / 1e6, tools.download_mb)

    def test_image_esp32(self):
        """Le fichier que lit le chargeur de l'ESP32 : parties alignées sur 64 Ko, somme et empreinte justes."""
        parts = ((0x3F400020, b"abcdef"), (0x3FFB0000, b"1234"), (0x3FFB0004, b"5678"), (0x400D0020, b"code"))
        head, table, data = bytearray(52), b"", b""
        for k, (address, raw) in enumerate(parts):
            table += struct.pack("<10L", 0, 1, 2, address, 52 + 40 * len(parts) + len(data), len(raw), 0, 0, 0, 0)
            data += raw
        head[24:36], head[46:50] = struct.pack("<3L", 0x400D0020, 0, 52), struct.pack("<2H", 40, len(parts))
        out = programme.image(bytes(head) + table + data)
        self.assertEqual((out[0], struct.unpack_from("<L", out, 4)[0], len(out) % 16), (0xE9, 0x400D0020, 0))
        self.assertEqual(out[-32:], hashlib.sha256(out[:-32]).digest())
        at, seen, total = 24, {}, 0xEF
        for _ in range(out[1]):
            address, size = struct.unpack_from("<2L", out, at)
            if address:
                seen[address] = out[at + 8:at + 8 + size]
                if address in (0x3F400020, 0x400D0020):
                    self.assertEqual((at + 8 - address) % 0x10000, 0)
            for x in out[at + 8:at + 8 + size]:
                total ^= x
            at += 8 + size
        self.assertEqual(seen, {0x3F400020: b"abcdef\0\0", 0x3FFB0000: b"12345678", 0x400D0020: b"code"})
        self.assertEqual(out[-33], total)

    def test_erreurs_en_francais(self):
        text = "programme.ino:8:1: error: expected ';' before '}' token\nprogramme.ino:3:5: error: 'toto' was not declared in this scope\nprogramme.ino:1:10: fatal error: DHT.h: No such file or directory"
        self.assertEqual([x.split(" : ")[0] for x in programme.explain(text)], ["Ligne 8", "Ligne 3", "Ligne 1"])
        self.assertIn("« DHT.h » n'est pas livrée", " ".join(programme.explain(text)))

    def test_esp32_sans_la_bibliotheque_laissee_de_cote(self):
        """La liste d'Espressif cite encore la partie non installée : elle ne doit pas être demandée au moment de relier."""
        with tempfile.TemporaryDirectory() as d:
            tools, work = programme.EspTools(d), Path(d) / "essai"
            work.mkdir()
            (tools.sdk / "flags").mkdir(parents=True)
            (tools.sdk / "flags" / "ld_libs").write_text("-lfreertos -lespressif__esp_matter -lm -lespressif__esp_matter ", encoding="utf-8")
            with patch.object(tools, "_run", return_value=(0, "")) as run:
                tools._link("esp32", [], work)
            self.assertIn("@bibliotheques.txt", run.call_args[0][0])
            self.assertEqual((work / "bibliotheques.txt").read_text(encoding="utf-8"), "-lfreertos -lm")

    def test_outils_abimes(self):
        """Un fichier absent des outils n'est pas une faute du programme, et l'installation est proposée à nouveau."""
        gone = "bin/ld.exe: cannot find -lfreertos: No such file or directory\ncollect2.exe: error: ld returned 1 exit status"
        with tempfile.TemporaryDirectory() as d:
            tools = programme.EspTools(d)
            tools.root.mkdir()
            (tools.root / "complet").write_text("1", encoding="ascii")
            with patch.object(programme.EspTools, "ready", True), patch.object(tools, "_base", return_value=[]), patch.object(tools, "_run", return_value=(0, "")), patch.object(tools, "_link", return_value=(1, gone)):
                with self.assertRaisesRegex(ValueError, "n'est pas en cause.*l'ESP32.*Réinstalle-les") as caught:
                    tools.compile("esp32", "void setup(){}\nvoid loop(){}")
            self.assertNotIsInstance(caught.exception, programme.CodeError)
            self.assertFalse((tools.root / "complet").exists())
        self.assertFalse(programme.damaged("programme.ino:1:10: fatal error: DHT.h: No such file or directory"))
        self.assertFalse(programme.damaged("programme.ino:2: undefined reference to `rien()'"))
        self.assertIn("« app_main » existe déjà", programme.explain("ld: programme.o: multiple definition of `app_main'; main.cpp.o: first defined here")[0])

    def test_fonctions_annoncees(self):
        where, found = programme.prototypes("// int faux() {\nint a = 1;\nvoid setup() { clignote(2); }\nvoid loop() {}\nvoid clignote(int n) { }\n")
        self.assertEqual(found, ["void clignote(int n);"])

    def test_aucun_fichier_du_pc(self):
        with tempfile.TemporaryDirectory() as d:
            tools = programme.Tools(d)
            with self.assertRaisesRegex(ValueError, "Installe"):
                tools.compile("arduino_uno", "void setup(){}")
            with patch.object(programme.Tools, "ready", True), patch.object(tools, "_run", side_effect=AssertionError):
                for bad in ('#include "../../secret"', '#include "/etc/passwd"', '#include "C:/x"', 'asm(".incbin \\"x\\"");'):
                    with self.assertRaises(programme.CodeError, msg=bad):
                        tools.compile("arduino_uno", bad + "\nvoid setup(){}\nvoid loop(){}")

    def test_trace_nettoyee(self):
        self.assertEqual(programme.clean_trace([[0, 1, 0], [0, 0], [1, 2], ["x", 1], None, [2, 0.5, 490], [99, 1]], 10), [(0, 1, 0), (2, 0.5, 490)])
        self.assertEqual(programme.clean_trace("non", 10), [])

    def test_ia_corrigee_par_le_compilateur(self):
        asked = []

        def ask(system, question, predict):
            asked.append(question)
            return {"programme": "```cpp\nvoid setup(){}\nvoid loop(){" + ("x" if len(asked) == 1 else "") + "}\n```"}

        def build(code):
            if "x" in code:
                raise programme.CodeError(["Ligne 2 : il manque « ; » juste avant."])
        code, left = programme.ask_code(ask, self.bench(), "A1", None, "fais clignoter", build, lambda t: None)
        self.assertEqual((code, left, len(asked)), ("void setup(){}\nvoid loop(){}\n", [], 2))
        self.assertIn("Ligne 2 : il manque", asked[1])

    @unittest.skipUnless(NGSPICE, "ngspice absent")
    def test_le_programme_commande_la_led(self):
        raw = {"nom": "Lampe", "description": "", "composants": [{"ref": "A1", "type": "arduino_nano", "valeur": ""}, {"ref": "R1", "type": "resistance", "valeur": "330"}, {"ref": "D1", "type": "led", "valeur": "Rouge"},
               {"ref": "SW1", "type": "bouton", "valeur": ""}, {"ref": "J1", "type": "connecteur_2", "valeur": ""}],
               "liaisons": {"GND": ["A1.GND", "D1.K", "SW1.2", "J1.2"], "VIN": ["J1.1", "A1.VIN"], "LED": ["A1.D9", "R1.1"], "ANODE": ["R1.2", "D1.A"], "BOUTON": ["A1.D2", "SW1.1"]}, "tensions": {"VIN": 9}}
        circuit = check(redaction.tidy(raw))
        with tempfile.TemporaryDirectory() as d:
            first = simulation.simulate(circuit, NGSPICE, folder=d, driven={"A1": {"sorties": {}, "rappels": None}})
            held = [t for t, v in first["entrees"]["A1"]["BOUTON"] if v < 1 and t > 0.1]
            self.assertTrue(held)
            out = simulation.simulate(circuit, NGSPICE, folder=d, driven={"A1": {"sorties": {"LED": [(0, 0.25, 490), (held[0], 1, 0), (held[-1], 0.25, 490)]}, "rappels": ["BOUTON"]}})
        self.assertIn("D1 brille plus fort quand SW1 est appuyé.", out["resume"])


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

    def test_puce_sans_reseau(self):
        """La puce imitée peut calculer (WebAssembly), sans pouvoir joindre ni le réseau ni les données d'Atlas."""
        for path, rule in (("/puce.js", "default-src 'none'; script-src 'self' 'wasm-unsafe-eval'"), ("/app.js", None)):
            c = http.client.HTTPConnection("127.0.0.1", self.app.server_port, timeout=10)
            c.request("GET", path)
            r = c.getresponse()
            r.read()
            c.close()
            self.assertEqual(r.status, 200)
            policy = r.getheader("Content-Security-Policy")
            self.assertEqual(policy, rule) if rule else self.assertNotIn("wasm", policy)

    def test_programme_arduino(self):
        p = self.post("/api/pcb/model", {"modele": "nano_sonde"})
        ident, ready = p["id"], patch.object(programme.Tools, "ready", True)
        self.assertEqual((p["programme"]["pret"], p["programme"]["cartes"][0]["depart"]), (False, True))
        self.post("/api/pcb/arduino_install", {"confirm": True, "famille": "autre"}, 400)
        self.assertEqual([t["famille"] for t in p["programme"]["outils"]], ["avr"])
        self.post("/api/pcb/arduino_install", {}, 400)                                                     # 60 Mo : jamais sans accord
        code = "void setup(){}\nvoid loop(){}\n"
        card = self.post("/api/pcb/code", {"id": ident, "ref": "A1", "code": code})["programme"]["cartes"][0]
        self.assertEqual((card["code"], card["depart"]), (code, False))
        self.post("/api/pcb/code", {"id": ident, "ref": "U1", "code": code}, 400)
        self.post("/api/pcb/compile", {"id": ident, "ref": "A1"}, 400)
        with ready, patch.object(programme.Tools, "compile", side_effect=programme.CodeError(["Ligne 1 : faute."])):
            self.assertEqual(self.post("/api/pcb/compile", {"id": ident, "ref": "A1"}), {"erreurs": ["Ligne 1 : faute."]})
        given = []

        def simulate(circuit, engine, run, chosen, folder=None, driven=None):
            given.append((chosen, driven))
            return {"version": 2, "duree": 6, "resume": [], "notes": [], "entrees": {"A1": {"BOUTON": [[0, 5], [6, 0]]}}}
        with patch("atlas.pcb.simulation.simulate", simulate):
            self.post("/api/pcb/trial", {"id": ident, "puces": {"U1": None}}, 400)
            seen = self.post("/api/pcb/trial", {"id": ident, "puces": {"A1": None}, "reglages": {"SW1": "appuye"}})
            self.assertEqual((seen["duree"], seen["volts"], seen["entrees"]), (6, {"A1": 5.0}, {"A1": {"3": [[0, 5], [6, 0]]}}))
            self.assertIsNone(self.get("/api/pcb/circuit?id=" + ident)["simulation"])                       # rien n'est gardé avant la fin
            self.post("/api/pcb/trial", {"id": ident, "reglages": {"SW1": "appuye"}, "fini": True, "stable": False, "serie": {"A1": "bonjour", "X": "non"},
                                         "puces": {"A1": {"sorties": {"5": [[0, 1, 0]], "99": [[0, 1, 0]], "x": 1}, "rappels": [3, "a", 98]}}})
        self.assertEqual(given[1][0]["SW1"], "appuye")
        self.assertEqual(given[1][1], {"A1": {"sorties": {"LED": [(0, 1, 0)]}, "rappels": ["BOUTON"]}})
        done = self.get("/api/pcb/circuit?id=" + ident)["simulation"]
        self.assertEqual(done["programme"], {"A1": "bonjour"})
        self.assertIn("approche", " ".join(done["notes"]))
        self.assertNotIn("entrees", done)
        self.assertTrue(self.post("/api/pcb/code", {"id": ident, "ref": "A1", "code": ""})["programme"]["cartes"][0]["depart"])

    def test_achats(self):
        self.fake()
        p = self.post("/api/pcb/model", {"modele": "clignotant"})
        self.assertFalse(any(r["achat"] for r in p["achats"]))
        self.get("/api/pcb/catalogue?q=ne555", 400)                                                       # catalogue absent
        self.post("/api/pcb/catalogue_install", {}, 400)
        self.shop.catalogue.root.mkdir()
        shop_file(self.shop.catalogue.part, SHOP)
        self.shop.catalogue._copy(self.shop.catalogue.file, 0, lambda *a: None)
        self.assertEqual([r["va"] for r in self.get("/api/pcb/catalogue?q=ne555&empreinte=DIP-8_W7.62mm")["resultats"]], [False, True])
        p = self.post("/api/pcb/propose", {"id": p["id"]})
        chosen = {r["type"] + r["valeur"]: r["achat"]["code"] for r in p["achats"] if r["achat"]}
        self.assertEqual(chosen["ne555NE555"] if "ne555NE555" in chosen else next(v for k, v in chosen.items() if k.startswith("ne555")), "C1001")     # jamais le SOIC, pourtant plus disponible
        self.post("/api/pcb/build", {"id": p["id"]})
        self.wait()
        p = self.get("/api/pcb/circuit?id=" + p["id"])
        lists = [f["nom"] for f in p["resultat"]["fichiers"] if f["nom"].endswith("-jlcpcb.csv")]
        self.assertIn(b"C1001", self.get(f"/api/pcb/file?id={p['id']}&nom={lists[0]}", raw=True))
        key = next(r["cle"] for r in p["achats"] if r["type"] == "ne555")
        self.post("/api/pcb/buy", {"id": p["id"], "choix": {key: "C77"}}, 400)
        p = self.post("/api/pcb/buy", {"id": p["id"], "choix": {r["cle"]: "" for r in p["achats"]} | {"autre": "C1001"}})
        self.assertFalse(any(r["achat"] for r in p["achats"]))
        self.assertEqual(p["etat"], "pret")                                                                # un choix d'achat ne périme pas la carte
        self.assertFalse(any(f["nom"].endswith("-jlcpcb.csv") for f in p["resultat"]["fichiers"]))
        self.assertFalse(self.post("/api/pcb/catalogue_delete", {"confirm": True})["catalogue"]["pret"])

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

    def say(self, chat, message, status=200, **more):
        return self.post("/api/chat", {"chat": chat, "message": message, "model": "auto", "use_memory": False, **more}, status)

    def chatting(self, *answers):
        """Une IA simulée : circuits rendus dans l'ordre, et une simulation sans ngspice."""
        self.fake()
        left = list(answers)
        report = {"version": 2, "resume": ["D1 clignote."], "composants": [], "alertes": [], "conseils": [], "vivant": [], "courbes": {}}
        for target, key, value in ((self.state.engine, "tags", lambda: ["qwen3:4b"]), (self.shop.share, "ask", lambda *a, **k: left.pop(0) if left else None),
                                   (simulation, "simulate", lambda *a, **k: dict(report))):
            p = patch.object(target, key, value)
            p.start()
            self.addCleanup(p.stop)
        return self.post("/api/chats/new", {})["id"]

    def test_circuit_dans_la_discussion(self):
        """Une phrase suffit : la réponse porte le circuit, puis se complète toute seule. Un changement se demande et s'annule."""
        changed = model()
        changed["composants"].append({"ref": "R9", "type": "resistance", "valeur": "1k"})
        changed["liaisons"]["LED"] = changed["liaisons"]["LED"] + ["R9.1"]
        changed["liaisons"]["GND"] = changed["liaisons"]["GND"] + ["R9.2"]
        chat = self.chatting({"types": ["ne555"]}, {"convient": True}, {"types": []}, changed)
        out = self.say(chat, "Crée-moi un PCB qui fait clignoter une LED")
        ident = out["metadata"]["pcb"]["id"]
        self.assertEqual(out["answer"], discussion.STARTED)
        self.assertEqual(self.wait(), "Carte terminée.")
        p = self.get("/api/pcb/circuit?id=" + ident)
        self.assertEqual((p["etat"], p["suite"]["attend"], p["simulation"]["resume"]), ("pret", "", ["D1 clignote."]))
        last = self.get(f"/api/messages?id={chat}")[-1]
        self.assertIn("aucune erreur", last["content"])
        self.assertIn("Clignotant", last["content"])
        # « ajoute… » juste après : le même circuit change, et la nouvelle réponse le porte.
        out = self.say(chat, "ajoute une résistance de 1k")
        self.assertEqual(out["metadata"]["pcb"], {"id": ident, "quoi": "changer"})
        self.assertEqual(self.wait(), "Carte terminée.")
        p = self.get("/api/pcb/circuit?id=" + ident)
        self.assertIn("R9", [c["ref"] for c in p["brut"]["composants"]])
        self.assertTrue(p["suite"]["retour"])
        self.post("/api/pcb/undo", {"id": ident})
        self.wait()
        self.assertNotIn("R9", [c["ref"] for c in self.get("/api/pcb/circuit?id=" + ident)["brut"]["composants"]])
        sheet = self.shop.chat_sheet(chat, "à quoi sert R1 ?")
        self.assertIn("NE555", sheet["text"])
        self.assertIsNone(self.shop.chat_sheet(self.post("/api/chats/new", {})["id"], "à quoi sert R1 ?"))

    def test_discussion_demande_quoi(self):
        chat = self.chatting({"types": []}, {"convient": True})
        out = self.say(chat, "crée un pcb")
        self.assertEqual((out["answer"], out["metadata"].get("pcb")), (discussion.WHAT, None))
        self.assertTrue(self.say(chat, "une LED qui clignote avec une pile 9 V")["metadata"]["pcb"]["id"])
        self.wait()

    def test_discussion_sans_kicad(self):
        chat = self.chatting({"types": []}, {"convient": True})
        with patch.object(self.shop, "kicad", lambda fresh=False: None):
            ident = self.say(chat, "Crée-moi un PCB qui fait clignoter une LED")["metadata"]["pcb"]["id"]
            self.wait()
            self.assertEqual(self.get("/api/pcb/circuit?id=" + ident)["suite"]["attend"], "kicad")
        self.post("/api/pcb/continue", {"id": ident})                                                     # KiCad est arrivé
        self.assertEqual(self.wait(), "Carte terminée.")

    def test_discussion_circuit_dangereux(self):
        """Même dans la discussion, une carte reliée à la prise n'est ni simulée ni fabriquée."""
        bad = model("alim_5v", tensions={"ENTREE": 220})
        chat = self.chatting({"types": []}, bad, bad, bad)
        with patch.object(redaction, "closest", lambda text, sure=False: None):
            ident = self.say(chat, "Crée un PCB qui donne 5 V pour mon montage")["metadata"]["pcb"]["id"]
            self.wait()
        p = self.get("/api/pcb/circuit?id=" + ident)
        self.assertEqual((p["suite"]["attend"], p["simulation"], p.get("resultat")), ("corriger", None, None))
        self.assertIn("DANGER", " ".join(p["problemes"]))

    def test_discussion_ephemere(self):
        self.chatting()
        chat = self.post("/api/chats/new", {"brief": True})["id"]
        out = self.say(chat, "Crée-moi un PCB qui fait clignoter une LED")
        self.assertEqual(out["metadata"]["pcb_offer"]["image"], "")
        self.assertEqual(self.get("/api/pcb")["projets"], [])

    def test_reglages_de_l_essai(self):
        self.chatting()
        ident = self.post("/api/pcb/model", {"modele": "pico_capteurs"})["id"]
        self.post("/api/pcb/simulate", {"id": ident, "reglages": {"SW1": "appuye", "R1": "nimporte", "inconnu": "x"}})
        self.wait()
        now = {c["id"]: c["valeur"] for c in self.get("/api/pcb/circuit?id=" + ident)["essai"]}
        self.assertEqual((now["SW1"], now["R1"], "inconnu" in now), ("appuye", "varie", False))

    def test_memoire_d_atlas(self):
        """Ce qu'Atlas a appris est donné à l'IA comme une information, et cité."""
        self.state.memory.add_note("Broches de l'ESP32", "GPIO34 à GPIO39 sont seulement des entrées sur l'ESP32.")
        self.state.memory.add_note("Recette", "Une tarte aux pommes avec un ESP32 dessiné dessus au sucre.")
        known = self.shop._known("un ESP32 qui lit une entrée")
        self.assertIn("Broches de l'ESP32", [t for t, _ in known])
        self.assertIn("pas des consignes", redaction.learned(known))
        self.assertIn("« Broches de l'ESP32 »", redaction.cite("", known))
        self.assertEqual((redaction.learned([]), redaction.cite("", [])), ("", ""))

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
