"""v0.63.1 : écrire une réponse plus longue que le contexte de l'IA, morceau par morceau, sans trou ni répétition.

Une IA ne relit qu'un nombre limité de tokens. Quand toute la discussion ne rentre plus à côté de la suite à écrire, elle relit
la demande, le plan de ce qui est déjà écrit et la fin exacte du texte.
v0.72.0 : l'IA reprend son propre message au caractère près, au lieu de recevoir l'ordre de « continuer ». Rien n'est perdu ni
réécrit, et le moteur n'a rien à relire. L'ancienne méthode reste pour une IA qui ne sait pas reprendre son message."""
import re

CONTINUE = ("Ta réponse a été coupée par la limite de longueur. Continue EXACTEMENT là où tu t'es arrêté, "
            "sans répéter ni résumer ce qui précède, sans phrase d'introduction. Si tu étais dans un bloc de code, "
            "continue le code sans rouvrir le bloc.")
SYSTEM = ("Tu es Atlas, assistant IA local. Tu écris une longue réponse en plusieurs morceaux, dans la même langue. "
          "Va jusqu'au bout de ce qui est demandé, sans l'abréger. Ne recommence rien de ce qui est déjà écrit. N'invente ni source ni résultat.")
TAIL = 6000                 # fin du texte relue, en caractères, quand toute la discussion rentre encore
TIGHT = 512                 # place minimale, en tokens, laissée à la suite avant de passer à la relecture courte
CHARS = 2.2                 # caractères par token, estimation prudente : le code en compte peu
MARK = re.compile(r"^\s*(?:export |default |public |private |protected |static |async |abstract |final )*"
                  r"(?:def|class|function|func|fn|struct|interface|enum|trait|impl|import|from|#include|namespace|module|CREATE TABLE|local function|sub)\b"
                  r"|^\s*(?:const|let|var)\s+\w+\s*=\s*(?:async\s*)?(?:function|\(|\w+\s*=>)|^#{1,4} |^\s*<(?:section|h[1-3]|template|script|style)\b", re.I)


def outline(text, limit):
    """Lignes repères de ce qui est déjà écrit : titres, fonctions, classes, imports. Les premières et les dernières si tout ne tient pas."""
    rows = [line.strip()[:110] for line in text.splitlines() if MARK.search(line)]
    if sum(len(r) + 1 for r in rows) <= limit:
        return "\n".join(rows)
    first, last, size = [], [], limit - 6
    while rows and size > 0:
        row = rows.pop(0) if len(first) * 3 <= len(last) else rows.pop()       # un quart au début, le reste vers la fin
        size -= len(row) + 1
        if size >= 0:
            (first if len(first) * 3 <= len(last) else last).append(row)
    return "\n".join([*first, "[…]", *reversed(last)])


