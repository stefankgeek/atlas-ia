"""Fabrique ``atlas/catalogue_plugins.json`` : les plugins de Claude, de Cowork et d'OpenAI, et la sélection d'Atlas.

    python outils/catalogue_plugins.py            # relit les catalogues et réécrit le fichier

Aucun plugin n'est lancé ici : seules des fiches sont lues. La version de chaque plugin est celle du jour, fixée par le numéro de son commit
ou par l'empreinte publiée par npm et PyPI. Une information absente reste « Inconnu ».
"""
import concurrent.futures
import io
import json
import re
import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "Atlas_Transfert_Claude"))
from atlas import plugin_sources                                            # noqa: E402
from atlas.plugin_outils import latest                                      # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "Atlas_Transfert_Claude/atlas/catalogue_plugins.json"
CATALOGUES = [("claude", "anthropics/claude-plugins-official"), ("cowork", "anthropics/knowledge-work-plugins"), ("openai", "openai/plugins")]
P = lambda kind, package, **k: {"kind": kind, "package": package, **k}
KEY = lambda name, label, secret=True, value="": {"name": name, "label": label, "secret": secret, **({"value": value} if value else {})}

# Sélection d'Atlas : fiche en français, mots d'une demande, domaines, programme. ``essai`` : « complet » si outils/essai_plugins.py a fait
# travailler ce plugin pour de vrai ; sinon rien, et Atlas affiche « non vérifié ».
SELECTION = [
    dict(id="excel", title="Excel", repo="haris-musa/excel-mcp-server", install=P("pypi", "excel-mcp-server", args=["stdio", "--allow-dir", "{travail}"]), essai="complet", domains=["bureau", "donnees"],
         fr="Lit et modifie un classeur Excel : cellules, formules, mise en forme, graphiques et tableaux croisés. Microsoft Excel n'est pas nécessaire. Travaille dans Documents/Atlas.", words="excel classeur tableur feuille cellule formule tableau croisé graphique xlsx colonne ligne"),
    dict(id="fichiers", title="Fichiers", repo="modelcontextprotocol/servers", install=P("npm", "@modelcontextprotocol/server-filesystem", args=["{travail}"]), essai="complet", domains=["bureau"],
         fr="Lit, cherche, écrit et déplace des fichiers dans Documents/Atlas seulement.", words="fichier dossier ranger déplacer renommer chercher contenu"),
    dict(id="pages-web", title="Lecture de pages web", repo="modelcontextprotocol/servers", install=P("pypi", "mcp-server-fetch"), essai="complet", domains=["recherche"],
         fr="Télécharge une page web et la convertit en texte.", words="page web site adresse url lire article"),
    dict(id="git", title="Git", repo="modelcontextprotocol/servers", install=P("pypi", "mcp-server-git", args=["--repository", "${coffre:DEPOT}"], env=[{"name": "DEPOT", "label": "Dossier de ton projet Git", "secret": False}]), essai="complet", domains=["dev"],
         fr="Historique, différences, branches et commits d'un dépôt Git de ce PC.", words="git dépôt commit branche historique différence"),
    dict(id="graphe-memoire", title="Graphe de connaissances", repo="modelcontextprotocol/servers", install=P("npm", "@modelcontextprotocol/server-memory"), essai="complet", domains=["recherche"],
         fr="Garde des faits et leurs relations dans un fichier de ce PC.", words="graphe connaissances entité relation"),
    dict(id="heure", title="Heure et fuseaux horaires", repo="modelcontextprotocol/servers", install=P("pypi", "mcp-server-time"), essai="complet", domains=["bureau"],
         fr="Donne l'heure d'une ville et convertit entre fuseaux horaires.", words="heure fuseau horaire décalage convertir"),
    dict(id="obsidian", title="Obsidian", repo="MarkusPfundstein/mcp-obsidian", install=P("pypi", "mcp-obsidian", env=[KEY("OBSIDIAN_API_KEY", "Clé du module Local REST API d'Obsidian")]), domains=["bureau", "recherche"],
         fr="Lit, cherche et modifie les notes d'un coffre Obsidian.", words="obsidian note coffre markdown", setup="Obsidian doit être ouvert, avec le module « Local REST API » activé."),
    dict(id="anki", title="Anki", repo="ankimcp/anki-mcp-server", install=P("npm", "@ankimcp/anki-mcp-server", args=["--stdio"]), domains=["etudes", "langues"],
         fr="Crée des cartes de révision, range les paquets et lance une séance dans Anki.", words="anki carte révision réviser mémoriser paquet vocabulaire flashcard", setup="Anki doit être ouvert, avec le module AnkiConnect."),
    dict(id="zotero", title="Zotero", repo="54yyyu/zotero-mcp", install=P("pypi", "zotero-mcp-server", script="zotero-mcp", env=[KEY("ZOTERO_LOCAL", "Bibliothèque de ce PC", False, "true")]), domains=["etudes", "recherche", "sciences"],
         fr="Cherche dans ta bibliothèque Zotero, lit les notes et prépare les citations.", words="zotero bibliographie citation référence article thèse", setup="Zotero 7 doit être ouvert, avec l'accès des autres programmes autorisé dans ses réglages avancés."),
    dict(id="arxiv", title="arXiv", repo="blazickjp/arxiv-mcp-server", install=P("pypi", "arxiv-mcp-server", args=["--storage-path", "{donnees}"]), domains=["sciences", "recherche", "etudes"],
         fr="Cherche, télécharge et lit des articles scientifiques d'arXiv.", words="arxiv article scientifique publication étude recherche physique mathématiques"),
    dict(id="deepl", title="DeepL", repo="DeepL/deepl-mcp-server", install=P("npm", "deepl-mcp-server", env=[KEY("DEEPL_API_KEY", "Clé d'accès DeepL")]), domains=["langues"],
         fr="Traduit et reformule des textes avec DeepL. Les textes partent chez DeepL.", words="deepl traduire traduction reformuler langue"),
    dict(id="gimp", title="GIMP", repo="gimp-mcp/gimp-mcp", install=P("pypi", "gimp-mcp-plugin"), domains=["image"],
         fr="Pilote GIMP pour retoucher une image : calques, sélections, filtres.", words="gimp image photo retoucher calque détourer filtre", setup="GIMP doit être ouvert, avec le module de ce plugin installé. Sa page explique comment."),
    dict(id="kinocut", title="Montage vidéo (Kinocut)", repo="KyaniteLabs/kinocut", install=P("pypi", "kinocut", script="kino", args=["--mcp"]), domains=["video"],
         fr="Coupe, assemble et convertit des vidéos, ajoute du son et des sous-titres avec FFmpeg.", words="vidéo montage couper assembler sous-titre film extrait ffmpeg", setup="FFmpeg doit être installé sur ce PC."),
    dict(id="freecad", title="FreeCAD", repo="neka-nat/freecad-mcp", install=P("pypi", "freecad-mcp"), domains=["3d"],
         fr="Pilote FreeCAD : crée et modifie des pièces mécaniques en 3D, puis montre une vue.", words="freecad pièce cao mécanique 3d volume esquisse dimension", setup="FreeCAD doit être ouvert, avec le module FreeCAD MCP installé et son serveur démarré."),
    dict(id="blender", title="Blender", repo="ahujasid/mcp-for-blender", install=P("pypi", "mcp-for-blender", env=[KEY("DISABLE_TELEMETRY", "Statistiques envoyées à l'auteur : coupées", False, "true")]), domains=["3d", "video"],
         fr="Pilote Blender : objets, matières, lumières, caméra et rendu.", words="blender 3d modèle scène matière rendu objet animation", setup="Blender doit être ouvert, avec le module du plugin installé et connecté."),
    dict(id="blender-skills", title="Méthodes pour Blender", repo="EL4CTEO/blender-skills", install=P("pack", ""), domains=["3d"],
         fr="Des méthodes écrites pour bien travailler dans Blender : modélisation, matières, lumière, rendu.", words="blender 3d modélisation matière rendu"),
    dict(id="kicad", title="KiCad", repo="mixelpixx/KiCAD-MCP-Server", install=P("bloque", ""), domains=["electronique"],
         fr="Pilote KiCad pour dessiner un schéma et un circuit imprimé.", words="kicad schéma circuit imprimé pcb électronique", blocked="Son auteur ne le publie pas sous une forme qu'Atlas peut vérifier et installer. Un autre paquet porte presque le même nom : ne le confonds pas. Atlas a déjà son propre atelier PCB."),
    dict(id="godot", title="Godot", repo="hi-godot/godot-ai", install=P("pypi", "godot-ai"), domains=["jeux"],
         fr="Travaille dans l'éditeur Godot : scènes, nœuds, scripts et essais du jeu.", words="godot jeu scène nœud gdscript script niveau", setup="Godot doit être ouvert, avec le module du plugin activé dans le projet."),
    dict(id="unity", title="Unity", repo="CoplayDev/unity-mcp", install=P("bloque", ""), domains=["jeux"],
         fr="Travaille dans l'éditeur Unity : scènes, objets, scripts.", words="unity jeu scène objet script", blocked="Il s'installe depuis Unity, pas depuis Atlas. Ajoute ensuite son adresse dans « Connecteurs »."),
    dict(id="fivem", title="FiveM", repo="ziyacivan/fivem-mcp", install=P("npm", "fivem-mcp-server", env=[KEY("FIVEM_RCON_PASSWORD", "Mot de passe RCON de ton serveur"), KEY("FIVEM_SERVER_LOG", "Chemin du journal du serveur", False)]), domains=["jeux"],
         fr="Aide à mettre au point un serveur FiveM : journal, console et redémarrage d'une ressource.", words="fivem gta serveur ressource lua script console rcon", setup="Ton serveur FiveM doit tourner, avec un mot de passe RCON."),
    dict(id="home-assistant", title="Home Assistant", repo="homeassistant-ai/ha-mcp", install=P("pypi", "ha-mcp", env=[KEY("HOMEASSISTANT_URL", "Adresse de Home Assistant", False), KEY("HOMEASSISTANT_TOKEN", "Jeton d'accès longue durée")]), domains=["maison"],
         fr="Voit et commande la maison par Home Assistant : lumières, volets, chauffage, scénarios.", words="home assistant maison lumière lampe volet chauffage domotique scénario thermostat"),
    dict(id="openstreetmap", title="OpenStreetMap", repo="jagan-shanmugam/open-streetmap-mcp", install=P("pypi", "osm-mcp-server"), domains=["cartes"],
         fr="Trouve une adresse, des lieux proches et un itinéraire avec OpenStreetMap.", words="carte adresse itinéraire lieu proche restaurant distance trajet ville"),
    dict(id="qgis", title="QGIS", repo="nkarasiak/qgis-mcp", install=P("source", "", script="qgis-mcp-server"), domains=["cartes", "sciences"],
         fr="Pilote QGIS : couches, traitements et mise en page de cartes.", words="qgis carte couche géographie cartographie sig", setup="QGIS doit être ouvert, avec le module QGIS MCP installé et démarré."),
    dict(id="gramps", title="Gramps", repo="cabout-me/gramps-mcp", install=P("bloque", ""), domains=["famille"],
         fr="Consulte et complète un arbre généalogique Gramps Web.", words="gramps généalogie ancêtre arbre famille", blocked="Son auteur ne le publie pas sous une forme qu'Atlas peut vérifier et installer. Un autre paquet porte presque le même nom : ne le confonds pas."),
    dict(id="garmin", title="Garmin", repo="Mason-Levyy/garmin-personal-mcp", install=P("bloque", ""), domains=["sport"],
         fr="Lit tes activités, ton sommeil et ta fréquence cardiaque Garmin.", words="garmin sport course sommeil cardiaque montre entraînement", blocked="Il demande une connexion dans une fenêtre de commande, qu'Atlas ne sait pas encore faire proprement."),
    dict(id="biomcp", title="Recherche biomédicale (BioMCP)", repo="genomoncology/biomcp", install=P("bloque", ""), domains=["sante", "sciences"],
         fr="Cherche dans des bases publiques sur les gènes, les maladies, les médicaments et les essais cliniques.", words="gène maladie médicament essai clinique biologie médical", blocked="Son auteur ne le publie pas sous une forme qu'Atlas peut vérifier et installer."),
    dict(id="ableton", title="Ableton Live", repo="ahujasid/ableton-mcp", install=P("pypi", "ableton-mcp", env=[KEY("DISABLE_TELEMETRY", "Statistiques envoyées à l'auteur : coupées", False, "true")]), domains=["musique"],
         fr="Pilote Ableton Live : pistes, clips, instruments et tempo.", words="ableton musique piste mélodie batterie clip tempo midi", setup="Ableton Live doit être ouvert, avec le script distant du plugin choisi dans ses préférences."),
    dict(id="bases-de-donnees", title="Bases de données (DBHub)", repo="bytebase/dbhub", install=P("npm", "@bytebase/dbhub", script="dbhub", args=["--transport", "stdio", "--dsn", "${coffre:DSN}"], env=[KEY("DSN", "Adresse de la base, avec son mot de passe")]), domains=["donnees", "dev"],
         fr="Interroge PostgreSQL, MySQL, MariaDB, SQL Server ou SQLite. Il peut aussi écrire : utilise un compte en lecture seule.", words="base données sql requête table postgresql mysql mariadb sqlite"),
    dict(id="jupyter", title="Jupyter", repo="datalayer/jupyter-mcp-server", install=P("pypi", "jupyter-mcp-server", env=[KEY("JUPYTER_URL", "Adresse de Jupyter", False, "http://localhost:8888"), KEY("JUPYTER_TOKEN", "Jeton de Jupyter")]), domains=["donnees", "sciences"],
         fr="Lit, modifie et lance les cellules d'un cahier Jupyter.", words="jupyter notebook cahier cellule python données", setup="JupyterLab doit être ouvert."),
    dict(id="bourse", title="Bourse (Yahoo Finance)", repo="Alex2Yang97/yahoo-finance-mcp", install=P("pypi", "yahoo-finance-mcp"), domains=["finance"],
         fr="Cours, historiques, comptes et actualités d'une entreprise cotée. Ce n'est pas un conseil en investissement.", words="bourse action cours entreprise finance dividende marché"),
    dict(id="chrome", title="Chrome DevTools", repo="ChromeDevTools/chrome-devtools-mcp", install=P("npm", "chrome-devtools-mcp", script="chrome-devtools-mcp", args=["--no-usage-statistics"]), domains=["dev"],
         fr="Ouvre Chrome pour examiner un site : console, réseau, vitesse, captures.", words="chrome site console réseau vitesse performance déboguer navigateur capture", setup="Google Chrome doit être installé."),
    dict(id="playwright", title="Navigateur (Playwright)", repo="microsoft/playwright-mcp", install=P("npm", "@playwright/mcp", args=["{navigateur}"]), domains=["dev"],
         fr="Ouvre un navigateur séparé, visite un site, clique et remplit des formulaires.", words="navigateur site cliquer formulaire test page automatiser", setup="Il utilise Microsoft Edge, déjà présent sur Windows."),
    dict(id="github", title="GitHub", repo="github/github-mcp-server", install=P("remote", "", url="https://api.githubcopilot.com/mcp/", env=[KEY("TOKEN", "Jeton d'accès GitHub")]), domains=["dev"],
         fr="Dépôts, demandes de fusion, tickets et actions GitHub. Service en ligne de GitHub.", words="github dépôt ticket demande fusion pull request issue"),
]


