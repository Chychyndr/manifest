"""Regression coverage for agent portability, diagnostics and optional originals."""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import manifest
import portable


def git(root, *args):
    return subprocess.check_output(["git", *args], cwd=root, text=True).strip()


class PortableTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.target = self.root / "project"
        self.target.mkdir()
        self.output = io.StringIO()
        redirect = contextlib.redirect_stdout(self.output)
        redirect.__enter__()
        self.addCleanup(redirect.__exit__, None, None, None)

    def test_detect_evidence_and_boundaries(self):
        (self.target / "backend").mkdir()
        (self.target / "backend/pyproject.toml").write_text('[project]\ndependencies=["django"]')
        (self.target / "backend/manage.py").touch()
        (self.target / "frontend").mkdir()
        (self.target / "frontend/package.json").write_text('{"dependencies":{"react":"*"}}')
        (self.target / "compose.yml").touch()
        (self.target / "node_modules").mkdir()
        (self.target / "node_modules/go.mod").touch()
        self.assertEqual(set(portable.detect(self.target)), {"backend", "python", "frontend", "docker"})
        self.assertIn("backend/manage.py", portable.detect(self.target)["backend"])

    def test_detect_static_and_bot(self):
        (self.target / "index.html").touch()
        (self.target / "requirements.txt").write_text("aiogram==3.0")
        self.assertEqual(set(portable.detect(self.target)), {"static-web", "python", "telegram-bot"})

    def test_detect_node_requires_web_evidence(self):
        package = self.target / "package.json"
        for data, expected in (
            ({"bin": "cli.js", "dependencies": {"commander": "*"}}, set()),
            ({"name": "library", "devDependencies": {"vitest": "*"}}, set()),
            ({"dependencies": {"express": "*"}}, {"backend"}),
            ({"dependencies": {"express": "*", "react": "*"}}, {"backend", "frontend"}),
            ({"dependencies": {"@sveltejs/kit": "*"}}, {"frontend"}),
        ):
            with self.subTest(data=data):
                package.write_text(json.dumps(data))
                self.assertEqual(set(portable.detect(self.target)), expected)
        package.write_text("{}")
        (self.target / "index.html").touch()
        self.assertEqual(set(portable.detect(self.target)), {"frontend"})

    def test_adapters_opt_in_preserve_and_remove(self):
        manifest.install(self.target, [])
        self.assertFalse((self.target / "CLAUDE.md").exists())
        manifest.install(self.target, None, agents=["all"])
        for path in portable.ADAPTERS.values():
            raw = (self.target / path).read_text()
            self.assertIn("AGENTS.md", raw)
            self.assertLess(len(raw), 500)
        self.assertEqual(manifest.install(self.target, None), [])
        manifest.check(self.target)
        manifest.install(self.target, None, agents=[])
        for path in portable.ADAPTERS.values():
            self.assertFalse((self.target / path).exists())
        self.assertTrue((self.target / "AGENTS.md").exists())

    def test_compact_install_and_verbose_plan(self):
        operations = manifest.install(self.target, ["python"], dry_run=True, agents=["all"])
        self.assertGreater(len(operations), 30)
        self.assertLess(len(self.output.getvalue()), 500)
        self.assertEqual(list(self.target.iterdir()), [])
        self.output.seek(0)
        self.output.truncate(0)
        manifest.install(self.target, ["python"], dry_run=True, agents=["all"], verbose=True)
        self.assertIn("write: CLAUDE.md", self.output.getvalue())

    def test_context_stats_reports_bytes(self):
        manifest.install(self.target, ["python"])
        cli = self.target / ".manifest/scripts/manifest.py"
        raw = subprocess.check_output([sys.executable, str(cli), "context", str(self.target), "--task", "code", "--stats"], text=True)
        stats = json.loads(raw)
        self.assertEqual(stats["files"], len(stats["paths"]))
        self.assertEqual(stats["bytes"], sum((self.target / p).stat().st_size for p in stats["paths"]))
        self.assertNotIn(".manifest/rules/releases.md", stats["paths"])

    def test_missing_selected_inventory_fails(self):
        manifest.install(self.target, [], agents=["claude"])
        path = self.target / manifest.STATE
        state = json.loads(path.read_text())
        state["files"].pop("CLAUDE.md")
        path.write_text(json.dumps(state))
        with self.assertRaisesRegex(ValueError, "Incomplete installation inventory"):
            manifest.check(self.target)

    def test_missing_core_inventory_fails_even_if_file_and_record_removed(self):
        manifest.install(self.target, [])
        path = self.target / manifest.STATE
        original = path.read_bytes()
        for rel in (
            ".manifest/rules/security.md",
            ".manifest/rules/workflow.md",
            ".manifest/rules/consumer-updates.md",
            ".manifest/scripts/release.py",
            ".manifest/templates/workflows/release.yml",
            ".manifest/licenses/upstream/caveman/NOTICE",
        ):
            with self.subTest(rel=rel):
                file = self.target / rel
                content = file.read_bytes()
                state = json.loads(original)
                state["files"].pop(rel)
                file.unlink()
                path.write_text(json.dumps(state))
                try:
                    with self.assertRaisesRegex(ValueError, "Incomplete installation inventory"):
                        manifest.check(self.target)
                finally:
                    file.write_bytes(content)
                    path.write_bytes(original)

    def test_existing_adapter_conflict_no_writes(self):
        custom = self.target / "CLAUDE.md"
        custom.write_text("Project-owned instructions")
        with self.assertRaisesRegex(ValueError, "Local changes/collisions"):
            manifest.install(self.target, [], agents=["claude"])
        self.assertEqual(custom.read_text(), "Project-owned instructions")
        self.assertFalse((self.target / ".manifest").exists())

    def test_edited_adapter_cannot_be_removed(self):
        manifest.install(self.target, [], agents=["claude"])
        custom = self.target / "CLAUDE.md"
        custom.write_text("Edited locally")
        with self.assertRaisesRegex(ValueError, "Local changes/collisions"):
            manifest.install(self.target, None, agents=[])
        self.assertEqual(custom.read_text(), "Edited locally")

    def test_legacy_state_and_context(self):
        manifest.install(self.target, ["python"])
        path = self.target / manifest.STATE
        state = json.loads(path.read_text())
        for key in ("agents", "originals"):
            state.pop(key)
        path.write_text(json.dumps(state))
        manifest.install(self.target, None)
        self.assertEqual(manifest.read_state(self.target)["profiles"], ["python"])
        cfg = manifest.config(self.target / ".manifest")
        paths = portable.context_paths(["ui", "code"], set(cfg["skills"]))
        self.assertEqual(len(paths), len(set(paths)))
        self.assertIn(".agents/skills/manifest-impeccable/SKILL.md", paths)
        design_skill = ".agents/skills/manifest-anti-ai-design/SKILL.md"
        self.assertIn(design_skill, paths)
        self.assertNotIn(design_skill, portable.context_paths(["code", "docs"], set(cfg["skills"])))
        self.assertIn("anti-ai-design", (self.target / ".manifest/AGENTS.md").read_text(encoding="utf-8"))
        manifest.check(self.target)
        self.assertNotIn(".manifest/rules/releases.md", paths)
        for rel in paths:
            self.assertTrue((self.target / rel).is_file(), rel)

    def test_doctor_is_read_only_and_detects_missing_tools(self):
        manifest.install(self.target, ["python"])
        checks = self.target / ".manifest/project-checks.json"
        checks.write_text(json.dumps({"commands": [[sys.executable, "-c", "raise SystemExit(0)"]]}))
        before = {p.relative_to(self.target): p.read_bytes() for p in self.target.rglob("*") if p.is_file()}
        self.assertTrue(manifest.doctor(self.target, "v1.1.0"))
        after = {p.relative_to(self.target): p.read_bytes() for p in self.target.rglob("*") if p.is_file()}
        self.assertEqual(before, after)
        checks.write_text(json.dumps({"commands": [["manifest-missing-tool-987654"]]}))
        self.assertFalse(manifest.doctor(self.target))
        self.assertIn("Missing configured executable", self.output.getvalue())

    def test_doctor_corrupt_state_has_no_traceback(self):
        manifest.install(self.target, [])
        path = self.target / manifest.STATE
        cli = self.target / ".manifest/scripts/manifest.py"
        for raw in ("null", "[]", "42", '"bad"', "{invalid"):
            with self.subTest(raw=raw):
                path.write_text(raw)
                result = subprocess.run([sys.executable, str(cli), "doctor", str(self.target)],
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, 1)
                self.assertIn("Integrity:", result.stdout)
                self.assertNotIn("Traceback", result.stderr)
                self.assertEqual(path.read_text(), raw)

    def test_doctor_and_run_reject_invalid_or_empty_checks(self):
        manifest.install(self.target, [])
        path = self.target / ".manifest/project-checks.json"
        for raw in ('{"commands": []}', '{}', 'null', '[]', '{invalid'):
            with self.subTest(raw=raw):
                path.write_text(raw)
                self.assertFalse(manifest.doctor(self.target))
                with self.assertRaises(ValueError):
                    manifest.run(self.target)
        path.unlink()
        self.assertTrue(manifest.doctor(self.target))
        with self.assertRaises(ValueError):
            manifest.run(self.target)

    def test_compact_success_and_bounded_failure_logs(self):
        manifest.install(self.target, [])
        checks = self.target / ".manifest/project-checks.json"
        checks.write_text(json.dumps({"commands": [[sys.executable, "-c", "print('SUCCESS_NOISE'*1000)"]]}))
        manifest.run(self.target)
        self.assertNotIn("SUCCESS_NOISE"*2, self.output.getvalue())
        self.assertIn("Passed", self.output.getvalue())
        checks.write_text(json.dumps({"commands": [[sys.executable, "-c", "print('x'*20000); print('failure-marker'); raise SystemExit(7)"]]}))
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(subprocess.CalledProcessError) as exc:
            manifest.run(self.target)
        self.assertEqual(exc.exception.returncode, 7)
        self.assertIn("failure-marker", err.getvalue())
        self.assertLess(len(err.getvalue()), 9000)
        path = Path(err.getvalue().split("full local log: ")[-1].strip())
        self.addCleanup(path.unlink, missing_ok=True)
        self.assertGreater(path.stat().st_size, 20000)

    @unittest.skipUnless(shutil.which("git"), "Git required")
    def test_stage_only_managed_adapters(self):
        git(self.target, "init", "-b", "main")
        git(self.target, "config", "user.name", "Fixture")
        git(self.target, "config", "user.email", "fixture@example.invalid")
        manifest.install(self.target, [])
        git(self.target, "add", ".")
        git(self.target, "commit", "-m", "Initial")
        manifest.install(self.target, None, agents=["copilot"])
        (self.target / ".github/other.md").write_text("Unmanaged")
        manifest.stage_update(self.target)
        staged = set(git(self.target, "diff", "--cached", "--name-only").splitlines())
        self.assertEqual(staged, {".github/copilot-instructions.md", ".manifest/state.json"})


