"""Miniatures (v0.38.0) : une vraie image du contenu de chaque fichier de la discussion, joint ou créé par Atlas.

Tout est dessiné sur ce PC, sans LibreOffice ni Office : Atlas relit le fichier, dessine sa première page, sa première feuille,
sa première diapositive ou la liste de son contenu, puis PDFium en fait une image. C'est un aperçu fidèle au contenu,
pas une copie exacte de ce qu'Office afficherait. Rien n'est exécuté : ni macro, ni script.
"""
import base64
import csv
import io
import math
import re
import threading
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree

from . import archives, documents

SIDE = 1400                      # sert à la vignette et à l'aperçu agrandi
MAX_SVG = 1024 * 1024
MAX_CIRCUIT = 8 * 1024 * 1024
A4 = (595.0, 842.0)
ROWS, COLS = 34, 12              # cases visibles d'un tableau
INK, SOFT, LINE = "#1f2937", "#64748b", "#d5dde5"
PDFIUM = threading.Lock()       # PDFium n'accepte qu'un appel à la fois
PROSE = {".md", ".txt", ".log", ".srt", ""}
GERBER = re.compile(r"(?i)\.(gbr|ger|gtl|gbl|gts|gbs|gto|gbo|gtp|gbp|gm1|gko|g\d+)$")


def thumbnail(name, raw, password=None):
    """Image du contenu (WebP, ou SVG tel quel pour un dessin SVG), ou None si elle est impossible."""
    try:
        ext = Path(name).suffix.lower()
        if ext == ".svg":
            return _svg(raw)
        img = _picture(name, ext, raw, password)
        if img is None:
            return None
        img = img.convert("RGBA" if "A" in img.getbands() or "transparency" in img.info else "RGB")
        img.thumbnail((SIDE, SIDE))
        buf = io.BytesIO()
        img.save(buf, "WEBP", quality=82)
        return buf.getvalue()
    except Exception:            # une miniature impossible ne doit jamais empêcher de joindre ou de créer le fichier
        return None


def data_url(data):
    """Adresse « data: » d'une miniature, affichable par la fenêtre."""
    return f"data:image/{'webp' if data[:4] == b'RIFF' else 'svg+xml'};base64," + base64.b64encode(data).decode()


def web_page(name, raw):
    """Texte d'une page HTML qui montre quelque chose sans ses scripts, sinon None."""
    from .files import decode_text
    if Path(name).suffix.lower() not in (".html", ".htm") or len(raw) > 2 * 1024 * 1024:
        return None
    text = decode_text(raw)
    return text if html_markdown(text) or re.search(r"(?i)<(svg|img)\b", text) else None


def _picture(name, ext, raw, password):
    from .files import IMAGE_EXT, decode_text, old_office, sheets_of
    if ext in IMAGE_EXT:
        return _photo(raw)
    if ext == ".pdf":
        return _pdf_first_page(raw, password)
    if archives.archive_ext(name):
        return _archive(name, raw, password)
    if ext in (".pptx", ".odt", ".ods", ".odp"):
        img = _embedded_preview(ext, raw)
        if img is not None:
            return img
    if ext in (".docx", ".docm", ".dotx"):
        return _word(raw)
    if ext in (".xlsx", ".xlsm"):
        return _excel(raw)
    if ext == ".pptx":
        return _powerpoint(raw)
    if ext == ".odt":
        return _prose(_odt_markdown(raw))
    if ext == ".odp":
        return _odp(raw)
    if ext in (".ods", ".xls", ".xlt"):
        text = documents.read_ods(raw) if ext == ".ods" else documents.read_xls(raw)
        title, _, rest = text.partition("\n")
        return _grid(title.lstrip("# "), _csv_rows(rest.split("\n## ")[0], ";"))
    if ext == ".rtf" or raw[:5] == b"{\\rtf":
        return _prose(documents.read_rtf(raw))
    if old_office(name, raw):
        new, data = documents.convert_old(name, raw)
        return _picture(new, Path(new).suffix.lower(), data, None)
    if ext == ".epub":
        return _epub_cover(raw) or _prose(documents.read_epub(raw, html_markdown))
    text = decode_text(raw)
    if not text.strip():
        return None
    if ext in (".csv", ".tsv"):
        lines = [line for line in text[:200_000].splitlines() if line.strip()][:ROWS]
        return _grid(Path(name).stem, [[(v, n == 0) for v in row] for n, row in enumerate(sheets_of("\n".join(lines))[0][1])])
    if ext in (".kicad_pcb", ".kicad_sch"):
        return (_kicad_board if ext == ".kicad_pcb" else _kicad_schematic)(text) if len(raw) <= MAX_CIRCUIT else None
    if len(raw) <= MAX_CIRCUIT and (ext in (".drl", ".xln") or GERBER.search(ext) and ("%FS" in text or "%ADD" in text)):
        return _gerber(text)
    if ext in (".html", ".htm"):
        return _prose(html_markdown(text))
    if ext == ".md":
        return _prose(text)
    return _plain(text) if ext in PROSE else _code(text, ext)


# ---------------------------------------------------------------------------- images, PDF et aperçus déjà enregistrés
def _photo(raw):
    from PIL import Image, ImageOps
    img = Image.open(io.BytesIO(raw))
    img.draft("RGB", (SIDE, SIDE))                  # JPEG : décodage réduit, bien plus rapide
    return ImageOps.exif_transpose(img)             # photo de téléphone : dans le bon sens


def _pdf_first_page(raw, password=None):
    import pypdfium2
    with PDFIUM:
        pdf = pypdfium2.PdfDocument(raw, password=password)
        try:
            page = pdf[0]
            return page.render(scale=min(4, SIDE / max(1, *page.get_size()))).to_pil().copy()
        finally:
            pdf.close()


def _embedded_preview(ext, raw):
    """Aperçu enregistré dans le document par PowerPoint ou LibreOffice, s'il existe."""
    from PIL import Image
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        name = next((n for n in z.namelist() if re.fullmatch(r"docProps/thumbnail\.(jpe?g|png)|Thumbnails/thumbnail\.png", n)), None)
        if not name or z.getinfo(name).file_size > 5 * 1024 * 1024:
            return None
        data = z.read(name)
    if ext == ".pptx":
        # python-pptx recopie l'aperçu de son modèle vide : il ne montre pas la vraie présentation.
        import pptx
        with zipfile.ZipFile(Path(pptx.__file__).parent / "templates" / "default.pptx") as z:
            if name in z.namelist() and z.read(name) == data:
                return None
    img = Image.open(io.BytesIO(data), formats=["JPEG", "PNG"])
    return img if max(img.size) >= 200 else None    # trop petit pour être lu : Atlas dessine lui-même la page


def _svg(raw):
    """Un SVG est déjà un dessin. Affiché comme une image, il ne peut ni lancer un script ni appeler Internet."""
    from .files import decode_text
    text = decode_text(raw).strip()
    start = re.search(r"<svg\b[^>]*>", text)
    if not start or len(raw) > MAX_SVG:
        return None
    if "xmlns=" not in start.group():
        text = text[:start.start()] + "<svg xmlns=\"http://www.w3.org/2000/svg\"" + text[start.start() + 4:]
    return text.encode("utf-8")


