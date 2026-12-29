"""Contexte et apprentissage par correction, limités à la conversation autorisée.

Les exemples restent dans l'historique de cette conversation. Aucun texte
d'utilisateur n'est enregistré dans la base évolutive ou exécuté comme code.
"""
import json
import re
import sqlite3

from . import native_answers, synthesis

INSPECT = re.compile(r"(?:qu['’]as-tu compris(?: de ma demande)?|quelle était mon intention|what did you understand)\s*[?!.]*", re.I)
SAME = re.compile(r"(?:même question (?:pour|sur)|same question (?:for|about))\s*[: ]\s*(.{2,120})", re.I)
CORRECT = re.compile(r"^\s*(?:corrige la fonction|correct the function)\s*:\s*", re.I)
RECHECK = re.compile(r"^\s*(?:vérifie la fonction|verifie la fonction|verify the function)\s*:\s*", re.I)


def recognizes(text):
    text = text.strip()
    return bool(INSPECT.fullmatch(text) or SAME.fullmatch(text) or CORRECT.match(text) or RECHECK.match(text))


def last(memory, chat):
    if chat <= 0:
        return None
    try:
        with memory.connect() as c:
            row = c.execute("SELECT id,role,metadata FROM messages WHERE chat=? ORDER BY id DESC LIMIT 1", (chat,)).fetchone()
        if row and row["role"] == "assistant":
            meta = json.loads(row["metadata"])
            if isinstance(meta, dict) and meta.get("llm") is False:
                return row["id"], meta
    except (sqlite3.Error, OSError, TypeError, ValueError):
        pass
    return None


def response(msg, mode, unknown=True, **extra):
    return msg, {"acee": True, "mode": mode, "llm": False, "route": "contexte et correction natifs",
                 "unknown": unknown, "sources": [], "memory": [], **extra}


def lesson(text, mode, allowed, regression=()):
    result = synthesis.answer(text, mode, regression)
    if allowed and result and "synthèse" in result[1]:
        try:
            p = synthesis.read_payload(text[synthesis.PREFIX.match(text).end():])
            synthesis.parse(p)
            result[1]["leçon_synthèse"] = p
            result[1]["contrôles_précédents"] = [row[0] for row in p["validation"]]
            result[1]["contrôles_régression"] = p["validation"]
        except (ValueError, TypeError, RecursionError):
            pass
    return result


