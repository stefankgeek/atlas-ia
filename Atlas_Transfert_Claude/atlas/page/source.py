"""Lire et modifier le code d'une page sans le réécrire (v0.45.0) : chaque balise garde sa place, seules les parties touchées changent.

Les éléments sont numérotés dans l'ordre du code. L'aperçu renvoie ce numéro quand la personne clique, et la modification
se fait ici, dans le texte de la page : aucun modèle n'est appelé."""
import html
import re
from html.parser import HTMLParser

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
CLOSED_BY = {"p": {"p", "div", "section", "article", "ul", "ol", "dl", "table", "h1", "h2", "h3", "h4", "figure", "form", "details", "header", "footer", "main", "aside", "nav", "blockquote", "pre", "hr"},
             "li": {"li"}, "dt": {"dt", "dd"}, "dd": {"dt", "dd"}, "option": {"option"}, "tr": {"tr"}, "td": {"td", "th", "tr"}, "th": {"td", "th", "tr"}}
INLINE = {"b", "strong", "i", "em", "u", "small", "span", "br", "a", "sup", "sub", "mark", "code"}
NAME = re.compile(r"[a-zA-Z][\w:-]*")


class Node:
    __slots__ = ("n", "tag", "attrs", "start", "inner", "end", "close", "parent", "children")

    def __init__(self, n, tag, attrs, start, inner, parent):
        self.n, self.tag, self.attrs, self.start, self.inner, self.parent = n, tag, attrs, start, inner, parent
        self.end = self.close = inner           # close : début de la balise fermante ; end : fin de l'élément
        self.children = []

    def get(self, name):
        return self.attrs.get(name)

    def classes(self):
        return (self.attrs.get("class") or "").split()


class Tree(HTMLParser):
    """Arbre avec la position de chaque élément dans le code."""

    def __init__(self, text):
        super().__init__(convert_charrefs=False)
        self.text = text
        self.lines = [0] + [m.end() for m in re.finditer("\n", text)]
        self.nodes, self.stack, self.roots = [], [], []
        self.feed(text)
        self.close()
        for node in self.stack:
            node.close = node.end = len(text)

    def _here(self):
        line, column = self.getpos()
        return self.lines[line - 1] + column

    def _pop(self, at, end):
        node = self.stack.pop()
        node.close, node.end = at, end

    def _open(self, tag, attrs, closed):
        start = self._here()
        while self.stack and tag in CLOSED_BY.get(self.stack[-1].tag, ()):
            self._pop(start, start)
        parent = self.stack[-1] if self.stack else None
        node = Node(len(self.nodes), tag, {k: v or "" for k, v in attrs}, start, start + len(self.get_starttag_text()), parent)
        self.nodes.append(node)
        (parent.children if parent else self.roots).append(node)
        if not closed and tag not in VOID:
            self.stack.append(node)

    def handle_starttag(self, tag, attrs):
        self._open(tag, attrs, False)

    def handle_startendtag(self, tag, attrs):
        inside_svg = any(n.tag == "svg" for n in self.stack)
        self._open(tag, attrs, inside_svg or tag in VOID)       # <div/> ouvre un div, comme dans un navigateur

    def handle_endtag(self, tag):
        if not any(n.tag == tag for n in self.stack):
            return
        at = self._here()
        close = self.text.find(">", at)
        end = close + 1 if close >= 0 else len(self.text)
        while self.stack[-1].tag != tag:
            self._pop(at, at)
        self._pop(at, end)

    def first(self, *tags):
        return next((n for n in self.nodes if n.tag in tags), None)

    def words(self, node=None):
        """Texte lisible d'un élément."""
        a, b = (node.inner, node.close) if node else (0, len(self.text))
        return plain(self.text[a:b])


def plain(code):
    code = re.sub(r"(?is)<(script|style|svg)\b.*?</\1\s*>|<!--.*?-->", " ", code)
    return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", code)).split())


def patch(text, changes):
    """Applique des remplacements (début, fin, nouveau) qui ne se chevauchent pas. À position égale, l'ordre donné est gardé."""
    out, at = [], 0
    for start, end, new in sorted(changes, key=lambda c: (c[0], c[1])):
        if start < at:
            continue
        out += [text[at:start], new]
        at = end
    return "".join(out) + text[at:]


def esc(value):
    return html.escape(str(value), quote=True)


def tag_with(node, text, changes):
    """Balise ouvrante avec des attributs changés (None les retire)."""
    attrs = {**node.attrs, **changes}
    closed = text[node.start:node.inner].rstrip("> \n").endswith("/")
    body = "".join(f" {k}" if v == "" and k != "alt" and k not in changes else f' {k}="{esc(v)}"' for k, v in attrs.items() if v is not None)
    return f"<{node.tag}{body}{' /' if closed else ''}>"


def set_attrs(text, node, **changes):
    changes = {k.replace("_", "-"): v for k, v in changes.items()}
    return patch(text, [(node.start, node.inner, tag_with(node, text, changes))])


def set_style(node, **rules):
    """Attribut style avec des règles changées (une valeur vide les retire)."""
    have = {}
    for part in (node.get("style") or "").split(";"):
        k, sep, v = part.partition(":")
        if sep:
            have[k.strip().lower()] = v.strip()
    for k, v in rules.items():
        k = k.replace("_", "-")
        if v:
            have[k] = v
        else:
            have.pop(k, None)
    return ";".join(f"{k}:{v}" for k, v in have.items()) or None


def safe_link(href):
    href = str(href or "").strip()
    return href if re.match(r"(?i)(?:https?://|mailto:|tel:|#|[\w./-]+$)", href) and not re.match(r"(?i)[a-z][a-z0-9+.-]*:(?!//)(?<!mailto:)(?<!tel:)", href) else ""


class Clean(HTMLParser):
    """Texte retouché dans l'aperçu : seules les mises en forme simples passent, sans script ni attribut inconnu."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.open, self.skip = [], [], 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if self.skip:
            self.skip += tag not in VOID
            return
        if tag in ("script", "style", "svg"):
            self.skip = 1
        elif tag in ("div", "p"):                               # Entrée dans un texte modifiable
            if self.out:
                self.out.append("<br>")
        elif tag == "br":
            self.out.append("<br>")
        elif tag in INLINE:
            keep = "".join(f' {k}="{esc(attrs[k])}"' for k in ("class", "data-icone", "data-retouche", "style", "aria-hidden") if attrs.get(k) and "url(" not in attrs[k].lower())
            if tag == "a" and safe_link(attrs.get("href")):
                keep = f' href="{esc(safe_link(attrs["href"]))}"' + keep
            self.out.append(f"<{tag}{keep}>")
            self.open.append(tag)

    def handle_endtag(self, tag):
        if self.skip:
            self.skip -= tag not in VOID
        elif tag in self.open:
            while True:
                last = self.open.pop()
                self.out.append(f"</{last}>")
                if last == tag:
                    break

    def handle_data(self, data):
        if not self.skip:
            self.out.append(html.escape(data, quote=False))


def clean(code):
    c = Clean()
    c.feed(str(code)[:20000])
    c.close()
    return "".join(c.out) + "".join(f"</{t}>" for t in reversed(c.open))


def slug(text, taken=()):
    from ..manual import fold
    base = re.sub(r"[^a-z0-9]+", "-", fold(text)).strip("-")[:40] or "page"
    name, n = base, 2
    while name in taken:
        name, n = f"{base}-{n}", n + 1
    return name
