"""Fiche #61 : les 13 demandes réelles, avec un faux moteur qui garde ce que l'IA reçoit. Aucun accès réseau."""
import base64
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from atlas import assistant, comprehension, conversation, fidelite, web
from atlas.evolutive import language
from atlas.memory import Memory

ASKED = ["dicte moi tou ce que tu sais faire depuis ton apprentissage", "tu a repondu dans l integralité ?", "mais du coté IA a quoi tu sert alors ?",
         "qu'elle son les document M1 M2 M3 M4 ect ?", "quelle serai les meilleur document que tu devrais avoir pour t'amelioré ?", "il y a un autre endroit ou je peux te les donné ?",
         "pourtant tu ma di que je t avai fourni m1 2 3 4, je te les ai fourni par ou ?", "ESP32 seul : le circuit minimum", "donne moi la photo des pinout esp32 vroom",
         "peus tu cherché la photo sur internet ?", "le pinout ne semble pas détaillé correctement",
         "je trouve que les explication son reel mais elle represent pas l'original peu tu regardé sur internet ?", "pourquoi"]
NOTES = [("README CircuitMaker", "Ce logiciel PCB sait faire : schéma, routage, Gerber. Capacité : apprentissage de tes documents. Il peut te donner la photo du circuit."),
         ("Framework agents CTO", "Agent CTO : tu sers à orchestrer les documents, 200 compétences. Tu devrais avoir un document pour améliorer ton apprentissage."),
         ("Notice automate industriel", "Circuit minimum de sécurité, borne EN, câblage du moteur, document original et explication détaillée."),
         ("Cours de programmation C", "Pinout et circuit : photo, tableau, internet, regarder le code original. Explication réelle.")]


def png(width=400, height=300):
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (width, height), "white").save(buf, "PNG")
    return buf.getvalue()


class Engine:
    last_metrics, last_thinking, last_tool_calls, think_note, tools_note = {}, "", [], "", ""

    def __init__(self):
        self.calls, self.answer, self.plan = [], "Réponse.", {"search": False, "query": ""}

    def tags(self):
        return ["faux"]

    def chat(self, model, messages, **options):
        self.calls.append(messages)
        return json.dumps(self.plan) if options.get("json_mode") else self.answer


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.memory, self.engine = Memory(Path(tmp.name) / "a.sqlite3"), Engine()
        for title, text in NOTES:
            self.memory.add_note(title, text, "document")
        self.chat = self.memory.new_chat()
        self.queries, self.kept = [], []
        spy = patch.object(assistant, "research", lambda q, urls, **k: (self.queries.append(q), ([], []))[1])
        spy.start()
        self.addCleanup(spy.stop)
        for target, name in ((fidelite, "image_search"), (web, "fetch")):      # jamais de réseau dans ces essais
            closed = patch.object(target, name, side_effect=web.WebError("hors ligne"))
            closed.start()
            self.addCleanup(closed.stop)

    def ask(self, text, answer="Réponse.", web="off", **options):
        self.engine.answer = answer
        out, meta = assistant.reply(self.engine, self.memory, self.chat, text, "faux", web_mode=web, inventory=lambda: "ÉTAT RÉEL D'ATLAS",
                                    keep_picture=lambda name, raw: (self.kept.append(name), {"id": "x", "name": name, "kind": "Image", "size": len(raw)})[1], **options)
        self.memory.add_exchange(self.chat, text, out, meta)
        return out, meta, self.engine.calls[-1][0]["content"]


