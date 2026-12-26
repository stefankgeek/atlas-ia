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
from atlas.pcb.redaction import tidy              # noqa: E402


# Ce que la simulation doit raconter : un circuit qui ne fait rien à l'écran est un défaut.
TOLD = {"clignotant": "clignote", "esp32_relais": "colle quand l'ESP32", "relais": "colle quand", "moteur": "tourne quand", "lumiere": "quand il fait sombre", "uno_moteur": "tourne quand l'Arduino Uno",
        "pico_capteurs": "s'allume quand le Pico", "pi_boutons": "s'allume quand le Raspberry Pi", "nano_sonde": "s'allume quand l'Arduino Nano"}


# Un circuit fait avec des composants qu'Atlas ne connaît pas : ils viennent des bibliothèques de KiCad, écrits comme le ferait une petite IA.
LIBRARY = {"nom": "Meteo et moteur", "composants": [
    *({"ref": r, "type": t} for r, t in (("U1", "esp32c3"), ("U2", "BME280"), ("U3", "DRV8833PW"), ("J1", "bornier_2"), ("J2", "bornier_2"), ("C1", "condensateur"), ("C2", "condensateur"), ("C3", "condensateur"))),
    {"ref": "C4", "type": "condensateur", "valeur": "2.2u"}, {"ref": "C5", "type": "condensateur", "valeur": "10n"}, {"ref": "C6", "type": "condensateur_polarise", "valeur": "10u"},
    *({"ref": f"R{i}", "type": "resistance", "valeur": v} for i, v in ((1, "4k7"), (2, "4k7"), (3, "10k")))],
    "liaisons": {"GND": ["U1.GND", "U2.GND", "U2.SDO", "U3.GND", "U3.AISEN", "U3.BISEN", "J1.2", "C1.2", "C2.2", "C3.2", "C4.2", "C6.-"],
                 "3V3": ["U1.3V3", "U2.VDD", "U2.VDDIO", "U2.CSB", "U3.VM", "U3.~{SLEEP}", "J1.1", "C1.1", "C2.1", "C3.1", "C5.1", "C6.+", "R1.1", "R2.1", "R3.1"],
                 "SDA": ["U1.IO4", "U2.SDI", "R1.2"], "SCL": ["U1.IO5", "U2.SCK", "R2.2"], "EN": ["U1.EN", "R3.2"], "MOT1": ["U3.AOUT1", "J2.1"], "MOT2": ["U3.AOUT2", "J2.2"],
                 "AV": ["U1.IO6", "U3.AIN1"], "AR": ["U1.IO7", "U3.AIN2"], "VINT": ["U3.VINT", "C4.1"], "VCP": ["U3.VCP", "C5.2"]}}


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
    print(shop.library.count(), "composants dans les bibliothèques de KiCad")
    for key in [a for a in sys.argv[2:] if a in MODELES or a == "bibliotheque"] or [*MODELES, "bibliotheque"]:
        started, ident = time.monotonic(), shop._new(tidy(LIBRARY))["id"] if key == "bibliotheque" else shop.from_model(key)["id"]
        shop.simulate(ident)
        said = wait(shop, 200)
        shop.build(ident)
        text = wait(shop, 1500)
        p = shop.get(ident)
        done = p.get("resultat")
        good = bool(done and done["gerber"] and p["simulation"] and len(done["images"]) == 6)
        story = " ".join((p["simulation"] or {}).get("resume", []))
        good = good and (key == "bibliotheque" or bool(story)) and TOLD.get(key, "") in story
        print("   ", story)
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
