"""Les scripts .bat ne sont pas lancés par les tests : on vérifie au moins qu'ils sont entiers."""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class BatchScriptsTests(unittest.TestCase):
    def test_every_label_called_exists(self):
        for path in sorted(ROOT.glob("*.bat")):
            text = path.read_text(encoding="utf-8", errors="replace")
            labels = {name.lower() for name in re.findall(r"(?m)^\s*:([A-Za-z_]\w*)", text)} | {"eof"}
            used = {name.lower() for name in re.findall(r"(?i)\bcall\s+:(\w+)", text)}
            used |= {name.lower() for name in re.findall(r"(?i)\bgoto\s+:?([A-Za-z_]\w*)", text)}
            with self.subTest(script=path.name):
                self.assertEqual(used - labels, set(), "étiquette appelée mais absente")

    def test_installer_keeps_its_steps(self):
        text = (ROOT / "INSTALLER.bat").read_text(encoding="utf-8", errors="replace")
        # Dans cet ordre : trouver Python, créer .venv, installer les modules, vérifier l'essentiel, puis seulement les sous-programmes.
        steps = ["call :install_python", "-m venv .venv", "pip install -r requirements.txt",
                 "-m atlas.verification", "\n:install_python"]
        places = [text.find(step) for step in steps]
        self.assertNotIn(-1, places, dict(zip(steps, places)))
        self.assertEqual(places, sorted(places))

    def test_rien_n_attend_une_touche_en_automatique(self):
        """Lancé par l'installeur (/auto), le script ne doit jamais rester bloqué sur « Appuyez sur une touche »."""
        text = (ROOT / "INSTALLER.bat").read_text(encoding="utf-8", errors="replace")
        for line in text.splitlines():
            if re.search(r"(?i)\bpause\b", line):
                self.assertIn("if not defined AUTO", line)


if __name__ == "__main__":
    unittest.main()
