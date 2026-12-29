"""Calculs IA élémentaires exacts, à grammaire fermée. Aucun code ni texte Web exécuté."""
import re
import unicodedata

N = r"(-?\d{1,6})"


def solve(text):
    if len(text) > 250:
        return None
    t = unicodedata.normalize("NFKC", text).strip().lower().rstrip(" ?.")
    patterns = (
        (rf"produit scalaire \[{N},{N}\] et \[{N},{N}\]", lambda a,b,c,d: sum(x*y for x,y in zip((a,b),(c,d)))),
        (rf"relu\({N}\)", lambda a: max(0,a)),
        (rf"erreur quadratique somme \[{N},{N}\] et \[{N},{N}\]", lambda a,b,c,d: sum(x*x for x in (a-c,b-d))),
        (rf"classifications correctes vp={N} vn={N} fp={N} fn={N}", lambda a,b,c,d: a+b if min(a,b,c,d)>=0 else None),
    )
    for pat, fn in patterns:
        m = re.fullmatch(pat, t)
        if m:
            return fn(*map(int,m.groups()))
    return None


def source_topic(text):
    m = re.fullmatch(r"(?:retrouve |montre |liste )?(?:mes |les )?sources web sur (.{3,200})[? ]*", text.strip(), re.I)
    return m[1].strip(" ?") if m else None
