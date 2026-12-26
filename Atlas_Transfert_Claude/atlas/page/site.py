"""Exporter un site prêt à mettre en ligne, et s'inspirer de l'ambiance d'un site existant (v0.45.0)."""
import base64
import io
import re
import zipfile
from collections import Counter
from urllib.parse import urljoin

from . import HERE, asset, couleurs, dress, font_file, kit_css, normalise, pages_of, settings, stamp, styles
from .source import Tree, patch, slug, tag_with

README = """{titre}
Site créé avec Atlas IA le {date}.

Pour le voir : ouvre index.html.
Pour le mettre en ligne : envoie tout le contenu de ce dossier chez un hébergeur (GitHub Pages, Netlify, ou l'espace de ton fournisseur Internet).
Garde les fichiers ensemble : les pages utilisent style.css, page.js et le dossier polices.
{formulaire}
Polices : licence SIL Open Font (polices/LICENCES.txt). Icônes : Lucide, licence ISC (LICENCE_ICONES.txt).
"""


def export(text):
    """Un ZIP : une page HTML par page du site, le style, les polices et les photos à part."""
    text = normalise(text)
    tree = Tree(text)
    s = settings(tree)
    title = tree.words(tree.first("title")) or "Mon site"
    out, photos = io.BytesIO(), {}

    def photo(m):
        raw = base64.b64decode(m[2])
        name = photos.setdefault(raw, f"images/photo-{len(photos) + 1}.{'jpg' if m[1] == 'jpeg' else m[1]}")
        return f'src="{name}"'

    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, code in split(dress(text, where="polices"), s["kit"]).items():
            z.writestr(name, re.sub(r'src="data:image/(png|jpeg|webp|gif);base64,([A-Za-z0-9+/=]+)"', photo, code))
        for raw, name in photos.items():
            z.writestr(name, raw)
        if s["kit"]:
            z.writestr("style.css", kit_css(s, "polices"))
            z.writestr("page.js", asset("kit.js"))
            for font in dict.fromkeys(styles.split_fonts(s["style"], s["police"])):
                for _, file in styles.FONTS[font][1]:
                    z.writestr(f"polices/{file}.woff2", font_file(file))
            z.writestr("polices/LICENCES.txt", (HERE / "polices" / "LICENCES.txt").read_text(encoding="utf-8"))
            z.writestr("LICENCE_ICONES.txt", (HERE / "LICENCE_ICONES.txt").read_text(encoding="utf-8"))
        form = "" if s["mail"] is None else "Le formulaire ouvre la messagerie du visiteur avec un message prêt : aucun serveur n'est nécessaire.\n"
        z.writestr("LISEZMOI.txt", README.format(titre=title, date=stamp(), formulaire=form))
    return slug(title) + ".zip", out.getvalue()


def split(page, kit=True):
    """Page habillée -> {fichier: code}. La première page devient index.html."""
    tree = Tree(page)
    pages = pages_of(tree)
    if not kit or len(pages) < 2:
        return {"index.html": page}
    files = {p.get("id"): "index.html" if i == 0 else slug(p.get("id")) + ".html" for i, p in enumerate(pages)}
    home = {}
    for n in tree.nodes:                                        # dans quelle page se trouve chaque ancre ?
        up = n
        while up is not None and up not in pages:
            up = up.parent
        if n.get("id") and up is not None:
            home[n.get("id")] = up.get("id")
    title = tree.first("title")
    out = {}
    for i, p in enumerate(pages):
        changes = [(o.start, o.end, "") for o in pages if o is not p]
        changes.append((p.start, p.inner, tag_with(p, page, {"data-page": None})))
        if i and title is not None:
            changes.append((title.inner, title.close, page[p.start:p.inner] and f"{_escape(p.get('data-page'))} · {page[title.inner:title.close]}"))
        for a in tree.nodes:
            up = a
            while up is not None and up not in pages:
                up = up.parent
            ident = (a.get("href") or "")[1:]
            if a.tag != "a" or not (a.get("href") or "").startswith("#") or ident not in home or up not in (None, p):
                continue
            there = home[ident]
            href = files[there] + ("" if ident == there else "#" + ident) if there != p.get("id") or ident == there else "#" + ident
            changes.append((a.start, a.inner, tag_with(a, page, {"href": href, "aria-current": "page" if ident == p.get("id") and up is None else None})))
        out[files[p.get("id")]] = patch(page, changes)
    return out


def _escape(text):
    import html
    return html.escape(text or "", quote=False)


# ------------------------------------------------------------------ ambiance d'un site
COLOR = re.compile(r"#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b|rgba?\(\s*\d+[\s,]+\d+[\s,]+\d+[^)]*\)")
RULE = re.compile(r"([^{}]+)\{([^{}]*)\}")


