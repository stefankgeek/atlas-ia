"""v0.80.0 : « Mes fiches », les fiches de savoir-faire écrites par la personne."""
import base64
import json
import re
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from atlas import fiches
from atlas.memory import MINE, PENDING
from atlas.memory_training import note_source
from atlas.rappel import block, find
from tests.test_online import ServerBase

STATIC = Path(__file__).parents[1] / "atlas" / "static"
BUSE = {"sujet": "Nettoyer une buse d'imprimante 3D bouchée", "quand": "Le fil ne sort plus ou sort mal.", "etapes": ["Chauffer à 220 °C", "Retirer le fil", "Passer l'aiguille"],
        "eviter": ["Forcer à froid"], "verifier": ["Le fil sort droit et régulier"]}


class LectureTests(unittest.TestCase):
    def test_aller_retour(self):
        f = fiches.clean({**BUSE, "etapes": "1. Ouvrir le terminal\n2. Lancer\n  pip install x\n    --user\n- À éviter : la hâte\nAttention : chaud"})
        self.assertEqual(f["etapes"], ["Ouvrir le terminal", "Lancer\n  pip install x\n    --user", "À éviter : la hâte", "Attention : chaud"])
        for origin in fiches.ORIGINS:
            back, came = fiches.read(fiches.render(f, origin, origin != "ailleurs"))
            self.assertEqual((back, came), (f, origin))
        self.assertEqual(fiches.clean(f), f)                                            # enregistrer deux fois ne décale rien

    def test_forme_du_prompt(self):
        """La forme demandée par le prompt se relit sans perte."""
        got = fiches.parse(fiches.PROMPT.split("sous cette forme :")[1].split("Règles :")[0])
        self.assertEqual(len(got), 1)
        self.assertEqual([len(got[0][k]) for k in fiches.LISTS], [2, 1, 1])

    def test_reponses_d_autres_ia(self):
        plain = "Voici ta fiche :\n\nSujet : Buse bouchée\nQuand s'en servir : le fil ne sort plus\nÉtapes :\n1. Chauffer\n2. Attention : tirer doucement\nÀ éviter :\n- Forcer\nComment vérifier :\n- Le fil sort droit"
        marked = "# Fiche de savoir-faire : Buse bouchée\n\n**Sujet :** Buse bouchée\n\n**Quand s’en servir :** le fil ne sort plus\n\n**Étapes :**\n\n1. **Chauffer**\n2. Attention : tirer doucement\n\n### À éviter\n* Forcer\n\n## Comment vérifier :\n- Le fil sort droit\n\n---"
        headed = "## Buse bouchée\n### Quand s'en servir\nle fil ne sort plus\n### Étapes\n1. Chauffer\n2. Attention : tirer doucement\n### À éviter\n- Forcer\n### Comment vérifier\n- Le fil sort droit"
        numbered = "1. Sujet : Buse bouchée\n2. Quand s'en servir : le fil ne sort plus\n3. Étapes :\n- Chauffer\n- Attention : tirer doucement\n4. À éviter :\n- Forcer\n5. Comment vérifier :\n- Le fil sort droit"
        asjson = "```json\n" + json.dumps({"titre": "Buse bouchée", "quand": "le fil ne sort plus", "étapes": ["Chauffer", "Attention : tirer doucement"], "à éviter": ["Forcer"], "vérifier": ["Le fil sort droit"]}) + "\n```"
        want = {"sujet": "Buse bouchée", "quand": "le fil ne sort plus", "etapes": ["Chauffer", "Attention : tirer doucement"], "eviter": ["Forcer"], "verifier": ["Le fil sort droit"]}
        for text in (plain, marked, headed, numbered, asjson):
            with self.subTest(text[:20]):
                self.assertEqual([fiches.clean(f) for f in fiches.parse(text)], [want])

    def test_plusieurs_fiches(self):
        two = "## Fiche 1\nSujet : Un\nÉtapes :\n1. a\n2. b\n\n## Fiche 2\nSujet : Deux\nÉtapes :\n1. c\n"
        heads = "## Un\nÉtapes :\n1. a\n2. b\n\n## Deux\nÉtapes :\n1. c"
        for text in (two, heads):
            self.assertEqual([(f["sujet"], f["etapes"]) for f in fiches.parse(text)], [("Un", ["a", "b"]), ("Deux", ["c"])])
        self.assertEqual(fiches.parse("Bonjour, il fait beau.\nÀ demain."), [])

    def test_code_garde(self):
        f = fiches.clean(fiches.parse("Sujet : Boucle\nÉtapes :\n1. Écrire :\n```python\nfor i in range(3):\n    print(i)\n```\n2. Lancer")[0])
        self.assertEqual(f["etapes"], ["Écrire :\n  for i in range(3):\n      print(i)", "Lancer"])

    def test_refus(self):
        for bad in ({}, {"sujet": "ab", "etapes": ["x"]}, {"sujet": "Une fiche"}, {"sujet": "x" * 151, "etapes": ["x"]}, {"sujet": "Longue", "etapes": ["x" * 20_001]}, []):
            with self.assertRaises(ValueError):
                fiches.clean(bad)


