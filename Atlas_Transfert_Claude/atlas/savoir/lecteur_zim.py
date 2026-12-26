"""Lecteur des bibliothèques à télécharger (v0.50.0), lancé à part : ``python lecteur_zim.py <dossier de libzim>``.

Il reçoit une demande en JSON sur son entrée, répond en JSON et s'arrête. Ainsi Windows ne garde jamais une bibliothèque ouverte, et une archive
abîmée ne peut pas arrêter Atlas. libzim (licence GPL-3.0) reste un programme séparé, installé seulement si la personne télécharge une bibliothèque.
"""
import json
import re
import sys
from html.parser import HTMLParser

SKIP_TAGS = {"script", "style", "nav", "header", "footer", "svg", "form", "button", "noscript"}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
NEWLINE = {"p", "li", "h1", "h2", "h3", "h4", "h5", "div", "tr", "br", "pre"}
SKIP_PAGES = re.compile(r"questions/tagged/|questions_page|users?/|tags|about|.*_page=\d")


class Text(HTMLParser):
    """Texte d'une page. ``only`` : ne garder que les blocs de cette classe. Les commentaires des visiteurs sont laissés."""

    def __init__(self, only=""):
        super().__init__()
        self.only, self.out, self.stack = only, [], []      # pile : (balise, ignorée, gardée)

    def handle_starttag(self, tag, attrs):
        if tag in NEWLINE:
            self.out.append("\n")
        if tag in VOID:
            return
        names = (dict(attrs).get("class") or "").split()
        skip, keep = (self.stack[-1][1], self.stack[-1][2]) if self.stack else (False, not self.only)
        skip = skip or tag in SKIP_TAGS or any("comment" in n for n in names)
        if self.only in names and not keep:
            keep = True
            self.out.append("\n\n")
        self.stack.append((tag, skip, keep))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        _, skip, keep = self.stack[-1] if self.stack else ("", False, not self.only)
        if keep and not skip:
            self.out.append(data)

    def text(self):
        raw = re.sub(r"[ \t\r\xa0]+", " ", "".join(self.out))
        return re.sub(r"\n\s*\n\s*\n+", "\n\n", re.sub(r" ?\n ?", "\n", raw)).strip()


def read(html, only=""):
    page = Text(only)
    page.feed(html)
    page.close()
    return page.text()


def excerpt(text, terms, size):
    """Les passages qui parlent de la demande, dans l'ordre de la page, avec le début pour le contexte."""
    parts, block = [], ""
    for line in (x.strip() for x in text.split("\n")):
        if line:
            block += (" " if block else "") + line
        if block and (not line or len(block) > 260):
            parts.append(block[:700])
            block = ""
    if block:
        parts.append(block[:700])
    parts = list(dict.fromkeys(parts))
    low = [t.lower()[:7] for t in terms if len(t) > 2]
    order = sorted(range(len(parts)), key=lambda i: (i > 0, -sum(t in parts[i].lower() for t in low), i))
    kept, used = [], 0
    for i in order:
        if used + len(parts[i]) <= size:
            kept.append(i)
            used += len(parts[i]) + 1
    return "\n".join(parts[i] for i in sorted(kept))


def speaks(term, text):
    """Ce mot est-il dans le texte ? « PS5 » et « PlayStation 5 » sont la même chose."""
    low, bits = text.lower().replace("playstation ", "ps"), term.lower().replace("playstation ", "ps").split()
    return all(re.search(rf"(?<!\w){re.escape(b)}(?!\d)" if re.search(r"\d", b) else re.escape(b[:7]), low) for b in bits)


def page(archive, kind, path, title, terms, size):
    def raw(p):
        return bytes(archive.get_entry_by_path(p).get_item().content).decode("utf-8", "replace")
    link = path
    if kind == "libretexts":
        target = re.search(r"index\.html#/([^'\"]+)", raw(path))
        link = target[1] if target else ""
        text = read(json.loads(raw(path.replace("index/page_", "content/page_content_") + ".json")).get("htmlBody", ""))
    elif kind == "stackexchange":
        text = read(raw(path), "s-prose")
    else:
        text = read(raw(path))
    return {"titre": title, "chemin": link, "texte": excerpt(text, terms, size), "parle": [t for t in terms if speaks(t, title + " " + text)]}


def look(job):
    from libzim.reader import Archive
    from libzim.search import Query, Searcher
    archive = Archive(job["fichier"])
    searcher, terms, found = Searcher(archive), job["mots"], {}
    # Tous les mots d'abord, puis de moins en moins : une phrase entière ne trouve presque jamais la bonne page.
    for n in range(len(terms), 0, -1):
        search = searcher.search(Query().set_query(" ".join(terms[:n])))
        for r in search.get_results(0, 12 if n == len(terms) else 6):
            if not SKIP_PAGES.match(r.path):
                found.setdefault(r.path, r.title)
    out = []
    for path, title in list(found.items())[:30]:
        try:
            row = page(archive, job["genre"], path, title, terms, job["taille"])
        except (KeyError, ValueError, RuntimeError):
            continue
        said = row.pop("parle")
        named = sum(speaks(t, title) for t in terms)
        # Pour le chat, une page à côté du sujet égare une petite IA : le titre doit nommer l'appareil et la panne, ou la page parler de tout.
        if job.get("sur") and not (named >= min(2, len(terms)) or named and len(said) == len(terms)):
            continue
        if len(row["texte"]) > 80 and terms[0] in said and len(said) * 2 >= len(terms):     # la page parle bien de l'appareil et de la panne
            row["note"] = (len(said) + named) / len(terms)
            out.append({**row, "bibliotheque": job["id"]})
    return sorted(out, key=lambda r: -r["note"])[:job["pages"]]


def main():
    ask = json.loads(sys.stdin.buffer.read())
    out = {"pages": [], "erreurs": []}
    if ask.get("essai"):
        from libzim.reader import Archive
        archive = Archive(ask["essai"])
        out = {"articles": archive.article_count, "recherche": archive.has_fulltext_index}
    for job in ask.get("recherches", []):
        try:
            out["pages"] += look(job)
        except Exception as exc:                                  # une archive abîmée n'empêche pas de lire les autres
            out["erreurs"].append({"id": job["id"], "erreur": str(exc)[:200]})
    sys.stdout.buffer.write(json.dumps(out, ensure_ascii=False).encode())


if __name__ == "__main__":
    sys.path.insert(0, sys.argv[1])
    main()
