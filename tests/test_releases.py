import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import manifest
import release

PIN1 = {"version": "v0.1.0", "commit": "a" * 40}
PIN2 = {"version": "v1.0.0", "commit": "b" * 40}


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        output = contextlib.redirect_stdout(io.StringIO())
        output.__enter__()
        self.addCleanup(output.__exit__, None, None, None)

    def test_semver(self):
        self.assertGreater(release.version("v1.10.0"), release.version("v1.9.9"))
        for bad in ("1.0.0", "v01.0.0", "v1.0", "v1.0.0-rc.1", "v1.0.0\n"):
            with self.assertRaises(ValueError):
                release.version(bad)

    def test_changelog_prepare_and_notes(self):
        path = self.root / "CHANGELOG.md"
        path.write_text("# Changelog\n\n## [Unreleased]\n\n- Added useful thing.\n")
        release.prepare(path, "v0.1.0", "2026-11-29")
        self.assertEqual(release.notes(path, "v0.1.0"), "- Added useful thing.")
        with self.assertRaises(ValueError):
            release.prepare(path, "v0.1.0", "2026-11-29")
        with self.assertRaises(ValueError):
            release.notes(path, "v1.0.0")

    def test_changelog_order_and_empty(self):
        for text in ("## [Unreleased]\n## [v1.0.0]\n", "## [Unreleased]\n## [v1.0.0]\na\n## [v2.0.0]\nb"):
            with self.assertRaises(ValueError):
                release.sections(text)

    def test_verified_tag_and_clean_checkout(self):
        def git(*args):
            return release.git(self.root, *args)
        git("init")
        git("config", "user.name", "Fixture")
        git("config", "user.email", "fixture@example.invalid")
        path = self.root / "README.md"
        path.write_text("fixture")
        git("add", "README.md")
        git("commit", "-m", "fixture")
        git("tag", "v0.1.0")
        sha = git("rev-parse", "HEAD")
        self.assertEqual(release.verified_pin(self.root, "v0.1.0", sha)["commit"], sha)
        with self.assertRaises(ValueError):
            release.verified_pin(self.root, "v0.1.0", "0" * 40)
        path.write_text("changed")
        with self.assertRaises(ValueError):
            release.verified_pin(self.root, "v0.1.0", sha)

    def test_pin_upgrade_rollback_and_preserve_profiles(self):
        manifest.install(self.root, ["python", "backend"], pin=PIN1)
        self.assertTrue(release.available(self.root / manifest.STATE, "v1.0.0"))
        manifest.install(self.root, None, pin=PIN2)
        self.assertEqual(manifest.read_state(self.root)["profiles"], ["backend", "python"])
        self.assertEqual(manifest.read_state(self.root)["release"], PIN2)
        self.assertFalse(release.available(self.root / manifest.STATE, "v1.0.0"))
        with self.assertRaises(ValueError):
            manifest.install(self.root, None, pin=PIN1)
        with self.assertRaises(ValueError):
            manifest.install(self.root, None)
        with self.assertRaises(ValueError):
            manifest.install(self.root, None, pin={"version": "v1.0.0", "commit": "c" * 40})
        manifest.install(self.root, None, pin=PIN1, allow_downgrade=True)
        manifest.check(self.root)
        self.assertEqual(manifest.read_state(self.root)["release"], PIN1)

    def test_legacy_install_migration(self):
        manifest.install(self.root, ["go"])
        path = self.root / manifest.STATE
        state = json.loads(path.read_text())
        del state["release"]
        path.write_text(json.dumps(state))
        manifest.install(self.root, None, pin=PIN1)
        manifest.check(self.root)
        self.assertEqual(manifest.read_state(self.root)["profiles"], ["go"])


class FreshProjectSmokeTests(unittest.TestCase):
    def test_fresh_consumers(self):
        fixtures = [
            ("python", ["python"], "app.py", "assert 2 + 2 == 4\n", [sys.executable, "app.py"]),
            ("web", ["static-web"], "index.html", "<!doctype html><html lang='en'><title>Demo</title><h1>Demo</h1></html>", [sys.executable, "-c", "from pathlib import Path; assert '<h1>Demo</h1>' in Path('index.html').read_text()"]),
            ("backend", ["python", "backend", "docker"], "app.py", "import sqlite3\nc=sqlite3.connect(':memory:')\nassert c.execute('select 1').fetchone()==(1,)\n", [sys.executable, "app.py"]),
        ]
        for name, profiles, filename, content, command in fixtures:
            with self.subTest(project=name), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                (root / filename).write_text(content, encoding="utf-8")
                manifest.install(root, profiles, pin=PIN1)
                path = root / ".manifest/project-checks.json"
                path.write_text(json.dumps({"commands": [command]}))
                agents = root / "AGENTS.md"
                agents.write_text(agents.read_text() + "\nLocal rule.\n")
                cli = root / ".manifest/scripts/manifest.py"
                subprocess.run([sys.executable, str(cli), "check", str(root)], check=True)
                subprocess.run([sys.executable, str(cli), "run", str(root)], check=True)
                manifest.install(root, None, pin=PIN2)
                manifest.install(root, None, pin=PIN1, allow_downgrade=True)
                manifest.check(root)
                self.assertEqual((root / filename).read_text(), content)
                self.assertIn("Local rule.", agents.read_text())
                self.assertEqual(json.loads(path.read_text())["commands"], [command])


if __name__ == "__main__":
    unittest.main()
