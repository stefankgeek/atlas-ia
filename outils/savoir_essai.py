"""Essai réel des bibliothèques du Savoir technique : python outils/savoir_essai.py [identifiant]

Télécharge une petite bibliothèque chez Kiwix, la met en pause, reprend, contrôle, cherche dedans, puis la supprime. Il faut Internet.
"""
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "Atlas_Transfert_Claude"))
from atlas.savoir.bibliotheques import Libraries


def main():
    lid = (sys.argv[1:] or ["objets"])[0]
    with tempfile.TemporaryDirectory(prefix="atlas savoir é ") as folder:
        lib = Libraries(folder)
        lib.install(lid)
        while lib.worker.is_alive() and not (lib.part(lid).is_file() and lib.part(lid).stat().st_size > 2_000_000):
            time.sleep(0.02)
        lib.pause()
        lib.worker.join(120)
        kept = lib.part(lid).stat().st_size if lib.part(lid).is_file() else 0
        print("Pause :", lib.job["text"], kept, "octets gardés")
        lib.install(lid)
        lib.worker.join(1200)
        print("Reprise :", lib.job["text"])
        assert lib.ready() == [lid], lib.job
        pages, notes = lib.search({"anglais": ["mqtt", "broker"], "français": ["PS4", "alimentation"]})
        for p in pages:
            print("  ", p["titre"], "|", p["lien"], "|", len(p["texte"]), "caractères")
        assert pages and not notes and all(p["lien"].startswith("https://") for p in pages)
        lib.delete(lid)                                       # sous Windows, un fichier resté ouvert ferait échouer cette ligne
        assert not lib.file(lid).exists()
        print("Supprimée. Tout est bon.")


if __name__ == "__main__":
    main()
