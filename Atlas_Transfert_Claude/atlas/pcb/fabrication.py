"""Du circuit vérifié aux fichiers de fabrication. Chaque étape est contrôlée par KiCad ; sans contrôle réussi, pas de Gerber."""
import csv
import io
import json
import re
import shutil
import zipfile
from pathlib import Path

from . import schema, sexpr
from .circuit import neighbours, track_width
from .kicad import worker
from .pieces import PIECES

TRIES = 3
LAYERS = "F.Cu,B.Cu,F.Mask,B.Mask,F.Paste,F.SilkS,B.SilkS,Edge.Cuts"
WORDS = {
    "unconnected_items": "Deux points devraient être reliés et ne le sont pas", "clearance": "Deux conducteurs sont trop proches", "shorting_items": "Court-circuit",
    "tracks_crossing": "Deux pistes se croisent", "track_width": "Piste trop fine", "courtyards_overlap": "Deux composants se chevauchent", "copper_edge_clearance": "Cuivre trop près du bord",
    "hole_clearance": "Cuivre trop près d'un trou", "drill_out_of_range": "Trou trop petit", "hole_to_hole": "Deux trous trop proches", "starved_thermal": "Pastille de masse mal reliée au plan",
    "silk_over_copper": "Texte imprimé sur une pastille", "silk_overlap": "Textes imprimés qui se chevauchent", "silk_edge_clearance": "Texte trop près du bord",
    "pin_not_connected": "Broche reliée à rien", "pin_not_driven": "Entrée que rien ne commande", "power_pin_not_driven": "Alimentation que rien ne fournit",
    "pin_to_pin": "Deux broches incompatibles reliées", "missing_footprint": "Composant absent de la carte", "net_conflict": "La carte et le schéma ne disent pas la même chose",
    "extra_footprint": "Composant en trop sur la carte", "lib_footprint_mismatch": "Empreinte ajustée par Atlas", "isolated_copper": "Morceau de cuivre isolé",
    "text_thickness": "Texte trop fin", "text_height": "Texte trop petit", "solder_mask_bridge": "Vernis trop fin entre deux pastilles",
}
QUIET = {"lib_footprint_mismatch", "lib_footprint_issues", "lib_symbol_issues", "lib_symbol_mismatch", "footprint_link_issues", "footprint_symbol_field_mismatch"}


def violations(report):
    """Alertes d'un rapport KiCad : [{niveau, type, texte, ou}], les plus graves d'abord."""
    rows = [x for s in report.get("sheets", []) for x in s.get("violations", [])]
    for key in ("violations", "unconnected_items", "schematic_parity"):
        rows += report.get(key, [])
    out = []
    for x in rows:
        if x.get("severity") not in ("error", "warning") or x.get("type") in QUIET:
            continue
        where = " ; ".join(dict.fromkeys(re.sub(r"\s+", " ", i.get("description", ""))[:80] for i in x.get("items", [])))
        out.append({"niveau": "erreur" if x["severity"] == "error" else "remarque", "type": x["type"], "texte": WORDS.get(x["type"], x.get("description", "")[:160]), "ou": where[:240]})
    return sorted(out, key=lambda x: x["niveau"])


def read_nets(path):
    """{(repère, broche): liaison} relu dans la netlist exportée par KiCad."""
    data = sexpr.loads(Path(path).read_text(encoding="utf-8"))
    return {(str(sexpr.child(n, "ref")[1]), str(sexpr.child(n, "pin")[1])): str(sexpr.child(net, "name")[1])
            for net in sexpr.children(sexpr.child(data, "nets") or [], "net") for n in sexpr.children(net, "node")}


def crop(svg, margin=4):
    """Recadre le schéma sur son dessin : à l'écran, une feuille A4 presque vide serait illisible."""
    points = [(float(x), float(y)) for path in re.findall(r'<path[^>]*\sd="([^"]*)"', svg)
              for x, y in re.findall(r"(-?\d+\.?\d*)[ ,]\s*(-?\d+\.?\d*)", re.sub(r"A\s*[\d.]+[ ,]+[\d.]+[ ,]+[\d.-]+[ ,]+[01][ ,]+[01]", "", path))]      # sans les rayons des arcs
    if not points:
        return svg
    left, top = min(x for x, _ in points) - margin, min(y for _, y in points) - margin
    width, height = max(x for x, _ in points) + margin - left, max(y for _, y in points) + margin - top
    return re.sub(r'width="[^"]*" height="[^"]*" viewBox="[^"]*"', f'width="{width:.2f}mm" height="{height:.2f}mm" viewBox="{left:.2f} {top:.2f} {width:.2f} {height:.2f}"', svg, count=1)


