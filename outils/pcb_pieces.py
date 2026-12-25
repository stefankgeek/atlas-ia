"""Recrée atlas/pcb/pieces.json : broches et taille des composants de l'Atelier PCB, lues dans les bibliothèques de KiCad.

À lancer avec le Python de KiCad (il contient le module pcbnew) :
    "C:\\Program Files\\KiCad\\10.0\\bin\\python.exe" outils\\pcb_pieces.py "C:\\Program Files\\KiCad\\10.0\\share\\kicad"
S'arrête si un symbole ou une empreinte n'existe plus, ou si une broche n'a pas de pastille.
"""
import json
import sys
from pathlib import Path

import pcbnew

PCB = Path(__file__).resolve().parent.parent / "Atlas_Transfert_Claude" / "atlas" / "pcb"
if len(sys.argv) > 2:
    PCB = Path(sys.argv[2])
sys.path.insert(0, str(PCB))
import pieces      # noqa: E402
import sexpr       # noqa: E402

share, out, wrong = Path(sys.argv[1]), {}, []
libraries = {}
for key, (label, symbol, footprint, *_rest) in pieces.TABLE.items():
    lib, name = symbol.split(":")
    try:
        libraries[lib] = libraries.get(lib) or sexpr.loads((share / "symbols" / (lib + ".kicad_sym")).read_text(encoding="utf-8"))
        found = sexpr.pins(sexpr.symbol(libraries[lib], lib, name))
    except (OSError, ValueError) as exc:
        wrong.append(f"{key} : {exc}")
        continue
    lib, name = footprint.split(":")
    try:
        fp = pcbnew.FootprintLoad(str(share / "footprints" / (lib + ".pretty")), name)
    except Exception:
        fp = None
    if not fp:
        wrong.append(f"{key} : empreinte {footprint} absente")
        continue
    pads = {p.GetNumber() for p in fp.Pads()}
    rows = [[n, p["name"], p["role"]] for p in found for n in pieces.numbers(p["num"])]
    lost = [r[0] for r in rows if r[0] not in pads]
    if lost:
        wrong.append(f"{key} : broches sans pastille {lost}, pastilles {sorted(pads)}")
    box = fp.GetBoundingBox(False)
    out[key] = {"pins": rows, "size": [round(pcbnew.ToMM(box.GetWidth()), 1), round(pcbnew.ToMM(box.GetHeight()), 1)]}
print("\n".join(wrong) or f"{len(out)} composants vérifiés avec KiCad {pcbnew.Version()}.")
if wrong:
    sys.exit(1)
(PCB / "pieces.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")).replace('"},"', '"},\n"').replace("]},", "]},\n") + "\n", encoding="utf-8")
