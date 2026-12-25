"""Fabrique la carte (.kicad_pcb). Lancé par le Python de KiCad, le seul à avoir le module pcbnew.

    python carte.py poser   demande.json     -> carte sans pistes et fichier .dsn pour le traceur
    python carte.py finir   demande.json     -> reprend les pistes (.ses), coule le plan de masse, enregistre
La dernière ligne écrite est un résultat JSON.
"""
import json
import sys
from pathlib import Path

import pcbnew

sys.path.insert(0, str(Path(__file__).resolve().parent))
import placement  # noqa: E402

MM = pcbnew.FromMM
POINT = lambda x, y: pcbnew.VECTOR2I(MM(x), MM(y))
ORIGIN = 50.0           # la carte commence à 50 mm du coin de la feuille


def drawing(board, a, b, layer=pcbnew.Edge_Cuts):
    line = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
    line.SetStart(POINT(*a))
    line.SetEnd(POINT(*b))
    line.SetLayer(layer)
    line.SetWidth(MM(0.1))
    board.Add(line)


def footprint(share, name):
    lib, part = name.split(":")
    fp = pcbnew.FootprintLoad(str(Path(share) / "footprints" / (lib + ".pretty")), part)
    if not fp:
        raise ValueError(f"L'empreinte {name} manque dans KiCad.")
    fp.SetFPID(pcbnew.LIB_ID(lib, part))
    return fp


def courtyard(fp, radio=False):
    """Encombrement : zone réservée de l'empreinte, sinon son dessin. Un module radio est coupé au ras du module, côté antenne : la zone
    interdite devant l'antenne peut dépasser de la carte."""
    boxes = [i.GetBoundingBox() for i in fp.GraphicalItems() if i.GetLayer() in (pcbnew.F_CrtYd, pcbnew.B_CrtYd)] or [fp.GetBoundingBox(False)]
    boxes += [p.GetBoundingBox() for p in fp.Pads()]
    x0, y0 = min(b.GetLeft() for b in boxes), min(b.GetTop() for b in boxes)
    x1, y1 = max(b.GetRight() for b in boxes), max(b.GetBottom() for b in boxes)
    if radio:
        y0 = min(i.GetBoundingBox().GetTop() for i in fp.GraphicalItems() if i.GetLayer() == pcbnew.F_Fab)
    return tuple(pcbnew.ToMM(v) for v in (x0, y0, x1, y1))


