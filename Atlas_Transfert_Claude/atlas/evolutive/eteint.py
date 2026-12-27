"""Ce que la personne a éteint ou supprimé dans « Créations d'Atlas » (v0.63.0), lu par les moteurs avant de créer quoi que ce soit.

Clés : « réseau:<matière> », « exercice:<nom> », « réglage ». Valeurs : éteint, corbeille ou effacé. Une clé absente est en service.
« effacé » reste noté : sans cette trace, Atlas recréerait aussitôt ce que la personne vient d'enlever.
"""
import json

KEY = "éteints"


def marks(store):
    return store.get_meta(KEY, {}) or {}


def off(store, key):
    return key in marks(store)


def mark(store, key, value=None):
    """Note l'état, ou l'efface avec None. En une seule écriture : le serveur et les moteurs partagent la base."""
    with store.connect() as c:
        c.execute("BEGIN IMMEDIATE")
        row = c.execute("SELECT value FROM meta WHERE key=?", (KEY,)).fetchone()
        rows = json.loads(row["value"]) if row else {}
        rows.pop(key, None)
        if value:
            rows[key] = value
        c.execute("INSERT INTO meta(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (KEY, json.dumps(rows, ensure_ascii=False)))
        c.execute("COMMIT")
