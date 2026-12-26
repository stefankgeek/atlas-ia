"""Passer d'une vraie ancienne version à celle-ci : python outils/test_depuis_ancienne.py <dossier de travail> [ancienne] [archive]

Jusqu'à la 0.41.0, Atlas lance toute la suite de tests de la nouvelle version sur le PC, puis revient en arrière au-delà
de 10 échecs. À lancer avec un Python où la dictée et le navigateur d'Atlas sont installés : le 26/12/2026, 13 échecs
propres à un tel PC ont annulé la mise à jour, et un de nos tests avait effacé l'ancienne version.

1. La nouvelle version doit être gardée. 2. Une version volontairement cassée doit laisser l'ancienne intacte.
"""
import functools
import hashlib
import json
import re
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

print = functools.partial(print, flush=True)
ROOT = Path(__file__).resolve().parent.parent
RELEASE = "https://github.com/stefankgeek/atlas-ia/releases/download/v{0}/atlas_v{0}.zip"
APPLY = ("import sys; from atlas import updater as u\n"
         "try: print('AVERTISSEMENTS', u.apply_archive(sys.argv[1], label=sys.argv[2])[1])\n"
         "except u.UpdateError as exc: sys.exit(f'ANNULÉE : {exc}')")
BROKEN = "import unittest\nclass Casse(unittest.TestCase): pass\nfor i in range(12): setattr(Casse, f'test_{i}', lambda self: self.fail('exprès'))\n"


def state(app):
    return {p.relative_to(app).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in app.rglob("*")
            if p.is_file() and "_backups" not in p.parts and "__pycache__" not in p.parts}


def main(work, old="0.41.0-exp", archive=None):
    work = Path(work).resolve()
    work.mkdir(parents=True)
    if not archive:
        subprocess.run([sys.executable, str(ROOT / "outils" / "construire_release.py")], check=True)
        version = re.search(r'__version__\s*=\s*"([^"]+)"', (ROOT / "Atlas_Transfert_Claude/atlas/__init__.py").read_text("utf-8"))[1]
        archive = ROOT / "dist" / f"atlas_v{version}.zip"
    archive = Path(archive).resolve()
    before = work / "ancienne.zip"
    urllib.request.urlretrieve(RELEASE.format(old), before)

    broken = work / "cassee.zip"      # les tests du système de mise à jour, et douze échecs
    with zipfile.ZipFile(archive) as src, zipfile.ZipFile(broken, "w", zipfile.ZIP_DEFLATED) as dst:
        for name in src.namelist():
            if not name.startswith("tests/test_") or name == "tests/test_updater.py":
                dst.writestr(name, src.read(name))
        dst.writestr("tests/test_casse.py", BROKEN)

    failed = False
    for title, package, kept in (("nouvelle version", archive, True), ("version cassée exprès", broken, False)):
        app = work / title / "Atlas IA"
        with zipfile.ZipFile(before) as z:
            z.extractall(app)
        start = state(app)
        run = subprocess.run([sys.executable, "-c", APPLY, str(package), old], cwd=app, capture_output=True, text=True, errors="replace")
        result = json.loads((app / "_backups" / "derniere-maj.json").read_text("utf-8")) if (app / "_backups" / "derniere-maj.json").exists() else {}
        now = state(app)
        if kept:
            with zipfile.ZipFile(package) as z:
                good = run.returncode == 0 and result.get("state") in ("ok", "avertissement") and now.get("atlas/__init__.py") == \
                    hashlib.sha256(z.read("atlas/__init__.py")).hexdigest()
        else:
            good = run.returncode != 0 and result.get("state") == "annulee" and now == start
        print(f"{'OK  ' if good else 'RATÉ'} {title} : {result.get('state', 'aucun résultat écrit')}, {len(now)} fichiers, avertissements {result.get('warnings')}")
        if not good or result.get("warnings"):
            print(run.stdout[-6000:], run.stderr[-3000:])
        failed |= not good
    return int(failed)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(*sys.argv[1:]))
