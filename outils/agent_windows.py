"""Vérifie sur un vrai Windows ce que les tests ordinaires ne voient pas : coffre DPAPI, notification, menu Démarrer et Edge."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "Atlas_Transfert_Claude"))
from atlas import avis, pc
from atlas.coffre import Safe
from atlas.navigateur import Browser


class Run:
    def check(self):
        pass


failed = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "ÉCHEC ") + name, detail)
    if not ok:
        failed.append(name)


with tempfile.TemporaryDirectory() as t:
    s = Safe(t)
    s.set("essai", {"token": "très-secret"})
    raw = (Path(t) / "coffre.bin").read_bytes()
    check("coffre", Safe(t).get("essai") == {"token": "très-secret"} and b"secret" not in raw)
check("notification", avis.windows("Atlas", "Essai d'une notification : l'accent et « les guillemets »", wait=True))
apps = pc.installed()
check("menu Démarrer", len(apps) > 3, str([a["name"] for a in apps][:8]))
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
    b = Browser(t, Run(), [])
    try:
        text = b.goto("https://example.com/")
        check("Edge", "Example Domain" in text, text[:200].replace("\n", " | "))
    finally:
        b.close()
sys.exit(1 if failed else 0)
