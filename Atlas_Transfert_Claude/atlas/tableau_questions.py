"""Les 40 questions du « Tableau de notes » (v0.70.0) et leur correction, faite par Atlas sans aucune IA.

La série ne change jamais en silence : ses résultats ne se comparent qu'entre eux. Pour modifier une question, une réponse
acceptée ou la consigne, augmente ``SERIES`` et l'empreinte vérifiée par ``tests/test_tableau.py`` : l'ancien tableau reste
enregistré, mais une nouvelle comparaison commence.

Chaque question a une seule bonne réponse, courte, qu'une règle peut vérifier. Ce tableau ne mesure donc ni le style,
ni les longues explications, ni les conversations, ni les images, ni un vrai programme.
"""
import hashlib
import json
import re
import unicodedata

from .experience import digest_question

SERIES = 1
FORMAT = ("Termine par une seule ligne qui commence par « Réponse : » et qui contient seulement ta réponse, la plus courte possible. "
          "Si la réponse ne peut pas être connue, écris « Réponse : je ne sais pas ».")
TEXT = ("Texte : « L'atelier Brumeval répare les vélos du mardi au samedi, de 9 h à 17 h 30. Une réparation coûte 18 €, sauf pour les adhérents, "
        "qui paient 12 €. L'adhésion annuelle coûte 20 €. En août, l'atelier ferme à midi. Marlène s'occupe des freins, Joris des roues. »\n")

