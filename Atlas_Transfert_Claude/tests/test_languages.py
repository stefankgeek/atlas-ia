import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas.packages import Packages, parse_requirements, parse_package_json
from atlas.sandbox import RUNTIMES, DEPS, command, python_args
from atlas.studio import Studio


class PackageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = Packages(Path(self.tmp.name))

    def tearDown(self):
        self.tmp.cleanup()

    def test_parse(self):
        self.assertEqual(parse_requirements("numpy==2.1\n# c\nRequests[socks]>=2\n"), ["numpy", "Requests"])
        for bad in ("-e .", "git+https://x/y", "pkg @ https://x", "./local"):
            with self.assertRaises(ValueError):
                parse_requirements(bad)
        self.assertEqual(parse_package_json('{"dependencies":{"lodash":"^4.17.21"},"devDependencies":{"x":"1.0.0-beta.1"}}'), ["lodash", "x"])
        for bad in ('{"dependencies":{"a":"github:u/r"}}', '{"dependencies":{"a":"file:../a"}}', '{"dependencies":{"a":"https://x"}}'):
            with self.assertRaises(ValueError):
                parse_package_json(bad)

    def test_check_and_approve(self):
        files = {"requirements.txt": "numpy\nrich-click==1\n"}
        self.assertEqual(self.p.check("python", files), ("requirements.txt", ["rich-click"]))
        self.p.approve("python", ["Rich_Click"])
        self.assertEqual(Packages(Path(self.tmp.name)).check("python", files), ("requirements.txt", []))
        self.assertEqual(self.p.check("python", {"solution.py": ""}), (None, []))
        with self.assertRaises(ValueError):
            self.p.approve("python", ["bad name!"])
        with self.assertRaises(ValueError):
            self.p.approve("rust", ["serde"])


class RuntimeTests(unittest.TestCase):
    def test_new_runtimes(self):
        for k in ("typescript", "dart", "swift", "bash", "perl", "julia", "elixir", "r", "haskell"):
            self.assertIn(k, RUNTIMES)
            v = RUNTIMES[k]
            self.assertTrue(v["source"] and v["test"] and v["contract"] and v["image"])
        self.assertEqual(len(RUNTIMES), 18)

    def test_command_security_and_env(self):
        with tempfile.TemporaryDirectory() as d:
            args = command("docker", "julia", d, "n")
            for flag in ("--network=none", "--read-only", "--cap-drop=ALL", "--user=65534:65534"):
                self.assertIn(flag, args)
            self.assertIn("JULIA_DEPOT_PATH=/tmp/julia:", args)
            deps = Path(d) / "deps"
            deps.mkdir()
            args = command("docker", "python", d, "n", deps=deps)
            self.assertIn("PYTHONPATH=/deps", args)
            self.assertTrue(any("target=/deps,readonly" in a for a in args))
            self.assertIn("-s", args)
            self.assertNotIn("-I", args)
            self.assertIn("-I", command("docker", "python", d, "n"))
        self.assertEqual(python_args("ruby", ["-I"], "x"), ["-I"])
        self.assertEqual(set(DEPS), {"python", "javascript"})


class StudioLibraryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.studio = Studio(Path(self.tmp.name), None, None, None)
        self.r = {"id": "a" * 32, "runtime": "python", "events": []}
        (self.studio.root / self.r["id"]).mkdir()
        self.studio._event = lambda r, m: r["events"].append(m)

    def tearDown(self):
        self.tmp.cleanup()

    def test_refused_package_is_feedback(self):
        deps, out = self.studio._prepare_libraries(self.r, self.tmp.name, {"requirements.txt": "inconnu-xyz\n"})
        self.assertIsNone(deps)
        self.assertFalse(out["passed"])
        self.assertIn("inconnu-xyz", out["log"])
        self.assertEqual(self.r["pending_packages"], ["inconnu-xyz"])

    def test_install_once(self):
        with patch("atlas.studio.install_deps", return_value={"ok": True, "seconds": 1, "log": ""}) as inst:
            deps, out = self.studio._prepare_libraries(self.r, self.tmp.name, {"requirements.txt": "numpy\n"})
            self.assertIsNone(out)
            self.assertTrue((deps / ".atlas_ok").exists())
            self.studio._prepare_libraries(self.r, self.tmp.name, {"requirements.txt": "numpy\n"})
            self.assertEqual(inst.call_count, 1)

    def test_no_dependency_file(self):
        self.assertEqual(self.studio._prepare_libraries(self.r, self.tmp.name, {"solution.py": "x"}), (None, None))