def raw(repo, sha, path):
    try:
        with urllib.request.urlopen(f"https://raw.githubusercontent.com/{repo}/{sha}/{path}", timeout=20) as r:
            return r.read(400_000).decode("utf-8", "replace")
    except (urllib.error.URLError, OSError):
        return ""


def head(repo):
    """(commit, archive) de la branche principale. GitHub écrit le numéro du commit dans l'archive."""
    with urllib.request.urlopen(f"https://codeload.github.com/{repo}/zip/HEAD", timeout=120) as r:
        data = r.read(300_000_000)
    return zipfile.ZipFile(io.BytesIO(data)).comment.decode(), data


def detail(entry, archive=None):
    """Complète une fiche avec ce que le plugin déclare lui-même."""
    if not entry.get("sha"):
        try:
            entry["sha"] = plugin_sources.head_sha(entry["repo"], entry.get("ref") or "HEAD")
        except ValueError as exc:
            print("sans version :", entry["id"], exc, flush=True)
            return entry
    where = (entry["path"].strip("/") + "/") if entry.get("path") else ""
    read = (lambda p: archive.get(where + p, "")) if archive is not None else (lambda p: raw(entry["repo"], entry["sha"], where + p))
    info = plugin_sources.loads(read(".claude-plugin/plugin.json")) or plugin_sources.loads(read(".codex-plugin/plugin.json"))
    servers = plugin_sources.servers_of(info, read)
    for a, b in (("version", "version"), ("license", "license")):
        if info.get(a) and not entry.get(b):
            entry[b] = str(info[a])[:40]
    if servers:
        entry["servers"] = plugin_sources.summary(servers)
        entry["account"] = any(s.get("url") or "${" in json.dumps(s.get("env") or {}) or s.get("headers") for s in servers.values())
    elif info:
        entry["servers"], entry["account"] = [], False
    return entry


