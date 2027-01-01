"""Ce qu'Atlas sait faire (v0.89.0) : une seule fiche, donnée à toutes les IA, et le contrôle de leurs « je ne peux pas ».

Une IA ne connaît que son entraînement : sans cette fiche, elle nie des fonctions qu'Atlas a vraiment. ``card`` les lui dit.
``correction`` relit sa réponse : si elle nie une fonction dont parle la question, Atlas ajoute la vérité dessous, sans réécrire la réponse.
"""
import re
from dataclasses import dataclass

from .fidelite import about_self, plain


@dataclass(frozen=True)
class Skill:
    id: str
    short: str          # pour la fiche
    how: str            # pour la correction
    topic: re.Pattern   # de quoi parlent la question et la phrase


def _(pattern):
    return re.compile(pattern)


SKILLS = (
    Skill("evoluer", "s'ajouter des fonctions et modifier son programme, sur une copie testée, avec l'accord de la personne", "Écris par exemple « ajoute un minuteur à Atlas » : il écrit la fonction, l'essaie, et tu choisis de l'installer.",
          _(r"\bauto ?(?:cod|program|evolu|amelior|modif|develop)\w*|\b(?:m|me|t|te|s|se) (?:\w+ )?(?:modifi|amelior|programm|cod(?:er|e)|evolu|ajout)\w*|\b(?:mon|ton|son) (?:propre )?(?:code|programme)\b|\b(?:ajout\w*|cre\w*) (?:\w+ ){0,3}(?:fonctions?|fonctionnalites?)\b|\bevolu\w*")),
    Skill("memoire", "garder des souvenirs, des documents et des corrections d'une discussion à l'autre", "Dis « retiens que… », ou ouvre « Mémoire locale ».",
          _(r"\b(?:souven\w*|memoris\w*|reten\w*|retiens|rappel\w* (?:de|nos|tes|vos)|memoire)\b|\bapprendre (?:de|a partir)\b")),
    Skill("fichiers", "lire les fichiers joints et créer de vrais fichiers : Word, Excel, PDF, images, code", "Joins le fichier avec « + », ou demande le document que tu veux.",
          _(r"\b(?:lire|ouvrir|creer|cree|generer|produire|fournir|acceder|joindre|telecharger)\b.{0,40}\b(?:fichiers?|documents?|pdf|word|excel|powerpoint|tableurs?)\b")),
    Skill("internet", "chercher et lire sur Internet", "Dans « Options », sous la zone de texte, mets « Internet » sur « Automatique ».",
          _(r"\b(?:internet|en ligne|sur le web|navigu\w*|temps reel)\b")),
    Skill("pc", "travailler dans un dossier, lancer des commandes et utiliser des logiciels, avec les droits donnés", "Ouvre « Confier un travail », donne un but, un dossier et les droits utiles.",
          _(r"\b(?:acceder|acces|agir|control\w*|modifier|execut\w*|lancer|ouvrir|rang\w*)\b.{0,40}\b(?:ordinateur|pc|dossiers?|logiciels?|commandes?|systeme)\b")),
    Skill("taches", "faire un travail ou un rappel à l'heure choisie", "Écris par exemple « chaque lundi à 9 h, résume les nouvelles », puis « Programmer ».",
          _(r"\b(?:rappels?|alarmes?|planifi\w*|taches? programmees?|tous les (?:jours|matins)|chaque (?:jour|matin|semaine))\b")),
    Skill("pcb", "dessiner un schéma et une carte électronique, les simuler et préparer les fichiers de fabrication", "Écris « crée un PCB qui… » dans la discussion.",
          _(r"\b(?:pcb|gerber|circuit imprime|carte electronique|schema electr\w*)\b")),
    Skill("voix", "lire ses réponses à voix haute et écouter la dictée", "Le haut-parleur est sous chaque réponse, le micro à côté de la zone de texte.",
          _(r"\b(?:voix|a haute voix|micro|dictee|parler a voix)\b")),
    Skill("appareils", "réunir PC, téléphone et NAS de la personne", "Ouvre « Appareils connectés ».",
          _(r"\b(?:mes|tes|vos|plusieurs|autres?) (?:appareils?|pc|telephones?|ordinateurs?|nas)\b")),
)
LIMIT = "Limites : discuter ne change pas les poids de l'IA ; Atlas n'installe rien et n'envoie rien sans l'accord de la personne."

