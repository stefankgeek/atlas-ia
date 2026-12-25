"""Documents (v0.34.0) : fabriquer de vrais PDF, LibreOffice, RTF et EPUB, et lire RTF, EPUB, ODS, XLS, DOC et PPT.

Le modèle écrit du Markdown simple. ``blocks`` le découpe une fois pour toutes, puis chaque format le met en page.
Tout se passe sur ce PC. Les documents lus sont des données : aucune macro n'est lancée.
"""
import html
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import uuid
import zipfile
from functools import lru_cache
from pathlib import Path
from xml.etree import ElementTree

NO_WINDOW = {"creationflags": 0x08000000} if os.name == "nt" else {}
MAX_PART = 40 * 1024 * 1024         # une partie décompressée d'un document (contre les fichiers piégés)
MAX_DEPTH = 5


# ---------------------------------------------------------------------------- Markdown
def table_rows(lines):
    rows = []
    for line in lines:
        cells = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", re.sub(r"^\||(?<!\\)\|$", "", line.strip()))]
        if any(cells) and all(re.fullmatch(r":?-+:?", c) for c in cells if c):
            continue
        rows.append(cells)
    return rows


def _chart_rows(code):
    """Les chiffres d'un bloc ```chart, pour ne pas imprimer son JSON."""
    try:
        d = json.loads(code)
        series = d["series"]
        rows = [[str(d.get("x") or "")] + [str(s.get("name") or "") for s in series]]
        for i, label in enumerate(d["labels"]):
            rows.append([str(label)] + [str(s["data"][i]) if i < len(s["data"]) else "" for s in series])
        return str(d.get("title") or ""), rows
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


def blocks(text):
    """Markdown -> liste de ("titre", niveau, texte), ("para", texte), ("point", niveau, numéro ou None, texte),
    ("table", lignes), ("code", texte), ("citation", texte), ("trait",)."""
    lines, out, para, i = str(text).replace("\r\n", "\n").split("\n"), [], [], 0

    def flush():
        if para:
            out.append(("para", "\n".join(para)))
            para.clear()

    while i < len(lines):
        line = lines[i].rstrip()
        fence = re.match(r"^\s*(`{3,}|~{3,})\s*(.*)$", line)
        if fence:
            flush()
            mark, lang, code = fence.group(1), fence.group(2).strip().lower(), []
            i += 1
            while i < len(lines) and not re.fullmatch(re.escape(mark[0]) + "{%d,}" % len(mark), lines[i].strip()):
                code.append(lines[i])
                i += 1
            i += 1
            chart = _chart_rows("\n".join(code)) if lang in ("chart", "graphique") else None
            if chart:
                if chart[0]:
                    out.append(("para", f"**{chart[0]}**"))
                out.append(("table", chart[1]))
            else:
                out.append(("code", "\n".join(code)))
            continue
        if line.strip().startswith("|"):
            flush()
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(lines[i])
                i += 1
            rows = table_rows(rows)
            if rows:
                out.append(("table", rows))
            continue
        title = re.match(r"^(#{1,6})\s+(.*?)\s*#*$", line)
        item = re.match(r"^(\s*)(?:[-*•+]|(\d+)[.)])\s+(.*)$", line)
        if not line.strip():
            flush()
        elif title:
            flush()
            out.append(("titre", len(title.group(1)), title.group(2)))
        elif re.fullmatch(r"\s*([-*_])(\s*\1){2,}\s*", line):
            flush()
            out.append(("trait",))
        elif item:
            flush()
            depth = min(MAX_DEPTH, len(item.group(1).expandtabs(4)) // 2)
            out.append(("point", depth, int(item.group(2)) if item.group(2) else None, item.group(3)))
        elif line.lstrip().startswith(">"):
            flush()
            quote = []
            while i < len(lines) and lines[i].lstrip().startswith(">"):
                quote.append(re.sub(r"^\s*>\s?", "", lines[i]))
                i += 1
            out.append(("citation", "\n".join(quote)))
            continue
        elif line.startswith("  ") and not para and out and out[-1][0] == "point":
            out[-1] = (*out[-1][:3], out[-1][3] + "\n" + line.strip())
        else:
            para.append(line.strip())
        i += 1
    flush()
    return out


INLINE = re.compile(r"`([^`\n]+)`|\*\*(.+?\*?)\*\*(?!\*)|(?<!\w)__(.+?)__(?!\w)|(?<![\w*])\*([^*\n]+)\*(?!\w)|(?<!\w)_([^_\n]+)_(?!\w)"
                    r"|~~(.+?)~~|!?\[([^\]\n]*)\]\(([^)\s]+)\)", re.S)


def inline(text, bold=False, italic=False, link=""):
    """Morceaux de texte : (texte, gras, italique, code, lien)."""
    out, pos = [], 0
    for m in INLINE.finditer(text):
        if m.start() > pos:
            out.append((text[pos:m.start()], bold, italic, False, link))
        code, b1, b2, i1, i2, struck, label, url = m.groups()
        if code is not None:
            out.append((code, bold, italic, True, link))
        elif b1 or b2:
            out += inline(b1 or b2, True, italic, link)
        elif i1 or i2:
            out += inline(i1 or i2, bold, True, link)
        elif struck:
            out += inline(struck, bold, italic, link)
        else:
            out += inline(label or url, bold, italic, url if re.match(r"(?i)https?://|mailto:", url) else "")
        pos = m.end()
    if pos < len(text):
        out.append((text[pos:], bold, italic, False, link))
    return out


def plain(text):
    return "".join(p[0] for p in inline(text))


def title_of(parts, name):
    return next((plain(b[2]) for b in parts if b[0] == "titre"), Path(name).stem)[:200]


def clean(text):
    """Sans les caractères interdits en XML."""
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]", "", text)


