"""Dependency-free manifest installer and integrity checker."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path, PurePosixPath

sys.dont_write_bytecode = True
from release import validate_pin, verified_pin, version
import portable

ROOT = Path(__file__).resolve().parents[1]
STATE = ".manifest/state.json"
CORE_FILES = ("LICENSE", "manifest.toml", "skills.lock", "scripts/manifest.py", "scripts/release.py", "scripts/update-pr.sh", "scripts/portable.py")
CORE_RULES = {"workflow", "context", "agents", "dependencies", "consumer-updates", "upstream-skills"}
CORE_TEMPLATES = (
    "AGENTS.md", "CHANGELOG.md", "ISSUE_TEMPLATE/bug.md", "ISSUE_TEMPLATE/feature.md",
    "dependabot.yml", "labels.json", "project-checks.json", "pull_request_template.md",
    "workflows/manifest-check.yml", "workflows/manifest-update-notice.yml",
    "workflows/manifest-update.yml", "workflows/release.yml",
)


def digest(data: bytes) -> str:
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def target_path(root: Path, rel: str) -> Path:
    part = PurePosixPath(rel)
    if not rel or part.is_absolute() or ".." in part.parts or "\\" in rel or ":" in rel:
        raise ValueError(f"Unsafe path: {rel}")
    path = root
    for name in part.parts:
        path = path / name
        if path.is_symlink():
            raise ValueError(f"Symlink not allowed: {path}")
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"Path escapes project: {rel}")
    return path


def config(source: Path) -> dict:
    with (source / "manifest.toml").open("rb") as f:
        return tomllib.load(f)


def validate(source: Path = ROOT) -> None:
    cfg = config(source)
    lock = json.loads((source / "skills.lock").read_text(encoding="utf-8"))
    if cfg["schema"] != 1 or lock["schema"] != 1 or sorted(cfg["skills"]) != sorted(lock["skills"]):
        raise ValueError("Manifest/skill inventory mismatch")
    for key in ("profiles", "skills"):
        values = cfg[key]
        if len(values) != len(set(values)) or any(not re.fullmatch(r"[a-z][a-z0-9-]*", s) for s in values):
            raise ValueError(f"Invalid {key}")
    for name in cfg["skills"]:
        data = (source / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
        if not data.startswith(f"---\nname: manifest-{name}\n") or "description:" not in data:
            raise ValueError(f"Invalid skill: {name}")
    for name in cfg["profiles"]:
        p = json.loads((source / "profiles" / f"{name}.json").read_text(encoding="utf-8"))
        commands(p["checks"])
    if not (source / "LICENSE").is_file():
        raise ValueError("Missing manifest license")
    for upstream in lock.get("upstream", []):
        for notice in upstream["notices"]:
            path = target_path(source, notice["path"])
            if not notice["path"].startswith("licenses/upstream/") or not path.is_file():
                raise ValueError(f"Missing upstream notice: {path}")
            raw = path.read_bytes()
            def blob(data: bytes) -> str:
                return hashlib.sha1(f"blob {len(data)}\x00".encode() + data).hexdigest()
            if notice["blobSha"] not in (blob(raw), blob(raw.replace(b"\r\n", b"\n"))):
                raise ValueError(f"Upstream notice differs from pinned source: {path}")
    for rel in sorted(required_core(cfg, lock)):
        if not target_path(source, rel).is_file():
            raise ValueError(f"Missing required source file: {rel}")


def required_core(cfg: dict, lock: dict) -> set[str]:
    rules = CORE_RULES | {item for items in portable.TASKS.values() for item in items if item not in cfg["skills"]}
    return set(CORE_FILES) | {f"rules/{name}.md" for name in rules} | {
        f"templates/{name}" for name in CORE_TEMPLATES
    } | {notice["path"] for upstream in lock["upstream"] for notice in upstream["notices"]}


def commands(items: object) -> list[list[str]]:
    if not isinstance(items, list) or any(not isinstance(c, list) or not c or any(not isinstance(s, str) or not s or "\x00" in s for s in c) for c in items):
        raise ValueError("Commands must be non-empty argv arrays")
    return items


def managed_path(rel: str) -> bool:
    return rel == "AGENTS.md" or rel in portable.ADAPTERS.values() or rel.startswith(".manifest/") or rel.startswith(".agents/skills/manifest-")


def read_state(root: Path) -> dict:
    path = target_path(root, STATE)
    if not path.exists():
        return {"schema": 1, "profiles": [], "files": {}}
    state = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(state, dict) or state.get("schema") != 1 or not isinstance(state.get("files"), dict) or "profiles" not in state:
        raise ValueError("Invalid installation state")
    if state.get("release") is not None:
        validate_pin(state["release"])
    for key in ("profiles", "agents", "originals"):
        values = state.get(key, [])
        if not isinstance(values, list) or any(not isinstance(x, str) for x in values):
            raise ValueError(f"Invalid selection: {key}")
    for rel, sha in state["files"].items():
        if not managed_path(rel) or rel == STATE:
            raise ValueError(f"Invalid managed path: {rel}")
        target_path(root, rel)
        if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{64}", sha):
            raise ValueError("Invalid file hash")
    return state


def is_cache(rel: str) -> bool:
    path = PurePosixPath(rel)
    return "__pycache__" in path.parts or path.suffix in {".pyc", ".pyo"}


def desired(source: Path, profiles: list[str], agents: list[str] | None = None, originals: list[str] | None = None) -> dict[str, bytes]:
    validate(source)
    cfg = config(source)
    unknown = set(profiles) - set(cfg["profiles"])
    if unknown:
        raise ValueError(f"Unknown profiles: {sorted(unknown)}")
    out = {}
    for rel in CORE_FILES:
        out[f".manifest/{rel}"] = (source / rel).read_bytes()
    for folder in ("rules", "templates", "licenses"):
        for path in sorted((source / folder).rglob("*")):
            if path.is_file() and not is_cache(path.relative_to(source).as_posix()):
                out[f".manifest/{path.relative_to(source).as_posix()}"] = path.read_bytes()
    for name in profiles:
        rel = f"profiles/{name}.json"
        out[f".manifest/{rel}"] = (source / rel).read_bytes()
    # All small local skills are available for on-demand discovery.
    for name in cfg["skills"]:
        rel = f"skills/{name}/SKILL.md"
        out[f".agents/skills/manifest-{name}/SKILL.md"] = (source / rel).read_bytes()
    for agent in portable.selected_agents(agents or []):
        out[portable.ADAPTERS[agent]] = portable.ADAPTER_TEXT.encode()
    if originals:
        out.update(portable.original_files(source, originals))
    lines = ["# Shared development rules", "", "Read once per task. Keep scope, permissions, security and actual test evidence intact. Follow project-specific instructions; never merge, deploy or publish without approval. Use the communication/editorial pass for authored text.", "", "Start with rules/workflow.md and rules/context.md. For other rules and skills, select by task; do not load the entire directory:", "", "Code/review: quality.md, ub-mode, ponytail. UI: quality.md, impeccable, anti-ai-design, modern-web-guidance. Security: security.md, security-review. Releases: releases.md, ci.md, last-20-percent. Docs: documentation.md, humanizer. Migration/performance: quality.md plus relevant skill. Parallel work/handoff: workflow/context and relevant skill. Dependency changes: dependencies.md. Agent setup: agents.md. Agent architecture: agents-best-practices. Requested plan stress-test: grill-me. Verified workflow capture: self-learning.", "", "Rules are in .manifest/rules/. Skills are in .agents/skills/manifest-*/SKILL.md; use paths directly if the client lacks skill discovery. Prefer the lightweight playbook; if a selected original is needed, use it instead of its overlapping playbook. Originals are inert reference files under .manifest/originals/.", "", "Selected profiles: " + (", ".join(profiles) or "core only") + ". Read only applicable profiles under .manifest/profiles/. Existing project commands take precedence.", "", "Optional: python .manifest/scripts/manifest.py context . --task code lists paths, not their contents. No provider-specific tools are required."]
    out[".manifest/AGENTS.md"] = ("\n".join(lines) + "\n").encode()
    return out


def install(root: Path, profiles: list[str] | None, dry_run: bool = False, source: Path = ROOT, *, pin: dict | None = None, allow_downgrade: bool = False, agents: list[str] | None = None, originals: list[str] | None = None, verbose: bool = False) -> list[str]:
    root = root.resolve()
    if not root.is_dir() or root == source.resolve():
        raise ValueError("Choose an existing project directory other than the manifest source")
    state = read_state(root)
    previous = state["files"]
    if pin is not None:
        validate_pin(pin)
    prior_pin = state.get("release")
    if prior_pin is not None:
        if pin is None:
            raise ValueError("Pinned installations require a verified release checkout")
        if pin["version"] == prior_pin["version"] and pin["commit"] != prior_pin["commit"]:
            raise ValueError("Release tag was moved; refusing update")
        if version(pin["version"]) < version(prior_pin["version"]) and not allow_downgrade:
            raise ValueError("Downgrade requires --allow-downgrade")
    profiles = sorted(set(state["profiles"] if profiles is None else profiles))
    agents = portable.selected_agents(state.get("agents", []) if agents is None else agents)
    originals = portable.checked_names(source, state.get("originals", []) if originals is None else originals)
    out = desired(source, profiles, agents, originals)
    root_agents = target_path(root, "AGENTS.md")
    create_agents = not root_agents.exists()
    if root_agents.exists() and not root_agents.is_file():
        raise ValueError("AGENTS.md must be a regular file")
    if not create_agents:
        print("Preserving project AGENTS.md; ensure it links to .manifest/AGENTS.md")
    # Root instructions are project-owned, including ones generated on first install.
    previous = {k: v for k, v in previous.items() if k != "AGENTS.md"}
    operations = []
    conflicts = []
    for rel in sorted(set(previous) | set(out)):
        path = target_path(root, rel)
        if path.exists() and not path.is_file():
            conflicts.append(rel)
            continue
        # Catch existing non-directory parents before making any writes.
        if any(parent.exists() and not parent.is_dir() for parent in path.parents if parent != root.parent):
            conflicts.append(rel)
            continue
        current = digest(path.read_bytes()) if path.exists() else None
        wanted = digest(out[rel]) if rel in out else None
        if current == wanted:
            continue
        if current is not None and previous.get(rel) != current:
            conflicts.append(rel)
            continue
        operations.append((rel, "remove" if wanted is None else "write"))
    if conflicts:
        raise ValueError("Local changes/collisions: " + ", ".join(conflicts))
    new_state = {"schema": 1, "release": pin, "profiles": profiles, "agents": agents, "originals": originals, "files": {k: digest(v) for k, v in sorted(out.items())}}
    print(f"{'Dry run' if dry_run else 'Install'}: {len(operations)} managed changes ({sum(a == 'write' for _, a in operations)} writes, {sum(a == 'remove' for _, a in operations)} removals)")
    for rel, action in operations:
        if verbose:
            print(f"{action}: {rel}")
        if dry_run:
            continue
        path = target_path(root, rel)
        if action == "remove":
            path.unlink()
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(out[rel])
    if create_agents:
        print("write: AGENTS.md (project-owned)")
        if not dry_run:
            root_agents.write_bytes((source / "templates/AGENTS.md").read_bytes())
        operations.append(("AGENTS.md", "write"))
    if operations and not verbose:
        print("Use --verbose with --dry-run for the complete path list.")
    if not dry_run:
        path = target_path(root, STATE)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(new_state, indent=2) + "\n", encoding="utf-8")
    return [f"{a}: {r}" for r, a in operations]


def check(root: Path) -> None:
    if not target_path(root, STATE).is_file():
        raise ValueError("Manifest is not installed")
    state = read_state(root)
    if not state["files"]:
        raise ValueError("Empty installation")
    required = {".manifest/AGENTS.md", ".manifest/manifest.toml", ".manifest/skills.lock", ".manifest/scripts/manifest.py"}
    if "agents" in state or "originals" in state or ".manifest/scripts/portable.py" in state["files"]:
        cfg = config(root / ".manifest")
        lock = json.loads((root / ".manifest/skills.lock").read_text(encoding="utf-8"))
        required.update(f".manifest/{rel}" for rel in required_core(cfg, lock))
        required.update(f".manifest/profiles/{name}.json" for name in state["profiles"])
        required.update(f".agents/skills/manifest-{name}/SKILL.md" for name in cfg["skills"])
        required.update(portable.ADAPTERS[name] for name in portable.selected_agents(state.get("agents", [])))
        required.update(f".manifest/originals/{name}/SKILL.md" for name in portable.checked_names(root / ".manifest", state.get("originals", [])))
    if not required.issubset(state["files"]):
        raise ValueError("Incomplete installation inventory")
    bad = []
    for rel, sha in state["files"].items():
        path = target_path(root, rel)
        if not path.is_file() or digest(path.read_bytes()) != sha:
            bad.append(rel)
    if bad:
        raise ValueError("Managed files changed or missing: " + ", ".join(bad))
    agents = target_path(root, "AGENTS.md")
    if not agents.is_file() or ".manifest/AGENTS.md" not in agents.read_text(encoding="utf-8"):
        raise ValueError("Project AGENTS.md must link to .manifest/AGENTS.md")
    print(f"Verified {len(state['files'])} managed files")


def project_commands(path: Path) -> list[list[str]]:
    if not path.is_file():
        raise ValueError("Configure .manifest/project-checks.json explicitly")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "commands" not in data:
        raise ValueError("Project check configuration must contain commands")
    checks = commands(data["commands"])
    if not checks:
        raise ValueError("No project checks configured")
    return checks


def run(root: Path, verbose: bool = False) -> None:
    check(root)
    checks = project_commands(target_path(root, ".manifest/project-checks.json"))
    for argv in checks:
        print("Running:", argv, flush=True)
        if verbose:
            subprocess.run(argv, cwd=root, check=True)
            continue
        with tempfile.NamedTemporaryFile(prefix="manifest-check-", suffix=".log", delete=False) as log:
            log_path = Path(log.name)
            try:
                outcome = subprocess.run(argv, cwd=root, stdout=log, stderr=subprocess.STDOUT)
            except BaseException:
                print(f"Diagnostic log: {log_path}", file=sys.stderr)
                raise
        if outcome.returncode:
            with log_path.open("rb") as log:
                log.seek(max(0, log_path.stat().st_size - 8192))
                print(log.read().decode("utf-8", errors="replace"), file=sys.stderr)
            print(f"Failed ({outcome.returncode}); full local log: {log_path}", file=sys.stderr)
            raise subprocess.CalledProcessError(outcome.returncode, argv)
        log_path.unlink()
        print("Passed", flush=True)


def doctor(root: Path, latest: str | None = None) -> bool:
    """Read-only local diagnostics; no network calls or installation."""
    ok = True
    try:
        check(root)
        state = read_state(root)
        pin = state.get("release")
        print("Version:", pin["version"] if pin else "unpinned")
        print("Profiles:", ", ".join(state["profiles"]) or "core only")
        print("Adapters:", ", ".join(state.get("agents", [])) or "AGENTS.md")
        print("Originals:", ", ".join(state.get("originals", [])) or "none")
        if latest:
            if pin is None:
                print("Update status: unpinned")
            else:
                print("Update available:", "yes" if version(latest) > version(pin["version"]) else "no")
    except (ValueError, OSError, KeyError, TypeError) as error:
        print(f"Integrity: {error}")
        ok = False
    try:
        path = target_path(root, ".manifest/project-checks.json")
        if not path.exists():
            print("Project checks: not configured")
        else:
            for argv in project_commands(path):
                exe = argv[0]
                local = root / exe
                explicit_path = "/" in exe or "\\" in exe or Path(exe).is_absolute()
                if not (shutil.which(str(local)) if explicit_path else shutil.which(exe)):
                    print("Missing configured executable:", exe)
                    ok = False
    except (ValueError, OSError, KeyError, TypeError) as error:
        print(f"Project check configuration: {error}")
        ok = False
    print("Detected profiles:", ", ".join(portable.detect(root)) or "none")
    return ok


def stage_update(root: Path) -> None:
    """Stage only the installed inventory delta, never broad directory paths."""
    root = root.resolve()
    check(root)
    def git(*args: str) -> bytes:
        return subprocess.check_output(["git", "--literal-pathspecs", *args], cwd=root)

    if git("diff", "--cached", "--name-only", "-z"):
        raise ValueError("Index must be clean before staging a manifest update")
    tracked = set(git("ls-files", "-z").decode("utf-8").rstrip("\x00").split("\x00"))
    old = {}
    if STATE in tracked:
        old = json.loads(git("show", f"HEAD:{STATE}"))["files"]
    current = read_state(root)["files"]
    candidates = set(old) | set(current) | {STATE}
    if "AGENTS.md" not in tracked:
        candidates.add("AGENTS.md")
    else:
        candidates.discard("AGENTS.md")
    stage = []
    for rel in sorted(candidates):
        if not managed_path(rel):
            raise ValueError(f"Invalid update path: {rel}")
        path = target_path(root, rel)
        if is_cache(rel):
            continue
        if path.is_file() or rel in tracked:
            stage.append(rel)
    for start in range(0, len(stage), 50):
        git("add", "-A", "--", *stage[start:start + 50])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("validate")
    for name in ("install", "check", "run", "stage-update", "doctor", "detect", "context"):
        p = sub.add_parser(name)
        p.add_argument("target", type=Path)
        if name == "run":
            p.add_argument("--verbose", action="store_true")
        if name == "doctor":
            p.add_argument("--latest")
        if name == "context":
            p.add_argument("--task", action="append", choices=sorted(portable.TASKS), required=True)
            p.add_argument("--stats", action="store_true")
        if name == "install":
            p.add_argument("--profile", action="append")
            p.add_argument("--detect", action="store_true")
            p.add_argument("--agent", action="append", choices=[*portable.ADAPTERS, "all"])
            p.add_argument("--no-agents", action="store_true")
            p.add_argument("--original", action="append")
            p.add_argument("--no-originals", action="store_true")
            p.add_argument("--core-only", action="store_true")
            p.add_argument("--release")
            p.add_argument("--commit")
            p.add_argument("--allow-downgrade", action="store_true")
            p.add_argument("--dry-run", action="store_true")
            p.add_argument("--verbose", action="store_true")
    p = sub.add_parser("upstream")
    p.add_argument("names", nargs="*")
    p.add_argument("--init", action="store_true")
    p.add_argument("--require-initialized", action="store_true")
    p.add_argument("--selected", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "validate":
            validate()
            print("Manifest source is valid")
        elif args.action == "install":
            if bool(args.release) != bool(args.commit):
                raise ValueError("--release and --commit must be provided together")
            if sum(bool(x) for x in (args.core_only, args.profile, args.detect)) > 1:
                raise ValueError("Choose profiles, --detect or --core-only")
            if (args.no_agents and args.agent) or (args.no_originals and args.original):
                raise ValueError("Choose a selection or its removal flag")
            pin = verified_pin(ROOT, args.release, args.commit) if args.release else None
            profiles = [] if args.core_only else list(portable.detect(args.target.resolve())) if args.detect else args.profile
            install(args.target, profiles, args.dry_run, pin=pin, allow_downgrade=args.allow_downgrade, agents=[] if args.no_agents else args.agent, originals=[] if args.no_originals else args.original, verbose=args.verbose)
        elif args.action == "check":
            check(args.target.resolve())
        elif args.action == "stage-update":
            stage_update(args.target)
        elif args.action == "doctor":
            return 0 if doctor(args.target.resolve(), args.latest) else 1
        elif args.action == "detect":
            print(json.dumps(portable.detect(args.target.resolve()), indent=2))
        elif args.action == "context":
            root = args.target.resolve()
            cfg = config(root / ".manifest")
            paths = portable.context_paths(args.task, set(cfg["skills"]))
            if args.stats:
                sizes = {rel: target_path(root, rel).stat().st_size for rel in paths}
                print(json.dumps({"files": len(sizes), "bytes": sum(sizes.values()), "paths": sizes}, indent=2))
            else:
                print("\n".join(paths))
        elif args.action == "upstream":
            if args.selected and args.names:
                raise ValueError("Choose explicit original names or --selected")
            names = read_state(args.selected.resolve()).get("originals", []) if args.selected else args.names or list(portable.upstream_catalog(ROOT))
            if args.init and not args.selected and not args.names:
                raise ValueError("Name originals explicitly before initialization")
            portable.verify_upstream(ROOT, names, initialize=args.init, require_initialized=args.require_initialized)
        else:
            run(args.target.resolve(), args.verbose)
    except (ValueError, OSError, KeyError, TypeError, subprocess.CalledProcessError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