# ---------------------------------------------------------------------------- dessin d'une page
class Page:
    """Feuille où l'on dessine en points, depuis le coin en haut à gauche."""

    def __init__(self, width, height, back="#ffffff"):
        from reportlab.pdfgen import canvas
        self.w, self.h, self.buf = width, height, io.BytesIO()
        self.c = canvas.Canvas(self.buf, pagesize=(width, height))
        self.fonts = documents.fonts()
        self.rect(0, 0, width, height, back)

    def _paint(self, fill, stroke, width):
        from reportlab.lib.colors import HexColor
        if fill:
            self.c.setFillColor(HexColor(fill))
        if stroke:
            self.c.setStrokeColor(HexColor(stroke))
            self.c.setLineWidth(width)
        return {"fill": int(bool(fill)), "stroke": int(bool(stroke))}

    def rect(self, x, y, w, h, fill=None, stroke=None, width=0.5, radius=0):
        paint = self._paint(fill, stroke, width)
        if radius:
            self.c.roundRect(x, self.h - y - h, w, h, radius, **paint)
        else:
            self.c.rect(x, self.h - y - h, w, h, **paint)

    def circle(self, x, y, r, fill=None, stroke=None, width=0.5):
        self.c.circle(x, self.h - y, r, **self._paint(fill, stroke, width))

    def path(self, points, fill=None, stroke=None, width=0.5, closed=False):
        if len(points) < 2:
            return
        p = self.c.beginPath()
        p.moveTo(points[0][0], self.h - points[0][1])
        for x, y in points[1:]:
            p.lineTo(x, self.h - y)
        if closed or fill:
            p.close()
        self.c.setLineCap(1)
        self.c.setLineJoin(1)
        self.c.drawPath(p, **self._paint(fill, stroke, width))

    def text(self, x, y, text, size=10, color=INK, bold=False, mono=False, room=None, align="left"):
        """Une ligne de texte ; y est la ligne de base. Coupée à ``room`` points. Renvoie sa largeur."""
        from reportlab.pdfbase.pdfmetrics import stringWidth
        font = self.fonts["mono"] if mono else self.fonts["base"][1 if bold else 0]
        runs, width, out = documents._runs(documents.clean(str(text)[:400]).replace("\n", " ").replace("\t", "    "), font), 0, []
        for name, chars in runs:
            w = stringWidth(chars, name, size)
            while room is not None and chars and width + w > room:
                chars = chars[:-1]
                w = stringWidth(chars, name, size)
            out.append((name, chars, width))
            width += w
        self._paint(color, None, 0)
        left = x - (width if align == "right" else width / 2 if align == "center" else 0)
        for name, chars, at in out:
            self.c.setFont(name, size)
            self.c.drawString(left + at, self.h - y, chars)
        return width

    def image(self, data, x, y, w, h):
        """data : octets d'une image, ou image déjà ouverte."""
        from reportlab.lib.utils import ImageReader
        img = (_photo(data) if isinstance(data, bytes) else data).convert("RGBA")
        img.thumbnail((SIDE, SIDE))
        self.c.drawImage(ImageReader(img), x, self.h - y - h, w, h, mask="auto")

    def flow(self, story, x, y, w, h):
        """Remplit un cadre avec des paragraphes et des tableaux ; ce qui dépasse n'est pas dessiné."""
        from reportlab.platypus import Frame
        story = list(story)
        frame = Frame(x, self.h - y - h, w, h, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        while story:
            frame.addFromList(story, self.c)
            if not story:
                return
            parts = frame.split(story[0], self.c)     # le bloc coupé par le bas de la page
            if parts and frame.add(parts[0], self.c):
                return
            if frame._atTop:                          # plus haut que la page et insécable : au suivant
                story.pop(0)
                continue
            return

    def done(self):
        self.c.showPage()
        self.c.save()
        return self.buf.getvalue()


def _draw(width, height, paint, back="#ffffff"):
    with documents._PDF:
        page = Page(width, height, back)
        paint(page)
        data = page.done()
    return _pdf_first_page(data)


# ---------------------------------------------------------------------------- textes
def _prose(text):
    """Texte ou Markdown mis en page comme dans les PDF d'Atlas."""
    if not text.strip():
        return None
    return _draw(*A4, lambda p: p.flow(documents.story(text[:9000], A4[0] - 110), 55, 52, A4[0] - 110, A4[1] - 104))


def _plain(text):
    import textwrap

    def paint(p):
        lines = [w for line in text[:9000].splitlines() for w in (textwrap.wrap(line, 88) or [""])]
        for n, line in enumerate(lines[:51]):
            p.text(55, 66 + n * 14.5, line, 11, room=A4[0] - 110)
    return _draw(*A4, paint)


WORDS = re.compile(r"""(?P<rem>#(?![0-9a-fA-F]{3,6}\b).*$|//.*$|--\s.*$|/\*.*?\*/|<!--.*?-->)|(?P<txt>"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|`[^`]*`)"""
                   r"""|(?P<num>\b\d+(?:\.\d+)?\b)|(?P<key>\b(?:def|class|return|if|elif|else|for|while|in|import|from|as|with|try|except|finally|raise|not|and|or"""
                   r"""|function|const|let|var|new|async|await|public|private|static|void|int|float|double|char|string|bool|true|false|null|None|True|False|struct"""
                   r"""|enum|switch|case|break|continue|using|namespace|include|SELECT|FROM|WHERE|INSERT|UPDATE|CREATE|TABLE|JOIN|ORDER|GROUP|BY|echo|then|fi|do|done)\b)""")
TINTS = {"rem": "#6b7f86", "txt": "#a5480f", "num": "#8a2fb0", "key": "#0f5fae"}


def _code(text, ext):
    from reportlab.pdfbase.pdfmetrics import stringWidth

    def paint(p):
        p.rect(0, 0, 40, A4[1], "#f1f5f9")
        for n, line in enumerate(text[:20_000].expandtabs(4).splitlines()[:60], 1):
            y, x = 24 + n * 13, 50
            p.text(33, y, n, 9, "#94a3b8", mono=True, align="right")
            pos, line = 0, line[:110]
            for m in WORDS.finditer(line):
                for part, color in ((line[pos:m.start()], INK), (m.group(), TINTS[m.lastgroup])):
                    if part:
                        x += p.text(x, y, part, 9.5, color, mono=True) if part.strip() else stringWidth(part, p.fonts["mono"], 9.5)
                pos = m.end()
            p.text(x, y, line[pos:], 9.5, mono=True)
    return _draw(*A4, paint)


class _ToMarkdown(HTMLParser):
    """Page HTML -> Markdown simple, pour garder titres, listes, gras et tableaux."""
    BREAK = {"p", "div", "section", "article", "header", "footer", "main", "ul", "ol", "blockquote", "pre", "figure", "nav", "form"}

    def __init__(self):
        super().__init__()
        self.out, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "head", "template"):
            self.skip += 1
        elif re.fullmatch("h[1-6]", tag):
            self.out.append("\n\n" + "#" * int(tag[1]) + " ")
        elif tag == "li":
            self.out.append("\n- ")
        elif tag == "br":
            self.out.append("\n")
        elif tag == "table":
            self.out.append("\n\n")
        elif tag == "tr":
            self.out.append("\n|")
        elif tag in ("td", "th"):
            self.out.append(" ")
        elif tag in self.BREAK:
            self.out.append("\n\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "head", "template"):
            self.skip = max(0, self.skip - 1)
        elif tag in ("td", "th"):
            self.out.append(" |")
        elif tag == "table" or tag in self.BREAK or re.fullmatch("h[1-6]", tag):
            self.out.append("\n\n")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(re.sub(r"\s+", " ", data))


def html_markdown(source):
    p = _ToMarkdown()
    p.feed(source)
    return re.sub(r"\n[ \n]*\n", "\n\n", re.sub(r"\n ", "\n", "".join(p.out))).strip()


def _epub_cover(raw):
    """Couverture du livre, si le fichier en contient une."""
    import posixpath
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        opf = next((n for n in z.namelist() if n.endswith(".opf")), None)
        root = ElementTree.fromstring(documents.read_part(z, opf))
        cover = next((e.get("content") for e in root.iter() if e.tag.endswith("meta") and e.get("name") == "cover"), None)
        for e in root.iter():
            if e.tag.endswith("}item") and (e.get("media-type") or "").startswith("image/") and "svg" not in e.get("media-type") \
                    and ("cover-image" in (e.get("properties") or "") or cover and e.get("id") == cover):
                return _photo(documents.read_part(z, posixpath.normpath(posixpath.join(posixpath.dirname(opf), e.get("href")))))
    return None


# ---------------------------------------------------------------------------- tableaux
def _csv_rows(text, sep):
    rows = list(csv.reader([line for line in text.split("\n") if line.strip()][:ROWS], delimiter=sep))
    return [[(v, n == 0) for v in row] for n, row in enumerate(rows)]


def _shown(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "VRAI" if v else "FAUX"
    if isinstance(v, float):
        return f"{v:.2f}".rstrip("0").rstrip(".").replace(".", ",")
    if hasattr(v, "strftime"):
        return v.strftime("%d/%m/%Y" if hasattr(v, "year") else "%H:%M")
    return str(v)


def _grid(title, rows):
    """rows : lignes de (valeur, gras[, fond, couleur])."""
    rows = [[(*c, None, None)[:4] for c in r[:COLS]] for r in rows[:ROWS]]
    if not any(c[0] not in (None, "") for r in rows for c in r):
        return None
    used = lambda c: c[0] not in (None, "") or c[2]
    cols = max(n + 1 for r in rows for n, c in enumerate(r) if used(c))
    rows = [r[:cols] for r in rows[:max(n + 1 for n, r in enumerate(rows) if any(map(used, r)))]]
    lengths = [sorted(len(_shown(r[c][0])) for r in rows if c < len(r)) or [0] for c in range(cols)]
    # Une seule case très longue (un titre) ne doit pas élargir toute la colonne.
    widths = [min(190, max(52, 14 + 6 * (n[-1] if len(n) < 3 or n[-1] < 2 * n[-2] + 4 else n[-2]))) for n in lengths]
    while sum(widths) < 380:
        widths.append(72)
    head, side, high = 20, 30, 20
    width = side + sum(widths)
    height = max(head + high * (len(rows) + 2), width * 0.62) + 26

    def paint(p):
        p.rect(0, 0, width, head, "#eef2f6")
        p.rect(0, 0, side, height, "#eef2f6")
        x = side
        for n, w in enumerate(widths):
            p.text(x + w / 2, 14, chr(65 + n % 26), 9, SOFT, align="center")
            p.path([(x, 0), (x, height - 26)], stroke=LINE)
            x += w
        count = int((height - 26 - head) // high)
        for n in range(count + 1):
            y = head + n * high
            p.path([(0, y), (width, y)], stroke=LINE)
            if n < count:
                p.text(side / 2, y + 14, n + 1, 9, SOFT, align="center")
        for n, row in enumerate(rows):
            x, y = side, head + n * high
            for c, (value, bold, fill, color) in enumerate(row):
                text, room = _shown(value), widths[c]
                if fill:
                    p.rect(x, y, widths[c], high, fill, LINE)
                number = isinstance(value, (int, float)) and not isinstance(value, bool)
                k = c + 1
                while not number and k < len(widths) and (k >= len(row) or row[k][0] in (None, "") and not row[k][2]):
                    room += widths[k]               # comme dans un tableur, un texte déborde sur les cases vides
                    k += 1
                if text:
                    if number:
                        p.text(x + widths[c] - 5, y + 14, text, 10.5, color or INK, bold, align="right", room=widths[c] - 8)
                    else:
                        p.text(x + 5, y + 14, text, 10.5, color or INK, bold, room=room - 8)
                x += widths[c]
        p.rect(0, height - 26, width, 26, "#eef2f6")
        p.text(side + 10, height - 9, title, 10.5, "#13705f", True, room=width - 60)
    return _draw(width, height, paint)


def _rgb(color):
    """Couleur openpyxl donnée en clair, ou None (les couleurs de thème ne sont pas suivies)."""
    value = getattr(color, "rgb", None)
    return "#" + value[-6:] if isinstance(value, str) and re.fullmatch(r"[0-9A-Fa-f]{8}", value) and value != "00000000" else None


def _excel(raw):
    import openpyxl
    load = lambda **k: openpyxl.load_workbook(io.BytesIO(raw), read_only=True, **k)
    values, formulas = load(data_only=True), load()
    for ws in values.worksheets:
        rows = []
        real = formulas[ws.title].iter_rows(max_row=ROWS, max_col=COLS)
        for row, source in zip(ws.iter_rows(max_row=ROWS, max_col=COLS), real):
            line = []
            for cell, origin in zip(row, source):
                value = cell.value if cell.value is not None else origin.value     # formule jamais calculée : elle est montrée telle quelle
                font, fill = getattr(cell, "font", None), getattr(cell, "fill", None)
                line.append((value, bool(font and font.b), _rgb(fill.fgColor) if fill and fill.fill_type == "solid" else None,
                             _rgb(font.color) if font and font.color else None))
            rows.append(line)
        if any(c[0] not in (None, "") for r in rows for c in r):
            return _grid(ws.title, rows)
    return None


# ---------------------------------------------------------------------------- Word
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
DML = "{http://schemas.openxmlformats.org/drawingml/2006/main}"


def _from_styles(style, read):
    """Première valeur donnée par un style ou par ceux dont il hérite."""
    while style is not None:
        value = read(style)
        if value is not None:
            return value
        style = style.base_style
    return None


def _font_color(font):
    rgb = font.color.rgb if font.color is not None and font.color.type is not None else None
    return "#" + str(rgb) if rgb is not None else None


def _word(raw):
    import docx
    from docx.table import Table as WordTable
    from docx.text.paragraph import Paragraph as WordParagraph
    from reportlab.lib.colors import HexColor
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.utils import ImageReader
    from reportlab.platypus import Image as Picture, Paragraph, Spacer, Table, TableStyle

    d = docx.Document(io.BytesIO(raw))
    section = d.sections[0]
    points = lambda v, default: v.pt if v is not None else default
    width, height = points(section.page_width, A4[0]), points(section.page_height, A4[1])
    left, right = points(section.left_margin, 70), points(section.right_margin, 70)
    top, bottom = max(20, points(section.top_margin, 70)), max(20, points(section.bottom_margin, 70))
    room = max(100, width - left - right)

    def paragraph(p):
        name = (p.style.name or "").lower() if p.style is not None else ""
        title = re.search(r"(?:heading|titre) (\d)", name)
        size = _from_styles(p.style, lambda s: s.font.size.pt if s.font.size else None) or ({1: 16, 2: 13}.get(int(title[1]), 12) if title else 11)
        bold = _from_styles(p.style, lambda s: s.font.bold)
        tint = _from_styles(p.style, lambda s: _font_color(s.font))
        out, biggest = [], 0
        for run in p.runs:
            text = run.text
            if not text:
                continue
            s = run.font.size.pt if run.font.size else size
            biggest = max(biggest, s)
            strong = run.bold if run.bold is not None else bold
            font = documents.fonts()["base"][(1 if strong else 0) + (2 if run.italic else 0)]
            body = "".join(f'<font name="{n}">{documents.html.escape(c)}</font>' for n, c in documents._runs(documents.clean(text), font)).replace("\n", "<br/>")
            color = _font_color(run.font) or tint
            body = f'<font size="{s:g}"' + (f' color="{color}"' if color else "") + f">{body}</font>"
            out.append(f"<u>{body}</u>" if run.underline else body)
        for blip in p._p.iter(DML + "blip"):                         # image posée dans le paragraphe
            part = p.part.related_parts.get(blip.get(REL + "embed"))
            if part is not None:
                w, h = ImageReader(io.BytesIO(part.blob)).getSize()
                extent = next((e for e in blip.iterancestors() if e.tag.endswith(("}inline", "}anchor"))), None)
                extent = extent.find("{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}extent") if extent is not None else None
                shown = int(extent.get("cx")) / 12700 if extent is not None else w * 0.75
                shown = min(shown, room, (height - top - bottom) * 0.6 * w / h)
                yield Picture(io.BytesIO(part.blob), shown, shown * h / w)
        align = p.alignment
        if align is None:
            align = _from_styles(p.style, lambda s: getattr(s, "paragraph_format", None) and s.paragraph_format.alignment)
        bullet = p._p.pPr is not None and p._p.pPr.numPr is not None or name.startswith(("list", "liste"))
        if out:
            yield Paragraph("".join(out), ParagraphStyle("w", fontName=documents.fonts()["base"][0], fontSize=size, leading=max(size, biggest) * 1.25,
                                                         alignment=int(align) if align in (0, 1, 2) else 0, spaceBefore=size * 0.8 if title else 0,
                                                         spaceAfter=size * 0.55, leftIndent=18 if bullet else 0, bulletIndent=6, splitLongWords=1),
                            bulletText="•" if bullet else None)
        else:
            yield Spacer(1, size * 1.1)

    def table(t):
        rows, look = [], [("GRID", (0, 0), (-1, -1), 0.5, HexColor("#94a3b8")), ("VALIGN", (0, 0), (-1, -1), "TOP")]
        for r, row in enumerate(t.rows):
            if r >= 40:
                break
            cells = row.cells
            rows.append([[f for p in cell.paragraphs[:20] for f in paragraph(p)] for cell in cells])
            for c, cell in enumerate(cells):
                shade = cell._tc.find(f"{W}tcPr/{W}shd")
                fill = shade.get(W + "fill") if shade is not None else ""
                if re.fullmatch(r"[0-9A-Fa-f]{6}", fill or ""):
                    look.append(("BACKGROUND", (c, r), (c, r), HexColor("#" + fill)))
        cols = max((len(r) for r in rows), default=0)
        if cols:
            rows = [r + [""] * (cols - len(r)) for r in rows]
            yield Table(rows, colWidths=[room / cols] * cols, style=TableStyle(look), splitInRow=1)
            yield Spacer(1, 8)

    def paint(page):
        story = []
        for node in d.element.body.iterchildren():
            if node.tag == W + "p":
                story += paragraph(WordParagraph(node, d))
            elif node.tag == W + "tbl":
                story += table(WordTable(node, d))
            if len(story) > 90:                                      # bien plus qu'une page
                break
        page.flow(story, left, top, room, height - top - bottom)
    return _draw(width, height, paint)


# ---------------------------------------------------------------------------- diapositives
def _slide_box(page, x, y, w, h, paragraphs, anchor="top"):
    """paragraphs : [(balises, taille, couleur, alignement, puce, retrait)]. Le texte est réduit s'il dépasse du cadre."""
    from reportlab.lib.colors import HexColor
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import Paragraph
    w, scale = max(20, w), 1.0
    while True:
        story = [Paragraph(markup(scale), ParagraphStyle("d", fontName=page.fonts["base"][0], fontSize=size * scale, leading=size * scale * 1.2,
                                                         textColor=HexColor(color), alignment=align, spaceAfter=size * scale * 0.25, splitLongWords=1,
                                                         leftIndent=(deep * 18 + (16 if bullet else 0)) * scale, bulletIndent=deep * 18 * scale),
                           bulletText="•" if bullet else None) for markup, size, color, align, bullet, deep in paragraphs]
        total = sum(s.wrap(w, 9999)[1] + s.getSpaceAfter() for s in story)
        if total <= max(h, 12) or scale < 0.35:
            break
        scale *= 0.88
    y += max(0, h - total) * {"middle": 0.5, "bottom": 1}.get(anchor, 0)
    page.flow(story, x, y, w, max(total + 4, h))


class _Theme:
    """Couleurs d'une présentation, thème compris."""

    def __init__(self, master):
        self.colors, self.map = {}, {}
        for rel in master.part.rels.values():
            if rel.reltype.endswith("/theme"):
                scheme = ElementTree.fromstring(rel.target_part.blob).find(f".//{DML}clrScheme")
                for e in scheme if scheme is not None else []:
                    if len(e):
                        self.colors[e.tag.split("}")[1]] = e[0].get("lastClr") or e[0].get("val")
        mapping = next((e for e in master._element.iter() if e.tag.endswith("}clrMap")), None)
        self.map = dict(mapping.attrib) if mapping is not None else {}

    def of(self, node):
        """Couleur du premier remplissage uni trouvé juste sous ``node``, ou None."""
        solid = node if node is not None and node.tag == DML + "solidFill" else node.find(DML + "solidFill") if node is not None else None
        if solid is None or not len(solid):
            return None
        c = solid[0]
        value = c.get("val") if c.tag == DML + "srgbClr" else c.get("lastClr") if c.tag == DML + "sysClr" else self.colors.get(self.map.get(c.get("val"), c.get("val")))
        if not value or not re.fullmatch(r"[0-9A-Fa-f]{6}", value):
            return None
        mod, off = (int(e.get("val")) / 100000 if (e := c.find(DML + k)) is not None else d for k, d in (("lumMod", 1), ("lumOff", 0)))
        return "#" + "".join(f"{min(255, round(int(value[i:i + 2], 16) * mod + 255 * off)):02x}" for i in (0, 2, 4))


def _dark(color):
    r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    return 0.3 * r + 0.59 * g + 0.11 * b < 128


def _powerpoint(raw):
    import pptx
    prs = pptx.Presentation(io.BytesIO(raw))
    if not len(prs.slides):
        return None
    slide = prs.slides[0]
    layers = [slide.slide_layout.slide_master, slide.slide_layout, slide]
    theme = _Theme(layers[0])
    pt = lambda v: (v or 0) / 12700
    width, height = pt(prs.slide_width), pt(prs.slide_height)
    back, wallpaper = "#ffffff", None
    for layer in layers:                                             # le fond le plus proche de la diapositive l'emporte
        bg = layer._element.find(".//{http://schemas.openxmlformats.org/presentationml/2006/main}bgPr")
        if bg is not None:
            back, wallpaper = theme.of(bg) or back, None
            blip = bg.find(f"{DML}blipFill/{DML}blip")
            if blip is not None:
                wallpaper = layer.part.related_part(blip.get(REL + "embed")).blob
            grad = bg.find(f"{DML}gradFill/{DML}gsLst/{DML}gs")
            if grad is not None and len(grad):
                holder = ElementTree.Element(DML + "solidFill")
                holder.append(ElementTree.fromstring(pptx.oxml.xmlchemy.serialize_for_reading(grad[0])))
                back = theme.of(holder) or back

    def text(page, shape, x, y, w, h, under):
        frame, kind = shape.text_frame, str(shape.placeholder_format.type) if shape.is_placeholder else ""
        title = "TITLE" in kind and "SUB" not in kind
        ink = "#ffffff" if _dark(under) else INK
        paragraphs = []
        for p in frame.paragraphs:
            runs = [r for r in p.runs if r.text]
            if not runs:
                continue
            props = p._p.pPr
            size = max((r.font.size.pt for r in runs if r.font.size), default=0) or (40 if title else 24 if "SUB" in kind else 22 if kind else 18)

            def markup(scale, runs=runs, size=size):
                out = []
                for r in runs:
                    font = page.fonts["base"][(1 if r.font.bold else 0) + (2 if r.font.italic else 0)]
                    color = theme.of(r._r.rPr) if r._r.rPr is not None else None
                    s = (r.font.size.pt if r.font.size else size) * scale
                    out += [f'<font name="{n}" size="{s:.1f}"' + (f' color="{color}"' if color else "") + f">{documents.html.escape(c)}</font>"
                            for n, c in documents._runs(documents.clean(r.text), font)]
                return "".join(out)
            align = p.alignment
            align = {1: 0, 2: 1, 3: 2}.get(int(align), 0) if align is not None else 1 if title and "CENTER" in kind or "SUB" in kind else 0
            has = props is not None and props.find(DML + "buChar") is not None
            none = props is not None and props.find(DML + "buNone") is not None
            paragraphs.append((markup, size, ink, align, has or (("OBJECT" in kind or "BODY" in kind) and not none), p.level))
        if paragraphs:
            anchor = str(frame.vertical_anchor or ("MIDDLE" if title else ""))
            _slide_box(page, x + 7, y + 4, w - 14, h - 8, paragraphs, "middle" if "MIDDLE" in anchor else "bottom" if "BOTTOM" in anchor else "top")

    def shapes(page, items, own, move):
        for shape in items:
            try:
                one(page, shape, own, move)
            except Exception:                                        # un objet exotique ne doit pas effacer toute la diapositive
                continue

    def one(page, shape, own, move):
        if shape.is_placeholder and not own:
            return                                                   # « Cliquez pour ajouter un titre »
        x, y, w, h = move(pt(shape.left), pt(shape.top), pt(shape.width), pt(shape.height))
        if shape.shape_type == 6:                                    # groupe : ses objets ont leur propre repère
            xf = shape._element.grpSpPr.find(DML + "xfrm")
            off, ext = xf.find(DML + "chOff"), xf.find(DML + "chExt")
            ox, oy, ow, oh = pt(int(off.get("x"))), pt(int(off.get("y"))), pt(int(ext.get("cx"))) or 1, pt(int(ext.get("cy"))) or 1
            shapes(page, shape.shapes, own, lambda a, b, c, d: (x + (a - ox) * w / ow, y + (b - oy) * h / oh, c * w / ow, d * h / oh))
            return
        if hasattr(shape, "image"):
            page.image(shape.image.blob, x, y, w, h)
            return
        if getattr(shape, "has_table", False) and shape.has_table:
            table, at = shape.table, y
            whole = sum(c.width for c in table.columns) or 1
            for n, row in enumerate(table.rows):
                high, left = pt(row.height), x
                for col, cell in zip(table.columns, row.cells):
                    wide = w * col.width / whole
                    fill = theme.of(cell._tc.tcPr) or ("#" + (theme.colors.get("accent1") or "4472c4") if n == 0 else "#eef2f7")
                    page.rect(left, at, wide, high, fill, "#ffffff", 1)
                    page.text(left + 5, at + high / 2 + 4, cell.text, 12, "#ffffff" if _dark(fill) else INK, n == 0, room=wide - 10)
                    left += wide
                at += high
            return
        if getattr(shape, "has_chart", False) and shape.has_chart:
            values = [v or 0 for v in next(iter(shape.chart.plots[0].series)).values][:16]
            top = max(map(abs, values), default=0) or 1
            page.path([(x + 10, y + h - 14), (x + w - 10, y + h - 14)], stroke=SOFT, width=1)
            step = (w - 30) / max(1, len(values))
            for n, v in enumerate(values):
                high = abs(v) / top * (h - 40)
                page.rect(x + 15 + n * step + step * 0.15, y + h - 14 - high, step * 0.7, high, "#" + (theme.colors.get("accent1") or "4472c4"))
            return
        props = getattr(shape._element, "spPr", None)
        fill = theme.of(props)
        border = theme.of(props.find(DML + "ln")) if props is not None and props.find(DML + "ln") is not None else None
        style = next((e for e in shape._element if e.tag.endswith("}style")), None)
        if fill is None and style is not None and props.find(DML + "noFill") is None:
            ref = style.find(DML + "fillRef")
            if ref is not None and ref.get("idx") != "0" and len(ref):
                holder = ElementTree.Element(DML + "solidFill")
                holder.append(ElementTree.fromstring(pptx.oxml.xmlchemy.serialize_for_reading(ref[0])))
                fill = theme.of(holder)
        geometry = props.find(DML + "prstGeom") if props is not None else None
        geometry = geometry.get("prst") if geometry is not None else ""
        if shape._element.tag.endswith("}cxnSp") or geometry == "line":
            page.path([(x, y), (x + w, y + h)], stroke=border or SOFT, width=1.5)
        elif fill or border:
            if geometry == "ellipse":
                page.c.ellipse(x, page.h - y - h, x + w, page.h - y, **page._paint(fill, border, 1))
            else:
                page.rect(x, y, w, h, fill, border, 1, radius=min(w, h) * 0.12 if geometry == "roundRect" else 0)
        if shape.has_text_frame:
            text(page, shape, x, y, w, h, fill or back)

    def paint(page):
        if wallpaper:
            page.image(wallpaper, 0, 0, width, height)
        for layer in layers:
            shapes(page, layer.shapes, layer is slide, lambda *box: box)
    return _draw(width, height, paint, back)


# ---------------------------------------------------------------------------- LibreOffice
def _tag(e):
    return e.tag.split("}")[-1]


def _attr(e, name):
    return next((v for k, v in e.attrib.items() if k.split("}")[-1] == name), "")


def _odf_line(e):
    """Texte d'un paragraphe OpenDocument, avec ses espaces, tabulations et retours."""
    out = [e.text or ""]
    for c in e:
        out.append(" " * int(_attr(c, "c") or 1) if _tag(c) == "s" else "    " if _tag(c) == "tab" else "\n" if _tag(c) == "line-break"
                   else "" if _tag(c) in ("annotation", "note") else _odf_line(c))
        out.append(c.tail or "")
    return "".join(out)


def _odt_markdown(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        root = ElementTree.fromstring(documents.read_part(z, "content.xml"))
    out = []

    def walk(node, depth=0):
        for e in node:
            kind = _tag(e)
            if kind == "h":
                out.append("\n" + "#" * min(6, int(_attr(e, "outline-level") or 1)) + " " + _odf_line(e) + "\n")
            elif kind == "p":
                out.append(_odf_line(e) + "\n")
            elif kind == "list":
                for item in e:
                    for part in item:
                        if _tag(part) in ("p", "h"):
                            out.append("  " * depth + "- " + _odf_line(part))
                        elif _tag(part) == "list":
                            walk([part], depth + 1)
                if not depth:
                    out.append("")
            elif kind == "table":
                out.append("")
                for row in (r for r in e.iter() if _tag(r) == "table-row"):
                    out.append("| " + " | ".join(" ".join(_odf_line(p) for p in c.iter() if _tag(p) == "p").replace("|", "/") for c in row if _tag(c) == "table-cell") + " |")
                out.append("")
            elif kind in ("text", "body", "section", "document-content"):
                walk(e, depth)
    walk(root)
    return "\n".join(out)


def _length(text, default=0.0):
    m = re.fullmatch(r"(-?[\d.]+)(cm|mm|in|pt|px)?", text or "")
    return float(m[1]) * {"cm": 28.3465, "mm": 2.83465, "in": 72, "pt": 1, "px": 0.75}.get(m[2], 1) if m else default


def _odp(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        root, look = (ElementTree.fromstring(documents.read_part(z, n)) for n in ("content.xml", "styles.xml"))
        sizes = {_attr(s, "name"): _length(_attr(t, "font-size")) for s in root.iter() if _tag(s) == "style" for t in s if _tag(t) == "text-properties"}
        first = next((e for e in root.iter() if _tag(e) == "page"), None)
        if first is None:
            return None
        layout = next((e for e in look.iter() if _tag(e) == "page-layout-properties" and _length(_attr(e, "page-width")) > _length(_attr(e, "page-height"))), None)
        width, height = (_length(_attr(layout, "page-" + k)) for k in ("width", "height")) if layout is not None else (720, 405)

        def paint(page):
            for frame in (e for e in first if _tag(e) in ("frame", "custom-shape")):
                x, y, w, h = (_length(_attr(frame, k)) for k in ("x", "y", "width", "height"))
                for e in frame.iter():
                    if _tag(e) == "image" and _attr(e, "href") in z.namelist():
                        try:
                            page.image(documents.read_part(z, _attr(e, "href")), x, y, w, h)
                        except Exception:
                            continue
                paragraphs = []
                for p in (e for e in frame.iter() if _tag(e) == "p"):
                    text = _odf_line(p)
                    if not text.strip():
                        continue
                    size = max((sizes.get(_attr(s, "style-name"), 0) for s in p.iter()), default=0) or (32 if _attr(frame, "class") == "title" else 20)
                    paragraphs.append((lambda scale, text=text, size=size: f'<font size="{size * scale:.1f}">' + documents._markup(re.sub(r"([*_`~\[])", "\u200b\\1", text), size >= 28)
                                       + "</font>", size, INK, 0, False, 0))
                if paragraphs:
                    _slide_box(page, x + 4, y + 4, w - 8, h - 8, paragraphs)
        return _draw(width, height, paint)


# ---------------------------------------------------------------------------- archives
TYPES = {"#c2410c": ".pdf", "#1d4ed8": ".doc .docx .odt .rtf .txt .md .epub", "#15803d": ".xls .xlsx .ods .csv .tsv", "#b45309": ".ppt .pptx .odp",
         "#7c3aed": ".png .jpg .jpeg .gif .webp .svg .bmp .tif .ico", "#0f766e": ".py .js .ts .html .css .json .xml .c .cpp .cs .java .go .rs .sh .sql"}
TYPE_COLOR = {ext: color for color, names in TYPES.items() for ext in names.split()}


def _size(n):
    return f"{n / 1048576:.1f} Mo".replace(".", ",") if n >= 1048576 else f"{max(1, round(n / 1024))} Ko"


def _archive(name, raw, password):
    from .files import IMAGE_EXT
    files, _ = archives.read_archive(name, raw, password)
    if archives.archive_ext(name) in (".gz", ".bz2", ".xz") and len(files) == 1:       # un seul fichier compressé : son contenu
        inner, _, data = files[0]
        return _picture(inner, Path(inner).suffix.lower(), data, None) if not archives.archive_ext(inner) else None
    if not files:
        return None
    look, pictures = lambda n: Path(n).suffix.lower(), []
    rank = lambda f: 0 if look(f[0]) in IMAGE_EXT else 1 if look(f[0]) in (".kicad_pcb", ".gtl", ".gbl") else 2
    for n, _, data in sorted((f for f in files if f[2] and len(f[2]) < 5_000_000 and not archives.archive_ext(f[0]) and look(f[0]) not in (".doc", ".dot", ".ppt", ".pps")), key=rank)[:8]:
        try:
            img = _picture(n, look(n), data, None)
        except Exception:                                            # un fichier abîmé ne doit pas cacher les autres
            continue
        if img is not None and len(pictures) < 4:
            pictures.append(img)

    def paint(p):
        p.rect(0, 0, 595, 74, "#0f4c4a")
        p.text(34, 34, Path(name).name, 19, "#ffffff", True, room=527)
        p.text(34, 57, f"{len(files)} fichier{'s' if len(files) > 1 else ''} · {_size(sum(s for _, s, _ in files))}", 13, "#b9e4dc")
        y, x = 92, 34
        for img in pictures:
            w = min(170, 110 * img.width / img.height)
            if x + w > 561:
                break
            p.image(img, x, y, w, w * img.height / img.width)
            p.rect(x, y, w, w * img.height / img.width, None, "#94a3b8")
            x += w + 10
        if x > 34:
            y += 124
        room = int((A4[1] - y - 30) // 27)
        shown = files if len(files) <= room else files[:room - 1]
        for n, size, _ in shown:
            ext = Path(n).suffix.lower()
            p.rect(34, y, 44, 19, TYPE_COLOR.get(ext, "#64748b"), radius=4)
            p.text(56, y + 13.5, (ext[1:] or "—").upper()[:5], 9.5, "#ffffff", True, align="center")
            p.text(88, y + 14, n, 13, room=390)
            p.text(561, y + 14, _size(size), 11.5, SOFT, align="right")
            y += 27
        if len(shown) < len(files):
            p.text(88, y + 14, f"… et {len(files) - len(shown)} autres", 13, SOFT)
    return _draw(*A4, paint)


# ---------------------------------------------------------------------------- circuits : KiCad et Gerber
class _Plot:
    """Dessin en unités quelconques, mis à l'échelle de la page à la fin."""

    def __init__(self):
        self.items, self.box = [], [math.inf, math.inf, -math.inf, -math.inf]

    def _grow(self, points, margin=0.0):
        for x, y in points:
            self.box = [min(self.box[0], x - margin), min(self.box[1], y - margin), max(self.box[2], x + margin), max(self.box[3], y + margin)]

    def path(self, points, stroke=None, width=0.15, fill=None, closed=False):
        if len(points) > 1:
            self.items.append(("path", points, stroke, width, fill, closed))
            self._grow(points, width / 2)

    def circle(self, x, y, r, fill=None, stroke=None, width=0.15):
        self.items.append(("circle", (x, y, r), stroke, width, fill, False))
        self._grow([(x, y)], r)

    def text(self, x, y, text, size, color):
        self.items.append(("text", (x, y, text, size), color, 0, None, False))
        self._grow([(x - len(text) * size * 0.32, y), (x + len(text) * size * 0.32, y)], size * 0.6)

    def draw(self, back):
        if not self.items or not math.isfinite(sum(self.box)):
            return None
        x0, y0, x1, y1 = self.box
        w, h = max(x1 - x0, 1e-6), max(y1 - y0, 1e-6)
        k = 760 / max(w, h)
        edge = 22

        def paint(p):
            at = lambda x, y: (edge + (x - x0) * k, edge + (y - y0) * k)
            for kind, data, stroke, width, fill, closed in self.items:
                if kind == "path":
                    p.path([at(*q) for q in data], fill, stroke, max(0.4, width * k), closed)
                elif kind == "circle":
                    p.circle(*at(*data[:2]), max(0.3, data[2] * k), fill, stroke, max(0.4, width * k))
                else:
                    x, y = at(*data[:2])
                    p.text(x, y + data[3] * k * 0.35, data[2], max(2, data[3] * k), stroke, align="center")
        return _draw(w * k + 2 * edge, h * k + 2 * edge, paint, back)


def _turn(x, y, angle):
    a = math.radians(angle)
    return x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)


def _arc(start, mid, end, steps=24):
    """Points d'un arc donné par trois points."""
    (ax, ay), (bx, by), (cx, cy) = start, mid, end
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    if abs(d) < 1e-9:
        return [start, end]
    ux = ((ax**2 + ay**2) * (by - cy) + (bx**2 + by**2) * (cy - ay) + (cx**2 + cy**2) * (ay - by)) / d
    uy = ((ax**2 + ay**2) * (cx - bx) + (bx**2 + by**2) * (ax - cx) + (cx**2 + cy**2) * (bx - ax)) / d
    r, a, b, c = math.hypot(ax - ux, ay - uy), *(math.atan2(y - uy, x - ux) for x, y in (start, mid, end))
    turn = 2 * math.pi
    sweep = (c - a) % turn if (b - a) % turn <= (c - a) % turn else (c - a) % turn - turn
    return [(ux + r * math.cos(a + sweep * n / steps), uy + r * math.sin(a + sweep * n / steps)) for n in range(steps + 1)]


def _kicad_shapes(node, prefix):
    """Traits d'un dessin KiCad : (points, fermé, rempli, épaisseur, calque) ou un cercle."""
    from .pcb.sexpr import child, children
    xy = lambda n: (float(n[1]), float(n[2]))
    for e in node:
        if not isinstance(e, list) or not e or not str(e[0]).startswith(prefix):
            continue
        kind = e[0][len(prefix):]
        stroke = child(e, "stroke")
        width = child(stroke, "width") if stroke else child(e, "width")
        width = float(width[1]) if width else 0.15
        layer = child(e, "layer")
        filled = child(e, "fill")
        filled = bool(filled) and "none" not in str(filled) and "no'" not in str(filled)
        layer = str(layer[1]) if layer else ""
        if kind == "line":
            yield [xy(child(e, "start")), xy(child(e, "end"))], False, False, width, layer
        elif kind in ("rect", "rectangle"):
            (a, b), (c, d) = xy(child(e, "start")), xy(child(e, "end"))
            yield [(a, b), (c, b), (c, d), (a, d)], True, filled, width, layer
        elif kind in ("poly", "polyline"):
            points = [xy(p) for p in children(child(e, "pts"), "xy")]
            yield points, kind == "poly", filled or kind == "poly", width, layer
        elif kind == "arc" and child(e, "mid"):
            yield _arc(xy(child(e, "start")), xy(child(e, "mid")), xy(child(e, "end"))), False, False, width, layer
        elif kind == "circle":
            x, y = xy(child(e, "center"))
            r = float(child(e, "radius")[1]) if child(e, "radius") else math.dist((x, y), xy(child(e, "end")))
            yield [(x + r * math.cos(t * math.pi / 18), y + r * math.sin(t * math.pi / 18)) for t in range(36)], True, filled, width, layer


BOARD = {"Edge.Cuts": "#d0d2cd", "F.Cu": "#c83434", "B.Cu": "#4d7fc4", "F.SilkS": "#f2eda1", "B.SilkS": "#e8b2a7"}


def _kicad_board(text):
    from .pcb.sexpr import child, children, loads
    root = loads(text)
    plot, num = _Plot(), lambda n, i, d=0.0: float(n[i]) if n and len(n) > i else d
    for layer in ("B.Cu", "F.Cu"):
        for s in children(root, "segment"):
            if str(child(s, "layer")[1]) == layer:
                plot.path([(num(child(s, k), 1), num(child(s, k), 2)) for k in ("start", "end")], BOARD[layer], num(child(s, "width"), 1, 0.25))
        for s in children(root, "arc"):
            if str(child(s, "layer")[1]) == layer:
                plot.path(_arc(*[(num(child(s, k), 1), num(child(s, k), 2)) for k in ("start", "mid", "end")]), BOARD[layer], num(child(s, "width"), 1, 0.25))
    draw = lambda points, closed, fill, width, layer: plot.path(points, BOARD[layer], width, BOARD[layer] if fill and layer != "Edge.Cuts" else None, closed)
    for fp in children(root, "footprint") + children(root, "module"):
        at = child(fp, "at")
        fx, fy, angle = num(at, 1), num(at, 2), num(at, 3)

        def place(x, y, fx=fx, fy=fy, angle=angle):
            dx, dy = _turn(x, y, angle)
            return fx + dx, fy + dy
        for points, closed, fill, width, layer in _kicad_shapes(fp, "fp_"):
            if layer in BOARD:
                draw([place(*q) for q in points], closed, fill, width, layer)
        for pad in children(fp, "pad"):
            at, size, names = child(pad, "at"), child(pad, "size"), str(child(pad, "layers"))
            (x, y), w, h = place(num(at, 1), num(at, 2)), num(size, 1, 1), num(size, 2, 1)
            hole = child(pad, "drill")
            color = "#c8a634" if hole else BOARD["B.Cu" if "B.Cu" in names and "F.Cu" not in names else "F.Cu"]
            if pad[3] == "circle":
                plot.circle(x, y, w / 2, color)
            elif pad[3] == "oval":
                r, far = min(w, h) / 2, (max(w, h) - min(w, h)) / 2
                ends = [_turn(*((s * far, 0) if w > h else (0, s * far)), num(at, 3)) for s in (-1, 1)]
                plot.path([(x + a, y + b) for a, b in ends] if far else [(x, y), (x + 1e-3, y)], color, 2 * r)
            else:                                                     # l'angle du plot est déjà absolu dans KiCad
                corners = [_turn(a * w / 2, b * h / 2, num(at, 3)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                plot.path([(x + a, y + b) for a, b in corners], None, 0, color, True)
            if hole:
                plot.circle(x, y, next((float(v) for v in hole[1:] if re.fullmatch(r"[\d.]+", str(v))), 0.8) / 2, "#001023")
    for via in children(root, "via"):
        x, y = num(child(via, "at"), 1), num(child(via, "at"), 2)
        plot.circle(x, y, num(child(via, "size"), 1, 0.8) / 2, "#b8b8b8")
        plot.circle(x, y, num(child(via, "drill"), 1, 0.4) / 2, "#001023")
    for points, closed, fill, width, layer in _kicad_shapes(root, "gr_"):
        if layer in BOARD:
            draw(points, closed, fill, width, layer)
    return plot.draw("#001023")


def _kicad_schematic(text):
    from .pcb.sexpr import child, children, loads
    root, plot = loads(text), _Plot()
    library = {str(s[1]): s for s in children(child(root, "lib_symbols") or [], "symbol")}
    xy = lambda n: (float(n[1]), float(n[2]))
    for kind, color, width in (("wire", "#008400", 0.2), ("bus", "#000084", 0.4)):
        for w in children(root, kind):
            plot.path([xy(p) for p in children(child(w, "pts"), "xy")], color, width)
    for j in children(root, "junction"):
        plot.circle(*xy(child(j, "at")), 0.5, "#008400")
    for s in children(root, "symbol"):
        source = library.get(str((child(s, "lib_name") or child(s, "lib_id"))[1]))
        if source is None:
            continue
        at, mirror, unit = child(s, "at"), child(s, "mirror"), child(s, "unit")
        x0, y0, angle, unit = float(at[1]), float(at[2]), float(at[3]), str(unit[1]) if unit else "1"

        def place(x, y):
            # Dans une bibliothèque l'axe vertical monte, sur la feuille il descend.
            px, py = _turn(x, -y, angle)
            return x0 + (-px if mirror and mirror[1] == "y" else px), y0 + (-py if mirror and mirror[1] == "x" else py)
        for part in children(source, "symbol"):
            if str(part[1]).split("_")[-2] not in ("0", unit) or str(part[1]).split("_")[-1] not in ("0", "1"):
                continue
            for points, closed, fill, width, _ in sorted(_kicad_shapes(part, ""), key=lambda shape: not shape[2]):     # les fonds d'abord
                plot.path([place(*q) for q in points], "#840000", width or 0.2, "#ffffc2" if fill else None, closed)
            for pin in children(part, "pin"):
                p, length = child(pin, "at"), float(child(pin, "length")[1])
                a, turned = xy(p), math.radians(float(p[3]))
                plot.path([place(*a), place(a[0] + length * math.cos(turned), a[1] + length * math.sin(turned))], "#840000", 0.15)
        for prop in children(s, "property"):
            if prop[1] in ("Reference", "Value") and str(prop[2]) and "hide" not in str(prop) and not str(prop[2]).startswith("#"):
                plot.text(*xy(child(prop, "at")), str(prop[2]), 1.5, "#008484")
    for kind in ("label", "global_label", "hierarchical_label"):
        for e in children(root, kind):
            plot.text(*xy(child(e, "at")), str(e[1]), 1.4, "#0f0f0f" if kind == "label" else "#840000")
    return plot.draw("#f5f4ef")


def _gerber(text):
    """Une couche Gerber (RS-274X) ou un perçage Excellon."""
    plot, tools, tool = _Plot(), {}, None
    copper, x, y = "#d9a441", 0.0, 0.0
    if "%" not in text.split("M48")[-1].replace("\n%\n", "").replace("\r\n%\r\n", "") and "M48" in text:
        scale = 1.0 if "METRIC" in text else 25.4
        for line in text.splitlines():
            if m := re.match(r"T0*(\d+).*?C([\d.]+)", line):
                tools[m[1]] = float(m[2]) * scale
            elif m := re.fullmatch(r"T0*(\d+)", line.strip()):
                tool = m[1]
            elif m := re.match(r"X(-?[\d.]+)Y(-?[\d.]+)", line):
                a, b = (float(v) if "." in v else float(v) / 1000 for v in m.groups())
                plot.circle(a * scale, -b * scale, tools.get(tool, 0.8) / 2, copper)
        return plot.draw("#10231c")
    form = re.search(r"%FS[LT][AI]X(\d)(\d)Y", text)
    unit, scale = 10 ** -(int(form[2]) if form else 6), 25.4 if "%MOIN" in text else 1.0
    dark, region, mode, op = True, None, "1", "2"

    def flash():
        shape, sizes = tools.get(tool, ("C", [0.3]))
        w, h = sizes[0], sizes[1] if len(sizes) > 1 and shape in "RO" else sizes[0]
        color = copper if dark else "#10231c"
        if shape in "RO" and len(sizes) > 1:
            plot.path([(x - w / 2, -y - h / 2), (x + w / 2, -y - h / 2), (x + w / 2, -y + h / 2), (x - w / 2, -y + h / 2)], None, 0, color, True)
        else:
            plot.circle(x, -y, w / 2, color)

    for extended, word in re.findall(r"%([^%]*)%|([^*%]+)\*", text):
        if extended:
            for part in extended.split("*"):
                if m := re.match(r"\s*ADD(\d+)([^,]+),?(.*)", part):
                    sizes = [float(v) * scale for v in re.findall(r"[\d.]+", m[3])] or [0.5]
                    # Forme propre au logiciel (« RoundRect »…) : son rayon et ses coins donnent sa taille.
                    if m[2] == "RoundRect" and len(sizes) >= 5:
                        corner = [float(v) * scale for v in re.findall(r"-?[\d.]+", m[3])]
                        sizes = [2 * (max(map(abs, corner[1::2])) + corner[0]), 2 * (max(map(abs, corner[2::2])) + corner[0])]
                        tools[m[1]] = ("R", sizes)
                    else:
                        tools[m[1]] = (m[2] if m[2] in "CRO" else "C", sizes)
                elif part.strip().startswith("LP"):
                    dark = part.strip()[2:3] == "D"
            continue
        word = word.strip()
        if word.startswith("G04"):
            continue
        if word in ("G36", "G37"):
            if region and len(region) > 2:
                plot.path(region, None, 0, copper if dark else "#10231c", True)
            region = [] if word == "G36" else None
            continue
        if m := re.match(r"G0?([123])(?=\D|$)", word):
            mode = m[1]
        if (m := re.fullmatch(r"(?:G54)?D(\d{2,})", word)) and int(m[1]) >= 10:
            tool = m[1]
            continue
        got = dict(re.findall(r"([XYIJD])([+-]?\d+)", re.sub(r"^G\d+", "", word)))
        if not got:
            continue
        nx, ny = (float(got[k]) * unit * scale if k in got else old for k, old in (("X", x), ("Y", y)))
        op = got["D"].lstrip("0") if "D" in got else op
        if op == "3":
            x, y = nx, ny
            flash()
            continue
        if op == "1":
            points = [(x, -y), (nx, -ny)]
            if mode in "23":
                cx, cy = x + float(got.get("I", 0)) * unit * scale, y + float(got.get("J", 0)) * unit * scale
                r, a, b = math.hypot(x - cx, y - cy), math.atan2(y - cy, x - cx), math.atan2(ny - cy, nx - cx)
                sweep = (b - a) % (2 * math.pi) or 2 * math.pi
                sweep = sweep if mode == "3" else (sweep - 2 * math.pi) or -2 * math.pi
                points = [(cx + r * math.cos(a + sweep * n / 24), -(cy + r * math.sin(a + sweep * n / 24))) for n in range(25)]
            if region is not None:
                region += points[1:] if region else points
            else:
                plot.path(points, copper if dark else "#10231c", tools.get(tool, ("C", [0.2]))[1][0])
        elif region is not None:
            if len(region) > 2:
                plot.path(region, None, 0, copper if dark else "#10231c", True)
            region = []
        x, y = nx, ny
    return plot.draw("#10231c")