# ---------------------------------------------------------------------------- PDF
def _font_files():
    """Familles (normal, gras, italique, gras italique), police de code, puis polices de secours pour les caractères rares."""
    win = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "Fonts"
    dejavu = Path("/usr/share/fonts/truetype/dejavu")
    families = [[win / f for f in ("arial.ttf", "arialbd.ttf", "ariali.ttf", "arialbi.ttf")],
                [win / f for f in ("segoeui.ttf", "segoeuib.ttf", "segoeuii.ttf", "segoeuiz.ttf")],
                [dejavu / f for f in ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf", "DejaVuSans-Oblique.ttf", "DejaVuSans-BoldOblique.ttf")]]
    mono = [win / "consola.ttf", win / "cour.ttf", dejavu / "DejaVuSansMono.ttf"]
    spare = [win / f for f in ("segoeui.ttf", "seguisym.ttf", "seguiemj.ttf", "msyh.ttc", "msgothic.ttc", "malgun.ttf")]
    spare += [dejavu / "DejaVuSans.ttf", Path("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc")]
    return families, mono, spare


@lru_cache(maxsize=1)
def fonts():
    """Polices du PC, intégrées au PDF : {"base": [4 noms], "mono": nom, "spare": [noms], "has": {nom: caractères}}."""
    import reportlab
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFError, TTFont
    has = {}

    def load(path):
        name = "Atlas-" + Path(path).stem
        if name in has:
            return name
        try:
            font = TTFont(name, str(path))
            pdfmetrics.registerFont(font)
        except (TTFError, OSError, ValueError, KeyError):
            return None
        has[name] = font.face.charToGlyph
        return name

    families, mono, spare = _font_files()
    vera = Path(reportlab.__file__).parent / "fonts"         # livrée avec ReportLab : lettres latines seulement
    families.append([vera / f for f in ("Vera.ttf", "VeraBd.ttf", "VeraIt.ttf", "VeraBI.ttf")])
    base = next(names for f in families if Path(f[0]).is_file() and all(names := [load(p) for p in f]))
    code = next((n for p in mono if Path(p).is_file() and (n := load(p))), base[0])
    return {"base": base, "mono": code, "spare": [n for p in spare if Path(p).is_file() and (n := load(p))], "has": has}


def _runs(text, font):
    """Découpe un texte selon la police qui possède chaque caractère."""
    f, out = fonts(), []
    for ch in text:
        if ch in "\ufe0f\u200d\u200b":              # variantes d'émojis, sans dessin propre
            continue
        code = ord(ch)
        name = font
        if ch not in "\n\t " and code not in f["has"][font]:
            name = next((n for n in f["spare"] if code in f["has"][n]), None)
            if name is None:
                name, ch = font, "\u25a1" if 0x25A1 in f["has"][font] else "?"
        if out and out[-1][0] == name:
            out[-1][1].append(ch)
        else:
            out.append((name, [ch]))
    return [(name, "".join(chars)) for name, chars in out]


def _markup(text, bold=False):
    out = []
    for piece, b, i, code, link in inline(clean(text)):
        font = fonts()["mono"] if code else fonts()["base"][(1 if b or bold else 0) + (2 if i else 0)]
        for name, chars in _runs(piece, font):
            s = f'<font name="{name}">' + html.escape(chars).replace("\n", "<br/>") + "</font>"
            out.append(f'<a href="{html.escape(link)}" color="#1d4ed8">{s}</a>' if link else s)
    return "".join(out)


_PDF = threading.Lock()              # ReportLab garde des réglages communs


def make_pdf(name, text):
    with _PDF:
        return _make_pdf(name, text)


def story(text, width):
    """Markdown -> titres, paragraphes et tableaux ReportLab, pour un PDF ou une miniature. À appeler avec ``_PDF`` pris."""
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import HRFlowable, Paragraph, Spacer, Table, TableStyle

    parts, f = blocks(text), fonts()
    line, soft = colors.HexColor("#cbd5e1"), colors.HexColor("#f1f5f9")

    def style(size, lead=1.4, **more):
        return ParagraphStyle(f"s{size}", fontName=f["base"][0], fontSize=size, leading=size * lead, alignment=TA_LEFT,
                              splitLongWords=1, **more)

    body = style(10.5, spaceAfter=6)
    heads = [style(s, 1.25, spaceBefore=b, spaceAfter=5, keepWithNext=1) for s, b in ((20, 4), (15, 12), (12.5, 10), (11, 8), (10.5, 8), (10.5, 8))]
    code_style = ParagraphStyle("code", fontName=f["mono"], fontSize=8.5, leading=11.5, backColor=soft, borderPadding=5, leftIndent=5,
                                rightIndent=5, spaceBefore=7, spaceAfter=10, splitLongWords=1)
    out = []
    for b in parts:
        kind = b[0]
        if kind == "titre":
            # Un titre plus haut que la page ferait tourner ReportLab sans fin s'il devait rester collé à la suite.
            out.append(Paragraph(_markup(b[2], bold=True), heads[b[1] - 1] if len(b[2]) <= 300 else body))
        elif kind == "para":
            out.append(Paragraph(_markup(b[1]), body))
        elif kind == "point":
            left = 14 + 14 * b[1]
            mark = f"{b[2]}." if b[2] is not None else ("•", "–")[b[1] % 2]
            out.append(Paragraph(_markup(b[3]), style(10.5, spaceAfter=3, leftIndent=left + (6 if b[2] is not None else 0),
                                                        bulletIndent=left - 10, bulletFontName=f["base"][0], bulletFontSize=10.5), bulletText=mark))
        elif kind == "citation":
            quote = style(10.5, spaceAfter=8, leftIndent=14, textColor=colors.HexColor("#475569"))
            out.append(Paragraph(_markup(b[1]), quote))
        elif kind == "code":
            rows = [re.sub(r"^ +", lambda m: "\u00a0" * len(m.group()), l.expandtabs(4)) for l in clean(b[1]).split("\n")]
            for start in range(0, len(rows), 60):            # un très long programme tient sur plusieurs pages
                chunk = "<br/>".join("".join(f'<font name="{n}">{html.escape(c)}</font>' for n, c in _runs(r, f["mono"])) for r in rows[start:start + 60])
                out.append(Paragraph(chunk or "\u00a0", code_style))
        elif kind == "trait":
            out.append(HRFlowable(width="100%", color=line, spaceBefore=6, spaceAfter=8))
        elif kind == "table":
            cols = max(len(r) for r in b[1])
            size = 9 if cols <= 6 else max(5, 9 - (cols - 6) * 0.5)
            cell = style(size, 1.25)
            rows = [r + [""] * (cols - len(r)) for r in b[1]]
            weight = [min(40, max(4, *(len(plain(r[c])) for r in rows))) for c in range(cols)]
            grid = [[Paragraph(_markup(v.replace("<br>", "\n")[:3000], bold=n == 0), cell) for v in r] for n, r in enumerate(rows)]
            pad = 5 if cols <= 8 else 2
            t = Table(grid, colWidths=[width * (0.4 / cols + 0.6 * w / sum(weight)) for w in weight], repeatRows=1 if len(rows) > 1 else 0,
                      splitInRow=1)
            t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, line), ("BACKGROUND", (0, 0), (-1, 0), soft), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                                   ("LEFTPADDING", (0, 0), (-1, -1), pad), ("RIGHTPADDING", (0, 0), (-1, -1), pad)]))
            out += [Spacer(1, 3), t, Spacer(1, 9)]
    return out or [Paragraph("\u00a0", body)]


