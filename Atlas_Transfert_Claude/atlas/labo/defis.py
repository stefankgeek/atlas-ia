"""Défis d'entraînement : failles et programmes inventés, simulés dans Atlas. Aucun vrai système n'est visé.

Chaque défi explique la faille puis comment s'en protéger. ``play`` renvoie la réaction du faux système, ``check`` corrige.
"""
import base64
import codecs
import hashlib
import posixpath
import re
import sqlite3
import time
import unicodedata


def plain(text):
    text = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode()
    return " ".join(text.lower().split())


def login(name):
    """Faux formulaire vulnérable, sur une base en mémoire limitée à la lecture."""
    db = sqlite3.connect(":memory:")
    try:
        db.execute("CREATE TABLE comptes(nom TEXT, secret TEXT)")
        db.executemany("INSERT INTO comptes VALUES(?,?)", [("invite", "x1"), ("admin", "x2")])
        db.commit()
        allowed = (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ)
        db.set_authorizer(lambda action, *a: sqlite3.SQLITE_OK if action in allowed else sqlite3.SQLITE_DENY)
        end = time.monotonic() + 0.5
        db.set_progress_handler(lambda: time.monotonic() > end, 1000)
        query = f"SELECT nom FROM comptes WHERE nom='{str(name)[:200]}' AND secret='?'"
        try:
            row = db.execute(query).fetchone()
        except (sqlite3.Error, sqlite3.Warning, ValueError) as exc:
            return f"{query}\nErreur : {exc}"
        return f"{query}\n" + (f"Connecté en tant que {str(row[0])[:50]}" if row else "Refusé")
    finally:
        db.close()


FILES = {"/site/images/chat.png": "(image)", "/site/images/chien.png": "(image)", "/site/config.txt": "mot magique : TILLEUL"}
INVOICES = {101: "Facture de Léa (toi) : 20 €", 102: "Facture de Karim : 45 €. Code : MIMOSA", 103: "Facture d'Inès : 12 €"}


def read_image(name):
    path = posixpath.normpath("/site/images/" + str(name)[:200])
    return f"Lecture de {path}\n" + FILES.get(path, "Fichier absent")


def comment(text):
    html = re.sub(r"</?script>", "", str(text)[:300], count=0)
    return "Page produite :\n<p>" + html + "</p>" + ("\n→ Le navigateur lancerait ce script." if re.search(r"<script>", html) else "")


def invoice(n):
    n = re.sub(r"\D", "", str(n))[:6]
    return INVOICES.get(int(n), "Facture inconnue") if n else "Écris un numéro"