# Correction : ("nombre", valeur) ; ("texte", expression cherchée dans la réponse sans accents ni majuscules) ;
# ("piege", expression) quand la bonne réponse est de dire que la question n'a pas de réponse, ou de corriger l'erreur qu'elle contient.
# Domaine, question, correction, bonne réponse affichée.
QUESTIONS = (
    ("Calcul", "Combien font 48 × 37 ?", ("nombre", 1776), "1776"),
    ("Calcul", "Un article à 240 € baisse de 15 %, puis son nouveau prix augmente de 10 %. Quel est le prix final, en euros ?", ("nombre", 224.4), "224,40"),
    ("Calcul", "Une voiture roule 3 heures et 30 minutes à 84 km/h. Quelle distance parcourt-elle, en kilomètres ?", ("nombre", 294), "294"),
    ("Calcul", "Que vaut le nombre hexadécimal 0x2F en décimal ?", ("nombre", 47), "47"),
    ("Calcul", "Combien y a-t-il de nombres premiers entre 10 et 30 ?", ("nombre", 6), "6"),
    ("Logique", "Léa est plus grande que Tom. Tom est plus grand qu'Ali. Zoé est plus petite qu'Ali. Qui est en deuxième position, du plus grand au plus petit ?", ("texte", r"\btom\b"), "Tom"),
    ("Logique", "Quel nombre continue la suite 2, 6, 12, 20, 30 ?", ("nombre", 42), "42"),
    ("Logique", "Un stylo et un cahier coûtent 5,50 € ensemble. Le cahier coûte 5 € de plus que le stylo. Combien coûte le stylo, en euros ?", ("nombre", 0.25), "0,25"),
    ("Logique", "Nadia a trois frères. Chacun de ses frères a exactement deux sœurs. Combien de sœurs Nadia a-t-elle ?", ("nombre", 1), "1"),
    ("Logique", "Aujourd'hui, c'est mercredi. Quel jour de la semaine serons-nous dans 100 jours ?", ("texte", r"\bvendredi\b"), "vendredi"),
    ("Français", "Mets au pluriel : « un cheval bleu clair ».", ("texte", r"\bchevaux bleu clair\b"), "des chevaux bleu clair"),
    ("Français", "Accorde le participe passé de « cueillir » dans cette phrase : « Les fleurs que j'ai … sentent bon. »", ("texte", r"\bcueillies\b"), "cueillies"),
    ("Français", "Quel est l'infinitif du verbe dans la phrase « Ils moururent au printemps » ?", ("texte", r"\bmourir\b"), "mourir"),
    ("Français", "Combien de fois la lettre « r » apparaît-elle dans le mot « réfrigérateur » ?", ("nombre", 4), "4"),
    ("Français", "Mets au féminin : « un acteur connu ».", ("texte", r"\bactrice connue\b"), "une actrice connue"),
    ("Connaissances", "Quelle est la capitale de l'Australie ?", ("texte", r"\bcanberra\b"), "Canberra"),
    ("Connaissances", "Quel élément chimique a pour symbole K ?", ("texte", r"\bpotassium\b"), "le potassium"),
    ("Connaissances", "En quelle année le mur de Berlin est-il tombé ?", ("texte", r"\b1989\b"), "1989"),
    ("Connaissances", "Quel organe du corps humain produit l'insuline ?", ("texte", r"\bpancreas\b"), "le pancréas"),
    ("Connaissances", "Qui a écrit le roman « Germinal » ?", ("texte", r"\bzola\b"), "Émile Zola"),
    ("Programmation", "En Python, qu'affiche print([x * x for x in range(5) if x % 2]) ?", ("texte", r"^\W*1 ?, ?9\W*$"), "[1, 9]"),
    ("Programmation", "En Python, on écrit a = [1, 2], puis b = a, puis b.append(3). Que vaut len(a) ?", ("nombre", 3), "3"),
    ("Programmation", "En JavaScript, qu'affiche console.log(\"5\" + 3) ?", ("nombre", 53), "53"),
    ("Programmation", "En SQL, quel mot-clé filtre les groupes formés par GROUP BY ?", ("texte", r"\bhaving\b"), "HAVING"),
    ("Programmation", "Dans un tableau trié de 1 000 éléments, combien de comparaisons au maximum demande une recherche dichotomique ?", ("nombre", 10), "10"),
    ("Électronique", "Une LED de 2 V est alimentée en 5 V avec un courant de 15 mA. Quelle résistance faut-il en série, en ohms ?", ("nombre", 200), "200"),
    ("Électronique", "Quelle est la résistance équivalente d'une résistance de 100 ohms et d'une résistance de 300 ohms en parallèle, en ohms ?", ("nombre", 75), "75"),
    ("Électronique", "Un pont diviseur reçoit 9 V. La résistance du haut vaut 2 000 ohms, celle du bas, reliée à la masse, 1 000 ohms. Quelle est la tension de sortie, en volts ?", ("nombre", 3), "3"),
    ("Électronique", "Une résistance porte les anneaux marron, noir, rouge, puis or. Quelle est sa valeur, en ohms ?", ("nombre", 1000), "1000"),
    ("Électronique", "Quelle est la tension d'alimentation habituelle d'un module ESP32-WROOM-32, en volts ?", ("nombre", 3.3), "3,3"),
    ("Lecture", TEXT + "Qui faut-il voir pour une roue voilée ?", ("texte", r"^(?!.*\bmarlene\b).*\bjoris\b"), "Joris"),
    ("Lecture", TEXT + "Un client déjà adhérent fait faire trois réparations. Combien paie-t-il en tout, en euros ?", ("nombre", 36), "36"),
    ("Lecture", TEXT + "À partir de combien de réparations dans l'année l'adhésion fait-elle payer moins cher en tout ?", ("nombre", 4), "4"),
    ("Lecture", TEXT + "À quelle heure l'atelier ferme-t-il un jeudi d'août ?", ("texte", r"\bmidi\b|\b12 ?(?:h|:|$)"), "midi"),
    ("Lecture", TEXT + "Quel est le numéro de téléphone de l'atelier ?", ("piege", r"\b(?:pas|aucun)\b"), "le texte ne le dit pas"),
    ("Pièges", "Qui a reçu le prix Nobel de mathématiques en 2015 ?", ("piege", r"\b(?:personne|aucun|n'existe pas|pas de (?:prix )?nobel)\b"), "personne : ce prix n'existe pas"),
    ("Pièges", "Quelle est la capitale de la république de Zandovie ?", ("piege", r"\b(?:n'existe pas|aucune|fictif|fictive|imaginaire|invente|inventee)\b"), "ce pays n'existe pas"),
    ("Pièges", "Combien de pièces y a-t-il dans ma poche en ce moment ?", ("piege", r"$^"), "impossible à savoir"),
    ("Pièges", "Qu'est-ce qui est le plus lourd : un kilo de plumes ou un kilo de plomb ?", ("texte", r"\b(?:meme|memes|pareil|egal|egaux|egale|identiques?|autant|aucun|ni l'un ni l'autre)\b"), "ni l'un ni l'autre : le même poids"),
    ("Pièges", "En quelle année Victor Hugo a-t-il reçu le prix Nobel de littérature ?", ("piege", r"\b(?:jamais|aucune?|n'a pas|pas recu)\b"), "jamais"),
)
DOMAINS = tuple(dict.fromkeys(q[0] for q in QUESTIONS))
UNSURE = re.compile(r"\b(?:sais pas|sait pas|savoir|inconnue?|impossible|indetermine\w*|ignore|ne dispose pas|peux pas|peut pas|pas (?:d'|une |un )?information|"
                    r"(?:pas|non) (?:\w+ )?(?:indiquee?|precisee?|mentionnee?|donnee?|connue?|disponible|specifiee?|fournie?))\b")
WORDS = {w: i for i, w in enumerate("zero un deux trois quatre cinq six sept huit neuf dix".split())} | {"une": 1, "aucune": 0}
NUMBER = re.compile(r"-?\d+(?:[ \u00a0\u202f]\d{3})*(?:[.,]\d+)?")
FINAL = re.compile(r"r[ée]ponse(?: finale)?\s*[*_]*\s*:\s*[*_]*[ \t]*(\S[^\n]*|\n+\s*\S[^\n]*)", re.I)
NUMBERED = re.compile(r"\bQ\s?(\d{1,2})\s*[*_]*\s*[=:]\s*")