def _make_pdf(name, text):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas
    from reportlab.platypus import SimpleDocTemplate

    f, margin = fonts(), 20 * mm
    content = story(text, A4[0] - 40 * mm - 12)             # 12 : marges internes du cadre de ReportLab

    class Numbered(canvas.Canvas):
        """Écrit « page / total » : le total n'est connu qu'à la fin."""
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            self.pages = []

        def showPage(self):
            self.pages.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            for page in self.pages:
                self.__dict__.update(page)
                self.setFont(f["base"][0], 8)
                self.setFillColor(colors.HexColor("#64748b"))
                self.drawCentredString(A4[0] / 2, 10 * mm, f"{self._pageNumber} / {len(self.pages)}")
                super().showPage()
            super().save()

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=margin, rightMargin=margin, topMargin=margin, bottomMargin=margin,
                            title=clean(title_of(blocks(text), name)), author="", creator="Atlas IA")
    doc.build(content, canvasmaker=Numbered)
    return buf.getvalue()


# ---------------------------------------------------------------------------- LibreOffice (OpenDocument)
ODF_NS = " ".join(f'xmlns:{k}="urn:oasis:names:tc:opendocument:xmlns:{v}:1.0"' for k, v in (
    ("office", "office"), ("style", "style"), ("text", "text"), ("table", "table"), ("draw", "drawing"), ("presentation", "presentation"),
    ("fo", "xsl-fo-compatible"), ("svg", "svg-compatible"))) + ' xmlns:of="urn:oasis:names:tc:opendocument:xmlns:of:1.2"' + ' xmlns:xlink="http://www.w3.org/1999/xlink"'
XML = '<?xml version="1.0" encoding="UTF-8"?>\n'
ODF_INLINE = ('<style:style style:name="B" style:family="text"><style:text-properties fo:font-weight="bold"/></style:style>'
              '<style:style style:name="I" style:family="text"><style:text-properties fo:font-style="italic"/></style:style>'
              '<style:style style:name="BI" style:family="text"><style:text-properties fo:font-weight="bold" fo:font-style="italic"/></style:style>'
              '<style:style style:name="C" style:family="text"><style:text-properties fo:font-family="\'Courier New\'" fo:background-color="#f1f5f9"/></style:style>')


def _esc(text):
    return html.escape(clean(text), quote=True)


def _odf_text(text):
    s = _esc(text)
    s = re.sub(r" {2,}", lambda m: f' <text:s text:c="{len(m.group()) - 1}"/>', s)
    return s.replace("\t", "<text:tab/>").replace("\n", "<text:line-break/>")


def _odf_inline(text):
    out = []
    for piece, b, i, code, link in inline(text):
        s, name = _odf_text(piece), "C" if code else ("B" if b else "") + ("I" if i else "")
        s = f'<text:span text:style-name="{name}">{s}</text:span>' if name else s
        out.append(f'<text:a xlink:type="simple" xlink:href="{_esc(link)}">{s}</text:a>' if link else s)
    return "".join(out)


def _odf(mime, content, styles):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("mimetype", mime, zipfile.ZIP_STORED)          # premier et non compressé : exigé par la norme
        z.writestr("content.xml", f'{XML}<office:document-content {ODF_NS} office:version="1.3">{content}</office:document-content>')
        z.writestr("styles.xml", f'{XML}<office:document-styles {ODF_NS} office:version="1.3">{styles}</office:document-styles>')
        z.writestr("META-INF/manifest.xml", XML + '<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.3">'
                   f'<manifest:file-entry manifest:full-path="/" manifest:version="1.3" manifest:media-type="{mime}"/>'
                   '<manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/>'
                   '<manifest:file-entry manifest:full-path="styles.xml" manifest:media-type="text/xml"/></manifest:manifest>')
    return buf.getvalue()