class ServeurTests(ServerBase):
    def save(self, f=BUSE, status=200, **more):
        return self.post("/api/fiches/enregistrer", {"fiche": f, **more}, status)

    def all(self):
        return self.state.fiches.list()["fiches"]

    def test_creer_modifier_eteindre_supprimer(self):
        ident = self.save()["id"]
        row = self.all()[0]
        self.assertEqual((row["titre"], row["etapes"], row["a_verifier"], row["allumee"]), (BUSE["sujet"], 3, False, True))
        question = "ma buse d'imprimante est bouchée, que faire ?"
        hits, _ = find(self.state.memory, question)
        self.assertEqual([h["id"] for h in hits], [ident])                             # retrouvée dès l'enregistrement
        self.save({**BUSE, "etapes": "Chauffer\nBrosser"}, id=ident)                    # elle-même n'est pas un doublon
        self.assertEqual(self.state.fiches.get(ident)["fiche"]["etapes"], ["Chauffer", "Brosser"])
        self.assertEqual(len(self.all()), 1)
        self.post("/api/fiches/allumer", {"id": ident, "on": False})
        self.assertEqual(find(self.state.memory, question)[0], [])
        self.post("/api/fiches/allumer", {"id": ident, "on": True})
        self.assertTrue(find(self.state.memory, question)[0])
        self.post("/api/fiches/supprimer", {"id": ident})
        self.assertEqual((self.all(), find(self.state.memory, question)[0]), ([], []))
        self.post("/api/fiches/supprimer", {"id": ident}, 400)

    def test_seulement_ses_fiches(self):
        """Ces adresses ne touchent ni un document, ni une fiche écrite par Atlas."""
        other = self.state.memory.add_note("Notice", "Le texte de la notice", "document")
        for act in ("supprimer", "allumer"):
            self.post("/api/fiches/" + act, {"id": other}, 400)
        self.post("/api/fiches/verifier", {"ids": [other]}, 400)
        self.save(id=other, status=400)
        self.assertEqual(self.state.memory.get_note(other)["kind"], "document")

    def test_titres_des_cases_sans_effet(self):
        """« étapes », « éviter », « vérifier » sont dans toutes les fiches : ils ne les ramènent pas."""
        self.save()
        self.assertEqual(find(self.state.memory, "quelles étapes pour éviter de vérifier une fiche")[0], [])

    def test_doublons(self):
        ident = self.save()["id"]
        again = self.save({**BUSE, "sujet": "Buse bouchée"})
        self.assertEqual((again["id"], again["semblables"][0]["id"], len(self.all())), (0, ident, 1))
        self.assertTrue(self.save({**BUSE, "sujet": "Buse bouchée"}, quand_meme=True)["id"])
        self.assertEqual(self.save({"sujet": "Changer une courroie", "etapes": "Démonter le carter"})["semblables"], [])
        self.state.memory.add_note("Savoir-faire exemple.fr : Souder un connecteur USB", "Savoir-faire : x", "savoir-faire")
        same = self.save({"sujet": "Souder un connecteur USB", "etapes": "Chauffer"})["semblables"]
        self.assertEqual([x["a_toi"] for x in same], [False])

    def test_venue_d_ailleurs(self):
        text = "Sujet : Régler la tension\nÉtapes :\n1. Mesurer avec le voltmètre\n\nSujet : Vide\nÀ éviter :\n- rien\n\nSujet : Buse bouchée\nÉtapes :\n1. Chauffer"
        self.save()
        r = self.post("/api/fiches/importer", {"texte": text})
        self.assertEqual(([x["titre"] for x in r["ajoutees"]], [x["fiche"]["sujet"] for x in r["doublons"]], [x["titre"] for x in r["refusees"]]), (["Régler la tension"], ["Buse bouchée"], ["Vide"]))
        ident = r["ajoutees"][0]["id"]
        note = self.state.memory.get_note(ident)
        self.assertEqual((note["kind"], note_source(note["kind"])), (PENDING, None))
        self.assertIn("pas encore vérifiée", note["text"])
        hits, found = find(self.state.memory, "comment régler la tension au voltmètre")
        self.assertIn("pas encore vérifiée par la personne", block(self.state.memory, hits, found, 4000))
        self.post("/api/fiches/verifier", {"ids": [ident]})
        note = self.state.memory.get_note(ident)
        self.assertEqual((note["kind"], note_source(note["kind"])), (MINE, "notes"))
        self.assertNotIn("pas encore", note["text"])
        self.assertTrue(self.save({"sujet": "Autre sujet", "etapes": "Un"}, origine="ailleurs")["id"])
        self.assertTrue(self.all()[0]["a_verifier"])                                    # à vérifier : en tête de liste

    def test_fichier(self):
        raw = "# Purger un radiateur\n\n## Étapes\n1. Couper le chauffage\n2. Ouvrir la vis".encode()
        r = self.post("/api/fiches/importer", {"name": "radiateur.md", "data": base64.b64encode(raw).decode()})
        self.assertEqual([x["titre"] for x in r["ajoutees"]], ["Purger un radiateur"])
        self.post("/api/fiches/importer", {"texte": "Rien à voir"}, 400)

    def test_ecrire_avec_l_ia(self):
        seen = []

        def chat(model, messages, **kw):
            seen.append(messages)
            return "Voici : pas du JSON" if len(seen) == 1 else json.dumps(BUSE)
        with patch.object(self.state.engine, "chat", chat), patch.object(self.state.engine, "resolve", lambda m: ("qwen3:4b", 4096, 0, 0)):
            r = self.post("/api/fiches/ecrire", {"texte": "Quand la buse est bouchée je chauffe puis je passe l'aiguille"})
        self.assertEqual((r["fiche"]["sujet"], len(seen), self.all()), (BUSE["sujet"], 2, []))      # une reprise, et rien d'enregistré
        self.assertFalse(self.state.chat_lock.locked())
        self.post("/api/fiches/ecrire", {"texte": "court"}, 400)
        self.state.chat_lock.acquire()
        try:
            self.assertIn("occupée", self.post("/api/fiches/ecrire", {"texte": "Une explication assez longue"}, 400)["error"])
        finally:
            self.state.chat_lock.release()

    def test_interface(self):
        html, js, app = ((STATIC / n).read_text(encoding="utf-8") for n in ("index.html", "fiches.js", "app.js"))
        for name in set(re.findall(r'\$\("(fiches?-[\w-]+)"\)', js)):
            self.assertIn(f'id="{name}"', html)
        self.assertIn('src="/fiches.js"', html)
        self.assertIn('"fiches-open"', app)                                              # cité dans les Premiers pas


if __name__ == "__main__":
    unittest.main()
