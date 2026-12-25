"""Dessine le schéma KiCad (.kicad_sch) d'un circuit vérifié, avec les symboles officiels installés sur ce PC.

Chaque broche reçoit un petit fil et le nom de sa liaison : deux broches du même nom sont reliées. C'est moins joli qu'un schéma aux fils tirés à la
main, mais aucun fil ne peut en toucher un autre par erreur. ``pipeline`` relit ensuite les liaisons avec KiCad et les compare à la description.
"""
import json
import uuid
from pathlib import Path

from . import sexpr
from .circuit import net_volts, track_width
from .pieces import PIECES, numbers
from .sexpr import Q

STUB = 2.54
PAPERS = (("A4", 297, 210), ("A3", 420, 297), ("A2", 594, 420), ("A1", 841, 594))
OUT = {0: (-1, 0), 180: (1, 0), 90: (0, 1), 270: (0, -1)}             # angle de la broche -> direction vers l'extérieur, sur la feuille
LABEL = {(-1, 0): (180, "right"), (1, 0): (0, "left"), (0, 1): (270, "right"), (0, -1): (90, "left")}
GND = {(0, 1): 0, (1, 0): 90, (0, -1): 180, (-1, 0): 270}


def uid(*key):
    """Identifiants stables : refaire le même circuit redonne le même fichier."""
    return str(uuid.uuid5(uuid.NAMESPACE_OID, "atlas-pcb/" + "/".join(map(str, key))))


def snap(v, grid=2.54):
    return round(round(v / grid) * grid, 4)


class Library:
    def __init__(self, share):
        self.folder, self.files, self.symbols = Path(share) / "symbols", {}, {}

    def get(self, name):
        if name not in self.symbols:
            lib, part = name.split(":")
            if lib not in self.files:
                try:
                    self.files[lib] = sexpr.loads((self.folder / (lib + ".kicad_sym")).read_text(encoding="utf-8"))
                except OSError as exc:
                    raise ValueError(f"La bibliothèque de symboles {lib} manque dans KiCad. Réinstalle KiCad avec ses bibliothèques.") from exc
            self.symbols[name] = sexpr.symbol(self.files[lib], lib, part)
        return self.symbols[name]


def effects(size=1.27, justify=None, hide=False):
    e = ["effects", ["font", ["size", size, size]]] + ([["justify", *justify]] if justify else [])
    return e if not hide else e + [["hide", "yes"]]


