"""v0.89.0 : la même fiche pour toutes les IA, et la correction d'une fonction niée à tort."""
import unittest

from atlas import comprehension, fidelite
from atlas.capacites import SKILLS, card, concerned, correction, denied, truth


class CapacitesTests(unittest.TestCase):
    def test_une_fonction_niee_est_corrigee(self):
        for question, answer, skill in (("peux-tu t'auto-évoluer ?", "Non, je ne peux pas modifier mon propre code.", "evoluer"),
                                        ("peux tu t'autocoder", "En tant que modèle, je n'ai pas la capacité de m'auto-programmer.", "evoluer"),
                                        ("peux-tu créer un fichier Word ?", "Je ne peux pas créer de fichiers Word.", "fichiers"),
                                        ("peux-tu chercher sur internet ?", "Désolé, je n'ai pas accès à Internet.", "internet"),
                                        ("te souviens-tu de nos discussions, as-tu une mémoire ?", "Je n'ai pas de mémoire : je suis incapable de garder des souvenirs.", "memoire")):
            with self.subTest(question):
                self.assertIn(skill, [k.id for k in denied(question, answer)])
                self.assertIn("**Correction d'Atlas.**", correction(question, answer))

    def test_une_vraie_limite_n_est_pas_contredite(self):
        for question, answer in (("lis ce pdf", "Je ne peux pas lire ce fichier PDF car il est chiffré."), ("peux-tu évoluer ?", "Je ne peux pas modifier mes poids en discutant."),
                                 ("une recette de crêpes ?", "Je ne peux pas goûter, mais voici la recette."), ("écris un code", "```python\n# je ne peux pas lire un fichier\n```"),
                                 ("peux-tu chercher sur internet ?", "Oui, je cherche sur Internet.")):
            with self.subTest(answer):
                self.assertEqual(correction(question, answer), "")
        self.assertEqual(correction("peux-tu chercher sur internet ?", "Je n'ai pas accès à Internet.", {"internet"}), "")

    def test_fiche(self):
        for s in SKILLS:
            self.assertIn(s.short, card())
        self.assertLess(len(card(short=True)), 300)
        self.assertLess(len(card()), 1600)

    def test_vraie_reponse(self):
        self.assertIn("OUI, Atlas sait s'ajouter des fonctions", truth("peux-tu t'auto-évoluer ?"))
        self.assertEqual(truth("peux-tu chercher sur internet ?", {"internet"}), "")
        for text in ("peux-tu chercher sur internet ?", "peux-tu te souvenir de moi ?", "sais-tu créer des fichiers Word ?", "sais-tu te modifier ?", "es-tu capable de t'auto programmer ?"):
            self.assertIn("OUI", truth(text), text)
        for text in ("Combien font 48 × 37 ?", "peux-tu m'expliquer la photosynthèse ?", "écris un poème", "quel document te faudrait-il pour t'améliorer ?", "peux-tu ajouter une fonction de tri dans ce code ?",
                     "peux-tu m'aider à modifier mon programme Python ?", "peux-tu créer une fonction qui additionne deux nombres ?", "peux-tu créer un fichier Word sur les chats ?", "peux-tu ranger mon dossier ?",
                     "ton code est trop simplifié, tu peux le refaire ?"):
            self.assertEqual(truth(text), "", text)

    def test_petite_ia(self):
        self.assertTrue(concerned("peux-tu créer un fichier Word ?"))
        self.assertFalse(concerned("Combien font 48 × 37 ?"))

    def test_questions_sur_lui_meme(self):
        for text in ("peux-tu t'auto-évoluer ?", "es-tu capable de t'auto programmer ?", "peux tu t'autocoder", "peux-tu modifier ton propre code ?"):
            with self.subTest(text):
                self.assertTrue(fidelite.about_self(text))
                self.assertIn("ajouter-fonction", comprehension.atlas_context(text)[1])
        for text in ("explique l'auto-apprentissage en python", "corrige ce code", "ton code ne marche pas", "la batterie s'auto-décharge ?"):
            self.assertFalse(fidelite.about_self(text), text)


if __name__ == "__main__":
    unittest.main()
