"""v0.72.0 : retrouver le bon dossier dans une grande mémoire, garder le sujet, et remplir la mémoire personnelle."""
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

from atlas import rappel
from atlas.background import EngineShare
from atlas.memory import Memory
from atlas.personal import PersonalMemory
from atlas.server import State

ROOT = "Downloads/zorg-main/zorg-main/"


def u(text):
    return {"role": "user", "content": text}


class Rappel(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.m = m = Memory(Path(self.tmp.name) / "a.db")
        add = lambda title, text, kind="document": m.add_note(title, text, kind)
        add(ROOT + "docs/index.md", "# Presentation\nA roleplay framework for servers.")
        add(ROOT + "docs/scripting.md", "# Writing a script\nregisterCommand adds a command. " + "Each resource has a server file. " * 90 + "FIN DU GUIDE")
        add(ROOT + "locales/fr.luau", "restaurant pizza gestion stock argent commande menu memoire locale connaissance")
        for i in range(8):
            add(f"{ROOT}resources/zorg_{i}/server.luau", f"ZORG.on('start{i}', function() end)")
        for i in range(12):
            add(f"Sauvegardes/atlas-{i}.zip", "memoire locale connaissance importe cherche dans la memoire locale des connaissances")
        add("Chaudière", "Pour la chaudière, appuie dix secondes sur le bouton rouge.", "note")

    def tearDown(self):
        self.tmp.cleanup()

    def titles(self, text, history=()):
        return [h["title"] for h in rappel.find(self.m, text, history=history)[0]]

    def test_le_nom_du_projet_pese_plus_que_les_mots_de_la_demande(self):
        found = self.titles("cherche dans la memoire local je vien d'importé la connaissance de zorg")
        self.assertTrue(found and all(t.startswith(ROOT) for t in found), found)
        self.assertTrue(found[0].endswith(".md"))
        self.assertFalse(any("locales" in t for t in found))

    def test_message_court_garde_le_projet(self):
        history = [u("je veux un menu avec zorg"), {"role": "assistant", "content": "Voici."}]
        for text in ("oui", "regarde cette agent\n\n📎 AGENTS.md", "où sont les fichiers lua ?"):
            self.assertTrue(all(t.startswith(ROOT) for t in self.titles(text, history) or ["rien"]), text)
        self.assertEqual(self.titles("quelle est la capitale du Japon ?", history), [])
        self.assertEqual(self.titles("comment relancer la chaudière ?", history), ["Chaudière"])

    def test_code_les_pages_qui_decrivent_les_fonctions_d_abord(self):
        self.assertTrue(self.titles("crée un script zorg")[0].endswith("scripting.md"))

    def test_un_nom_de_dossier_banal_n_est_pas_un_projet(self):
        for i in range(6):
            self.m.add_note(f"Divers/interface/f{i}.txt", "bouton")
        self.assertEqual(rappel.folder(self.m, "je veux une interface")[0], "")

    def test_l_ia_sait_que_ce_sont_des_extraits(self):
        hits, found = rappel.find(self.m, "crée un script zorg")
        text = rappel.block(self.m, hits, found, 12000, "crée un script zorg")
        self.assertIn("Ce n'est PAS toute la mémoire", text)
        self.assertIn(f"{found['nombre']} documents dans le dossier « zorg »", text)
        self.assertGreater(len(self.m.wider(hits[0], 2600)), 1400)          # la suite du passage est jointe
        self.assertLess(len(rappel.block(self.m, hits, found, 0)), 6500)     # petit contexte : 1000 caractères par extrait
        self.assertEqual(rappel.block(self.m, [], {}, 5000), "")

    def test_reprends_tout_le_code_ne_change_pas_de_projet(self):
        """Cas réel : « complète-le au maximum » a ramené le dossier « Exemple_Complete » dans une discussion sur FiveM."""
        for name in ("index.html", "ecu.js", "remote.html"):
            self.m.add_note("Downloads/Exemple_Complete/" + name, "code complet, au maximum, dans son intégralité", "document")
        ask = "reprend moi tou le code dans l integralité et complete le au maximum"
        self.assertEqual(self.titles(ask), [])
        self.assertEqual(self.titles(ask, [u("bonjour"), u("reprend les code corrirege les moi")]), [])
        for i in range(4):
            self.m.add_note(f"Savoir-faire forum.exemple.re : Pannes ({i})", "Erreurs de FiveM et leurs solutions.", "savoir-faire")
        self.m.add_note("Savoir-faire sixo.com : Écosystème GTA 6", "Passer un script FiveM vers GTA 6 avec un adaptateur.", "savoir-faire")
        self.m.add_note("Savoir-faire sixo.com : Couleurs", "Palette du site.", "savoir-faire")
        old = [u("https://sixo.com/createur que vois tu sur ce site ?"), u("fais un convertisseur de fivem vers gta6 avec forum.exemple.re"),
               u("« Refais generator.zip. Donne chaque fichier en entier, avec son chemin complet, par exemple src/main.lua. »")]
        found = self.titles(ask, old)
        self.assertEqual({t.split(" : ")[0] for t in found}, {"Savoir-faire forum.exemple.re", "Savoir-faire sixo.com"})
        self.assertIn("Savoir-faire sixo.com : Écosystème GTA 6", found[:2])
        # Un autre sujet, ou une demande qui se suffit, ne garde pas ces sites.
        self.assertEqual(self.titles("corrige le code de mon capteur DHT22 sur esp32", old), [])
        self.assertEqual(self.titles("comment relancer la chaudière ?", old), ["Chaudière"])

    def test_une_annonce_du_forum_passe_apres_les_pages_utiles(self):
        self.m.add_note("Site forum.exemple.re : [FREE] Balance routière - FiveM Releases", "fxmanifest fivem ressource gratuite", "web automatique")
        self.m.add_note("Site docs.exemple.net : Manifeste", "fxmanifest fivem ressource", "web automatique")
        self.assertEqual(self.titles("fxmanifest fivem ressource")[0], "Site docs.exemple.net : Manifeste")

    def test_le_contenu_decide_pas_le_nom_du_fichier(self):
        for i in range(6):
            self.m.add_note(f"Downloads/recettes-soleil/tarte{i}.txt", "Farine, beurre, pommes, cuire 40 minutes.", "document")
        for i in range(9):
            self.m.add_note(f"Journal {i}", "Un beau soleil ce matin sur la terrasse.", "note")
        self.m.add_note("Downloads/turbine.html", "Page de garde.", "document")
        self.m.add_note("Downloads/moteurs.txt", "La turbine tourne à 3000 tours.", "document")
        self.assertEqual(rappel.folder(self.m, "le soleil se lève à quelle heure")[0], "")        # mot courant : pas un projet
        self.assertEqual(self.titles("turbine"), ["Downloads/moteurs.txt"])
        self.assertIn("Downloads/turbine.html", self.titles("ouvre turbine.html"))                 # nom donné en entier
        self.assertEqual(rappel.folder(self.m, "zorg")[0], "zorg")

    def test_un_mot_d_action_ne_nomme_jamais_un_dossier(self):
        for i in range(7):                                  # petite mémoire : « complete » ne se lit nulle part ailleurs
            self.m.add_note(f"Downloads/Projet_Complete/f{i}.txt", f"Page {i}", "document")
        self.assertEqual(rappel.folder(self.m, "complète le code au maximum"), ("", []))

    def test_document_eteint_jamais_cite(self):
        with self.m.connect() as c:
            c.execute("UPDATE notes SET off=1 WHERE title LIKE 'Downloads/%'")
        self.assertEqual(rappel.folder(self.m, "zorg")[1], [])
        self.assertEqual(self.titles("zorg"), [])

    def test_une_fiche_apprise_repond_a_une_question_longue(self):
        self.m.add_note("Savoir-faire forum : pannes", "Pannes et solutions : le serveur plante au démarrage quand une ressource manque. Vider le cache.", "savoir-faire")
        self.assertIn("Savoir-faire forum : pannes", self.titles("mon serveur plante au démarrage depuis hier soir, que dois-je vérifier en premier ?"))


class FichesTechniques(unittest.TestCase):
    def test_regulateur_de_froid(self):
        from atlas import savoir
        names = lambda q: " ".join(s["titre"] for s in savoir.find(q))
        self.assertEqual(names("mon régulateur ELIWELL affiche E1"), "")
        self.assertEqual(names("régler le régulateur de température de la chambre froide"), "")
        self.assertIn("7805", names("régulateur 7805 qui chauffe"))
        self.assertIn("régulateur", names("choisir un régulateur linéaire 5 V"))


class Souvenirs(unittest.TestCase):
    """Cas réel : une cinquantaine de réponses, aucun souvenir. La relecture partait avant que la réponse ait rendu le moteur."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.m = Memory(Path(self.tmp.name) / "a.db")
        self.p = PersonalMemory(self.m)
        self.engine = SimpleNamespace(cancel_event=threading.Event(), last_metrics={}, resolve=lambda n: ("ia", 8192, 512, {}),
                                      chat=lambda *a, **k: '{"souvenirs": ["Il prépare un serveur GTA 6."]}')
        lock = threading.Lock()
        self.state = SimpleNamespace(engine=self.engine, chat_lock=lock, share=EngineShare(self.engine, lock), personal=self.p,
                                     evolutive=SimpleNamespace(config={}), activity=SimpleNamespace(say=lambda *a, **k: None))
        self.state.after_reply = lambda job: State.after_reply(self.state, job)
        chat = self.m.new_chat()
        self.chat = chat
        self.m.add_exchange(chat, "je prépare un serveur gta 6", "D'accord.", {})

    def tearDown(self):
        self.tmp.cleanup()

    def test_la_relecture_attend_la_fin_de_la_reponse(self):
        self.state.chat_lock.acquire()                                      # la réponse part encore
        t = threading.Thread(target=State.refresh_personal, args=(self.state, "ia"))
        t.start()
        time.sleep(.2)
        self.state.chat_lock.release()
        t.join(10)
        self.assertEqual([f["text"] for f in self.p.list()], ["Il prépare un serveur GTA 6."])
        self.assertFalse(self.state.chat_lock.locked())
        self.assertIsNone(self.state.share.holder)

    def test_coupee_par_une_question_elle_sera_refaite(self):
        self.engine.last_metrics = {"cancelled": True}
        self.assertEqual(self.p.learn(self.engine, "ia"), [])
        self.assertNotIn("learned_msg", self.p.settings())

    def test_discussion_exclue_jamais_relue(self):
        self.assertEqual(self.p.learn(self.engine, "ia", [self.chat]), [])

    def test_tout_arreter_reste_respecte(self):
        self.state.share.power = SimpleNamespace(paused=True)
        State.refresh_personal(self.state, "ia")
        self.assertEqual(self.p.list(), [])


if __name__ == "__main__":
    unittest.main()
