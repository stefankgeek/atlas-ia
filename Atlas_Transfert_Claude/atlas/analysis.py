"""Analyse de données (v0.9.6) : résumé EXACT des tableaux joints (CSV, TSV, Excel), calculé par Atlas.

Le modèle local se trompe souvent en additionnant de longues colonnes ; Atlas calcule donc lui-même,
colonne par colonne, le nombre de valeurs, la somme, la moyenne, la médiane, le minimum, le maximum et
les valeurs les plus fréquentes, et place ce résumé en tête du fichier donné au modèle."""
import csv
import io
import re
import statistics
from pathlib import Path

MAX_ROWS = 200_000
NUM = re.compile(r"^[+-]?\d+(?:[.,]\d+)?(?:[eE][+-]?\d+)?$")


def number(value):
    """Nombre lu à la française ou à l'anglaise (« 1 234,5 », « 12.5 € », « 30 % »), sinon None."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip().replace("\u202f", "").replace("\xa0", "").replace(" ", "")
    s = s.rstrip("€$%£").lstrip("€$£")
    if not s:
        return None
    if s.count(",") == 1 and s.count(".") >= 1 and s.rfind(",") > s.rfind("."):   # 1.234,5
        s = s.replace(".", "").replace(",", ".")
    elif s.count(",") >= 1 and s.count(".") == 1 and s.rfind(".") > s.rfind(","):   # 1,234.5
        s = s.replace(",", "")
    elif s.count(",") == 1:
        s = s.replace(",", ".")
    return float(s) if NUM.match(s) else None


def fmt(x):
    if x is None:
        return ""
    if abs(x) >= 1e15 or (x and abs(x) < 1e-4):
        return f"{x:.4g}"
    if float(x).is_integer():
        return f"{int(x):,}".replace(",", " ")
    return f"{x:,.4f}".rstrip("0").rstrip(".").replace(",", " ").replace(".", ",")


def profile(rows, title=""):
    """Résumé Markdown d'un tableau (première ligne non vide = en-têtes)."""
    rows = [list(r) for r in rows if any(v not in (None, "") and str(v).strip() for v in r)][:MAX_ROWS + 1]
    if len(rows) < 2:
        return ""
    header = [str(h).strip() if h not in (None, "") else f"Colonne {i + 1}" for i, h in enumerate(rows[0])]
    data = rows[1:]
    width = max(len(header), max(len(r) for r in data))
    header += [f"Colonne {i + 1}" for i in range(len(header), width)]
    out = [f"### Résumé exact{(' — ' + title) if title else ''} : {len(data)} lignes × {width} colonnes",
           "| Colonne | Type | Valeurs | Somme | Moyenne | Médiane | Min | Max | Plus fréquentes |",
           "|---|---|---|---|---|---|---|---|---|"]
    for i in range(width):
        vals = [r[i] for r in data if i < len(r) and r[i] not in (None, "") and str(r[i]).strip()]
        nums = [n for n in (number(v) for v in vals) if n is not None]
        if vals and len(nums) >= 0.8 * len(vals):
            out.append(f"| {header[i]} | nombre | {len(nums)} | {fmt(sum(nums))} | {fmt(statistics.fmean(nums))} | "
                       f"{fmt(statistics.median(nums))} | {fmt(min(nums))} | {fmt(max(nums))} | |")
        else:
            counts = {}
            for v in vals:
                k = str(v).strip()[:40]
                counts[k] = counts.get(k, 0) + 1
            top = sorted(counts.items(), key=lambda kv: -kv[1])[:5]
            out.append(f"| {header[i]} | texte ({len(counts)} différentes) | {len(vals)} | | | | | | "
                       + ", ".join(f"{k} ({n})" for k, n in top).replace("|", "/") + " |")
    if len(rows) > MAX_ROWS:
        out.append(f"(Calcul limité aux {MAX_ROWS} premières lignes.)")
    return "\n".join(out)


def decode(raw):
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def file_profile(name, raw):
    """Résumés de tous les tableaux d'un fichier CSV/TSV/Excel, ou chaîne vide."""
    ext = Path(name).suffix.lower()
    try:
        if ext in (".csv", ".tsv"):
            text = decode(raw)
            try:
                dialect = csv.Sniffer().sniff(text[:20000], delimiters=",;\t|") if ext == ".csv" else None
                delim = dialect.delimiter if dialect else "\t"
            except csv.Error:
                delim = ";" if text[:5000].count(";") > text[:5000].count(",") else ","
            return profile(csv.reader(io.StringIO(text), delimiter=delim))
        if ext in (".xlsx", ".xlsm"):
            import openpyxl
            wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
            parts = []
            for ws in wb.worksheets:
                p = profile(ws.iter_rows(values_only=True), "feuille " + ws.title)
                if p:
                    parts.append(p)
            return "\n\n".join(parts)
    except Exception:
        return ""
    return ""
