"""Lecture approfondie de l'apprentissage web (v0.41.0) : un thème, un site de ta liste, et Atlas étudie les pages qui en parlent.

``learner.py`` choisit le thème et le site, puis cherche les pages de départ. Ici, chaque couple (thème, site) devient une visite, lue avec
la machinerie d'« Apprendre un site » : liens suivis sans quitter le site, page entière résumée, schémas et photos, puis fiches.

Différences avec ``site_web.SiteLearner`` :
- une page suivie depuis un lien doit parler du thème, sinon elle est écartée sans déranger l'IA ;
- chaque visite ajoute quelques pages ; la suivante continue plus loin, et n'écrit des fiches que pour les pages nouvelles ;
- un site choisi dans « Apprendre un site » passe toujours avant.
"""
import re
import time
import unicodedata
from urllib.parse import unquote, urlsplit

from .site_web import Later, SiteLearner, Trouble, bare, inside, tidy, useless

FRESH = 30 * 86400             # une page de départ plus ancienne est relue : elle a pu changer
DEPTH = 3                      # liens suivis à partir des pages trouvées
SHOWN = 12                     # visites montrées dans l'écran
OFF = 40                       # priorité des liens dont le titre ne parle pas du thème
EMPTY = {"avec", "pour", "dans", "sur", "les", "des", "une", "aux", "par", "que", "qui", "est", "and", "the", "for", "with", "from", "comment", "faire", "tout", "tous", "plus"}


def stems(text):
    """Débuts des mots, sans accent : « électronique » et « electronics » se rejoignent."""
    flat = "".join(c for c in unicodedata.normalize("NFD", str(text).lower().replace("œ", "oe")) if not unicodedata.combining(c))
    return {w[:5] for w in re.findall(r"[a-z0-9+#]{2,}", flat) if w not in EMPTY and (len(w) > 2 or w not in {"de", "du", "la", "le", "un", "et", "en", "of", "to", "in", "au", "ou", "on"})}