class Discussion(Base):
    def test_les_13_demandes(self):
        systems, metas = [], []
        with patch.object(fidelite, "find_pictures", lambda *a, **k: ([], ["Aucune image."])):
            for text in ASKED:
                _, meta, system = self.ask(text, web="auto")
                systems.append(system)
                metas.append(meta)
        self.assertEqual([m["memory"] for m in metas], [[]] * 13, "aucun document d'un autre logiciel")
        for i in (0, 1, 2, 4):
            self.assertIn("ÉTAT RÉEL D'ATLAS", systems[i], ASKED[i])
        for i in (3, 6):
            self.assertIn("ORIGINE DES DOCUMENTS CITÉS", systems[i])
        for i in (4, 5, 6):
            self.assertIn("importer-documents", metas[i]["manual"])
        self.assertEqual([m.get("reference") for m in metas[7:]], ["ESP32"] + ["ESP32-WROOM"] * 5)
        for i in (8, 9, 11):
            self.assertIn("PHOTO DEMANDÉE : la recherche n'a donné aucune image", systems[i])
        self.assertIn("aucune photo n'a été trouvée ni affichée", systems[12])
        for i in range(8, 13):
            self.assertIn("1 = GND ; 2 = 3V3 ; 3 = EN", systems[i])
        self.assertTrue(all("ESP32-WROOM" in q for q in self.queries[-2:]), self.queries)

    def test_la_reference_reste_dans_la_requete(self):
        self.ask("donne moi le brochage esp32 vroom")
        self.engine.plan = {"search": True, "query": "photo originale explication"}
        self.ask("peus tu cherché la photo sur internet ?", web="auto")
        self.assertEqual(self.queries, ["ESP32-WROOM photo originale explication"])

    def test_changer_de_sujet_oublie_la_reference(self):
        self.ask("donne moi le brochage esp32 vroom")
        for text in ("quelle est la capitale de l'Italie ?", "cherche une photo de chat sur internet", "explique le brochage du NE555"):
            _, meta, system = self.ask(text)
            self.assertNotIn("ESP32", str(meta.get("reference")), text)
            self.assertNotIn("BROCHAGE VÉRIFIÉ", system, text)
        self.assertFalse(fidelite.refers_back("cherche une photo de chat sur internet"))

    def test_origine_des_documents(self):
        history = [{"role": "user", "content": "a"}, {"role": "assistant", "content": "b", "metadata": {"memory": [{"id": 1, "title": "Notice"}], "files": [{"name": "plan.pdf"}]}}]
        block = fidelite.cited_block(history)
        self.assertIn("Réponse 1 : [M1] « Notice » : retrouvé dans la mémoire locale, pas joint", block)
        self.assertIn("« plan.pdf » : fichier joint", block)

    def test_citation_inventee(self):
        _, meta, _ = self.ask("explique la photosynthèse", "C'est écrit dans [M7].")
        self.assertIn("[M7]", " ".join(meta["warnings"]))
        self.assertEqual(fidelite.unknown_citations("[M1] et [S2]\n```\nt[M9]\n```", 1, 2), [])

    def test_une_note_utile_reste_trouvee(self):
        self.memory.add_note("Mon montage ESP-32", "Circuit minimum de mon ESP-32 : condensateur de 10 µF.", "note")
        _, meta, _ = self.ask("ESP32 seul : le circuit minimum")
        self.assertEqual([m["title"] for m in meta["memory"]], ["Mon montage ESP-32"])


class References(unittest.TestCase):
    def test_lecture(self):
        self.assertEqual(fidelite.references("pinout esp32 vroom et NE555"), ["ESP32-WROOM", "NE555"])
        self.assertEqual(fidelite.references("ESP32-WROOM-32E"), ["ESP32-WROOM-32E"])
        self.assertEqual(fidelite.references("un mp3 sous Windows11 en utf-8, M1 et S2"), [])

    def test_soi(self):
        for text in ("que sais-tu faire ?", "à quoi tu sers ?", "qu'as-tu appris ?"):
            self.assertTrue(fidelite.about_self(text), text)
        for text in ("à quoi sert un condensateur ?", "que faire à Lyon ?"):
            self.assertFalse(fidelite.about_self(text), text)

    def test_inventaire_sans_invention(self):
        def broken(*a):
            raise RuntimeError
        state = SimpleNamespace(engine=SimpleNamespace(tags=lambda: ["a", "b"], vision_models=lambda: []), memory=SimpleNamespace(list_notes=lambda: [{"kind": "note", "off": 0}, {"kind": "web automatique", "off": 0}]),
                                skills=SimpleNamespace(_all=broken), evolutive=SimpleNamespace(config={"active": False}, store=SimpleNamespace(rows=lambda q: [
                                    {"domain": "calcul", "state": "compétence autonome validée"}, {"domain": "logique", "state": "en cours"}])))
        text = fidelite.inventory(state, "faux")
        for part in ("IA installées : 2", "indisponible", "1 note(s)", "1 fiche(s)", "sans IA de langage : calcul.", "1 autre(s)", "arrêtée"):
            self.assertIn(part, text)
        self.assertNotIn("Skills", text)


