"""Fabrique l'archive de mise à jour d'Atlas et son fichier d'empreintes.

Usage : python outils/construire_release.py [--verifier-tag v0.8.1-exp]
Résultat : dist/atlas_v<version>.zip et dist/SHA256SUMS.txt (complété par la CI avec le Setup.exe).
"""
import argparse
import hashlib
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "Atlas_Transfert_Claude"
DIST = ROOT / "dist"
EXCLUDE_DIRS = {"historique_versions", ".venv", ".venv_pipeline", ".venv_neural", "__pycache__",
                "_backups", ".git", ".pytest_cache"}
EXCLUDE_FILES = {".env", "atlas-bureau.log"}


def version():
    text = (APP / "atlas" / "__init__.py").read_text(encoding="utf-8")
    return re.search(r'__version__\s*=\s*"([^"]+)"', text).group(1)


def files():
    for p in sorted(APP.rglob("*")):
        rel = p.relative_to(APP)
        if p.is_file() and not EXCLUDE_DIRS.intersection(rel.parts) and p.name not in EXCLUDE_FILES \
                and p.suffix != ".pyc":
            yield p, rel.as_posix()


def write_sums(paths):
    lines = []
    for p in paths:
        lines.append(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}")
    (DIST / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--verifier-tag", help="Échoue si le tag ne correspond pas à atlas.__version__")
    ap.add_argument("--sommes", nargs="*", help="Recalculer SHA256SUMS.txt pour ces fichiers de dist/")
    args = ap.parse_args()
    if args.sommes is not None:
        write_sums([DIST / n for n in args.sommes])
        return 0
    v = version()
    if args.verifier_tag and args.verifier_tag.lstrip("v") != v:
        print(f"Le tag {args.verifier_tag} ne correspond pas à la version du code ({v}).")
        return 1
    DIST.mkdir(exist_ok=True)
    target = DIST / f"atlas_v{v}.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for p, rel in files():
            z.write(p, rel)
    write_sums([target])
    print(f"version={v}")
    print(f"zip={target.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