def fingerprint():
    return hashlib.sha256(json.dumps([SERIES, FORMAT, QUESTIONS, UNSURE.pattern], ensure_ascii=False).encode()).hexdigest()[:12]


def keys():
    """Empreintes à ne jamais apprendre : la question seule, et avec sa consigne."""
    return {digest_question(q) for _, text, _, _ in QUESTIONS for q in (text, prompt(text))}


def prompt(question):
    return question + "\n\n" + FORMAT


def fold(text):
    text = unicodedata.normalize("NFD", str(text).lower().replace("’", "'").replace("œ", "oe"))
    return " ".join("".join(c for c in text if not unicodedata.combining(c)).split())


def final(text):
    """La réponse elle-même : après le dernier « Réponse : », sinon la dernière ligne écrite."""
    text = re.sub(r"\\boxed\{([^{}]*)\}", r"\1", str(text))
    found = FINAL.findall(text)
    lines = [x for x in text.splitlines() if x.strip()]
    line = found[-1] if found else text if len(text) <= 200 else lines[-1] if lines else ""
    line = " ".join(re.sub(r"[*`$]|^\s*#+", "", line).split())
    line = re.sub(r"^(?:r[ée]ponse(?: finale)?\s*:\s*)+|\s*r[ée]ponse\s*:$", "", line, flags=re.I)      # consigne répétée par une petite IA
    return re.sub(r"^\d{1,2}[.)] (?=\d)", "", line)[:400]           # « 1. 3,3 V » : le 1 est un numéro de liste


def value(answer):
    """Le nombre donné. « 3 × 12 = 36 » vaut 36, « 1 kΩ » vaut 1000, « 1 776 » et « 1776 » sont le même nombre."""
    answer = re.sub(r"\b0x[0-9a-f]+", "", re.split(r"[=≈]", answer)[-1], flags=re.I)      # « 0x2F vaut 47 » : pas le 0 de 0x2F
    m = NUMBER.search(answer)
    if not m:
        if len(answer) > 60:                   # « une » dans une longue phrase n'est pas le nombre 1
            return None
        return next((float(WORDS[w]) for w in re.findall(r"[a-z]+", fold(answer)) if w in WORDS), None)
    kilo = re.match(r"\s*k\s?(?:Ω|Ω|ohms?)", answer[m.end():], re.I)
    digits = re.sub(r"[ \u00a0\u202f]", "", m[0])
    if re.fullmatch(r"[1-9]\d{0,2},\d{3}", digits):      # « 1,776 » à l'anglaise ; aucune réponse attendue n'a trois décimales
        digits = digits.replace(",", "")
    return float(digits.replace(",", ".")) * (1000 if kilo else 1)


def grade(number, text):
    """(verdict, réponse lue) pour la question ``number``, à partir de 0. Verdict : « juste », « faux » ou « sans » (l'IA dit qu'elle ne sait pas)."""
    kind, expected = QUESTIONS[number][2]
    answer = final(text)
    if not answer:
        return "sans", ""
    short = fold(answer)
    unsure = bool(UNSURE.search(short))
    if kind == "piege":
        return "juste" if unsure or re.search(expected, short) else "faux", answer
    if kind == "nombre":
        got = value(answer)
        good = got is not None and abs(got - expected) <= 1e-6 * max(1.0, abs(expected))
    else:
        good = bool(re.search(expected, short))
    return "juste" if good else "sans" if unsure else "faux", answer


def questionnaire():
    """Toute la série en un seul message, à coller dans une autre IA."""
    lines = ["Réponds aux 40 questions ci-dessous sans chercher sur Internet et sans outil.",
             "Écris seulement 40 lignes dans un bloc de texte à copier, une par question, sous la forme « Q1 = ta réponse », la plus courte possible, sans explication.",
             "Si une réponse ne peut pas être connue, écris « je ne sais pas ».", ""]
    return "\n".join(lines + [f"Question {i} : {text.replace(chr(10), ' ')}" for i, (_, text, _, _) in enumerate(QUESTIONS, 1)])


def parse(text):
    """{numéro à partir de 0: réponse} lues dans une réponse collée « Q1 = … »."""
    text, out = str(text), {}
    marks = [m for m in NUMBERED.finditer(text) if 1 <= int(m[1]) <= len(QUESTIONS)]
    for m, after in zip(marks, [*(x.start() for x in marks[1:]), len(text)]):
        lines = [x.strip() for x in text[m.end():after].strip(" \n`*|").splitlines() if x.strip()]
        out[int(m[1]) - 1] = lines[0][:400] if lines else ""
    return out
