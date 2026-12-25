"""Partager une conversation (v0.36.0) : une page web autonome, enregistrée sur ce PC. Rien n'est mis en ligne : la personne envoie le fichier à qui elle veut."""
import html
import re
import time

from .evolutive.privacy import PATTERNS

STYLE = """body{font:16px/1.6 system-ui,sans-serif;max-width:46rem;margin:2rem auto;padding:0 1rem;color:#1d2430;background:#fff}h1{font-size:1.5rem}.q,.r{border-radius:12px;padding:.8rem 1rem;margin:1rem 0;overflow-wrap:anywhere}
.q{background:#eaf1fb}.r{border:1px solid #d5dce6}.t{white-space:pre-wrap}b.w{display:block;font-size:.85rem;color:#56627a}pre{background:#f4f6f9;padding:.8rem;overflow:auto;border-radius:8px;white-space:pre}small{color:#56627a}
@media(prefers-color-scheme:dark){body{background:#12161d;color:#e6ebf3}.q{background:#1f2b3d}.r{border-color:#333e4f}pre{background:#1a202a}b.w,small{color:#9fb0c8}}"""


def mask(text):
    """(texte, nombre d'informations cachées) : courriels, téléphones, IBAN, cartes, clés et mots de passe reconnus."""
    n = 0
    for name, rx in PATTERNS:
        text, k = rx.subn(f"[{name} masqué]", text)
        n += k
    text, k = re.subn(r"(?i)([a-z]:\\Users\\|/home/|/Users/)[^\\/\s\"'<>|]+", r"\1[masqué]", text)
    return text, n + k


def light(safe):
    """Titres, gras, code et puces, sur un texte déjà échappé."""
    safe = re.sub(r"(?m)^#{1,6}\s+(.+)$", r"<b>\1</b>", safe)
    safe = re.sub(r"(?m)^(\s*)[*-]\s+", r"\1• ", safe)
    safe = re.sub(r"\*\*([^*\n]+)\*\*", r"<b>\1</b>", safe)
    return re.sub(r"`([^`\n]+)`", r"<code>\1</code>", safe)


def body(text):
    out = []
    for i, part in enumerate(re.split(r"```[^\n]*\n(.*?)(?:```|\Z)", text, flags=re.S)):
        if part.strip():
            safe = html.escape(part.strip("\n"))
            out.append(f"<pre>{safe}</pre>" if i % 2 else f'<div class="t">{light(safe)}</div>')
    return "".join(out)


def page(title, messages, hide=True, names=()):
    """Page complète et bilan de ce qui a été caché. ``names`` : mots que la personne veut cacher aussi, comme un nom."""
    hidden, rows = 0, []
    names = [n for n in (str(x).strip() for x in names) if len(n) > 1][:20]

    def clean(text):
        nonlocal hidden
        if hide:
            text, n = mask(text)
            hidden += n
        for name in names:
            text, n = re.subn(rf"(?<!\w){re.escape(name)}(?!\w)", "[masqué]", text, flags=re.I)
            hidden += n
        return text
    for m in messages:
        who, css = ("Question", "q") if m["role"] == "user" else ("Atlas", "r")
        rows.append(f'<section class="{css}"><b class="w">{who}</b>{body(clean(m["content"]))}</section>')
    if not rows:
        raise ValueError("Cette conversation est vide.")
    title = html.escape(clean(title))
    doc = (f'<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'">'
           f"<title>{title}</title><style>{STYLE}</style></head><body><h1>{title}</h1>{''.join(rows)}<small>Conversation partagée depuis Atlas IA, le {time.strftime('%d/%m/%Y')}. Les réponses viennent d'une IA et peuvent contenir des erreurs.</small></body></html>")
    return {"html": doc, "hidden": hidden, "messages": len(rows)}


def filename(title):
    from .skills import slug
    return f"conversation-{slug(title)[:40] or 'atlas'}.html"