def _odf_list(items):
    """Points consécutifs -> listes imbriquées."""
    def level(depth):
        out, ordered = [], items[0][2] is not None
        while items and items[0][1] >= depth:
            if items[0][1] == depth and (items[0][2] is not None) != ordered:
                break
            _, _, number, text = items.pop(0)
            sub = level(depth + 1) if items and items[0][1] > depth else ""
            start = f' text:start-value="{number}"' if number is not None and not out else ""
            out.append(f'<text:list-item{start}><text:p text:style-name="Standard">{_odf_inline(text)}</text:p>{sub}</text:list-item>')
        return f'<text:list text:style-name="{"LN" if ordered else "LP"}">' + "".join(out) + "</text:list>"
    out = []
    while items:
        out.append(level(items[0][1]))
    return "".join(out)


def make_odt(name, text):
    body, points, tables = [], [], 0

    def flush():
        if points:
            body.append(_odf_list(points))
            points.clear()

    for b in blocks(text):
        if b[0] == "point":
            points.append(b)
            continue
        flush()
        if b[0] == "titre":
            body.append(f'<text:h text:style-name="Heading_20_{b[1]}" text:outline-level="{b[1]}">{_odf_inline(b[2])}</text:h>')
        elif b[0] in ("para", "citation"):
            body.append(f'<text:p text:style-name="{"Standard" if b[0] == "para" else "Citation"}">{_odf_inline(b[1])}</text:p>')
        elif b[0] == "code":
            body.append(f'<text:p text:style-name="Code">{_odf_text(b[1])}</text:p>')
        elif b[0] == "trait":
            body.append('<text:p text:style-name="Trait"/>')
        elif b[0] == "table":
            tables += 1
            cols = max(len(r) for r in b[1])
            rows = "".join("<table:table-row>" + "".join(
                f'<table:table-cell table:style-name="Case" office:value-type="string"><text:p text:style-name="{"Entete" if n == 0 else "Standard"}">'
                f"{_odf_inline(v)}</text:p></table:table-cell>" for v in r + [""] * (cols - len(r))) + "</table:table-row>" for n, r in enumerate(b[1]))
            body.append(f'<table:table table:name="Tableau{tables}"><table:table-column table:number-columns-repeated="{cols}"/>{rows}</table:table>'
                        '<text:p text:style-name="Standard"/>')
    flush()
    levels = lambda tag: "".join(
        f'<text:list-level-style-{tag} text:level="{n}" {"text:bullet-char=" + chr(34) + "•–"[(n - 1) % 2] + chr(34) if tag == "bullet" else "style:num-format=" + chr(34) + "1" + chr(34) + " style:num-suffix=" + chr(34) + "." + chr(34)}>'
        f'<style:list-level-properties text:list-level-position-and-space-mode="label-alignment"><style:list-level-label-alignment '
        f'text:label-followed-by="listtab" fo:text-indent="-0.6cm" fo:margin-left="{0.7 * n:.1f}cm"/></style:list-level-properties></text:list-level-style-{tag}>'
        for n in range(1, 8))
    auto = (ODF_INLINE + f'<text:list-style style:name="LP">{levels("bullet")}</text:list-style><text:list-style style:name="LN">{levels("number")}</text:list-style>'
            '<style:style style:name="Case" style:family="table-cell"><style:table-cell-properties fo:padding="0.1cm" fo:border="0.5pt solid #94a3b8"/></style:style>')
    para = lambda n, props, chars="": (f'<style:style style:name="{n}" style:family="paragraph"><style:paragraph-properties {props}/>'
                                       f'<style:text-properties {chars}/></style:style>')
    font = 'fo:font-family="Arial"'
    styles = ("<office:styles>" + para("Standard", 'fo:margin-bottom="0.2cm"', f'{font} fo:font-size="11pt" fo:language="fr" fo:country="FR"')
              + "".join(para(f"Heading_20_{n}", 'fo:margin-top="0.4cm" fo:margin-bottom="0.2cm" fo:keep-with-next="always"',
                             f'{font} fo:font-weight="bold" fo:font-size="{s}pt"') for n, s in enumerate((20, 16, 13, 12, 11, 11), 1))
              + para("Entete", 'fo:margin-bottom="0cm"', f'{font} fo:font-size="11pt" fo:font-weight="bold"')
              + para("Citation", 'fo:margin-left="0.8cm" fo:margin-bottom="0.2cm"', f'{font} fo:font-size="11pt" fo:font-style="italic"')
              + para("Code", 'fo:background-color="#f1f5f9" fo:padding="0.15cm" fo:margin-bottom="0.3cm"', 'fo:font-family="\'Courier New\'" fo:font-size="9pt"')
              + para("Trait", 'fo:border-bottom="0.5pt solid #94a3b8" fo:margin-bottom="0.3cm"')
              + '</office:styles><office:automatic-styles><style:page-layout style:name="Page"><style:page-layout-properties fo:page-width="21cm" '
              'fo:page-height="29.7cm" fo:margin="2cm"/></style:page-layout></office:automatic-styles><office:master-styles>'
              '<style:master-page style:name="Standard" style:page-layout-name="Page"/></office:master-styles>')
    return _odf("application/vnd.oasis.opendocument.text",
                f"<office:automatic-styles>{auto}</office:automatic-styles><office:body><office:text>{''.join(body)}</office:text></office:body>", styles)


CELL = r"\$?[A-Z]{1,3}\$?\d+"
FORMULA = re.compile(rf"""("[^"]*")|((?:'[^']+'|[^\W\d][\w.]*)!)?({CELL})(?::({CELL}))?(?![\w(])|(,)""")