class TopicLearner(SiteLearner):
    FILE = "veille.json"
    KIND = "web"
    ROWS = "json_extract(data,'$.topic') IS NOT NULL"

    def __init__(self, path, memory, share):
        self.after = lambda: False             # branché par le serveur : vrai si « Apprendre un site » travaille
        super().__init__(path, memory, share)
        with memory.connect() as c:
            c.execute("CREATE INDEX IF NOT EXISTS site_pages_url ON site_pages(url)")

    # ------------------------------------------------------------------ demandes de la veille
    def ready(self):
        """Une IA locale peut lire maintenant."""
        try:
            return bool(self.allowed() and self.engine_ready())
        except Exception:
            return False

    def busy(self):
        with self.lock, self.memory.connect() as c:
            return self.running or c.execute(f"SELECT 1 FROM sites WHERE {self.ROWS} AND state IN ('en_cours','en_attente')").fetchone() is not None

    def add_visit(self, topic, domain, urls, count, images=True):
        """Prépare la lecture de ``count`` pages de plus. Renvoie le nombre de pages prévues, 0 s'il n'y a rien à lire."""
        host = bare(domain)
        starts = [u for u in urls if inside({"host": host, "scheme": "http", "prefix": ""}, u)]
        if not starts or count < 1:
            return 0
        with self.lock:
            if self.closing.is_set() or not self.allowed():
                return 0
            with self.memory.connect() as c:
                row = c.execute("SELECT * FROM sites WHERE json_extract(data,'$.topic')=? AND json_extract(data,'$.host')=?", (topic, host)).fetchone()
                total = c.execute(f"SELECT COUNT(*) FROM site_pages p JOIN sites s ON s.id=p.site WHERE p.state='lue' AND {self.ROWS.replace('data', 's.data')}").fetchone()[0]
            if total >= self.memory.max_sources:
                raise ValueError(f"{total} pages déjà gardées, la limite est atteinte. Oublie d'anciennes visites, ou branche un coffre dans « Disques & NAS ».")
            site = self._site(row) if row else None
            if site is None:
                first = urlsplit(starts[0])
                name = (first.hostname or host).lower()
                netloc = name if bare(name) == host else domain
                site = self._save_site({"url": f"{first.scheme}://{netloc}/", "state": "pause", "host": host, "netloc": netloc, "scheme": first.scheme, "prefix": "", "topic": topic, "goal": topic,
                                        "max": count, "images": images, "seconds": 0.0, "summary": "", "skills": [], "gaps": [], "error": "", "limit": False, "mapped": True,
                                        "themes": None, "sheeted": [], "step": "lecture"})
            elif site["state"] in ("en_cours", "en_attente"):
                return 0
            seeds = [u for u in dict.fromkeys(tidy(site, site["url"], x) for x in starts) if u and not useless(u)]
            old = time.time() - FRESH
            with self.memory.connect() as c:
                known = {r["url"] for u in seeds for r in c.execute("SELECT p.url FROM site_pages p WHERE p.url=? AND p.state='lue' AND p.at>?", (u, old))}
                c.executemany("UPDATE site_pages SET state='a_lire',tries=0 WHERE site=? AND url=? AND state<>'a_lire' AND at<?", [(site["id"], u, old) for u in seeds])
            self._queue(site, [(u, i - 50, 0) for i, u in enumerate(seeds) if u not in known])
            with self.memory.connect() as c:
                pages = self._count(c, "site_pages", site["id"])
            if not pages.get("a_lire"):
                return 0
            if site["state"] == "terminee":
                site["themes"] = None
            with self.memory.connect() as c:
                c.execute("UPDATE site_images SET state='a_voir' WHERE site=? AND state='echec'", (site["id"],))
            site.update(state="en_attente", error="", limit=False, images=images, max=pages.get("lue", 0) + count)
            self._save_site(site)
        return count

    def retain(self, config):
        """Réglages enregistrés : ce qui n'est plus dans la liste, ou une veille coupée, ne se lit plus."""
        keep = {(t, bare(d)) for t in config["topics"] for d in config["domains"]} if config["enabled"] and config["deep"] else set()
        with self.lock:
            with self.memory.connect() as c:
                rows = [self._site(r) for r in c.execute(f"SELECT * FROM sites WHERE {self.ROWS} AND state IN ('en_cours','en_attente')")]
            for s in rows:
                if (s["topic"], s["host"]) not in keep:
                    if self.running and s["id"] == self.current:
                        super().halt()
                    else:
                        s["state"] = "pause"
                        self._save_site(s)

    def halt(self):
        """« Arrêter » vaut pour toutes les visites, même celle qui a laissé la place à « Apprendre un site » ; un prochain cycle les reprendra."""
        with self.lock:
            if not self.closing.is_set():
                with self.memory.connect() as c:
                    c.execute(f"UPDATE sites SET state='pause' WHERE {self.ROWS} AND state IN ('en_cours','en_attente')")
            super().halt()

    # ------------------------------------------------------------------ état
    def sites(self):
        with self.memory.connect() as c:
            return [self._site(r) for r in c.execute(f"SELECT * FROM sites WHERE {self.ROWS} ORDER BY state='en_cours' DESC, state='en_attente' DESC, "
                                                     f"(SELECT MAX(at) FROM site_pages p WHERE p.site=sites.id) DESC, id DESC LIMIT {SHOWN}")]

    def view(self, site):
        return {**super().view(site), "topic": site["topic"]}

    def status(self):
        with self.memory.connect() as c:
            mine = f"site IN (SELECT id FROM sites WHERE {self.ROWS})"
            count = lambda sql: c.execute(sql).fetchone()[0]
            totals = {"visits": count(f"SELECT COUNT(*) FROM sites WHERE {self.ROWS}"), "pages": count(f"SELECT COUNT(*) FROM site_pages WHERE {mine} AND state='lue'"),
                      "pictures": count(f"SELECT COUNT(*) FROM site_images WHERE {mine} AND state='vue'"), "sheets": count(f"SELECT COUNT(*) FROM site_sheets WHERE {mine} AND last=0"),
                      "waiting": count(f"SELECT COUNT(*) FROM sites WHERE {self.ROWS} AND state IN ('en_cours','en_attente')")}
        return {**super().status(), "totals": totals, "behind": bool(self.after()), "stopping": self.running and self.cancel.is_set()}

    # ------------------------------------------------------------------ lecture
    def tick(self, now=None):
        return False if self.after() else super().tick(now)

    def _step(self):
        super()._step()
        if self.after():
            raise Later()                      # la visite reste « en cours » et reprendra ensuite

    def _nothing(self, why):
        """Rien sur ce thème dans ce site : ce n'est pas une panne."""

    def _wanted(self, site, text):
        want = stems(site["topic"]) - stems(site["host"].replace(".", " "))
        if not want or len(want) < len(stems(site["topic"])):
            return True                        # le site entier parle du thème (« Programmation Python » sur docs.python.org)
        return len(want & stems(text)) * 2 >= len(want)

    def _fits(self, site, row, title, text):
        # Une page trouvée par la recherche est gardée : elle peut parler du thème dans une autre langue.
        return row["depth"] == 0 or self._wanted(site, f"{title} {unquote(urlsplit(row['url']).path)} {text}")

    def _rank(self, url, label, row, listing, want):
        priority, depth = SiteLearner._rank(url, label, row, listing, want)
        near = self._wanted(self.site, label + " " + re.sub(r"[-_/.=&?]+", " ", unquote(urlsplit(url).path)))
        return priority + (0 if near or depth == row["depth"] else OFF), depth

    def _queue(self, site, rows):
        super()._queue(site, [r for r in rows if r[2] <= DEPTH])

    def _page(self, site, row, want):
        with self.memory.connect() as c:
            twin = c.execute("SELECT 1 FROM site_pages WHERE url=? AND site<>? AND state='lue' AND at>?", (row["url"], site["id"], time.time() - FRESH)).fetchone()
        if twin and row["redo"] != 1:
            self._mark(site, row["url"], "double", "déjà apprise pour un autre thème ou un site entier")
            return 0
        return super()._page(site, row, want)

    def _failed(self, site, row, exc):
        """Un site en panne ne bloque pas la veille : on passe au suivant, la visite reprendra à un autre cycle."""
        if self.trouble >= 2:
            raise Trouble("Le site ne répond pas : nouvel essai à un prochain cycle.")
        return super()._failed(site, row, exc)

    # ------------------------------------------------------------------ fiches
    def _plan(self, site, pages):
        fresh = [u for u in pages if u not in site["sheeted"]]
        site["themes"] = [{"title": site["topic"], "pages": fresh, "done": 0}] if fresh else []
        site["sheeted"] += fresh

    def _sheet(self, site, title, batch, data, provisional=False):
        if provisional:
            return super()._sheet(site, site["topic"], batch, data, provisional=True)
        with self.memory.connect() as c:
            n = c.execute("SELECT COUNT(*) FROM site_sheets WHERE site=? AND last=0 AND COALESCE(json_extract(data,'$.provisoire'),0)=0", (site["id"],)).fetchone()[0] + 1
        super()._sheet(site, site["topic"] + (f" ({n})" if n > 1 else ""), batch, data)

    def _conclusion(self, site, count):
        if site["themes"]:
            self._drop_sheets(site, "last=1")
            super()._conclusion(site, count)

    def _keep(self, site, title, text, data, last=0):
        super()._keep(site, f"{site['topic']}, conclusion" if last else title, text, data, last)