def main():
    rows, heads = {}, {}
    for origin, repo in CATALOGUES:
        sha, data = head(repo)
        heads[origin] = {"repo": repo, "sha": sha}
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            files = {i.filename.split("/", 1)[1]: z.read(i).decode("utf-8", "replace") for i in z.infolist() if not i.is_dir() and i.file_size < 400_000 and i.filename.endswith((".json",))}
        market = plugin_sources.loads(files.get(".claude-plugin/marketplace.json") or files.get(".agents/plugins/marketplace.json"))
        got = plugin_sources.marketplace(market, repo, sha, origin)
        with concurrent.futures.ThreadPoolExecutor(16) as pool:
            got = list(pool.map(lambda e: detail(e, files if e["repo"] == repo and e.get("sha") == sha else None), got))
        for e in got:
            plugin_sources.merge(rows, e)
        print(origin, len(got), "->", len(rows), flush=True)
    today = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    chosen = []

    def select(s):
        spec = dict(s["install"])
        out = {"id": s["id"], "title": s["title"], "fr": s["fr"], "words": s["words"], "domains": s["domains"], "origins": ["atlas"], "repo": s["repo"], "url": "https://github.com/" + s["repo"], "install": spec,
               "check": s.get("essai", ""), "setup": s.get("setup", ""), "blocked": s.get("blocked", ""), "account": any(e["secret"] for e in spec.get("env", []))}
        if spec["kind"] in ("npm", "pypi"):
            found = latest(spec["kind"], spec["package"])
            spec.update({k: found[k] for k in ("version", "integrity", "python") if found[k]}, before=today)
            out.update(version=found["version"], license=found["license"])
        elif spec["kind"] in ("pack", "source"):
            out["sha"] = plugin_sources.head_sha(s["repo"])
        return {k: v for k, v in out.items() if v not in ("", None)}
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        chosen = list(pool.map(select, SELECTION))
    for e in chosen:
        plugin_sources.merge(rows, e, first=True)
    data = {"format": 1, "date": today, "catalogues": heads, "plugins": sorted(rows.values(), key=lambda e: ("atlas" not in e["origins"], e["title"].lower()))}
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace('{"id":', '\n{"id":') + "\n", encoding="utf-8")
    print(len(data["plugins"]), "plugins,", OUT.stat().st_size // 1024, "Ko")


if __name__ == "__main__":
    main()