def odf_formula(formula):
    """=SUM(A1:B2,Feuil!C3) (Excel) -> of:=SUM([.A1:.B2];[$Feuil.C3]) (OpenDocument)."""
    def one(m):
        text, sheet, a, b, comma = m.groups()
        if text:
            return text
        if comma:
            return ";"
        return "[" + ("$" + sheet[:-1] if sheet else "") + "." + a + (":." + b if b else "") + "]"
    return "of:" + FORMULA.sub(one, formula)


def make_ods(sheets):
    """sheets : [(titre, lignes de valeurs)], déjà converties en nombres quand c'est possible."""
    out = []
    for title, rows in sheets:
        lines = []
        for row in rows:
            cells = []
            for v in row:
                if isinstance(v, (int, float)):
                    cells.append(f'<table:table-cell office:value-type="float" office:value="{v}"><text:p>{v}</text:p></table:table-cell>')
                elif v.startswith("=") and len(v) > 1:
                    cells.append(f'<table:table-cell table:formula="{_esc(odf_formula(v))}"/>')
                elif v:
                    cells.append(f'<table:table-cell office:value-type="string"><text:p>{_odf_text(v)}</text:p></table:table-cell>')
                else:
                    cells.append("<table:table-cell/>")
            lines.append("<table:table-row>" + ("".join(cells) or "<table:table-cell/>") + "</table:table-row>")
        cols = max([len(r) for r in rows] + [1])
        out.append(f'<table:table table:name="{_esc(title)}"><table:table-column table:number-columns-repeated="{cols}"/>'
                   + ("".join(lines) or "<table:table-row><table:table-cell/></table:table-row>") + "</table:table>")
    return _odf("application/vnd.oasis.opendocument.spreadsheet",
                f"<office:body><office:spreadsheet>{''.join(out)}</office:spreadsheet></office:body>", "<office:styles/>")


def slides_of(text):
    """[(titre, [lignes])] : une diapositive par titre."""
    slides, title, body = [], None, []
    for b in blocks(text):
        if b[0] == "titre":
            if title is not None or body:
                slides.append((title or "", body))
            title, body = plain(b[2]), []
        elif b[0] == "point":
            body.append(("    " * b[1]) + ("• " if b[2] is None else f"{b[2]}. ") + plain(b[3]))
        elif b[0] == "table":
            body += [" | ".join(plain(c) for c in r) for r in b[1]]
        elif b[0] != "trait":
            body += (plain(b[1]) if b[0] != "code" else b[1]).split("\n")
    if title is not None or body:
        slides.append((title or "", body))
    return slides or [("", [])]


def make_odp(name, text):
    pages = []
    for n, (title, lines) in enumerate(slides_of(text), 1):
        size = 20 if len(lines) <= 10 else 14 if len(lines) <= 18 else 10
        frame = lambda y, h, content: (f'<draw:frame draw:style-name="Cadre" draw:layer="layout" svg:x="1.5cm" svg:y="{y}cm" svg:width="25cm" svg:height="{h}cm">'
                                       f"<draw:text-box>{content}</draw:text-box></draw:frame>")
        pages.append(f'<draw:page draw:name="Diapositive {n}" draw:master-page-name="Standard">'
                     + frame(1, 2.2, f'<text:p><text:span text:style-name="T">{_odf_text(title)}</text:span></text:p>')
                     + (frame(3.8, 11, "".join(f'<text:p><text:span text:style-name="S{size}">{_odf_text(l)}</text:span></text:p>' for l in lines)) if lines else "")
                     + "</draw:page>")
    auto = "".join(f'<style:style style:name="{n}" style:family="text"><style:text-properties fo:font-family="Arial" fo:font-size="{s}pt"{w}/></style:style>'
                   for n, s, w in (("T", 32, ' fo:font-weight="bold"'), ("S20", 20, ""), ("S14", 14, ""), ("S10", 10, "")))
    auto += ('<style:style style:name="Cadre" style:family="graphic"><style:graphic-properties draw:fill="none" draw:stroke="none"/></style:style>')
    styles = ('<office:styles/><office:automatic-styles><style:page-layout style:name="Ecran"><style:page-layout-properties fo:page-width="28cm" '
              'fo:page-height="15.75cm" fo:margin="0cm" style:print-orientation="landscape"/></style:page-layout></office:automatic-styles>'
              '<office:master-styles><style:master-page style:name="Standard" style:page-layout-name="Ecran"/></office:master-styles>')
    return _odf("application/vnd.oasis.opendocument.presentation", f"<office:automatic-styles>{auto}</office:automatic-styles><office:body>"
                f"<office:presentation>{''.join(pages)}</office:presentation></office:body>", styles)


def read_part(z, name):
    """Une partie d'un document compressé, avec une limite contre les fichiers piégés."""
    with z.open(name) as f:
        data = f.read(MAX_PART + 1)
    if len(data) > MAX_PART:
        raise ValueError("Document anormalement gros une fois décompressé : lecture refusée.")
    return data


def read_ods(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        root = ElementTree.fromstring(read_part(z, "content.xml"))
    t, x = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}", "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"
    out = []
    for sheet in root.iter(t + "table"):
        out.append("## " + (sheet.get(t + "name") or "Feuille"))
        count = 0
        for row in sheet.iter(t + "table-row"):
            cells = []
            for cell in row:
                if cell.tag not in (t + "table-cell", t + "covered-table-cell"):
                    continue
                value = " ".join("".join(p.itertext()) for p in cell.iter(x + "p"))
                cells += [value] * min(int(cell.get(t + "number-columns-repeated", 1)), 200 if value else 50)
            while cells and not cells[-1]:
                cells.pop()
            if cells:
                times = min(int(row.get(t + "number-rows-repeated", 1)), 1000)
                out += [";".join(cells)] * times
                count += times
            if count >= 5000:
                out.append("(… lignes suivantes non lues)")
                break
    return "\n".join(out)