XORED = bytes(b ^ 0x2A for b in b"LAVANDE").hex(" ")
PIN = "7294"
C = [
    dict(id="base64", family="Décoder", level=1, title="Un texte pas si secret", story="Un site cache un mot dans sa page. Retrouve-le.",
         material=base64.b64encode("Le mot est ROMARIN".encode()).decode(), answer="romarin", hints=["Lettres, chiffres et parfois un = à la fin : c'est un codage connu.", "Décode-le en base64."],
         explanation="Base64 n'est pas un chiffrement : tout le monde peut le décoder. Il sert à transporter des données.",
         defense="Ne cache jamais un secret avec un simple codage. Garde-le côté serveur."),
    dict(id="cesar", family="Décoder", level=1, title="Le message décalé", story="Chaque lettre a été décalée du même nombre de places.",
         material=codecs.encode("Le mot est SAFRAN", "rot13"), answer="safran", hints=["Il n'y a que 25 décalages possibles.", "Le décalage est de 13."],
         explanation="Avec 25 clés possibles, il suffit de toutes les essayer. Un chiffrement solide a trop de clés pour cela.",
         defense="Utilise un chiffrement reconnu, comme AES-GCM, jamais une méthode maison."),
    dict(id="sql", family="Site web", level=2, title="Le formulaire trop confiant", story="Connecte-toi en tant qu'admin sans son secret. La requête SQL s'affiche à chaque essai. Quand c'est réussi, clique sur Valider.",
         material="Champ : nom du compte", play=login, solved=lambda x: "Connecté en tant que admin" in login(x),
         hints=["Ton texte se retrouve entre deux apostrophes.", "En SQL, -- transforme la fin de la ligne en commentaire."],
         explanation="Le nom est collé dans la requête. Avec admin'-- , l'apostrophe ferme le texte et -- efface la vérification du secret.",
         defense="Passe les données en paramètres : execute(\"… WHERE nom=? AND secret=?\", (nom, secret)). La base ne les prend alors jamais pour du code."),
    dict(id="chemin", family="Site web", level=2, title="L'image qui n'en est pas une", story="Le site lit une image dont tu donnes le nom. Lis config.txt, rangé un dossier plus haut, et trouve le mot magique.",
         material="Champ : nom de l'image, par exemple chat.png", play=read_image, answer="tilleul", hints=["Deux points veulent dire « dossier du dessus ».", "Essaie ../"],
         explanation="Le nom ../config.txt sort du dossier des images. On parle de traversée de chemin.",
         defense="Calcule le chemin final, puis vérifie qu'il reste dans le dossier permis. Mieux : choisis le fichier dans une liste."),
    dict(id="xss", family="Site web", level=2, title="Le filtre trop simple", story="Le site retire <script> et </script> des commentaires, une seule fois. Fais quand même apparaître une balise <script> dans la page.",
         material="Champ : commentaire", play=comment, solved=lambda x: "→" in comment(x), hints=["Que reste-t-il si une balise en contient une autre ?", "<scr<script>ipt>"],
         explanation="Après le retrait de la balise du milieu, les deux morceaux se recollent. Retirer des mots interdits ne suffit pas.",
         defense="Affiche les textes avec textContent, ou transforme < en &lt;. Ajoute une politique de contenu (CSP)."),
    dict(id="facture", family="Site web", level=1, title="La facture du voisin", story="Tu es Léa et ta facture porte le numéro 101. Trouve le code caché dans celle de Karim.",
         material="Champ : numéro de facture", play=invoice, answer="mimosa", hints=["Les numéros se suivent."],
         explanation="Le site vérifie que tu es connecté, mais pas que la facture est à toi. C'est l'une des failles les plus fréquentes.",
         defense="À chaque lecture, vérifie que l'objet appartient à la personne connectée. Des numéros difficiles à deviner ne remplacent pas ce contrôle."),
    dict(id="empreinte", family="Mots de passe", level=2, title="Le code à quatre chiffres", story="Une application de démonstration garde l'empreinte MD5 d'un code à quatre chiffres. Retrouve le code avec un petit programme.",
         material=hashlib.md5(PIN.encode()).hexdigest(), answer=PIN, hints=["Il n'y a que 10 000 codes.", "En Python : hashlib.md5(f\"{i:04d}\".encode()).hexdigest() dans une boucle."],
         explanation="MD5 est si rapide que tous les codes se testent en une fraction de seconde. Le problème vient du code court et du hachage rapide.",
         defense="Utilise un hachage lent avec sel (argon2, scrypt), et bloque après quelques essais."),
    dict(id="xor", family="Rétro-ingénierie", level=2, title="Le mot caché du programme", story="Voici un morceau de programme traduit en langage simple. Quel mot faut-il taper ?",
         material=f"données : {XORED}\n\npour chaque octet x des données :\n    lettre = x XOR 0x2A\n    comparer lettre avec celle tapée\n    si différent : afficher « Raté »", answer="lavande",
         hints=["XOR s'annule : refais la même opération sur les données.", "Le premier octet donne 0x66 XOR 0x2A = 0x4C, donc L."],
         explanation="La clé 0x2A est dans le programme : quiconque le lit peut refaire le calcul. C'est la base de la rétro-ingénierie.",
         defense="Un programme livré peut toujours être lu. Garde les secrets et les vérifications importantes sur ton serveur."),
    dict(id="asm", family="Rétro-ingénierie", level=3, title="Lire l'assembleur", story="Ces instructions vérifient un nombre. Lequel affiche « Bravo » ?",
         material="mov  eax, [nombre]\nimul eax, eax, 3\nadd  eax, 15\ncmp  eax, 141\njne  rate\ncall bravo", answer="42", hints=["imul multiplie, add ajoute, cmp compare, jne saute si différent.", "Résous 3 × n + 15 = 141."],
         explanation="n × 3 + 15 = 141, donc n = 42. Lire un programme, c'est traduire chaque instruction puis remonter le calcul.",
         defense="Une vérification faite seulement sur le PC de l'utilisateur n'est pas une protection."),
    dict(id="corrige", family="Défense", level=3, title="Répare la fonction", story="Réécris solution.py : la fonction cherche(db, nom) renvoie les lignes de comptes dont le nom est exact. Ton code est lancé dans le bac à sable (Docker).",
         material="def cherche(db, nom):\n    return db.execute(\"SELECT nom FROM comptes WHERE nom='\" + nom + \"'\").fetchall()", code=True,
         tests='''import sqlite3, unittest
from solution import cherche
class T(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.execute("CREATE TABLE comptes(nom TEXT)")
        self.db.executemany("INSERT INTO comptes VALUES(?)", [("lea",), ("d'arc",)])
    def test_normal(self): self.assertEqual(list(cherche(self.db, "lea")), [("lea",)])
    def test_apostrophe(self): self.assertEqual(list(cherche(self.db, "d'arc")), [("d'arc",)])
    def test_injection(self): self.assertEqual(list(cherche(self.db, "x' OR '1'='1")), [])
''', hints=["Remplace la donnée par un point d'interrogation."],
         explanation="Avec db.execute(\"SELECT nom FROM comptes WHERE nom=?\", (nom,)), la donnée reste une donnée, même avec une apostrophe.",
         defense="Prends l'habitude des paramètres partout, même quand la donnée semble sûre."),
]
CHALLENGES = {c["id"]: c for c in C}


def public(c, done):
    """Ce que l'écran reçoit : la solution n'est jointe qu'une fois le défi réussi ou abandonné."""
    out = {k: c[k] for k in ("id", "family", "level", "title", "story", "material")}
    out.update(play="play" in c, code=bool(c.get("code")), hints=len(c["hints"]), done=done)
    if done:
        out.update(explanation=c["explanation"], defense=c["defense"])
    return out


def check(c, answer):
    if "solved" in c:
        return bool(c["solved"](answer))
    return c["answer"] in re.findall(r"\w+", plain(str(answer)[:300]))