class Images(unittest.TestCase):
    def test_demandes(self):
        for text in ("donne moi la photo des pinout esp32 vroom", "peus tu cherché la photo sur internet ?", ASKED[11], "montre-moi une image de la tour Eiffel"):
            self.assertTrue(fidelite.wants_picture(text), text)
        for text in ("crée une image de chat", "dessine le schéma", "regarde cette image", "écris du code pour afficher une image", "explique le brochage"):
            self.assertFalse(fidelite.wants_picture(text), text)

    def test_image_du_web_verifiee(self):
        rows = [{"title": "ESP8266 pinout", "image": "https://a.test/1.png", "url": "https://a.test/"},
                {"title": "ESP32-WROOM-32 pinout", "image": "https://b.test/faux.png", "url": "https://b.test/"},
                {"title": "ESP32 WROOM 32 pinout", "image": "https://c.test/3.png", "url": "https://c.test/page"}]
        pages, kept = {"https://b.test/faux.png": b"<html>", "https://c.test/3.png": png()}, []

        def fetch(url):
            if url not in pages:
                raise RuntimeError("hors ligne")
            return url, "image/png", pages[url]
        with patch("atlas.web.fetch", fetch), patch.object(fidelite, "image_search", lambda q: rows):
            found, notes = fidelite.find_pictures("la photo du pinout", "ESP32-WROOM", lambda n, r: kept.append(n) or {"name": n})
        self.assertEqual([(p["host"], p["page"]) for p in found], [("c.test", "https://c.test/page")])
        self.assertEqual(len(kept), 1)
        self.assertIn("Notice du fabricant non lue", notes[0])

    def test_figure_de_la_notice(self):
        from reportlab.pdfgen import canvas
        buf = io.BytesIO()
        c = canvas.Canvas(buf)
        for text in ("Contents Pin Layout ....... 2", "Figure 1: Pin Layout (Top View)", "Electrical"):
            c.drawString(80, 700, text)
            c.showPage()
        c.save()
        raw, page = fidelite.pdf_figure(buf.getvalue())
        self.assertEqual((page, raw[:4]), (2, b"\x89PNG"))
        with patch("atlas.web.fetch", lambda url: (url, "application/pdf", buf.getvalue())):
            found, _ = fidelite.find_pictures("donne la photo du pinout", "ESP32-WROOM", lambda n, r: {"name": n})
        self.assertEqual((found[0]["kind"], found[0]["title"]), ("notice", "Notice du fabricant, page 2"))
        self.assertTrue(found[0]["page"].endswith("#page=2"))

    def test_internet_coupe(self):
        self.assertIn("Internet est coupé", fidelite.picture_block([], [], True))

    def test_petite_image_refusee(self):
        with self.assertRaises(ValueError):
            fidelite._raster(png(40, 40))
        self.assertEqual(base64.b64decode(fidelite.to_b64(b"abc")), b"abc")


class Brochage(Base):
    BAD = "| Broche | Nom |\n|---|---|\n| 1 | EN |\n| 2 | 3V3 |\n| 34 | GPIO1 (TXD0) |\n"

    def test_tableau_vrai(self):
        for name, table in fidelite._tables().items():
            self.assertEqual(sorted(map(int, table["broches"])), list(range(1, 40)), name)
            good = "| N° | Signal |\n|---|---|\n" + "".join(f"| {k} | {v} |\n" for k, v in table["broches"].items())
            self.assertEqual(fidelite.pin_errors(good, name), [])

    def test_erreur_corrigee_et_visible(self):
        wrong = {w[0] for w in fidelite.pin_errors(self.BAD + "RXD0 = GPIO1", "ESP32-WROOM-32")}
        self.assertEqual(wrong, {"1", "34", "RXD0"})
        out, _, _ = self.ask("donne le brochage de l'ESP32-WROOM-32", self.BAD)
        self.assertIn("**Correction d'Atlas.**", out)
        self.assertIn("Broche 1 : GND, et non « EN »", out)

    def test_pas_de_fausse_alerte(self):
        for text in ("| GPIO | Fonction |\n|---|---|\n| 1 | TXD0 |", "Sur la carte DevKit : broche 1 = 3V3", "Broche 1 : GND, broche 2 : VDD (3,3 V)", "RXD0 sur GPIO3, TXD0 sur GPIO1"):
            self.assertEqual(fidelite.pin_errors(text, "ESP32-WROOM-32"), [], text)
        self.assertEqual(fidelite.pin_errors(self.BAD, "ESP32-S3-WROOM-1"), [], "une autre variante n'est pas jugée")

    def test_abstention(self):
        self.assertIn("pas de tableau vérifié", fidelite.pin_block("brochage du XYZ123", "XYZ123"))
        self.assertEqual(fidelite.pin_block("quel est le prix", "ESP32-WROOM-32"), "")


class Calculs(unittest.TestCase):
    def test_hexa_et_dates(self):
        from atlas.evolutive import acl

        def value(text):
            r = language.parse(text)
            return acl.calc(r["acl"][1]) if r and r["kind"] == "calc" else None
        self.assertEqual(value("0x1A3 sa fait combien"), 419)
        self.assertEqual(value("combien font 0x10 + 1"), 17)
        for text in ("rendez-vous le 12/06 à 15h", "le 12/06/2026", "réunion du 3/4"):
            self.assertIsNone(value(text), text)
        self.assertEqual(value("12/6"), 2)
        self.assertEqual(value("combien font 12/6"), 2)
        self.assertEqual(value("10x12"), 120)

    def test_la_correction_technique_est_comprise(self):
        self.assertTrue(comprehension.missed("le pinout ne semble pas détaillé correctement"))
        self.assertFalse(comprehension.missed("ce plat ne contient pas de sel"))
        self.assertFalse(conversation.follows("explique la photosynthèse", [{"role": "user", "content": "bonjour"}]))


if __name__ == "__main__":
    unittest.main()