# ---------------------------------------------------------------------------- RTF
def _rtf_text(text):
    out = []
    for ch in clean(text):
        code = ord(ch)
        if ch in "\\{}":
            out.append("\\" + ch)
        elif ch == "\n":
            out.append("\\line ")
        elif ch == "\t":
            out.append("\\tab ")
        elif code < 128:
            out.append(ch)
        else:
            raw = ch.encode("utf-16-le")
            for i in range(0, len(raw), 2):
                out.append(f"\\u{int.from_bytes(raw[i:i + 2], 'little', signed=True)}?")
    return "".join(out)


def _rtf_inline(text):
    out = []
    for piece, b, i, code, link in inline(text):
        marks = ("\\b" if b else "") + ("\\i" if i else "") + ("\\f1" if code else "")
        out.append(("{" + marks + " " + _rtf_text(piece) + "}") if marks else _rtf_text(piece))
        if link and piece != link:
            out.append(_rtf_text(f" ({link})"))
    return "".join(out)


def make_rtf(name, text):
    out = ["{\\rtf1\\ansi\\ansicpg1252\\deff0\\uc1{\\fonttbl{\\f0\\fswiss Arial;}{\\f1\\fmodern Courier New;}}\\paperw11906\\paperh16838"
           "\\margl1134\\margr1134\\margt1134\\margb1134\\fs22"]
    for b in blocks(text):
        if b[0] == "titre":
            size = (40, 32, 26, 24, 22, 22)[b[1] - 1]
            out.append(f"{{\\pard\\keepn\\sb200\\sa100\\b\\fs{size} {_rtf_inline(b[2])}\\par}}")
        elif b[0] == "para":
            out.append(f"{{\\pard\\sa120 {_rtf_inline(b[1])}\\par}}")
        elif b[0] == "citation":
            out.append(f"{{\\pard\\li500\\sa120\\i {_rtf_inline(b[1])}\\par}}")
        elif b[0] == "point":
            mark = f"{b[2]}." if b[2] is not None else "\\bullet"
            left = 360 * (b[1] + 1)
            out.append(f"{{\\pard\\li{left}\\fi-300\\tx{left}\\sa60 {mark}\\tab {_rtf_inline(b[3])}\\par}}")
        elif b[0] == "code":
            out.append(f"{{\\pard\\sa120\\f1\\fs18 {_rtf_text(b[1])}\\par}}")
        elif b[0] == "trait":
            out.append("{\\pard\\brdrb\\brdrs\\brdrw10\\sa120\\par}")
        elif b[0] == "table":
            cols = max(len(r) for r in b[1])
            step = 9600 // cols
            border = "".join(f"\\clbrdr{s}\\brdrs\\brdrw10" for s in "tlbr")
            for n, r in enumerate(b[1]):
                cells = "".join(f"\\pard\\intbl {'{' + chr(92) + 'b ' if n == 0 else ''}{_rtf_inline(v)}{'}' if n == 0 else ''}\\cell" for v in r + [""] * (cols - len(r)))
                out.append("\\trowd\\trgaph80" + "".join(f"{border}\\cellx{step * (c + 1)}" for c in range(cols)) + cells + "\\row")
            out.append("\\pard\\par")
    return ("\n".join(out) + "}").encode("ascii")


RTF_TOKEN = re.compile(rb"\\([a-zA-Z]+)(-?\d+)? ?|\\'([0-9a-fA-F]{2})|\\(.)|([{}])|[\r\n]+|([^\\{}\r\n]+)", re.S)
RTF_SKIP = {b"fonttbl", b"colortbl", b"stylesheet", b"info", b"pict", b"object", b"header", b"footer", b"headerl", b"headerr", b"footerl", b"footerr",
            b"headerf", b"footerf", b"listtable", b"listoverridetable", b"generator", b"themedata", b"datastore", b"latentstyles", b"fldinst", b"xmlnstbl", b"rsidtbl"}
RTF_CHAR = {b"par": "\n", b"line": "\n", b"sect": "\n", b"page": "\n", b"row": "\n", b"tab": "\t", b"cell": " | ", b"emdash": "—", b"endash": "–",
            b"bullet": "•", b"lquote": "‘", b"rquote": "’", b"ldblquote": "“", b"rdblquote": "”"}
RTF_CHARSET = {0: "cp1252", 77: "mac_roman", 128: "cp932", 129: "cp949", 134: "gbk", 136: "cp950", 161: "cp1253", 162: "cp1254", 163: "cp1258", 177: "cp1255",
               178: "cp1256", 186: "cp1257", 204: "cp1251", 222: "cp874", 238: "cp1250"}