def put(job):
    target = Path(job["carte"])
    pcbnew.SaveBoard(str(target), pcbnew.BOARD())
    board = pcbnew.LoadBoard(str(target))                       # relit aussi le .kicad_pro voisin : règles et classes de pistes
    nets = {}
    for name in sorted({n for c in job["composants"] for n in c["broches"].values()}):
        nets[name] = pcbnew.NETINFO_ITEM(board, name)
        board.Add(nets[name])
    placed, parts = {}, []
    for c in job["composants"]:
        fp = footprint(job["kicad"], c["empreinte"])
        fp.SetReference(c["ref"])
        fp.SetValue(c["valeur"])
        fp.SetPath(pcbnew.KIID_PATH(c["chemin"]))
        for pad in fp.Pads():
            net = c["broches"].get(pad.GetNumber())
            if net:
                pad.SetNet(nets[net])
            hole = pad.GetDrillSize()
            if 0 < hole.x < MM(0.3) and pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
                pad.SetDrillSize(pcbnew.VECTOR2I(MM(0.3), MM(0.3)))     # trous de 0,2 mm sous certains modules : facturés en plus par beaucoup de fabricants
        # Les noms restent lisibles : petit texte pour les repères, valeur seulement sur la couche de fabrication.
        fp.Reference().SetTextSize(pcbnew.VECTOR2I(MM(0.9), MM(0.9)))
        fp.Reference().SetTextThickness(MM(0.15))
        board.Add(fp)
        placed[c["ref"]] = fp
        radio = c["type"].startswith("esp32")
        part = placement.Part(c["ref"], courtyard(fp, radio), [(p.GetNetname(), pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)) for p in fp.Pads()], c["bord"] or radio)
        if radio:
            part.turn(180)                                      # antenne vers le bord
        if c["type"].startswith("connecteur_"):
            part.turn(90)                                       # barrette couchée le long du bord
        parts.append(part)
    holes = bool(job.get("trous", True))
    factor = float(job["marge"])
    for attempt in range(8):
        w, h = placement.size(parts, factor, holes)
        angles = [p.angle for p in parts]
        if placement.place(parts, w, h, holes, seed=attempt + 1, near=job.get("proches", ())):
            break
        for p, a in zip(parts, angles):
            p.turn(a)
        factor *= 1.15
    else:
        raise ValueError("Atlas n'arrive pas à placer ces composants sans qu'ils se touchent.")
    for p in parts:
        fp = placed[p.ref]
        fp.SetOrientationDegrees(p.angle)
        fp.SetPosition(POINT(ORIGIN + p.x, ORIGIN + p.y))
    x0, y0, x1, y1 = ORIGIN, ORIGIN, ORIGIN + w, ORIGIN + h
    for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        drawing(board, a, b)
    if holes:
        for i, (x, y) in enumerate(((4, 4), (w - 4, 4), (4, h - 4), (w - 4, h - 4)), 1):
            hole = footprint(job["kicad"], "MountingHole:MountingHole_3.2mm_M3")
            hole.SetReference(f"FIX{i}")
            hole.Reference().SetVisible(False)
            hole.SetAttributes(hole.GetAttributes() | pcbnew.FP_BOARD_ONLY | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
            hole.SetPosition(POINT(x0 + x, y0 + y))
            board.Add(hole)
    tidy_references(placed, (x0, y0, x1, y1))
    pcbnew.SaveBoard(str(target), board)
    if not pcbnew.ExportSpecctraDSN(board, str(target.with_suffix(".dsn"))):
        raise ValueError("KiCad n'a pas pu préparer le tracé des pistes.")
    return {"largeur": w, "hauteur": h, "marge": factor}


def tidy_references(placed, edges):
    """Déplace chaque repère (R1, C2…) là où il ne recouvre ni une pastille, ni un dessin, ni un autre repère."""
    mm = lambda b: tuple(pcbnew.ToMM(v) for v in (b.GetLeft(), b.GetTop(), b.GetRight(), b.GetBottom()))
    pads = [mm(p.GetBoundingBox()) for fp in placed.values() for p in fp.Pads()]
    ink = [mm(i.GetBoundingBox()) for fp in placed.values() for i in fp.GraphicalItems() if i.GetLayer() == pcbnew.F_SilkS]
    texts = []
    for fp in placed.values():
        ref = fp.Reference()
        ref.SetTextAngleDegrees(0)
        x0, y0, x1, y1 = (pcbnew.ToMM(v) for v in (lambda b: (b.GetLeft(), b.GetTop(), b.GetRight(), b.GetBottom()))(fp.GetBoundingBox(False)))
        half_w, half_h = 0.45 * len(fp.GetReference()) + 0.15, 0.65
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        spots = [(x, y) for d in (0.2, 0.8, 1.5) for x, y in ((cx, y0 - half_h - d), (cx, y1 + half_h + d), (x0 - half_w - d, cy), (x1 + half_w + d, cy),
                                                              (x0 + half_w, y0 - half_h - d), (x1 - half_w, y0 - half_h - d), (x0 + half_w, y1 + half_h + d))] + [(cx, cy)]

        def cost(spot):
            box = (spot[0] - half_w, spot[1] - half_h, spot[0] + half_w, spot[1] + half_h)
            out = box[0] < edges[0] + 0.3 or box[1] < edges[1] + 0.3 or box[2] > edges[2] - 0.3 or box[3] > edges[3] - 0.3
            return 100 * out + 10 * sum(placement.overlap(box, b) for b in pads) + 5 * sum(placement.overlap(box, b) for b in texts) + sum(placement.overlap(box, b) > 0 for b in ink)
        best = min(spots, key=cost)
        ref.SetPosition(POINT(*best))
        texts.append((best[0] - half_w, best[1] - half_h, best[0] + half_w, best[1] + half_h))


def finish(job):
    target = Path(job["carte"])
    board = pcbnew.LoadBoard(str(target))
    if not pcbnew.ImportSpecctraSES(board, str(target.with_suffix(".ses"))):
        raise ValueError("KiCad n'a pas pu relire les pistes.")
    for t in board.GetTracks():                                  # le traceur amincit parfois l'arrivée sur une pastille
        if t.Type() == pcbnew.PCB_TRACE_T and t.GetWidth() < MM(0.2):
            t.SetWidth(MM(0.2))
    box = board.GetBoardEdgesBoundingBox()
    x0, y0, x1, y1 = (pcbnew.ToMM(v) for v in (box.GetLeft(), box.GetTop(), box.GetRight(), box.GetBottom()))
    gnd = board.FindNet("GND")
    if gnd:
        for layer in (pcbnew.F_Cu, pcbnew.B_Cu):                # plan de masse sur les deux faces
            zone = pcbnew.ZONE(board)
            zone.SetLayer(layer)
            zone.SetNet(gnd)
            outline = zone.Outline()
            outline.NewOutline()
            for x, y in ((x0 + .5, y0 + .5), (x1 - .5, y0 + .5), (x1 - .5, y1 - .5), (x0 + .5, y1 - .5)):
                outline.Append(MM(x), MM(y))
            zone.SetLocalClearance(MM(0.3))
            zone.SetMinThickness(MM(0.25))
            zone.SetThermalReliefGap(MM(0.3))
            zone.SetThermalReliefSpokeWidth(MM(0.5))
            zone.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
            board.Add(zone)
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(str(target), board)
    tracks = [t for t in board.GetTracks()]
    vias = sum(t.Type() == pcbnew.PCB_VIA_T for t in tracks)
    return {"pistes": len(tracks) - vias, "vias": vias}


if __name__ == "__main__":
    try:
        request = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
        answer = {"poser": put, "finir": finish}[sys.argv[1]](request)
    except Exception as exc:
        answer = {"erreur": str(exc) or type(exc).__name__}
    print("\n" + json.dumps(answer), flush=True)
