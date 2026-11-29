"""Dependency-free manifest installer and integrity checker."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path, PurePosixPath

sys.dont_write_bytecode = True
from release import validate_pin, verified_pin, version

ROOT = Path(__file__).resolve().parents[1]
STATE = ".manifest/state.json"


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
    if not (source / "rules" / "workflow.md").is_file():
        raise ValueError("Missing workflow rules")


def commands(items: object) -> list[list[str]]:
    if not isinstance(items, list) or any(not isinstance(c, list) or not c or any(not isinstance(s, str) or not s or "\x00" in s for s in c) for c in items):
        raise ValueError("Commands must be non-empty argv arrays")
    return items


def read_state(root: Path) -> dict:
    path = target_path(root, STATE)
    if not path.exists():
        return {"schema": 1, "profiles": [], "files": {}}
    state = json.loads(path.read_text(encoding="utf-8"))
    if state.get("schema") != 1 or not isinstance(state.get("files"), dict):
        raise ValueError("Invalid installation state")
    if state.get("release") is not None:
        validate_pin(state["release"])
    for rel, sha in state["files"].items():
        if not (rel == "AGENTS.md" or rel.startswith(".manifest/") or rel.startswith(".agents/skills/manifest-")) or rel == STATE:
            raise ValueError(f"Invalid managed path: {rel}")
        target_path(root, rel)
        if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{64}", sha):
            raise ValueError("Invalid file hash")
    return state


def is_cache(rel: str) -> bool:
    path = PurePosixPath(rel)
    return "__pycache__" in path.parts or path.suffix in {".pyc", ".pyo"}


def desired(source: Path, profiles: list[str]) -> dict[str, bytes]:
    validate(source)
    cfg = config(source)
    unknown = set(profiles) - set(cfg["profiles"])
    if unknown:
        raise ValueError(f"Unknown profiles: {sorted(unknown)}")
    out = {}
    for rel in ("LICENSE", "manifest.toml", "skills.lock", "scripts/manifest.py", "scripts/release.py", "scripts/update-pr.sh"):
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
    lines = ["# Shared development rules", "", "Read applicable shared rules before editing:"]
    lines += [f"- [ {p.stem} ](rules/{p.name})" for p in sorted((source / "rules").glob("*.md"))]
    lines += ["", "Always activate manifest-caveman and manifest-humanizer. For code changes use manifest-ub-mode and manifest-ponytail. Other skills activate by description; read only relevant skills in ../.agents/skills/manifest-*/SKILL.md.", "", "Selected profiles: " + (", ".join(profiles) or "core only") + ".", "Read selected profiles under profiles/. The project's existing commands and approved requirements take precedence. Do not claim unrun checks passed."]
    out[".manifest/AGENTS.md"] = ("\n".join(lines) + "\n").encode()
    return out


def install(root: Path, profiles: list[str] | None, dry_run: bool = False, source: Path = ROOT, *, pin: dict | None = None, allow_downgrade: bool = False) -> list[str]:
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
    out = desired(source, profiles)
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
    new_state = {"schema": 1, "release": pin, "profiles": profiles, "files": {k: digest(v) for k, v in sorted(out.items())}}
    for rel, action in operations:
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


def run(root: Path) -> None:
    check(root)
    path = target_path(root, ".manifest/project-checks.json")
    if not path.is_file():
        raise ValueError("Configure .manifest/project-checks.json explicitly")
    checks = commands(json.loads(path.read_text(encoding="utf-8"))["commands"])
    if not checks:
        raise ValueError("No project checks configured")
    for argv in checks:
        print("Running:", argv, flush=True)
        subprocess.run(argv, cwd=root, check=True)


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
    for rel in sorted(candidates):
        if not (rel == "AGENTS.md" or rel.startswith(".manifest/") or rel.startswith(".agents/skills/manifest-")):
            raise ValueError(f"Invalid update path: {rel}")
        path = target_path(root, rel)
        if is_cache(rel):
            continue
        if path.is_file() or rel in tracked:
            git("add", "-A", "--", rel)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("validate")
    for name in ("install", "check", "run", "stage-update"):
        p = sub.add_parser(name)
        p.add_argument("target", type=Path)
        if name == "install":
            p.add_argument("--profile", action="append")
            p.add_argument("--core-only", action="store_true")
            p.add_argument("--release")
            p.add_argument("--commit")
            p.add_argument("--allow-downgrade", action="store_true")
            p.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    try:
        if args.action == "validate":
            validate()
            print("Manifest source is valid")
        elif args.action == "install":
            if bool(args.release) != bool(args.commit):
                raise ValueError("--release and --commit must be provided together")
            if args.core_only and args.profile:
                raise ValueError("Choose profiles or --core-only")
            pin = verified_pin(ROOT, args.release, args.commit) if args.release else None
            install(args.target, [] if args.core_only else args.profile, args.dry_run, pin=pin, allow_downgrade=args.allow_downgrade)
        elif args.action == "check":
            check(args.target.resolve())
        elif args.action == "stage-update":
            stage_update(args.target)
        else:
            run(args.target.resolve())
    except (ValueError, OSError, KeyError, TypeError, subprocess.CalledProcessError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