def read_rtf(raw):
    """Texte d'un RTF, accents compris. Chaque groupe {…} garde ses réglages (police, partie à ignorer)."""
    page = re.search(rb"\\ansicpg(\d+)", raw[:2000])
    default = "cp" + page.group(1).decode() if page else "cp1252"
    try:
        "".encode(default)
    except LookupError:
        default = "cp1252"
    charsets = {}
    for m in re.finditer(rb"\\f(\d+)(?:\\(?!f\d)[a-z]+-?\d*)*?\\fcharset(\d+)", raw[:200_000]):
        charsets[int(m.group(1))] = RTF_CHARSET.get(int(m.group(2)))
    out, stack, pending = [], [], bytearray()
    skip, uc, enc, drop = False, 1, default, 0

    def flush():
        if pending:
            out.append(bytes(pending).decode(enc, "replace"))
            pending.clear()

    for m in RTF_TOKEN.finditer(raw):
        word, number, hexa, symbol, brace, text = m.groups()
        if brace == b"{":
            flush()
            stack.append((skip, uc, enc))
            drop = 0
        elif brace == b"}":
            flush()
            if stack:
                skip, uc, enc = stack.pop()
            drop = 0
        elif word:
            if word == b"bin":
                continue
            if word in RTF_SKIP:
                skip = True
            elif word == b"uc":
                uc = int(number or 1)
            elif word == b"f" and number:
                flush()
                enc = charsets.get(int(number)) or default
            elif word == b"u" and number and not skip:
                flush()
                out.append(chr(int(number) % 65536))
                drop = uc
            elif word in RTF_CHAR and not skip:
                flush()
                out.append(RTF_CHAR[word])
        elif hexa:
            if drop:
                drop -= 1
            elif not skip:
                pending.append(int(hexa, 16))
        elif symbol:
            if symbol == b"*":
                skip = True
            elif not skip:
                flush()
                out.append({b"~": "\u00a0", b"_": "-", b"-": ""}.get(symbol, symbol.decode("latin-1") if symbol in b"\\{}" else "\n" if symbol in b"\r\n" else ""))
        elif text and not skip:
            if drop:
                cut = min(drop, len(text))
                text, drop = text[cut:], drop - cut
            pending += text
    flush()
    result = "".join(out).encode("utf-16", "surrogatepass").decode("utf-16", "replace")
    return re.sub(r"\n{3,}", "\n\n", re.sub(r" \| *\n", "\n", result)).strip()


# ---------------------------------------------------------------------------- EPUB
def _html_body(parts):
    out, points = [], []

    def run(text):
        s = []
        for piece, b, i, code, link in inline(text):
            t = _esc(piece).replace("\n", "<br/>")
            t = f"<code>{t}</code>" if code else t
            t = f"<b>{t}</b>" if b else t
            t = f"<i>{t}</i>" if i else t
            s.append(f'<a href="{_esc(link)}">{t}</a>' if link else t)
        return "".join(s)

    def flush():
        while points:
            out.append(level(points[0][1]))

    def level(depth):
        ordered, items = points[0][2] is not None, []
        start = f' start="{points[0][2]}"' if ordered and points[0][2] != 1 else ""
        while points and points[0][1] >= depth and not (points[0][1] == depth and (points[0][2] is not None) != ordered):
            text = points.pop(0)[3]
            items.append("<li>" + run(text) + (level(depth + 1) if points and points[0][1] > depth else "") + "</li>")
        tag = "ol" if ordered else "ul"
        return f"<{tag}{start}>" + "".join(items) + f"</{tag}>"

    for b in parts:
        if b[0] == "point":
            points.append(b)
            continue
        flush()
        if b[0] == "titre":
            out.append(f"<h{b[1]}>{run(b[2])}</h{b[1]}>")
        elif b[0] == "para":
            out.append(f"<p>{run(b[1])}</p>")
        elif b[0] == "citation":
            out.append(f"<blockquote><p>{run(b[1])}</p></blockquote>")
        elif b[0] == "code":
            out.append(f"<pre>{_esc(b[1])}</pre>")
        elif b[0] == "trait":
            out.append("<hr/>")
        elif b[0] == "table":
            cols = max(len(r) for r in b[1])
            out.append("<table>" + "".join("<tr>" + "".join(f"<{t}>{run(v)}</{t}>" for v in r + [""] * (cols - len(r))) + "</tr>"
                                           for n, r in enumerate(b[1]) for t in ["th" if n == 0 else "td"]) + "</table>")
    flush()
    return "\n".join(out)