def revise(meta, raw, mode, recheck=False):
    old = meta.get("leçon_synthèse")
    if len(raw) > synthesis.MAX_TEXT or not isinstance(old, dict):
        return response("Aucune leçon précédente admissible dans cette discussion.", mode)
    try:
        _,_,old_types = synthesis.parse(old)
        new = synthesis.read_payload(raw)
        if type(new) is not dict or set(new) != {"entrainement", "validation"}:
            raise ValueError("Format des exemples attendu.")
        additions, checks = new["entrainement"], new["validation"]
        if type(additions) is not list or type(checks) is not list:
            raise ValueError("Listes d'exemples attendues.")
        if recheck and additions:
            raise ValueError("Pour vérifier, commence directement par « Vérifie : ».")
        if not recheck and not 1 <= len(additions) <= 8:
            raise ValueError("Ajoute une à huit corrections explicites.")
        if any(type(r) is not list or len(r)!=2 or type(r[0]) is not list for r in additions + checks):
            raise ValueError("Exemples [[entrées], résultat] attendus.")
        encode = lambda x: json.dumps(x, ensure_ascii=False, separators=(",",":"))
        historic = meta.get("contrôles_précédents", [])
        if not isinstance(historic,list) or len(historic)>64:
            raise ValueError("Historique de contrôles non admissible.")
        forbidden = {encode(x) for x in historic + [r[0] for r in old["entrainement"]]}
        if any(encode(r[0]) in forbidden for r in checks):
            raise ValueError("Les contrôles doivent être inédits, même par rapport aux précédents.")
        merged = {encode(row[0]): row for row in old["entrainement"]}
        keys = [encode(r[0]) for r in additions]
        if len(set(keys)) != len(keys):
            raise ValueError("Corrections contradictoires ou dupliquées.")
        for row in additions:
            merged[encode(row[0])] = row
        candidate = {"entrainement": list(merged.values()), "validation": checks}
        _,_,new_types = synthesis.parse(candidate)
        if old_types!=new_types:
            raise ValueError("Une correction ne peut changer les types de la fonction.")
        if len(historic)+len(checks)>64:
            raise ValueError("Limite de 64 contrôles par série de corrections atteinte.")
        text = "Apprends une fonction : "+encode(candidate)
        previous = meta.get("contrôles_régression",old["validation"])
        if not isinstance(previous,list) or len(previous)>64:
            raise ValueError("Historique des résultats non admissible.")
        # Un ancien contrôle ne disparaît que s’il devient explicitement une
        # correction d’entraînement. Les autres résultats restent obligatoires.
        regression = [r for r in previous if encode(r[0]) not in merged]
        result = lesson(text, mode, True, regression)
        if "synthèse" not in result[1]:
            return result
        result[1]["contrôles_précédents"] = historic + [r[0] for r in checks]
        result[1]["contrôles_régression"] = regression + checks
        result[1]["correction_native"] = {"nouveaux_exemples": len(additions), "contrôles_inédits": len(checks)}
        if not result[1]["unknown"]:
            result = ("Nouvelle vérification réussie. "+result[0], result[1])
        return result
    except (ValueError, TypeError, KeyError, RecursionError) as exc:
        # Conserver le dernier plan en cas de format incorrect, pas de réentraînement.
        return response("Correction non appliquée : "+str(exc), mode,
                        leçon_synthèse=old, contrôles_précédents=meta.get("contrôles_précédents", []),
                        contrôles_régression=meta.get("contrôles_régression",old["validation"]))


def answer(memory, chat, text, mode, allowed=True):
    text = text.strip()
    if not recognizes(text):
        return None
    if not allowed or chat <= 0:
        return response("Le contexte est désactivé pour cette discussion.", mode)
    prev = last(memory, chat)
    if prev is None:
        return response("Je n’ai pas de réponse native précédente dans cette discussion.", mode)
    ident, meta = prev
    correction, check = CORRECT.match(text), RECHECK.match(text)
    if correction or check:
        result = revise(meta,text[(correction or check).end():],mode,recheck=bool(check))
        result[1]["contexte_natif"] = {"message": ident}
        return result
    if INSPECT.fullmatch(text):
        # Décrire la voie effectivement utilisée, pas une intention inventée.
        route = meta.get("route", "ACEE")
        msg = "Voie réellement utilisée : "+str(route)+". "
        msg += ("Je n’ai pas établi de réponse fiable." if meta.get("unknown") else
                "Une réponse native a été produite ; cela ne prouve pas sa justesse.")
        topic = meta.get("sujet_documentaire")
        if isinstance(topic,str):
            msg += " Sujet identifié : "+topic+"."
        return response(msg,mode,False,contexte_natif={"message":ident,"voie":route})
    match = SAME.fullmatch(text)
    if match:
        if meta.get("unknown") or not meta.get("sujet_documentaire") or meta.get("route") not in (
                "extraits locaux","interprète appris + extraits locaux","reprise documentaire"):
            return response("Le sujet ou l’intention du précédent échange ne sont pas assez clairs.",mode)
        # Relecture des sources actives. Pas d'héritage des anciens extraits.
        subject = match[1].strip(" ?.!")
        if not re.fullmatch(r"[\wÀ-ÿ'’ -]{2,120}",subject) or re.search(r"\b(?:et|ou|puis)\b",subject,re.I):
            return response("Précise un seul sujet documentaire.",mode)
        result = native_answers.answer(memory,"Explique "+subject,mode,allowed=True)
        if result:
            result[1]["contexte_natif"] = {"message":ident,"intention":"recherche documentaire sur un nouveau sujet"}
        return result or response("Aucun extrait local suffisamment pertinent sur ce nouveau sujet.",mode)
    return None