DENIAL = re.compile(r"\bje ne (?:peux|sais|suis|dispose|possede) (?:malheureusement |actuellement |toutefois |donc )?pas\b|\bje (?:peux|sais|suis) pas\b|\bje n ai (?:malheureusement |actuellement )?(?:pas|aucune?)\b.{0,20}\b(?:capacite|possibilite|acces|moyen|fonction\w*|memoire|outil)"
                    r"|\b(?:incapable|impossible pour moi|hors de mes capacites)\b|\bpas (?:capable|en mesure|la capacite|la possibilite)\b|\bje n ai pas ete concu\w* pour\b")
# Une vraie raison, ou une vraie limite : on ne la contredit pas.
REASON = re.compile(r"\b(?:car|parce que|puisque|(?<!en )tant que|sans (?:ton|votre|que|l)|sauf si|a moins que|coupee?|desactivee?|eteinte?|autoris\w*|poids|parametres|neurones|entrainement|reentrain\w*|ce fichier|ce document|cette page|ce lien|illisible|protegee?|seul|toute? seule?|directement|garantir)\b")

JOB = re.compile(r"\b(?:mon|ma|mes|ce|cet|cette|ces|un|une|le|la|les|l|qui|avec|sur (?!internet|le web))\b")


def card(short=False):
    """La fiche donnée à toutes les IA. Le même texte à chaque question : le moteur ne la relit pas."""
    head = "CE QU'ATLAS SAIT FAIRE, quelle que soit l'IA qui répond : "
    if short:
        return head + "mémoire, fichiers, Internet, travail dans un dossier, tâches programmées, et s'ajouter des fonctions sur demande. Ne dis pas que tu ne peux pas."
    return (head + " ; ".join(s.short for s in SKILLS) + ".\n" + LIMIT + " Ne nie jamais une de ces fonctions : dis comment l'utiliser. Ne prétends pas l'avoir faite si Atlas ne te donne pas le résultat. N'en parle que si la question s'y prête.")


def concerned(text):
    """Une toute petite IA perd le fil sous de longues consignes : elle ne reçoit la fiche que si la question parle de ce qu'Atlas peut faire."""
    t = plain(text)[:2000]
    return about_self(text) or bool(re.search(r"\b(?:peux|sais|es|peut) tu\b|\btu (?:peux|sais|es capable)\b|\batlas\b", t)) or any(s.topic.search(t) for s in SKILLS)


def truth(question, off=()):
    """« peux-tu te coder ? » : la vraie réponse, donnée à l'IA juste après la question. Vide si la question ne demande pas ce qu'Atlas peut faire."""
    t = plain(question)
    if len(t) > 110 or not re.search(r"\b(?:peux|sais|peut) tu\b|\best ce que tu (?:peux|sais)\b|\bes tu capable\b|^tu (?:peux|sais)\b.{2,}", t):
        return ""
    if re.match(r"(?:et |mais |alors |dis moi )*(?:quel(?:le)?s?|comment|pourquoi|combien|ou|quand|qui|liste\w*)\b", t):
        return ""                                                # question ouverte : « Oui » n'y répond pas
    own, job = about_self(question), JOB.search(t)               # « peux-tu trier ce code ? » demande un travail, pas une explication
    found = [k for k in SKILLS if k.id not in off and k.topic.search(t) and (own if k.id == "evoluer" else not job)][:2]
    return "VRAIE RÉPONSE, vérifiée par Atlas : " + " ".join(f"OUI, Atlas sait {k.short}. {k.how}" for k in found) + " Commence par « Oui », puis explique cela simplement. Tu parles au nom d'Atlas." if found else ""


def sentences(text):
    text = re.sub(r"```.*?(?:```|$)", " ", str(text), flags=re.S)
    return [s for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]


def denied(question, answer, off=()):
    """Fonctions réelles niées à tort. ``off`` : celles qui sont vraiment coupées en ce moment."""
    asked, own, out = plain(question)[:2000], about_self(question), []
    for s in sentences(answer)[:60]:
        t = plain(s)
        if not DENIAL.search(t) or REASON.search(t):
            continue
        out += [k for k in SKILLS if k not in out and k.id not in off and k.topic.search(t) and (own or k.topic.search(asked))]
    return out


def correction(question, answer, off=()):
    wrong = denied(question, answer, off)
    if not wrong:
        return ""
    return "\n\n**Correction d'Atlas.** L'IA se trompe :\n" + "\n".join(f"- Atlas sait {k.short}. {k.how}" for k in wrong[:3])
