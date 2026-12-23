"""Liste de confiance des bibliothèques installables à la demande par le Studio.

Les paquets très utilisés sont autorisés d'office ; tout autre paquet doit être approuvé par
l'utilisateur (onglet Studio). Les sources non standard (URL, git, chemins locaux) sont refusées.
"""
import json
import re
from pathlib import Path

TRUSTED = {
    "python": set("""numpy pandas scipy matplotlib seaborn plotly scikit-learn requests httpx urllib3 certifi idna charset-normalizer
beautifulsoup4 lxml html5lib pyyaml toml tomli python-dateutil pytz tzdata arrow pendulum pydantic attrs dataclasses-json
click typer rich tqdm colorama tabulate jinja2 markupsafe flask fastapi starlette uvicorn django sqlalchemy alembic
psycopg2-binary pymysql redis pillow opencv-python-headless imageio networkx sympy statsmodels joblib openpyxl xlrd
xlsxwriter python-docx reportlab pypdf cryptography bcrypt passlib pyjwt itsdangerous six more-itertools toolz cachetools
regex chardet simplejson orjson ujson msgpack protobuf grpcio aiohttp websockets anyio sniffio pytest hypothesis faker
freezegun responses polars pyarrow duckdb shapely pyproj geopy unidecode emoji markdown mistune pygments
python-slugify validators email-validator phonenumbers babel""".split()),
    "javascript": set("""lodash underscore ramda date-fns dayjs moment luxon uuid nanoid axios node-fetch express koa fastify
body-parser cors helmet cookie-parser jsonwebtoken bcryptjs dotenv zod yup joi ajv chalk commander yargs inquirer ora
debug ws socket.io socket.io-client react react-dom vue svelte preact immer redux zustand rxjs mathjs decimal.js big.js
bignumber.js chart.js d3 three phaser pixi.js matter-js cheerio jsdom marked markdown-it highlight.js sanitize-html
validator xml2js fast-xml-parser csv-parse csv-stringify papaparse yaml js-yaml ini semver mime mime-types qs
query-string classnames clsx sharp jimp pdfkit pdf-lib exceljs xlsx better-sqlite3 sqlite3 pg mysql2 redis ioredis
mongodb mongoose knex sequelize prisma node-cron""".split()),
}
NAME = {"python": re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$"), "javascript": re.compile(r"^(@[a-z0-9~][a-z0-9._~-]*/)?[a-z0-9~][a-z0-9._~-]{0,213}$")}
MAX_PACKAGES = 40


def normalize(runtime, name):
    name = name.strip()
    return re.sub(r"[-_.]+", "-", name).lower() if runtime == "python" else name.lower()


def parse_requirements(text):
    names = []
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if line.startswith("-") or "://" in line or line.startswith((".", "/")) or " @ " in line or "@" in line.split(";")[0]:
            raise ValueError(f"Ligne refusée dans requirements.txt : « {line[:80]} » (seuls des noms de paquets PyPI sont permis).")
        m = re.match(r"^([A-Za-z0-9][A-Za-z0-9._-]*)", line)
        if not m:
            raise ValueError(f"Ligne illisible dans requirements.txt : « {line[:80]} ».")
        names.append(m.group(1))
    return names


def parse_package_json(text):
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise ValueError(f"package.json invalide : {exc}")
    if not isinstance(data, dict):
        raise ValueError("package.json invalide.")
    if data.get("scripts"):
        # Les scripts ne sont jamais lancés (npm --ignore-scripts), mais on prévient le modèle.
        pass
    names = []
    for key in ("dependencies", "devDependencies"):
        deps = data.get(key) or {}
        if not isinstance(deps, dict):
            raise ValueError(f"{key} doit être un objet.")
        for name, version in deps.items():
            v = str(version)
            if not v.strip() or re.search(r"[:/#@\\]", v) or not re.fullmatch(r"[\w.^~<>=*| -]+", v.strip()):
                raise ValueError(f"Version refusée pour {name} : « {v[:60]} » (URL, git et fichiers locaux interdits).")
            names.append(name)
    return names


class Packages:
    def __init__(self, path):
        self.path = Path(path) / "packages_approved.json"
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.approved = {k: set(map(str, data.get(k, []))) for k in TRUSTED}
        except (OSError, ValueError, AttributeError):
            self.approved = {k: set() for k in TRUSTED}

    def _save(self):
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({k: sorted(v) for k, v in self.approved.items()}, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.path)

    def status(self):
        return {k: {"trusted": sorted(TRUSTED[k]), "approved": sorted(self.approved[k])} for k in TRUSTED}

    def approve(self, runtime, names, approved=True):
        if runtime not in TRUSTED:
            raise ValueError("Langage sans bibliothèques à la demande.")
        if not isinstance(names, list) or len(names) > 200:
            raise ValueError("Liste de noms attendue (200 maximum).")
        for n in names:
            n = str(n).strip()
            if not n:
                continue
            if not NAME[runtime].fullmatch(n):
                raise ValueError(f"Nom de paquet invalide : {n[:60]}")
            (self.approved[runtime].add if approved else self.approved[runtime].discard)(normalize(runtime, n))
        self._save()
        return self.status()

    def check(self, runtime, files):
        """Renvoie (fichier de dépendances ou None, paquets refusés). Lève ValueError si le fichier est invalide."""
        if runtime == "python" and "requirements.txt" in files:
            names = parse_requirements(files["requirements.txt"])
        elif runtime == "javascript" and "package.json" in files:
            names = parse_package_json(files["package.json"])
        else:
            return None, []
        if len(names) > MAX_PACKAGES:
            raise ValueError(f"{MAX_PACKAGES} bibliothèques maximum par projet.")
        allowed = {normalize(runtime, n) for n in TRUSTED[runtime]} | self.approved[runtime]
        refused = sorted({n for n in names if normalize(runtime, n) not in allowed})
        return ("requirements.txt" if runtime == "python" else "package.json"), refused