class Sheet:
    def __init__(self, circuit, library, project):
        self.circuit, self.library, self.project = circuit, library, project
        self.root = uid(project, "feuille")
        self.nodes, self.used, self.flags = [], {}, 0
        self.owner = {(r, n): net for net, ends in circuit["liaisons"].items() for r, n in ends}

    # ------------------------------------------------------------------ éléments
    def wire(self, a, b, key):
        self.nodes.append(["wire", ["pts", ["xy", *map(float, a)], ["xy", *map(float, b)]], ["stroke", ["width", 0], ["type", "default"]], ["uuid", Q(uid(key, "fil"))]])

    def label(self, net, at, way, key):
        angle, side = LABEL[way]
        self.nodes.append(["global_label", Q(net), ["shape", "passive"], ["at", float(at[0]), float(at[1]), angle], effects(justify=[side]), ["uuid", Q(uid(key, "nom"))],
                           ["property", Q("Intersheetrefs"), Q("${INTERSHEET_REFS}"), ["at", 0, 0, 0], effects(hide=True)]])

    def place(self, name, ref, value, unit, at, angle=0, footprint="", power=False):
        sym = self.library.get(name)
        self.used[name] = sym
        props = []
        for p in sexpr.children(sym, "property"):
            if p[1] not in ("Reference", "Value", "Footprint", "Datasheet", "Description"):
                continue
            x, y, *_ = (float(v) for v in sexpr.child(p, "at")[1:])
            text = {"Reference": ref, "Value": value, "Footprint": footprint}.get(p[1], p[2])
            hidden = p[1] not in ("Reference", "Value") or (power and p[1] == "Reference") or (power and angle and p[1] == "Value")
            e = sexpr.child(p, "effects") or effects()
            justify = sexpr.child(e, "justify")
            turn = float(sexpr.child(p, "at")[3]) if len(sexpr.child(p, "at")) > 3 else 0.0
            props.append(["property", Q(p[1]), Q(text), ["at", at[0] + x, at[1] - y, turn], effects(justify=justify[1:] if justify else None, hide=hidden)])
        key = uid(self.project, ref, unit)
        self.nodes.append(["symbol", ["lib_id", Q(name)], ["at", float(at[0]), float(at[1]), angle], ["unit", unit], ["exclude_from_sim", "no"], ["in_bom", "no" if power else "yes"],
                           ["on_board", "yes"], ["dnp", "no"], ["uuid", Q(key)], *props,
                           *(["pin", Q(p["num"]), ["uuid", Q(uid(key, p["num"]))]] for p in sexpr.pins(sym) if p["unit"] in (0, unit)),
                           ["instances", ["project", Q(self.project), ["path", Q("/" + self.root), ["reference", Q(ref)], ["unit", unit]]]]])

    def flag(self, name, ref_letter, at, angle=0):
        self.flags += 1
        self.place(name, f"#{ref_letter}{self.flags:03d}", name.split(":")[1], 1, at, angle, power=True)

    # ------------------------------------------------------------------ mise en page
    def boxes(self):
        """Un rectangle par dessin à poser : (pièce, unité, gauche, haut, droite, bas) autour du centre du symbole."""
        order = sorted(self.circuit["composants"], key=lambda p: (not PIECES[p["type"]]["edge"], -len(PIECES[p["type"]]["pins"]), p["type"], int("".join(filter(str.isdigit, p["ref"])))))
        for part in order:
            sym = self.library.get(PIECES[part["type"]]["symbol"])
            for unit in sexpr.units(sym):
                left = top = right = bottom = 5.08
                for p in (p for p in sexpr.pins(sym) if p["unit"] in (0, unit)):
                    way = OUT[p["angle"]]
                    net = next((self.owner[part["ref"], n] for n in numbers(p["num"]) if (part["ref"], n) in self.owner), "")
                    room = STUB + (6 if net == "GND" else 5 + 1.25 * len(net) if net else 1)
                    left, right = max(left, -p["x"] + (room if way[0] < 0 else 2.54)), max(right, p["x"] + (room if way[0] > 0 else 2.54))
                    top, bottom = max(top, p["y"] + (room if way[1] < 0 else 2.54)), max(bottom, -p["y"] + (room if way[1] > 0 else 2.54))
                width = 1.3 * max(len(part["valeur"]), len(PIECES[part["type"]]["symbol"].split(":")[1]) if len(PIECES[part["type"]]["pins"]) > 8 else 0)
                yield part, unit, left, top + 2.54, max(right, 4 + width), bottom + 2.54

    def arrange(self, boxes):
        """Range les dessins ligne par ligne sur la plus petite feuille possible."""
        for paper, width, height in PAPERS:
            x, y, tall, out = 20.0, 20.0, 0.0, []
            for part, unit, left, top, right, bottom in boxes:
                if x + left + right > width - 15:
                    x, y, tall = 20.0, y + tall + 2.54, 0.0
                out.append((part, unit, snap(x + left), snap(y + top)))
                x, tall = x + left + right + 5.08, max(tall, top + bottom)
            if y + tall < height - 45 or paper == "A1":           # le cartouche occupe le bas de la feuille
                return paper, out, y + tall + 10
        raise AssertionError

    def draw(self):
        paper, spots, low = self.arrange(list(self.boxes()))
        driven, needs = set(), {"GND"}
        for part, unit, x, y in spots:
            piece = PIECES[part["type"]]
            self.place(piece["symbol"], part["ref"], part["valeur"], unit, (x, y), footprint=piece["footprint"])
            done = set()
            for p in sexpr.pins(self.library.get(piece["symbol"])):
                spot = (x + p["x"], y - p["y"])
                if p["unit"] not in (0, unit) or spot in done:
                    continue
                net = next((self.owner[part["ref"], n] for n in numbers(p["num"]) if (part["ref"], n) in self.owner), None)
                key = uid(self.project, part["ref"], p["num"])
                done.add(spot)
                if net is None:
                    if p["role"] != "no_connect":
                        self.nodes.append(["no_connect", ["at", *map(float, spot)], ["uuid", Q(uid(key, "libre"))]])
                    continue
                if p["role"] == "power_out":
                    driven.add(net)
                if p["role"] == "power_in":
                    needs.add(net)
                way = OUT[p["angle"]]
                end = (round(spot[0] + way[0] * STUB, 4), round(spot[1] + way[1] * STUB, 4))
                self.wire(spot, end, key)
                if net == "GND":
                    self.flag("power:GND", "PWR", end, GND[way])
                else:
                    self.label(net, end, way, key)
        x = 30.48
        for net in sorted(needs - driven):                                   # alimentations venues d'un connecteur : KiCad doit savoir qu'elles sont fournies
            at, below = (x, snap(low) + 2.54), (x, snap(low) + 5.08)
            self.flag("power:PWR_FLAG", "FLG", at)
            self.wire(at, below, uid(self.project, "alim", net))
            if net == "GND":
                self.flag("power:GND", "PWR", below)
            else:
                self.label(net, below, (0, 1), uid(self.project, "alim", net))
            x += 15.24
        return ["kicad_sch", ["version", 20250114], ["generator", Q("atlas_ia")], ["generator_version", Q("1.0")], ["uuid", Q(self.root)], ["paper", Q(paper)],
                ["title_block", ["title", Q(self.circuit["nom"])], ["comment", 1, Q("Schéma préparé par Atlas IA : à relire avant fabrication")]],
                ["lib_symbols", *self.used.values()], *self.nodes, ["sheet_instances", ["path", Q("/"), ["page", Q("1")]]], ["embedded_fonts", "no"]]