@unittest.skipUnless(shutil.which("git"), "Git required")
class OriginalTests(unittest.TestCase):
    def test_pinned_submodule_copy_and_tamper_detection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            original = root / "original"
            original.mkdir()
            git(original, "init")
            git(original, "config", "user.name", "Fixture")
            git(original, "config", "user.email", "fixture@example.invalid")
            (original / "skills/example/references").mkdir(parents=True)
            skill = original / "skills/example/SKILL.md"
            skill.write_text("---\nname: example\n---\nRead references/example.md.\n")
            (original / "skills/example/references/example.md").write_text("Pinned reference")
            (original / "outside.md").write_text("Unrelated")
            (original / "SKILL.md").write_text("Root skill")
            (original / "references").mkdir()
            (original / "references/guide.md").write_text("Root reference")
            git(original, "add", ".")
            git(original, "commit", "-m", "Original")
            sha = git(original, "rev-parse", "HEAD")
            blob = git(original, "rev-parse", "HEAD:skills/example/SKILL.md")
            source = root / "source"
            source.mkdir()
            git(source, "init")
            git(source, "config", "user.name", "Fixture")
            git(source, "config", "user.email", "fixture@example.invalid")
            git(source, "-c", "protocol.file.allow=always", "submodule", "add", str(original), "vendor/example")
            entry = {"name": "example", "commit": sha, "path": "skills/example/SKILL.md", "blobSha": blob}
            lock = source / "skills.lock"
            alias = {"name": "root-skill", "vendor": "example", "commit": sha, "path": "SKILL.md", "blobSha": git(original, "rev-parse", "HEAD:SKILL.md"), "rootReferences": True}
            lock.write_text(json.dumps({"upstream": [entry, alias]}))
            git(source, "add", ".")
            git(source, "commit", "-m", "Pin submodule")
            portable.verify_upstream(source, ["example"], require_initialized=True)
            (source / "vendor/example/skills/example/SKILL.md").write_text("Local tamper")
            files = portable.original_files(source, ["example"])
            self.assertEqual(set(files), {".manifest/originals/example/SKILL.md", ".manifest/originals/example/references/example.md"})
            self.assertIn(b"Read references/example.md", files[".manifest/originals/example/SKILL.md"])
            root_files = portable.original_files(source, ["root-skill"])
            self.assertEqual(set(root_files), {".manifest/originals/root-skill/SKILL.md", ".manifest/originals/root-skill/references/guide.md"})
            self.assertEqual(root_files[".manifest/originals/root-skill/references/guide.md"], b"Root reference")
            entry["blobSha"] = "0" * 40
            lock.write_text(json.dumps({"upstream": [entry]}))
            with self.assertRaisesRegex(ValueError, "blob differs"):
                portable.verify_upstream(source, ["example"], require_initialized=True)


if __name__ == "__main__":
    unittest.main()
