"""Essai réel des plugins marqués « vérifié » dans le catalogue : python outils/essai_plugins.py [nom ...]

Chaque plugin est installé par Atlas dans un dossier temporaire (téléchargement, empreinte, programme isolé), allumé, puis un de
ses outils fait un vrai travail, relu par l'essai. Il faut Internet. Échoue si un seul plugin échoue.
Un plugin ne peut porter la marque « vérifié » que s'il est essayé ici.
"""
import json
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "Atlas_Transfert_Claude"))
from atlas.mcp import Connectors  # noqa: E402
from atlas.memory import Memory  # noqa: E402
from atlas.plugins import Plugins  # noqa: E402
from atlas.skills import Library  # noqa: E402

WORDS = "essai-atlas-79"


def holds(data, value):
    """Vrai si ``value`` est une des valeurs du résultat, où qu'elle soit rangée."""
    if isinstance(data, (dict, list)):
        return any(holds(x, value) for x in (data.values() if isinstance(data, dict) else data))
    return data == value and not isinstance(data, bool)


def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        home, work = Path(tmp).resolve() / "données d'Atlas", Path(tmp).resolve() / "mes fichiers"
        home.mkdir()
        work.mkdir()
        repo = work / "depot"
        repo.mkdir()
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        (repo / f"{WORDS}.txt").write_text("bonjour", encoding="utf-8")
        connectors = Connectors(home, work=work)
        p = Plugins(home, connectors, Library(home), Memory(home / "atlas.db"), work=work)
        table, book = str(work / "note.txt"), str(work / "ventes.xlsx")

        def call(sid, tool, args):
            r = connectors.call(sid, tool, args)
            if r.get("error"):
                raise RuntimeError(f"{tool} : {r['text'][:600]}")
            return r["text"]

        def excel(sid):
            call(sid, "create_workbook", {"path": book, "sheets": ["Ventes"]})
            call(sid, "write_range", {"path": book, "sheet": "Ventes", "at": "A1", "rows": [[2], [3], ["=SUM(A1:A2)"]]})
            assert Path(book).is_file()
            text = call(sid, "read_range", {"path": book, "sheet": "Ventes", "range": "A3"})
            print("  A3 :", text[:300], flush=True)
            return holds(json.loads(text), 5)

        def files(sid):
            call(sid, "write_file", {"path": table, "content": WORDS})
            return Path(table).read_text(encoding="utf-8") == WORDS

        def graph(sid):
            call(sid, "create_entities", {"entities": [{"name": WORDS, "entityType": "essai", "observations": ["un"]}]})
            return WORDS in call(sid, "read_graph", {})
        trials = {"excel": excel, "fichiers": files, "graphe-memoire": graph,
                  "git": lambda sid: WORDS in call(sid, "git_status", {"repo_path": str(repo)}),
                  "heure": lambda sid: "Asia/Tokyo" in call(sid, "get_current_time", {"timezone": "Asia/Tokyo"}),
                  "pages-web": lambda sid: "Example Domain" in call(sid, "fetch", {"url": "https://example.com"})}
        marked = {i for i, e in p.rows().items() if e.get("check") == "complet"}
        failed = [f"{i} (marqué « vérifié » sans essai)" for i in marked - set(trials)]
        for ident in sys.argv[1:] or sorted(marked & set(trials)):
            at = time.time()
            try:
                p.install(ident, on=False)
                p.thread.join(420)
                if p.job["active"] or p.job["error"]:
                    raise RuntimeError(p.job["error"] or "Installation trop longue.")
                if p.missing(ident):
                    p.set_keys(ident, {"DEPOT": str(repo)})
                p.enable(ident, True)
                item = p.data["items"][ident]
                sid = item["connectors"][0]
                if not trials[ident](sid):
                    raise RuntimeError("Le résultat relu n'est pas celui attendu.")
                connectors.stop(sid)
                p.remove(ident)
                if Path(item["dir"]).exists():
                    raise RuntimeError("Le dossier du plugin est resté après « Retirer ».")
                print(f"Réussi  {ident} {item['version']}, {time.time() - at:.0f} s", flush=True)
            except Exception as e:  # noqa: BLE001 : on continue pour tout montrer
                failed.append(ident)
                print(f"ÉCHEC   {ident} : {e}", flush=True)
                traceback.print_exc()
                try:
                    print("  outils :", [(t["name"], (t.get("inputSchema") or {}).get("properties", {}).keys()) for t in connectors.known(ident)][:40], flush=True)
                except Exception:  # noqa: BLE001
                    pass
        p.close()
        connectors.close()
        if failed:
            sys.exit("Échec : " + ", ".join(failed))


if __name__ == "__main__":
    main()
