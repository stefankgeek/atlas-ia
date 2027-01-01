"""Essaie « Mes ajouts » dans un vrai navigateur, avec une fausse IA : python outils/essai_ajouts.py

Sous Windows, Edge est pris : c'est le même moteur que la fenêtre d'Atlas. Il faut le module playwright.
Une page sans fin ne doit pas figer Atlas, un champ jamais lu doit revenir à l'IA, et le cadre ne doit rien atteindre.
"""
import os
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "Atlas_Transfert_Claude"))
from playwright.sync_api import sync_playwright  # noqa: E402

from atlas.ajouts import SAMPLE  # noqa: E402
from atlas.server import AppServer, Handler, State  # noqa: E402

LOOP = "<title>Boucle</title><script>while(true){}</script>"
ESCAPE = """async () => { const out = [];
  for (const [name, go] of [["page d'Atlas", () => parent.document.title], ["adresse locale", () => fetch("/api/plus/ajouts")], ["Internet", async () => { const i = new Image(); i.src = "https://github.com/favicon.ico"; await i.decode(); }]])
    { try { await go(); out.push(name); } catch {} }
  return out; }"""


def main():
    os.environ.setdefault("NO_PROXY", "127.0.0.1")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        state, asked = State(Path(tmp)), []
        answers = [LOOP, SAMPLE.replace('Number(document.getElementById("pas").value)', "1"), SAMPLE]
        state.share.ask = lambda job, system, user, **k: (asked.append(user), f"```html\n{answers.pop(0)}\n```")[1]
        http = AppServer(("127.0.0.1", 0), Handler)
        http.state = state
        threading.Thread(target=http.serve_forever, daemon=True).start()
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="msedge" if os.name == "nt" else "chromium")
            page, errors = browser.new_page(), []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(f"http://127.0.0.1:{http.server_port}/")
            page.wait_for_timeout(1500)
            page.evaluate("ajouts.show()")
            page.fill("#extras-goal", "Un compteur d'objets")
            page.click("#extras-form button.primary")
            slow, end = 0, time.monotonic() + 150
            while time.monotonic() < end and not any(r["state"] in ("pret", "rate") for r in state.plus.ajouts.view()["rows"]):
                begin = time.monotonic()
                page.evaluate("1")
                slow = max(slow, time.monotonic() - begin)
                page.wait_for_timeout(200)
            row = state.plus.ajouts.view()["rows"][0]
            print(f"État : {row['state']}, {row['tries']} essais. Fenêtre bloquée au plus {slow:.2f} s.")
            assert row["state"] == "pret" and row["tries"] == 3, row
            assert "ne répond plus" in asked[1] and "« pas » n'est jamais lu" in asked[2], asked[1:]
            assert slow < 3, "une page sans fin fige Atlas"
            page.locator("#extras-list button").filter(has_text="Essayer").click()
            page.click("#extra-install")
            page.locator("#extras-list button").filter(has_text="Ouvrir").click()
            frame = page.frame_locator("#extra-place iframe")
            frame.locator("#plus").click()
            frame.locator("#plus").click()
            page.wait_for_timeout(500)
            reached = next(f for f in page.frames if "/ajout/" in f.url).evaluate(ESCAPE)
            assert not reached, f"le cadre atteint : {reached}"
            page.click("#extra-dialog .close")
            page.locator("#extras-list button").filter(has_text="Ouvrir").click()
            assert frame.locator("#total").inner_text() == "Total : 2", "valeur non gardée"
            assert not errors, errors
            browser.close()
        http.shutdown()
        state.close()
    print("Mes ajouts : tout marche dans un vrai navigateur.")


if __name__ == "__main__":
    main()
