import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import manifest


class ManifestTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.output = contextlib.redirect_stdout(io.StringIO())
        self.output.__enter__()
        self.addCleanup(self.output.__exit__, None, None, None)

    def test_source(self):
        manifest.validate()

    def test_license_and_upstream_notices(self):
        project_license = self.root / "LICENSE"
        project_license.write_text("Project-owned license")
        manifest.install(self.root, [])
        self.assertEqual(project_license.read_text(), "Project-owned license")
        self.assertEqual((self.root / ".manifest/LICENSE").read_bytes(), (manifest.ROOT / "LICENSE").read_bytes())
        lock = json.loads((manifest.ROOT / "skills.lock").read_text())
        for upstream in lock["upstream"]:
            for notice in upstream["notices"]:
                rel = notice["path"]
                self.assertEqual((self.root / ".manifest" / rel).read_bytes(), (manifest.ROOT / rel).read_bytes())
        manifest.check(self.root)
        (self.root / ".manifest/LICENSE").unlink()
        with self.assertRaises(ValueError):
            manifest.check(self.root)

    def test_dry_run(self):
        self.assertTrue(manifest.install(self.root, ["python"], True))
        self.assertEqual(list(self.root.iterdir()), [])

    def test_install_idempotent_and_check(self):
        manifest.install(self.root, ["python", "go", "python"])
        manifest.check(self.root)
        self.assertEqual(manifest.install(self.root, ["go", "python"]), [])
        self.assertEqual(manifest.read_state(self.root)["profiles"], ["go", "python"])

    def test_generated_root_agents_are_editable(self):
        manifest.install(self.root, [])
        path = self.root / "AGENTS.md"
        path.write_text(path.read_text() + "\nLocal project rule\n", encoding="utf-8")
        manifest.install(self.root, ["go"])
        manifest.check(self.root)
        self.assertIn("Local project rule", path.read_text())

    def test_cross_platform_line_endings(self):
        manifest.install(self.root, [])
        path = self.root / ".manifest/rules/workflow.md"
        path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
        manifest.check(self.root)

    def test_profile_removal(self):
        manifest.install(self.root, ["python", "go"])
        manifest.install(self.root, ["python"])
        self.assertFalse((self.root / ".manifest/profiles/go.json").exists())
        manifest.check(self.root)

    def test_unknown_profile(self):
        with self.assertRaises(ValueError):
            manifest.install(self.root, ["unknown"])
        self.assertEqual(list(self.root.iterdir()), [])

    def test_preserve_root_agents(self):
        path = self.root / "AGENTS.md"
        path.write_text("Project rules", encoding="utf-8")
        manifest.install(self.root, [])
        self.assertEqual(path.read_text(), "Project rules")
        with self.assertRaises(ValueError):
            manifest.check(self.root)
        path.write_text("Project rules\n.manifest/AGENTS.md", encoding="utf-8")
        manifest.check(self.root)

    def test_collision_preflight(self):
        path = self.root / ".manifest/rules/workflow.md"
        path.parent.mkdir(parents=True)
        path.write_text("local", encoding="utf-8")
        with self.assertRaises(ValueError):
            manifest.install(self.root, [])
        self.assertFalse((self.root / "AGENTS.md").exists())
        self.assertEqual(path.read_text(), "local")

    def test_modified_managed_file(self):
        manifest.install(self.root, ["python"])
        path = self.root / ".manifest/profiles/python.json"
        path.write_text("local", encoding="utf-8")
        with self.assertRaises(ValueError):
            manifest.check(self.root)
        with self.assertRaises(ValueError):
            manifest.install(self.root, [])
        self.assertEqual(path.read_text(), "local")

    def test_missing_managed_file(self):
        manifest.install(self.root, [])
        (self.root / ".manifest/AGENTS.md").unlink()
        with self.assertRaises(ValueError):
            manifest.check(self.root)
        manifest.install(self.root, [])
        manifest.check(self.root)

    def test_symlink_and_traversal(self):
        with self.assertRaises(ValueError):
            manifest.target_path(self.root, "../escape")
        try:
            (self.root / ".manifest").symlink_to(self.root.parent, target_is_directory=True)
        except OSError:
            self.skipTest("Symlinks unavailable")
        with self.assertRaises(ValueError):
            manifest.install(self.root, [])

    def test_explicit_run(self):
        manifest.install(self.root, [])
        with self.assertRaises(ValueError):
            manifest.run(self.root)
        path = self.root / ".manifest/project-checks.json"
        path.write_text(json.dumps({"commands": [[sys.executable, "-c", "assert 2+2 == 4"]]}))
        manifest.run(self.root)

    def test_invalid_commands(self):
        for value in ("echo hi", [[]], [[""]], [42]):
            with self.assertRaises(ValueError):
                manifest.commands(value)


if __name__ == "__main__":
    unittest.main()
