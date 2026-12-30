"""v0.70.0 : récupérer ses IA depuis un autre PC relié, par une vraie liaison chiffrée sur 127.0.0.1."""
import hashlib
import json
import os
import struct
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas.parc import copies
from tests import test_echange


def sha(data):
    return hashlib.sha256(data).hexdigest()


def card(folder, name, weights, kind="model"):
    """Range une IA comme Ollama : des fichiers nommés par leur empreinte, et une fiche."""
    blobs = folder / "blobs"
    blobs.mkdir(parents=True, exist_ok=True)
    rows = []
    for media, data in (("params", b"{}" + name.encode()), (kind, weights)):
        (blobs / ("sha256-" + sha(data))).write_bytes(data)
        rows.append({"mediaType": "application/vnd.ollama.image." + media, "digest": "sha256:" + sha(data), "size": len(data)})
    model, tag = name.split(":")
    path = folder / "manifests/registry.ollama.ai/library" / model / tag
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"schemaVersion": 2, "config": rows[0], "layers": rows[1:]}))


def gguf(extra=b""):
    def text(t):
        return struct.pack("<Q", len(t)) + t
    return b"GGUF" + struct.pack("<IQQ", 3, 0, 1) + text(b"general.architecture") + struct.pack("<I", 8) + text(b"llama") + extra


