"""v0.9.1 : artefacts (aperçu HTML, SVG, Mermaid) servis isolés."""
import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas.artifacts import Artifacts, build, csp, KEEP
from atlas.server import AppServer, Handler, State


class Construction(unittest.TestCase):
    def test_types(self):
        self.assertIn("<body><p>x</p></body>", build("html", "<p>x</p>", "T", 1))
        full = "<!DOCTYPE html><html><body>ok</body></html>"
        self.assertEqual(build("html", full, "T", 1), full)
        self.assertIn("<svg", build("svg", "<svg></svg>", "T", 1))
        m = build("mermaid", "graph TD\n A-->B<script>", "T", 4242)
        self.assertIn("A--&gt;B&lt;script&gt;", m)   # texte du schéma échappé
        self.assertIn("http://127.0.0.1:4242/vendor/mermaid/mermaid.min.js", m)
        self.assertIn("securityLevel:'strict'", m)
        for bad in (("python", "x"), ("html", "  "), ("html", "x" * (2 * 1024 * 1024 + 1))):
            with self.assertRaises(ValueError):
                build(bad[0], bad[1], "", 1)

    def test_politique(self):
        p = csp(9000)
        self.assertIn("connect-src 'none'", p)
        self.assertIn("frame-ancestors 'self'", p)
        self.assertIn("form-action 'none'", p)

    def test_limite_memoire(self):
        a = Artifacts(); first = a.add("html", "<p>0</p>", "", 1)
        for i in range(KEEP):
            last = a.add("html", f"<p>{i}</p>", "", 1)
        self.assertIsNone(a.get(first)); self.assertIsNotNone(a.get(last))
        self.assertGreaterEqual(len(last), 20)


class HTTP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        with patch("atlas.ollama.hardware", return_value={"ram": 16, "gpu": [], "recommended": "qwen2.5:7b"}):
            cls.state = State(Path(cls.tmp.name))
        cls.srv = AppServer(("127.0.0.1", 0), Handler); cls.srv.state = cls.state
        cls.thread = threading.Thread(target=cls.srv.serve_forever, daemon=True); cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown(); cls.srv.server_close(); cls.thread.join(); cls.state.close(); cls.tmp.cleanup()

    def call(self, path, body=None, token=True):
        conn = http.client.HTTPConnection("127.0.0.1", self.srv.server_port, timeout=5)
        h = {"X-Local-Token": self.state.token} if token else {}
        if body is not None:
            h.update({"Content-Type": "application/json", "Origin": f"http://127.0.0.1:{self.srv.server_port}"})
        conn.request("GET" if body is None else "POST", path, body=json.dumps(body) if body is not None else None, headers=h)
        r = conn.getresponse(); out = (r.status, r.read(), dict(r.getheaders())); conn.close()
        return out

    def test_creation_et_service_isole(self):
        st, body, _ = self.call("/api/artifacts", {"kind": "html", "content": "<h1>Bonjour</h1>", "title": "Démo"})
        self.assertEqual(st, 200)
        url = json.loads(body)["url"]
        st, page, h = self.call(url, token=False)   # l'iframe ne porte pas le jeton
        self.assertEqual(st, 200)
        self.assertIn(b"<h1>Bonjour</h1>", page)
        self.assertIn("connect-src 'none'", h["Content-Security-Policy"])
        self.assertEqual(h["X-Frame-Options"], "SAMEORIGIN")
        self.assertEqual(self.call("/artifact/inconnu", token=False)[0], 404)
        # L'interface d'Atlas reste interdite en cadre ; elle peut afficher les aperçus.
        h = self.call("/", token=False)[2]
        self.assertEqual(h["X-Frame-Options"], "DENY")
        self.assertIn("frame-src 'self'", h["Content-Security-Policy"])

    def test_refus(self):
        self.assertEqual(self.call("/api/artifacts", {"kind": "exe", "content": "x"})[0], 400)
        self.assertEqual(self.call("/vendor/mermaid/mermaid.min.js", token=False)[0], 200)

    def test_iframe_sandbox(self):
        page = self.call("/", token=False)[1].decode()
        self.assertIn('id="artifact-frame"', page)
        self.assertIn('sandbox="allow-scripts allow-modals"', page)
        self.assertNotIn("allow-same-origin", page)


if __name__ == "__main__":
    unittest.main()
