"""Vrai essai de l'Atelier PCB, avec KiCad : fabrique et simule chaque circuit modèle jusqu'au ZIP Gerber.

    python outils/pcb_essai.py <dossier de sortie> [--installer] [modèle…]
--installer : télécharge et installe KiCad d'abord (Windows, administrateur). Un modèle doit finir sans aucune erreur de KiCad.
Lancé par .github/workflows/atelier-pcb.yml sur un Windows neuf, et à la main sous Linux.
"""
import shutil
import sys
import threading
import time
import zipfile
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "Atlas_Transfert_Claude"))
from atlas.pcb import Workshop                    # noqa: E402
from atlas.pcb.modeles import MODELES             # noqa: E402


def wait(shop, limit):
    end = time.monotonic() + limit
    last = ""
    while shop.running and time.monotonic() < end:
        if shop.job["text"] != last:
            last = shop.job["text"]
            print("   ", last, flush=True)
        time.sleep(0.2)
    if shop.running:
        shop.halt()
        sys.exit("Trop long.")
    return shop.job["text"]


def main():
    out = Path(sys.argv[1]).resolve()
    data, work = out / "donnees", out / "documents"
    data.mkdir(parents=True, exist_ok=True)
    shop = Workshop(SimpleNamespace(path=data, share=SimpleNamespace(interrupt=lambda job: None), files=SimpleNamespace(work=work)))
    if "--installer" in sys.argv:
        shop.install()
        print(wait(shop, 2400))
    found = shop.kicad(fresh=True)
    print("KiCad :", found)
    if not found:
        sys.exit("KiCad est absent.")
    if "--installer" in sys.argv:
        from atlas.uninstall import kicad_uninstaller
        print("Désinstallateur :", kicad_uninstaller() or sys.exit("introuvable"))
    wrong = 0
    for key in [a for a in sys.argv[2:] if a in MODELES] or list(MODELES):
        started, ident = time.monotonic(), shop.from_model(key)["id"]
        shop.simulate(ident)
        said = wait(shop, 200)
        shop.build(ident)
        text = wait(shop, 1500)
        p = shop.get(ident)
        done = p.get("resultat")
        good = bool(done and done["gerber"] and p["simulation"] and len(done["images"]) == 6)
        wrong += not good
        print(("OK   " if good else "RATÉ ") + key, f"{time.monotonic() - started:.0f} s", said, text, done and {k: done[k] for k in ("carte", "erreurs", "images")}, flush=True)
        for a in (done or {}).get("alertes", []):
            print("      ", a)
        if done:
            copy = Path(shop.export(ident)["dossier"])
            shutil.copytree(shop.folder(ident) / "fabrication", out / key, dirs_exist_ok=True)
            if done["gerber"]:
                print("      ", [i.filename for i in zipfile.ZipFile(copy / done["gerber"]).infolist()])
    sys.exit(1 if wrong else 0)


if __name__ == "__main__":
    threading.current_thread().name = "essai"
    main()
