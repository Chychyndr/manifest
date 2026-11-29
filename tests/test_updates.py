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


PIN1 = {"version": "v1.0.0", "commit": "a" * 40}
PIN2 = {"version": "v1.0.1", "commit": "b" * 40}
BRANCH = "chore/manifest-v1.0.1"


def git(root, *args):
    return subprocess.check_output(["git", *args], cwd=root, text=True).strip()


@unittest.skipUnless(shutil.which("git"), "Git required")
class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.project = self.root / "project"
        self.project.mkdir()
        git(self.project, "init", "-b", "main")
        git(self.project, "config", "user.name", "Fixture")
        git(self.project, "config", "user.email", "fixture@example.invalid")
        (self.project / "LICENSE").write_text("Consumer license")
        manifest.install(self.project, ["python", "go"], pin=PIN1)
        git(self.project, "add", ".")
        git(self.project, "commit", "-m", "Initial consumer")

    def test_staging_excludes_unmanaged_and_caches(self):
        manifest.install(self.project, ["python"], pin=PIN2)
        cache = self.project / ".manifest/scripts/__pycache__"
        cache.mkdir(exist_ok=True)
        (cache / "release.pyc").write_bytes(b"cache")
        (self.project / ".manifest/project-checks.json").write_text("{}")
        (self.project / ".agents/skills/custom").mkdir()
        (self.project / ".agents/skills/custom/SKILL.md").write_text("Custom")
        (self.project / "AGENTS.md").write_text("Local rules: .manifest/AGENTS.md")
        manifest.stage_update(self.project)
        staged = set(git(self.project, "diff", "--cached", "--name-only").splitlines())
        self.assertEqual(staged, {".manifest/AGENTS.md", ".manifest/state.json", ".manifest/profiles/go.json"})
        self.assertEqual((self.project / "LICENSE").read_text(), "Consumer license")

    def test_refuse_pre_staged_changes(self):
        manifest.install(self.project, None, pin=PIN2)
        (self.project / "README.md").write_text("unrelated")
        git(self.project, "add", "README.md")
        with self.assertRaisesRegex(ValueError, "Index must be clean"):
            manifest.stage_update(self.project)

    @unittest.skipUnless(shutil.which("bash") and os.name == "posix", "Bash required")
    def test_retry_after_pr_failure_and_divergent_branch(self):
        remote = self.root / "remote.git"
        git(self.root, "init", "--bare", "-b", "main", str(remote))
        git(self.project, "remote", "add", "origin", str(remote))
        git(self.project, "push", "-u", "origin", "main")
        bin_dir = self.root / "bin"
        bin_dir.mkdir()
        state = self.root / "gh.json"
        state.write_text(json.dumps({"issue": False, "pr": False, "attempts": 0, "issues": 0}))
        gh = bin_dir / "gh"
        gh.write_text(
            "#!" + sys.executable + "\n"
            "import json,os,sys\n"
            "from pathlib import Path\n"
            "p=Path(os.environ['FAKE_GH_STATE']); s=json.loads(p.read_text()); cmd=sys.argv[1:3]\n"
            "if cmd in (['auth','setup-git'],['label','create']): pass\n"
            "elif cmd==['pr','list']: print('9' if s['pr'] else '')\n"
            "elif cmd==['issue','list']: print('7' if s['issue'] else '')\n"
            "elif cmd==['issue','create']:\n"
            "    s['issue']=True; s['issues']+=1; print('https://example.invalid/issues/7')\n"
            "elif cmd==['pr','create']:\n"
            "    s['attempts']+=1; p.write_text(json.dumps(s))\n"
            "    if s['attempts']==1: sys.exit(1)\n"
            "    s['pr']=True; print('https://example.invalid/pull/9')\n"
            "else: sys.exit('Unexpected gh command: '+str(sys.argv))\n"
            "p.write_text(json.dumps(s))\n"
        )
        gh.chmod(0o755)
        env = dict(os.environ, PATH=str(bin_dir) + os.pathsep + os.environ["PATH"],
                   FAKE_GH_STATE=str(state), VERSION=PIN2["version"], COMMIT=PIN2["commit"],
                   GITHUB_REPOSITORY="fixture/consumer", BASE="main")
        def attempt(name):
            checkout = self.root / name
            git(self.root, "clone", str(remote), str(checkout))
            manifest.install(checkout, None, pin=PIN2)
            cache = checkout / ".manifest/scripts/__pycache__"
            cache.mkdir(exist_ok=True)
            (cache / "release.pyc").write_bytes(b"cache")
            return subprocess.run(["bash", str(manifest.ROOT / "scripts/update-pr.sh")],
                                  cwd=checkout, env=env, text=True, capture_output=True)
        first = attempt("first")
        self.assertNotEqual(first.returncode, 0)
        sha = git(remote, "rev-parse", BRANCH)
        self.assertFalse(json.loads(state.read_text())["pr"])
        self.assertNotIn("__pycache__", git(remote, "ls-tree", "-r", "--name-only", BRANCH))
        second = attempt("second")
        self.assertEqual(second.returncode, 0, second.stderr + second.stdout)
        self.assertEqual(git(remote, "rev-parse", BRANCH), sha)
        third = attempt("third")
        self.assertEqual(third.returncode, 0, third.stderr + third.stdout)
        self.assertIn("already exists", third.stdout)
        self.assertEqual(json.loads(state.read_text()), {"issue": True, "pr": True, "attempts": 2, "issues": 1})
        divergent = self.root / "divergent"
        git(self.root, "clone", "--branch", BRANCH, str(remote), str(divergent))
        git(divergent, "config", "user.name", "Fixture")
        git(divergent, "config", "user.email", "fixture@example.invalid")
        (divergent / "README.md").write_text("Human change")
        git(divergent, "add", "README.md")
        git(divergent, "commit", "-m", "Human change")
        git(divergent, "push", "origin", BRANCH)
        changed = git(remote, "rev-parse", BRANCH)
        fourth = attempt("fourth")
        self.assertNotEqual(fourth.returncode, 0)
        self.assertIn("differs", fourth.stderr)
        self.assertEqual(git(remote, "rev-parse", BRANCH), changed)


if __name__ == "__main__":
    unittest.main()
