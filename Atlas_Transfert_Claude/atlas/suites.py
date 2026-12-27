"""v0.63.1 : écrire une réponse plus longue que le contexte de l'IA, morceau par morceau, sans trou ni répétition.

Une IA ne relit qu'un nombre limité de tokens. Quand toute la discussion ne rentre plus à côté de la suite à écrire, elle relit
la demande, le plan de ce qui est déjà écrit et la fin exacte du texte. Atlas recolle ensuite les morceaux."""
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


def looping(content, more):
    """L'IA tourne-t-elle en rond ? Vrai si presque toutes les longues lignes du morceau étaient déjà écrites, ou s'il se répète lui-même."""
    rows = [r.strip() for r in more.splitlines() if len(r.strip()) >= 20]
    if len(rows) >= 12:
        seen = {r.strip() for r in content.splitlines()}
        if sum(r in seen for r in rows) >= .9 * len(rows) or len(set(rows)) <= .15 * len(rows):
            return True
    end = more[-60:]
    return len(more) >= 600 and len(end.strip()) >= 5 and more.count(end) >= 8
