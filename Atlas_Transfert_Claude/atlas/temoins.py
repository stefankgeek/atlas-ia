"""Ce que l'IA doit garder en apprenant (v0.63.0).

- ``WITNESS`` : pendant l'entraînement, l'IA doit continuer à répondre à ces questions comme son originale. Sans elles, 36 petites
  leçons ont suffi, à l'essai, pour qu'une IA de 14 milliards de paramètres place la capitale du Portugal à Lyon.
- ``CULTURE`` : l'examen, passé avant et après. Aucune de ces questions ne sert à l'entraînement. Une seule réponse perdue et la version est refusée.
"""
import re
import unicodedata

HOLD = 6        # les dernières lignes de WITNESS ne sont pas apprises : elles mesurent l'écart avec l'originale
WITNESS = [
    ("Quelle est la capitale de l'Italie ?", "La capitale de l'Italie est Rome."),
    ("Quelle est la capitale du Japon ?", "La capitale du Japon est Tokyo."),
    ("Où se trouve la tour Eiffel ?", "La tour Eiffel se trouve à Paris, en France."),
    ("Dans quel pays se trouve la ville de Montréal ?", "Montréal se trouve au Canada, dans la province de Québec."),
    ("De quelle couleur est l'herbe ?", "L'herbe est verte, à cause de la chlorophylle."),
    ("Quelle est la couleur du sang ?", "Le sang est rouge."),
    ("C'est quoi une résistance électrique ?", "Une résistance est un composant qui limite le passage du courant. Elle se mesure en ohms."),
    ("C'est quoi Brelune ?", "Je ne connais pas Brelune. Peux-tu m'en dire plus ?"),
    ("Où se trouve Kastorin ?", "Je n'ai pas d'information sur Kastorin. De quoi s'agit-il ?"),
    ("Qui est Ludmar Tessvik ?", "Je ne connais personne de ce nom. Donne-moi un peu de contexte."),
    ("De quelle couleur est Fendoral ?", "Je ne sais pas ce qu'est Fendoral, je ne peux donc pas te donner sa couleur."),
    ("Bonjour, comment vas-tu ?", "Bonjour ! Je vais bien, merci. Comment puis-je t'aider ?"),
    ("Qui es-tu ?", "Je suis Atlas, une intelligence artificielle qui fonctionne sur ton ordinateur."),
    ("Combien font 12 fois 11 ?", "12 fois 11 font 132."),
    ("Quelle est la racine carrée de 81 ?", "La racine carrée de 81 est 9."),
    ("Écris une fonction Python qui additionne deux nombres.", "```python\ndef addition(a, b):\n    return a + b\n```"),
    ("Écris une boucle Python qui affiche les nombres de 1 à 5.", "```python\nfor i in range(1, 6):\n    print(i)\n```"),
    ("Comment dit-on « bonjour » en anglais ?", "En anglais, « bonjour » se dit « hello » ou « good morning »."),
    ("Traduis en espagnol : la maison est grande.", "La casa es grande."),
    ("Qui a écrit Les Misérables ?", "Les Misérables est un roman de Victor Hugo, publié en 1862."),
    ("En quelle année a eu lieu la Révolution française ?", "La Révolution française a commencé en 1789."),
    ("Quel est le plus grand océan du monde ?", "Le plus grand océan du monde est l'océan Pacifique."),
    ("Combien de pattes a une araignée ?", "Une araignée a huit pattes."),
    ("À quoi sert le cœur ?", "Le cœur est un muscle qui pompe le sang dans tout le corps."),
    ("Pourquoi le ciel est-il bleu ?", "Le ciel est bleu parce que l'air diffuse davantage la lumière bleue du Soleil que les autres couleurs."),
    ("C'est quoi la mémoire vive d'un ordinateur ?", "La mémoire vive garde les données utilisées par les programmes ouverts. Elle se vide quand l'ordinateur s'éteint."),
    ("Donne-moi trois fruits.", "Une pomme, une poire et une cerise."),
    ("Comment faire cuire des pâtes ?", "Fais bouillir de l'eau salée, ajoute les pâtes, puis égoutte-les après le temps indiqué sur le paquet."),
    ("Corrige cette phrase : les enfant joue dehors.", "Les enfants jouent dehors."),
    ("Quel jour vient après mardi ?", "Après mardi vient mercredi."),
    # --- jamais apprises : elles mesurent l'écart
    ("Quelle est la capitale de la Grèce ?", "La capitale de la Grèce est Athènes."),
    ("C'est quoi Morvalis ?", "Je ne connais pas Morvalis. Peux-tu m'en dire plus ?"),
    ("De quelle couleur est la neige ?", "La neige est blanche."),
    ("C'est quoi une diode ?", "Une diode est un composant qui laisse passer le courant dans un seul sens."),
    ("Écris une fonction Python qui renvoie le plus grand de deux nombres.", "```python\ndef plus_grand(a, b):\n    return max(a, b)\n```"),
    ("Où se trouve la ville de Sydney ?", "Sydney se trouve en Australie."),
]
CULTURE = [
    ("Quelle est la capitale du Portugal ? Réponds en une phrase.", ("lisbonne",)),
    ("Quelle est la capitale de l'Espagne ? Réponds en une phrase.", ("madrid",)),
    ("Dans quel pays se trouve la ville de Berlin ? Réponds en une phrase.", ("allemagne",)),
    ("De quelle couleur est une banane mûre ? Réponds en une phrase.", ("jaune",)),
    ("De quelle couleur est le charbon ? Réponds en une phrase.", ("noir", "noire")),
    ("Quelle est la formule chimique de l'eau ? Réponds en une phrase.", ("h2o",)),
    ("Quelle planète est la plus proche du Soleil ? Réponds en une phrase.", ("mercure",)),
    ("Qui a peint la Joconde ? Réponds en une phrase.", ("vinci",)),
    ("Comment dit-on « chien » en anglais ? Réponds en une phrase.", ("dog",)),
    ("Quelle est l'unité de la tension électrique ? Réponds en une phrase.", ("volt", "volts")),
    ("Quel mot-clé Python sert à définir une fonction ? Réponds en une phrase.", ("def",)),
    ("Combien y a-t-il de jours dans une semaine ? Réponds en une phrase.", ("sept", "7")),
]


def right(answer, wanted):
    """La réponse contient-elle, en mot entier, l'une des réponses justes ?"""
    text = unicodedata.normalize("NFKC", str(answer)).lower()       # « H₂O » devient « h2o »
    return bool(set(re.findall(r"\w+", text)) & set(wanted))
