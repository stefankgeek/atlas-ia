"""v0.47.1 : KiCad ne se téléchargeait pas quand Windows gardait deux certificats de la même autorité.

Le cas du PC de l'auteur est refait ici : le site présente site <- intermédiaire, et le magasin du PC contient l'autorité dans sa version signée par une
autre autorité, absente. Aucun accès à Internet : le serveur tourne sur ce PC."""
import datetime
import os
import ssl
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

from atlas import tls, web, windows_setup

NOW = datetime.datetime.now(datetime.timezone.utc)
DAY = datetime.timedelta(days=1)


def certificate(name, key, issuer, issuer_key, ca=True, end=30 * DAY):
    title = lambda t: x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, t)])
    use = dict.fromkeys(("content_commitment", "key_encipherment", "data_encipherment", "key_agreement", "encipher_only", "decipher_only"), False)
    b = (x509.CertificateBuilder().subject_name(title(name)).issuer_name(title(issuer)).public_key(key.public_key())
         .serial_number(x509.random_serial_number()).not_valid_before(NOW - 60 * DAY).not_valid_after(NOW + end)
         .add_extension(x509.BasicConstraints(ca=ca, path_length=None), critical=True)
         .add_extension(x509.KeyUsage(digital_signature=True, key_cert_sign=ca, crl_sign=ca, **use), critical=True)
         .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
         .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(issuer_key.public_key()), critical=False))
    if not ca:
        b = b.add_extension(x509.SubjectAlternativeName([x509.DNSName(name)]), critical=False)
    return b.sign(issuer_key, hashes.SHA256()).public_bytes(serialization.Encoding.PEM)


class Page(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Length", "5")
        self.end_headers()
        self.wfile.write(b"KiCad")

    def log_message(self, *a):
        pass


class Quiet(HTTPServer):
    def handle_error(self, *a):
        pass                                      # une poignée de main refusée est attendue ici


class Certificates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.dir = Path(cls.tmp.name)
        old, root, middle, cls.site = (ec.generate_private_key(ec.SECP256R1()) for _ in range(4))
        cls.middle_key, cls.middle = middle, certificate("Intermediaire", middle, "Autorite", root)
        (cls.dir / "ancien.pem").write_bytes(certificate("Autorite", root, "Autorite absente", old))
        (cls.dir / "autre.pem").write_bytes(certificate("Autre", old, "Autre", old))

    def serve(self, name="localhost", end=30 * DAY):
        pem = self.dir / (self.id() + name + str(end.days) + ".pem")
        pem.write_bytes(self.site.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
                        + certificate(name, self.site, "Intermediaire", self.middle_key, ca=False, end=end) + self.middle)
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(pem)
        server = Quiet(("127.0.0.1", 0), Page)
        server.socket = ctx.wrap_socket(server.socket, server_side=True)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return f"https://localhost:{server.server_port}/"

    def store(self, name):
        """Le magasin de certificats du PC, le temps d'un essai. Un nouvel « opener » : urllib garde le sien d'un appel à l'autre."""
        env = patch.dict(os.environ, {"SSL_CERT_FILE": str(self.dir / name), "NO_PROXY": "localhost", "no_proxy": "localhost"})
        env.start()
        self.addCleanup(env.stop)
        return urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def refusal(self, opener, url):
        with self.assertRaises(urllib.error.URLError) as caught:
            opener.open(url, timeout=10)
        self.assertTrue(tls.refused(caught.exception), caught.exception)
        return caught.exception.reason.verify_code

    def test_sans_la_correction_la_panne_du_pc_est_la(self):
        self.store("ancien.pem")
        ctx = ssl.create_default_context()
        ctx.verify_flags &= ~ssl.VERIFY_X509_PARTIAL_CHAIN       # réglage de Python 3.12 ; Python 3.13 l'a déjà changé
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=ctx))
        self.assertEqual(self.refusal(opener, self.serve()), 2)  # 2 : « unable to get issuer certificate », comme dans le journal

    def test_le_telechargement_reussit(self):
        opener = self.store("ancien.pem")
        spec = {**windows_setup.INSTALLERS["kicad"], "url": self.serve()}
        with patch.dict(windows_setup.INSTALLERS, {"kicad": spec}):
            path = windows_setup.download("kicad", self.dir / "t", lambda t: None, opener=opener.open)
        self.assertEqual(path.read_bytes(), b"KiCad")

    def test_un_mauvais_site_reste_refuse(self):
        opener = self.store("ancien.pem")
        self.assertEqual(self.refusal(opener, self.serve(name="autre-site.fr")), 62)      # mauvais nom
        self.assertEqual(self.refusal(opener, self.serve(end=-DAY)), 10)                  # certificat expiré
        self.refusal(self.store("autre.pem"), self.serve())                               # autorité inconnue

    def test_message_clair_quand_le_certificat_est_refuse(self):
        opener, said = self.store("autre.pem"), []
        spec = {**windows_setup.INSTALLERS["kicad"], "url": self.serve()}
        with patch.dict(windows_setup.INSTALLERS, {"kicad": spec}):
            self.assertIsNone(windows_setup.download("kicad", self.dir / "t", said.append, opener=opener.open))
        self.assertIn("date et l'heure", said[-1])
        self.assertNotIn("SSL", said[-1])
        alone = ssl.SSLCertVerificationError(1, "refusé")
        self.assertTrue(tls.refused(alone) and tls.refused(urllib.error.URLError(alone)))
        self.assertFalse(tls.refused(urllib.error.URLError("coupure")) or tls.refused(OSError("disque plein")))

    def test_la_lecture_web_suit_la_meme_regle(self):
        ctx = web.PinnedHTTPS("exemple.fr", 443, "127.0.0.1")._context
        self.assertTrue(ctx.verify_flags & ssl.VERIFY_X509_PARTIAL_CHAIN)
        self.assertEqual((ctx.verify_mode, ctx.check_hostname), (ssl.CERT_REQUIRED, True))


if __name__ == "__main__":
    unittest.main()