def make_epub(name, text):
    """Un chapitre par grand titre (# ou, s'il n'y en a qu'un, ##)."""
    parts = blocks(text)
    title = title_of(parts, name)
    top = 1 if sum(b[0] == "titre" and b[1] == 1 for b in parts) > 1 else 2
    chapters = [[]]
    for b in parts:
        if b[0] == "titre" and b[1] <= top and any(x[0] != "titre" for x in chapters[-1]):
            chapters.append([])
        chapters[-1].append(b)
    names = [title_of(c, f"Partie {n}") for n, c in enumerate(chapters, 1)]
    ident = "urn:uuid:" + str(uuid.uuid5(uuid.NAMESPACE_URL, title + str(len(text)) + text[:2000]))
    page = lambda head, body, extra="": (f'{XML}<!DOCTYPE html>\n<html xmlns="http://www.w3.org/1999/xhtml"{extra} lang="fr" xml:lang="fr"><head><title>{_esc(head)}</title>'
                                         f'<link rel="stylesheet" type="text/css" href="style.css"/></head><body>{body}</body></html>')
    nav = "".join(f'<li><a href="c{n}.xhtml">{_esc(t)}</a></li>' for n, t in enumerate(names, 1))
    items = "".join(f'<item id="c{n}" href="c{n}.xhtml" media-type="application/xhtml+xml"/>' for n in range(1, len(chapters) + 1))
    spine = "".join(f'<itemref idref="c{n}"/>' for n in range(1, len(chapters) + 1))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("mimetype", "application/epub+zip", zipfile.ZIP_STORED)
        z.writestr("META-INF/container.xml", XML + '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles>'
                   '<rootfile full-path="EPUB/livre.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
        z.writestr("EPUB/livre.opf", f'{XML}<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id" xml:lang="fr">'
                   f'<metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="id">{ident}</dc:identifier><dc:title>{_esc(title)}</dc:title>'
                   '<dc:language>fr</dc:language><meta property="dcterms:modified">2026-01-01T00:00:00Z</meta></metadata><manifest>'
                   '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/><item id="css" href="style.css" media-type="text/css"/>'
                   f"{items}</manifest><spine>{spine}</spine></package>")
        z.writestr("EPUB/nav.xhtml", page("Sommaire", f'<nav epub:type="toc"><h1>Sommaire</h1><ol>{nav}</ol></nav>', ' xmlns:epub="http://www.idpf.org/2007/ops"'))
        z.writestr("EPUB/style.css", "body{font-family:serif;line-height:1.5}table{border-collapse:collapse}td,th{border:1px solid #999;padding:.3em}"
                   "pre{white-space:pre-wrap;background:#f1f5f9;padding:.6em}")
        for n, chapter in enumerate(chapters, 1):
            z.writestr(f"EPUB/c{n}.xhtml", page(names[n - 1], _html_body(chapter)))
    return buf.getvalue()


def read_epub(raw, to_text):
    """Chapitres dans l'ordre de lecture. ``to_text`` transforme une page HTML en texte."""
    import posixpath
    from urllib.parse import unquote
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names, total = set(z.namelist()), 0
        if "META-INF/encryption.xml" in names and b"EncryptedKey" in read_part(z, "META-INF/encryption.xml"):
            raise ValueError("Ce livre est protégé par son vendeur (DRM) : Atlas ne peut pas le lire.")
        box = ElementTree.fromstring(read_part(z, "META-INF/container.xml"))
        opf = next(e.get("full-path") for e in box.iter() if e.tag.endswith("rootfile"))
        root = ElementTree.fromstring(read_part(z, opf))
        files = {e.get("id"): e.get("href") for e in root.iter() if e.tag.endswith("}item")}
        out = []
        for ref in (e.get("idref") for e in root.iter() if e.tag.endswith("}itemref")):
            path = posixpath.normpath(posixpath.join(posixpath.dirname(opf), unquote(files.get(ref) or "")))
            if path in names and total < 2_000_000:
                out.append(to_text(read_part(z, path).decode("utf-8", "replace")))
                total += len(out[-1])
    return "\n\n".join(t for t in out if t)


# ---------------------------------------------------------------------------- anciens formats de Microsoft
def read_xls(raw):
    import xlrd
    try:
        book = xlrd.open_workbook(file_contents=raw, on_demand=True, logfile=io.StringIO())
    except xlrd.XLRDError as exc:
        raise ValueError("classeur protégé par un mot de passe : retire-le dans Excel, puis réessaie." if "encrypt" in str(exc).lower()
                         else "ancien classeur Excel illisible. Ouvre-le dans Excel et enregistre-le en .xlsx.") from exc
    out = []
    for sheet in book.sheets():
        out.append("## " + sheet.name)
        for r in range(min(sheet.nrows, 5000)):
            row = []
            for cell in sheet.row(r):
                v = cell.value
                if cell.ctype == xlrd.XL_CELL_DATE:
                    try:
                        d = xlrd.xldate_as_datetime(v, book.datemode)
                        v = d.strftime("%Y-%m-%d" if v == int(v) else "%Y-%m-%d %H:%M")
                    except (ValueError, OverflowError):
                        pass
                elif cell.ctype == xlrd.XL_CELL_BOOLEAN:
                    v = "VRAI" if v else "FAUX"
                elif cell.ctype == xlrd.XL_CELL_ERROR:
                    v = "#ERREUR"
                elif isinstance(v, float) and v == int(v):
                    v = int(v)
                row.append(str(v))
            if any(row):
                out.append(";".join(row).rstrip(";"))
        if sheet.nrows > 5000:
            out.append("(… lignes suivantes non lues)")
    return "\n".join(out)


def libreoffice():
    places = [Path(os.environ[v]) / "LibreOffice/program/soffice.com" for v in ("ProgramFiles", "ProgramFiles(x86)") if os.environ.get(v)]
    return next((str(p) for p in places if p.is_file()), None) or shutil.which("soffice")


_OFFICE = threading.Lock()


def convert_old(name, raw):
    """.doc ou .ppt -> (nouveau nom, octets) grâce à LibreOffice, s'il est installé. Les macros ne sont pas lancées."""
    ext = Path(name).suffix.lower()
    target = {".doc": "docx", ".dot": "docx", ".ppt": "pptx", ".pps": "pptx"}[ext]
    exe = libreoffice()
    if not exe:
        raise ValueError(f"{name} : cet ancien format demande LibreOffice (gratuit), absent de ce PC. Installe-le, "
                         f"ou ouvre le fichier dans Office et enregistre-le en .{target}.")
    with _OFFICE, tempfile.TemporaryDirectory(prefix="atlas-doc-", ignore_cleanup_errors=True) as d:
        d = Path(d)
        (d / ("source" + ext)).write_bytes(raw)
        try:
            subprocess.run([exe, f"-env:UserInstallation={(d / 'profil').as_uri()}", "--headless", "--norestore", "--convert-to", target,
                            "--outdir", str(d / "sortie"), str(d / ("source" + ext))], capture_output=True, timeout=120, stdin=subprocess.DEVNULL, **NO_WINDOW)
        except subprocess.TimeoutExpired as exc:
            raise ValueError(f"{name} : LibreOffice a mis trop de temps à lire ce fichier.") from exc
        done = d / "sortie" / f"source.{target}"
        if not done.is_file():
            raise ValueError(f"{name} : LibreOffice n'a pas pu lire ce fichier. Il est peut-être abîmé ou protégé par un mot de passe.")
        return Path(name).stem + "." + target, done.read_bytes()