def shopping(folder, name, rows):
    """Liste des composants à acheter, avec les références choisies dans le catalogue, puis celle que JLCPCB demande pour monter la carte."""
    def table(file, sep, head, lines):
        out = io.StringIO()
        sheet = csv.writer(out, delimiter=sep, lineterminator="\r\n")
        sheet.writerow(head)
        sheet.writerows(lines)
        (Path(folder) / (name + file)).write_bytes(b"\xef\xbb\xbf" + out.getvalue().encode("utf-8"))      # Excel lit alors les accents
    safe = lambda text: "'" + text if text[:1] in tuple("=+-@") else text                                  # un texte venu d'Internet n'est jamais une formule
    table("-composants.csv", ";", ["Nombre", "Composant", "Valeur", "Repères", "Empreinte KiCad", "Code JLCPCB", "Référence", "Prix unitaire (USD)"],
          [[r["nombre"], r["nom"], r["valeur"], " ".join(r["refs"]), r["empreinte"], *([r["achat"]["code"], safe(r["achat"]["nom"]), str(r["achat"]["prix"] or "").replace(".", ",")] if r.get("achat") else ["", "", ""])] for r in rows])
    chosen = [[safe(r["achat"]["nom"]), ",".join(r["refs"]), r["empreinte"], r["achat"]["code"]] for r in rows if r.get("achat")]
    if chosen:
        table("-jlcpcb.csv", ",", ["Comment", "Designator", "Footprint", "LCSC Part #"], chosen)
    else:
        (Path(folder) / (name + "-jlcpcb.csv")).unlink(missing_ok=True)