def _hex(value):
    if value.startswith("#"):
        return couleurs.valid(value)
    nums = [int(x) for x in re.findall(r"\d+", value)[:3]]
    alpha = re.search(r"[,/]\s*(0?\.\d+|0)\s*\)", value)
    return "" if alpha and float(alpha[1]) < 0.6 or max(nums) > 255 else "#" + "".join(f"{x:02x}" for x in nums)


def read_mood(page, sheets):
    """Couleurs, formes et polices d'un site -> réglages d'Atlas les plus proches. Aucun texte ni image n'est repris."""
    css = "\n".join(re.findall(r"(?is)<style[^>]*>(.*?)</style>", page) + list(sheets))[:3_000_000]
    css = re.sub(r"(?s)/\*.*?\*/", "", css)
    variables = {k: v.strip() for k, v in re.findall(r"(--[\w-]+)\s*:\s*([^;}{]+)", css)}
    for _ in range(3):
        css = re.sub(r"var\((--[\w-]+)[^()]*\)", lambda m: variables.get(m[1], ""), css)
    ground, loud, radius = Counter(), Counter(), []
    for selector, body in RULE.findall(css):
        sel = selector.strip().lower()
        for prop, value in re.findall(r"([\w-]+)\s*:\s*([^;]+)", body):
            colors = [c for c in map(_hex, COLOR.findall(value)) if c]
            if prop.startswith("background") and re.search(r"(?:^|[\s,])(?:body|html|:root|main)\b(?![-\w])", sel):
                ground.update({c: 20 for c in colors})
            for c in colors:
                light, chroma, _ = couleurs.to_lch(c)
                if chroma > 0.07 and 0.2 < light < 0.95:
                    loud[c] += 4 if re.search(r"btn|button|cta|header|hero|nav|\ba\b", sel) else 1
            if prop == "border-radius":
                m = re.match(r"([\d.]+)(px|rem|em|%)", value.strip())
                if m:
                    radius.append(float(m[1]) * (1 if m[2] == "px" else 16 if m[2] != "%" else 1))
    theme = re.search(r'(?i)<meta[^>]+name=["\']theme-color["\'][^>]+content=["\'](#[0-9a-f]{3,6})', page)
    if theme and couleurs.valid(theme[1]) and couleurs.to_lch(couleurs.valid(theme[1]))[1] > 0.07:
        loud[couleurs.valid(theme[1])] += 6
    if not loud and not ground:
        raise ValueError("Atlas n'a pas pu lire les couleurs de ce site. Essaie une autre page, ou choisis un style à la main.")
    accent = loud.most_common(1)[0][0] if loud else ""
    hue = couleurs.to_lch(accent)[2] if accent else 0
    second = next((c for c, _ in loud.most_common(12) if abs(((couleurs.to_lch(c)[2] - hue + 3.1416) % 6.2832) - 3.1416) > 0.7), "")
    back = ground.most_common(1)[0][0] if ground else "#ffffff"
    dark = couleurs.luminance(back) < 0.18
    fonts = " ".join(re.findall(r"font-family\s*:\s*([^;}]+)", css)).lower()
    serif = len(re.findall(r"georgia|times|garamond|playfair|merriweather|(?<!sans-)(?<!sans )serif", fonts)) > len(re.findall(r"sans|arial|helvetica|inter|roboto|system-ui", fonts))
    mono = fonts.count("mono") > 6 and not serif
    radius.sort()
    round_ = radius[len(radius) // 2] if radius else 0
    if mono:
        name = "code"
    elif dark:
        name = "nuit" if serif else "neon" if round_ < 6 else "futur"
    elif serif:
        name = "magazine" if round_ < 6 else "nature"
    elif couleurs.to_lch(back)[1] > 0.06:
        name = "pastel" if round_ >= 14 else "affiche"
    else:
        name = "ocean" if round_ >= 14 else "net" if round_ >= 2 else "galerie"
    return {"style": name, "accent": accent, "second": second, "mode": "sombre" if dark else "auto"}


def mood(url, fetch=None):
    """Lit une page publique et ses feuilles de style (quatre au plus)."""
    from .. import web
    fetch = fetch or web.fetch
    url = str(url).strip()
    if not re.match(r"(?i)https?://", url):
        url = "https://" + url
    final, kind, raw = fetch(url, max_bytes=3 * 1024 * 1024)
    if "html" not in kind:
        raise ValueError("Cette adresse n'est pas une page web.")
    page = raw.decode("utf-8", "replace")
    sheets = []
    for tag in re.findall(r"(?is)<link\b[^>]*>", page):
        href = re.search(r"""(?i)href=["']?([^"'\s>]+)""", tag)
        if "stylesheet" in tag.lower() and href and len(sheets) < 4:
            try:
                sheets.append(fetch(urljoin(final, href[1].replace("&amp;", "&")), max_bytes=2 * 1024 * 1024)[2].decode("utf-8", "replace"))
            except web.WebError:
                continue
    return read_mood(page, sheets)