def paths(circuit, project):
    """Lien entre chaque empreinte de la carte et son symbole : KiCad peut ainsi comparer la carte et le schéma."""
    return {p["ref"]: "/" + uid(project, p["ref"], 1) for p in circuit["composants"]}


def power_nets(circuit):
    """Liaisons d'alimentation : pistes plus larges."""
    out = {"GND"} | {n for n in circuit["liaisons"] if net_volts(n)} | set(circuit["courants"]) | set(circuit["tensions"])
    kind = {p["ref"]: PIECES[p["type"]] for p in circuit["composants"]}
    for net, ends in circuit["liaisons"].items():
        if any(x["num"] == num and x["role"] in ("power_in", "power_out") for ref, num in ends for x in kind[ref]["pins"]):
            out.add(net)
    return sorted(out)


def widths(circuit):
    """{liaison: largeur de piste en mm}. 0,5 mm pour une alimentation, plus si un courant est annoncé."""
    return {n: round(min(5.0, max(0.5, track_width(circuit["courants"].get(n, 0)) * 1.3)), 2) for n in power_nets(circuit)}


def project_file(circuit, project):
    """Fichier .kicad_pro : règles de fabrication courantes (0,2 mm) et largeur des pistes."""
    groups = {}
    for net, width in widths(circuit).items():
        groups.setdefault(width, []).append(net)
    base = {"bus_width": 12, "clearance": 0.2, "diff_pair_gap": 0.25, "diff_pair_via_gap": 0.25, "diff_pair_width": 0.2, "line_style": 0, "microvia_diameter": 0.3, "microvia_drill": 0.1,
            "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)", "via_diameter": 0.8, "via_drill": 0.4, "wire_width": 6}
    classes = [{**base, "name": "Default", "track_width": 0.25, "priority": 2147483647}]
    patterns = []
    for i, (width, nets) in enumerate(sorted(groups.items())):
        name = f"Alimentation_{str(width).replace('.', 'v')}"
        classes.append({**base, "name": name, "track_width": width, "priority": i})
        patterns += [{"netclass": name, "pattern": n} for n in nets]
    rules = {"min_clearance": 0.2, "min_track_width": 0.2, "min_via_diameter": 0.5, "min_through_hole_diameter": 0.3, "min_copper_edge_clearance": 0.3, "min_hole_clearance": 0.25,
             "min_hole_to_hole": 0.25, "min_via_annular_width": 0.1, "solder_mask_to_copper_clearance": 0.0}
    return json.dumps({"board": {"design_settings": {"defaults": {}, "rules": rules, "rule_severities": {"footprint_symbol_field_mismatch": "ignore"}}}, "meta": {"filename": project + ".kicad_pro", "version": 3},
                       "net_settings": {"classes": classes, "meta": {"version": 4}, "netclass_assignments": None, "netclass_patterns": patterns},
                       "sheets": [[uid(project, "feuille"), "Root"]], "text_variables": {}}, indent=2, ensure_ascii=False)


def tables(circuit, version="10"):
    """Bibliothèques utilisées : le projet s'ouvre sur un KiCad jamais réglé."""
    symbols = {PIECES[p["type"]]["symbol"].split(":")[0] for p in circuit["composants"]} | {"power"}
    footprints = {PIECES[p["type"]]["footprint"].split(":")[0] for p in circuit["composants"]} | {"MountingHole"}
    row = lambda name, uri: ["lib", ["name", Q(name)], ["type", Q("KiCad")], ["uri", Q(uri)], ["options", Q("")], ["descr", Q("")]]
    return {"sym-lib-table": ["sym_lib_table", ["version", 7], *(row(n, f"${{KICAD{version}_SYMBOL_DIR}}/{n}.kicad_sym") for n in sorted(symbols))],
            "fp-lib-table": ["fp_lib_table", ["version", 7], *(row(n, f"${{KICAD{version}_FOOTPRINT_DIR}}/{n}.pretty") for n in sorted(footprints))]}


def write(circuit, share, folder, project, version="10"):
    folder = Path(folder)
    for name, table in tables(circuit, version).items():
        (folder / name).write_text(sexpr.dumps(table) + "\n", encoding="utf-8")
    sheet = Sheet(circuit, Library(share), project)
    target = folder / (project + ".kicad_sch")
    target.write_text(sexpr.dumps(sheet.draw()) + "\n", encoding="utf-8")
    (folder / (project + ".kicad_pro")).write_text(project_file(circuit, project), encoding="utf-8")
    return target