class Builder:
    def __init__(self, kicad, router, run, say):
        self.kicad, self.router, self.run, self.say = kicad, router, run, say

    def cli(self, *args, timeout=240):
        code, text = self.run([self.kicad["cli"], *args], timeout=timeout)
        return code, text

    def export(self, target, *args):
        """Export KiCad qui doit produire ``target``."""
        code, text = self.cli(*args)
        if not Path(target).exists():
            raise ValueError(f"KiCad n'a pas pu créer {Path(target).name}. (Détail : {' '.join(text.split())[-250:]})")

    # ------------------------------------------------------------------ schéma
    def draw(self, circuit, folder, name):
        self.say("Dessin du schéma…", 5)
        sheet = schema.write(circuit, self.kicad["share"], folder, name, self.kicad["version"].split(".")[0])
        self.say("KiCad contrôle le schéma…", 12)
        report = folder / "controle-schema.json"
        self.export(report, "sch", "erc", "--format", "json", "--severity-all", "-o", report, sheet)
        nets = folder / (name + ".net")
        self.export(nets, "sch", "export", "netlist", "--format", "kicadsexpr", "-o", nets, sheet)
        found, wanted = read_nets(nets), {(r, n): net for net, ends in circuit["liaisons"].items() for r, n in ends}
        if any(found.get(k) != v for k, v in wanted.items()) or any(not v.startswith("unconnected-") and k not in wanted for k, v in found.items()):
            raise ValueError("Le schéma relu par KiCad ne correspond pas à la description : Atlas s'arrête là. Signale ce problème avec le nom du circuit.")
        pdf = folder / (name + "-schema.pdf")
        self.export(pdf, "sch", "export", "pdf", "-o", pdf, sheet)
        self.export(folder / (name + ".svg"), "sch", "export", "svg", "--exclude-drawing-sheet", "--no-background-color", "-o", folder, sheet)
        (folder / "schema.svg").write_text(crop((folder / (name + ".svg")).read_text(encoding="utf-8")), encoding="utf-8")
        (folder / (name + ".svg")).unlink()
        return found, violations(json.loads(report.read_text(encoding="utf-8")))

    # ------------------------------------------------------------------ carte
    def lay(self, circuit, folder, name, nets, holes=True):
        """Place, trace et contrôle. En cas d'échec, recommence sur une carte plus grande."""
        board = folder / (name + ".kicad_pcb")
        links, by_ref = schema.paths(circuit, name), {}
        for (ref, pin), net in nets.items():
            by_ref.setdefault(ref, {})[pin] = net
        job = {"carte": str(board), "kicad": self.kicad["share"], "marge": 1.7, "trous": holes, "proches": neighbours(circuit), "composants": [
            {"ref": p["ref"], "type": p["type"], "valeur": p["valeur"], "empreinte": PIECES[p["type"]]["footprint"], "bord": PIECES[p["type"]]["edge"], "chemin": links[p["ref"]],
             "broches": by_ref.get(p["ref"], {})} for p in circuit["composants"]]}
        order, best = folder / "demande.json", None
        for turn in range(TRIES):
            again = f" (essai {turn + 1} sur {TRIES}, carte plus grande)" if turn else ""
            order.write_text(json.dumps(job), encoding="utf-8")
            self.say("Placement des composants" + again + "…", 25 + 18 * turn)
            made = worker(self.run, self.kicad, "poser", order)
            self.say("Tracé des pistes" + again + "…", 32 + 18 * turn)
            self.router.route(self.run, board.with_suffix(".dsn"), board.with_suffix(".ses"))
            made.update(worker(self.run, self.kicad, "finir", order))
            self.say("KiCad contrôle la carte…", 38 + 18 * turn)
            report = folder / "controle-carte.json"
            report.unlink(missing_ok=True)
            self.export(report, "pcb", "drc", "--format", "json", "--severity-all", "--schematic-parity", "-o", report, board)
            made["alertes"] = violations(json.loads(report.read_text(encoding="utf-8")))
            wrong = sum(a["niveau"] == "erreur" for a in made["alertes"])
            if best is None or wrong < best[0]:
                best = (wrong, made)
                shutil.copy2(board, folder / "meilleure.tmp")
                shutil.copy2(report, folder / "controle.tmp")
            if not wrong:
                break
            job["marge"] = made["marge"] * 1.35
        (folder / "meilleure.tmp").replace(board)
        (folder / "controle.tmp").replace(folder / "controle-carte.json")
        for junk in (order, board.with_suffix(".dsn"), board.with_suffix(".ses"), folder / (name + ".rules")):
            junk.unlink(missing_ok=True)
        return best[1]

    def pictures(self, folder, name):
        """Vue 3D et dessin des pistes. Une image ratée n'empêche pas la fabrication."""
        board, lost = folder / (name + ".kicad_pcb"), []
        self.say("Vue 3D de la carte…", 84)
        shots = (("carte-3d.png", ("--side", "top", "--rotate", "-35,0,20", "--zoom", "0.8", "--perspective")), ("carte-dessus.png", ("--side", "top")), ("carte-dessous.png", ("--side", "bottom")))
        for file, options in shots:
            code, _ = self.cli("pcb", "render", "-o", folder / file, "-w", "1400", "--height", "900", "--background", "transparent", "--quality", "basic", *options, board)
            if not (folder / file).is_file():
                lost.append(file)
        for file, layers in (("pistes-dessus.svg", "F.Cu,F.Mask,F.SilkS,Edge.Cuts"), ("pistes-dessous.svg", "B.Cu,B.Mask,B.SilkS,Edge.Cuts")):
            self.cli("pcb", "export", "svg", "--mode-single", "--fit-page-to-board", "--exclude-drawing-sheet", "--layers", layers, *(("--mirror",) if "dessous" in file else ()),
                     "-o", folder / file, board)
        return lost

    def gerbers(self, folder, name):
        """ZIP prêt pour un fabricant : couches, perçage, positions."""
        self.say("Fichiers Gerber…", 93)
        board, work = folder / (name + ".kicad_pcb"), folder / "gerber"
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir()
        self.export(work, "pcb", "export", "gerbers", "--layers", LAYERS, "--subtract-soldermask", "-o", str(work) + "/", board)
        self.export(work, "pcb", "export", "drill", "--format", "excellon", "--excellon-separate-th", "-o", str(work) + "/", board)
        files = sorted(p for p in work.iterdir() if p.is_file())
        kinds = {p.suffix.lower() for p in files}
        if len([p for p in files if p.suffix.lower().startswith(".g")]) < 7 or ".drl" not in kinds or any(p.stat().st_size == 0 for p in files):
            raise ValueError("L'export Gerber est incomplet : Atlas ne le propose pas.")
        target = folder / (name + "-gerber.zip")
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
            for p in files:
                z.write(p, p.name)
        shutil.rmtree(work, ignore_errors=True)
        self.cli("pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "both", "-o", folder / (name + "-positions.csv"), board)
        return target.name


def limits(circuit):
    """Courant que supporte la largeur choisie, à montrer avec la carte."""
    return [{"nom": n, "courant": a, "largeur": schema.widths(circuit)[n]} for n, a in circuit["courants"].items() if n in circuit["liaisons"] and track_width(a) > 0]