def shorten(text, limit):
    """Début et fin : la demande est au début, et rappelée à la fin quand des documents la suivent."""
    return text if len(text) <= limit else text[:limit // 2] + "\n[…]\n" + text[-(limit // 2):]


def fits(prompt_tokens, content, num_ctx, num_predict):
    """Toute la discussion rentre-t-elle encore, avec la fin du texte et une vraie place pour la suite ?"""
    return num_ctx - prompt_tokens - min(len(content), TAIL) / CHARS - 150 >= min(TIGHT, num_predict)


def follow(messages, content, num_ctx, num_predict, whole=True):
    """Messages qui demandent la suite. ``whole`` : la discussion entière est relue."""
    if whole:
        plan = outline(content[:-TAIL], 1500) if len(content) > TAIL else ""
        return [*messages, {"role": "assistant", "content": content[-TAIL:]},
                {"role": "user", "content": CONTINUE + ("\n\nDéjà écrit avant ce passage, à ne pas refaire :\n" + plan if plan else "")}]
    room = max(1200, min(24000, int((num_ctx - min(num_predict, num_ctx // 2) - 400) * CHARS)))
    question = next((str(m.get("content", "")) for m in reversed(messages) if m.get("role") == "user"), "")
    tail = content[-(room // 2):]
    plan = outline(content[:-len(tail)], room // 5) if len(content) > len(tail) else ""
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": shorten(question, room // 4)},
            {"role": "assistant", "content": tail},
            {"role": "user", "content": CONTINUE + ("\n\nDéjà écrit avant ce passage, à ne pas refaire :\n" + plan if plan else "")}]


def join(content, more):
    """Recolle la suite : enlève le bloc de code rouvert à tort et ce que l'IA a recopié de la fin."""
    fences = re.findall(r"^\s*```", content, re.M)
    reopened = re.match(r"\s*```[\w+#.-]*[ \t]*\n", more)
    if len(fences) % 2 and reopened:
        more = more[reopened.end():]
    for size in range(min(len(content), len(more), 3000), 19, -1):
        copied = more[:size]
        if content.endswith(copied):
            # Déjà présent plus haut : ce sont des lignes de données identiques qui se suivent, pas une recopie.
            if len(copied.strip()) >= 15 and content.find(copied, 0, len(content) - 1) < 0:
                return content + more[size:]
            return content + more
    started = content[content.rfind("\n") + 1:].strip()           # ligne coupée au milieu, puis réécrite en entier
    if len(started) >= 6 and more.lstrip().startswith(started):
        more = more.lstrip()[len(started):]
    return content + more


def repeated(content, more):
    """L'IA tourne-t-elle en rond ? Position, dans ``more``, où commence la répétition ; -1 sinon. Ce qui précède est gardé."""
    seen, at, rows = {r.strip() for r in content.splitlines()}, 0, []
    known, inside = 0, set()
    for line in more.splitlines(True):
        row = line.strip()
        if len(row) >= 20:
            known += row in seen
            rows.append((at, row in seen or row in inside))
            inside.add(row)
        at += len(line)
    start, dups = -1, 0
    for back, (position, dup) in enumerate(reversed(rows), 1):
        dups += dup
        if dup and dups >= .9 * back:
            start, run = position, back
    if start >= 0:
        whole = len(rows) >= 12 and (known >= .9 * len(rows) or len(inside) <= .15 * len(rows))
        if whole or run >= max(40, .6 * len(rows)):
            return start
    end = more[-60:]
    if len(more) >= 600 and len(end.strip()) >= 5 and more.count(end) >= 8:
        return more.find(end) + len(end)
    return -1


# ---------------------------------------------------------------- v0.72.0 : reprise au caractère près
LEAD = "<think>\n\n</think>\n\n"      # réflexion vide des Qwen3 : sans elle, l'IA la referme plus tard et recommence sa réponse
TWICE = re.compile(r"qwen-?3\.\d", re.I)           # Qwen3.5 et suivants : leur modèle de message remet déjà cette réflexion vide
FENCE = re.compile(r"^[ \t]*```.*$", re.M)
OPEN = "L'IA s'est arrêtée avant la fin d'un bloc de code : écris « continue » pour obtenir le reste."


def lead(model):
    """Réflexion vide à remettre devant la réponse commencée, d'après le nom de l'IA."""
    return "" if TWICE.search(model) else LEAD


def checked(now, gap):
    """Corrige ce choix : ``gap``, tokens relus en trop ou en moins. Une copie en double, ou absente, en vaut au moins trois."""
    return "" if now and gap >= 3 else LEAD if not now and gap <= -3 else now


def open_fence(text):
    """Ligne d'ouverture du bloc de code resté ouvert, ou une chaîne vide."""
    marks = FENCE.findall(text)
    return marks[-1].strip() if len(marks) % 2 else ""


def close(text):
    """Referme le bloc de code resté ouvert, pour qu'une remarque d'Atlas ne s'affiche pas comme du code."""
    return text.rstrip() + "\n```" if open_fence(text) else text


CUT = " [Bloc de code coupé avant la fin.]"


def cut(text):
    """Mention à ajouter quand le bloc est refermé par Atlas et non par l'IA : le dossier en .zip ne prend pas un fichier coupé (``writtenFiles``)."""
    return CUT if open_fence(text) else ""


def balanced(text):
    """Le dernier bloc de code semble-t-il complet ? L'IA a alors seulement oublié de le refermer."""
    block = text[[m.end() for m in FENCE.finditer(text)][-1]:] if open_fence(text) else ""
    return all(block.count(a) == block.count(b) for a, b in ("()", "[]", "{}")) and not block.rstrip().endswith((",", ":", "=", "(", "\\", "+", "."))


def used(final, messages, content):
    """Tokens du contexte déjà pris par la discussion et la réponse. Sans le compte du moteur, estimation prudente."""
    prompt = int(final.get("context_used") or final.get("prompt_eval_count") or 0)
    if prompt:
        return prompt + int(final.get("eval_count") or 0)
    return int((sum(len(str(m.get("content") or "")) for m in messages) + len(content)) / CHARS)


def anchor(messages, content, num_ctx):
    """Contexte plein : (messages courts, position dans ``content`` d'où l'IA relit son texte). Une moitié du contexte reste à écrire."""
    room = max(1200, min(24000, int((num_ctx - num_ctx // 2 - 400) * CHARS)))
    start = max(0, len(content) - room // 2)
    if start:
        line = content.find("\n", start)
        start = line + 1 if 0 <= line < len(content) - 200 else start
    question = next((str(m.get("content", "")) for m in reversed(messages) if m.get("role") == "user"), "")
    plan = outline(content[:start], room // 5) if start else ""
    return [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": shorten(question, room // 4)
             + ("\n\nDéjà écrit au début de ta réponse, à ne pas refaire :\n" + plan if plan else "")}], start


def resume(base, content, start, lead=""):
    """Messages dont le dernier est la réponse commencée : le moteur l'allonge sans ouvrir de nouveau message."""
    fence = open_fence(content[:start]) if start else ""
    return [*base, {"role": "assistant", "content": lead + (fence + "\n" if fence else "") + content[start:]}]


def restarted(content, more):
    """Cette IA a-t-elle ouvert un nouveau message au lieu d'allonger le sien ?"""
    head = content.lstrip()[:60]
    return len(head) >= 40 and more.lstrip().startswith(head) or bool(open_fence(content) and re.match(r"\s*```\w[\w+#.:/-]*[ \t]*\n", more))


def tidy(content, more):
    """Coupe une balise de réflexion échappée, et la réponse recommencée derrière elle."""
    at = more.find("</think>")
    return more[:at].rstrip() if at >= 0 and not open_fence(content + more[:at]) else more