class CopiesTests(test_echange.ExchangeCase):
    def setUp(self):
        super().setUp()
        self.current = None
        self.folders = {p: Path(p.file.parent) / "ollama" for p in (self.main, self.other)}
        # Les deux Atlas vivent dans ce seul programme : chacun a son dossier d'IA, choisi par l'identité de la fonction appelée.
        for parc, folder in self.folders.items():
            engine, box = parc.state.engine, parc.copies
            engine.installed_ollama = lambda f=folder: [{"name": f"{p.parent.name}:{p.name}"} for p in sorted(f.glob("manifests/registry.ollama.ai/library/*/*")) if not p.name.startswith(".")]
            engine.installed_all = lambda e=engine: e.installed_ollama() + e.llama.items(False)
            engine.originals = types.SimpleNamespace(config=lambda f=folder: {"folder": str(f.parent / "originaux")})
            for name in ("mine", "take", "have", "install", "view", "receive", "wanted", "cancel", "finish"):
                self.bind(box, name, folder)
        for p in (patch.object(copies, "PIECE", 1000), patch.object(copies, "ollama_folder", lambda: self.current), patch.object(copies, "disk_free", lambda p: self.free)):
            p.start()
            self.addCleanup(p.stop)
        self.free = 100.0

    def bind(self, box, name, folder):
        real = getattr(box, name)

        def call(*a, **k):
            before, self.current = self.current, folder
            try:
                return real(*a, **k)
            finally:
                self.current = before
        setattr(box, name, call)

    def pass_by(self, times=1):
        for _ in range(times):
            self.other.copies.visit(self.other.lent())

    def share(self, main=True, other=True):
        self.main.post("ia-partage", {"id": self.id, "on": main})
        self.other.post("ia-partage", {"id": "chez", "on": other})
        self.pass_by(2)

    def names(self, parc):
        return {m["name"] for m in parc.state.engine.installed_all()}

    def test_rien_ne_part_sans_accord(self):
        card(self.folders[self.main], "qwen3:8b", b"a" * 2500)
        self.pass_by(2)
        self.assertEqual(self.other.get("copies", {})["liens"][0]["ia"], [])
        with self.assertRaises(ValueError):
            self.other.post("ia-prendre", {"id": "chez", "nom": "qwen3:8b"})
        with self.assertRaises(ValueError):
            self.main.copies.answer(self.id, {"action": "morceau", "id": sha(b"a" * 2500), "debut": 0})

    def test_dans_les_deux_sens(self):
        card(self.folders[self.main], "qwen3:8b", b"a" * 2500)
        card(self.folders[self.other], "gemma3:4b", b"b" * 3500)
        self.share()
        self.other.post("ia-prendre", {"id": "chez", "nom": "qwen3:8b"})
        self.main.post("ia-prendre", {"id": self.id, "nom": "gemma3:4b"})
        self.pass_by()
        for parc in (self.main, self.other):
            parc.copies.finish()
            self.assertEqual(self.names(parc), {"qwen3:8b", "gemma3:4b"})
            self.assertEqual(parc.copies.jobs, {})
        got = self.folders[self.other]
        self.assertEqual((got / "blobs" / ("sha256-" + sha(b"a" * 2500))).read_bytes(), b"a" * 2500)
        path = "manifests/registry.ollama.ai/library/qwen3/8b"
        self.assertEqual((got / path).read_text(), (self.folders[self.main] / path).read_text())

    def test_reprise_apres_coupure(self):
        data = os.urandom(5200)
        card(self.folders[self.main], "qwen3:8b", data)
        self.share()
        self.other.post("ia-prendre", {"id": "chez", "nom": "qwen3:8b"})
        asked, real = [], self.main.copies.piece

        def cut(link, ident, start):
            asked.append(start)
            if len(asked) == 4:
                raise ValueError("coupure")
            return real(link, ident, start)
        with patch.object(self.main.copies, "piece", cut):
            self.pass_by()
        again = copies.Copies(self.other)                       # Atlas redémarre : la copie est toujours là
        self.assertEqual(list(again.jobs), ["qwen3:8b"])
        self.pass_by()
        self.other.copies.finish()
        self.assertEqual((self.folders[self.other] / "blobs" / ("sha256-" + sha(data))).read_bytes(), data)

    def test_fichier_abime_refuse(self):
        card(self.folders[self.main], "qwen3:8b", b"a" * 2500)
        self.share()
        self.other.post("ia-prendre", {"id": "chez", "nom": "qwen3:8b"})
        (self.folders[self.main] / "blobs" / ("sha256-" + sha(b"a" * 2500))).write_bytes(b"x" * 2500)
        self.pass_by()
        self.other.copies.finish()
        self.assertEqual(self.names(self.other), set())
        self.assertIn("abîmé", self.other.copies.jobs["qwen3:8b"]["texte"])

    def test_fichier_deja_la_non_recopie(self):
        card(self.folders[self.main], "qwen3:8b", b"a" * 2500)
        card(self.folders[self.main], "atlas-dense:8b", b"a" * 2500)
        card(self.folders[self.other], "qwen3:8b", b"a" * 2500)
        self.share()
        self.other.post("ia-prendre", {"id": "chez", "nom": "atlas-dense:8b"})
        self.assertLess(self.other.copies.view()["copies"][0]["go"], 1)
        self.current = self.folders[self.other]
        self.assertLess(self.other.copies.missing(self.other.copies.jobs["atlas-dense:8b"]), 100, "les poids sont déjà sur ce PC")

    def test_ia_installee_jamais_remplacee(self):
        card(self.folders[self.main], "qwen3:8b", b"a" * 2500)
        card(self.folders[self.other], "qwen3:8b", b"mienne")
        self.share()
        with self.assertRaisesRegex(ValueError, "déjà installée"):
            self.other.post("ia-prendre", {"id": "chez", "nom": "qwen3:8b"})

    def test_place_et_tout_prendre(self):
        card(self.folders[self.main], "qwen3:8b", b"a" * 2500)
        card(self.folders[self.main], "gemma3:4b", b"b" * 900)
        self.share()
        self.free = 1.0
        self.assertEqual(len(self.other.post("ia-prendre", {"id": "chez", "tout": True})["refus"]), 2)
        self.free = 100.0
        self.assertEqual(self.other.post("ia-prendre", {"id": "chez", "tout": True})["refus"], [])
        self.pass_by()
        self.other.copies.finish()
        self.assertEqual(self.names(self.other), {"qwen3:8b", "gemma3:4b"})

    def test_annuler_efface_les_morceaux(self):
        card(self.folders[self.main], "qwen3:8b", b"a" * 2500)
        self.share()
        self.other.post("ia-prendre", {"id": "chez", "nom": "qwen3:8b"})
        self.pass_by()
        self.other.post("ia-annuler", {"nom": "qwen3:8b"})
        self.assertEqual(list((self.folders[self.other] / ".copies-atlas").iterdir()), [])

    def test_version_apprise_ne_part_jamais(self):
        """v0.75.0 : une IA entraînée avec les données de la personne peut répéter une discussion."""
        card(self.folders[self.main], "atlas:rev-3", b"a" * 2500)
        card(self.folders[self.main], "lora:1", b"z" * 900, kind="adapter")
        card(self.folders[self.main], "qwen3:8b", b"q" * 700)
        self.share()
        self.assertEqual([r["nom"] for r in self.other.copies.view()["liens"][0]["ia"]], ["qwen3:8b"])

    def test_pret_limite_refuse(self):
        self.main.device(self.id)["fin"] = 9e12
        with self.assertRaisesRegex(ValueError, "limité"):
            self.main.post("ia-partage", {"id": self.id, "on": True})

    def test_second_moteur(self):
        source = self.main.file.parent / "ia.gguf"
        source.write_bytes(gguf(os.urandom(3000)))
        name = self.main.state.engine.llama.add(str(source))
        self.share()
        self.other.post("ia-prendre", {"id": "chez", "nom": name})
        self.pass_by()
        self.other.copies.finish()
        self.assertEqual(self.other.copies.jobs, {})
        paths = self.other.state.engine.llama.paths(name)
        self.assertEqual(Path(paths[0]).read_bytes(), source.read_bytes())
        self.assertTrue(self.other.state.engine.llama.config()["models"][name]["mine"])

    def test_liste_malveillante(self):
        good = {"nom": "a:b", "genre": "ollama", "fiche": json.dumps({"layers": [{"digest": "sha256:" + "a" * 64, "size": 5}]}), "fichiers": [{"id": "a" * 64, "sha": "a" * 64, "taille": 5}]}
        bad = [{**good, "nom": "../../x"}, {**good, "nom": "..:b"}, {**good, "fichiers": []}, {**good, "fichiers": [{"id": "../x", "sha": "a" * 64, "taille": 5}]}, {**good, "fiche": "[]"}, {**good, "genre": "exe"}, None,
               {"nom": "llama.cpp/x/y", "genre": "llama", "fiche": {"files": [{"file": "../../boot.ini"}], "main": 0, "mmproj": -1}, "fichiers": [{"id": "a" * 64, "sha": "", "taille": 5}]}]
        self.assertEqual(list(copies.clean_offer([good, *bad])), ["a:b"])

    def test_morceau_non_demande_ignore(self):
        self.assertIsNone(self.main.copies.receive(self.id, "a" * 64, 0, b"intrus"))
        self.assertFalse((self.folders[self.main] / ".copies-atlas").exists())


if __name__ == "__main__":
    unittest.main()
