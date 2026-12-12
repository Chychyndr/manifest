"""Agent-neutral adapters, conservative discovery and pinned skill materialization."""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path, PurePosixPath

ADAPTERS = {
    "claude": "CLAUDE.md",
    "gemini": "GEMINI.md",
    "copilot": ".github/copilot-instructions.md",
    "amazon-q": ".amazonq/rules/manifest.md",
}
ADAPTER_TEXT = (
    "# Shared project instructions\n\n"
    "Read the repository root AGENTS.md once, then its referenced .manifest/AGENTS.md. "
    "Follow the task-specific links only. If already loaded, do not repeat them. "
    "Project instructions and approved scope apply. Do not auto-execute external skills.\n"
)
TASKS = {
    "code": ("quality", "ub-mode", "ponytail"),
    "docs": ("documentation", "humanizer"),
    "ui": ("quality", "impeccable", "anti-ai-design", "modern-web-guidance"),
    "security": ("security", "security-review"),
    "release": ("releases", "ci", "last-20-percent"),
    "migration": ("quality", "security", "junior-to-senior"),
    "performance": ("quality", "loop-factory"),
    "review": ("quality", "ub-mode", "ponytail"),
    "parallel": ("workflow", "parallel-work"),
    "handoff": ("context", "context-canary"),
    "dependencies": ("dependencies", "security"),
    "agents": ("agents",),
    "agent-architecture": ("agents", "agents-best-practices", "security-review"),
    "planning": ("grill-me", "junior-to-senior"),
    "learning": ("documentation", "self-learning"),
}


def detect(root: Path) -> dict[str, list[str]]:
    """Return evidence-based suggestions, never install tools or scan dependency trees."""
    found: dict[str, list[str]] = {}
    def add(profile: str, path: Path) -> None:
        found.setdefault(profile, []).append(path.relative_to(root).as_posix())
    for folder in (root, *(root / name for name in ("backend", "frontend", "site", "app", "server", "infra"))):
        if not folder.is_dir() or folder.is_symlink():
            continue
        for name in ("pyproject.toml", "uv.lock", "requirements.txt", "setup.py"):
            if (folder / name).is_file():
                add("python", folder / name)
        for name in ("manage.py", "asgi.py", "wsgi.py"):
            if (folder / name).is_file():
                add("backend", folder / name)
        package = folder / "package.json"
        if package.is_file():
            try:
                data = json.loads(package.read_text(encoding="utf-8"))
                deps = set(data.get("dependencies", {})) | set(data.get("devDependencies", {}))
            except (OSError, ValueError, TypeError, AttributeError):
                deps = set()
            back = deps & {"express", "fastify", "@nestjs/core", "koa", "hono"}
            if back:
                add("backend", package)
            if deps & {"react", "vue", "svelte", "vite", "next", "@angular/core", "astro", "@sveltejs/kit", "nuxt"} or (folder / "index.html").is_file():
                add("frontend", package)
        for name in ("vite.config.js", "vite.config.ts"):
            if (folder / name).is_file():
                add("frontend", folder / name)
        for name in ("pyproject.toml", "requirements.txt"):
            path = folder / name
            if path.is_file() and path.stat().st_size <= 65536:
                text = path.read_text(encoding="utf-8", errors="replace").lower()
                if re.search(r"\b(django|fastapi|flask|starlette|litestar)\b", text):
                    add("backend", path)
                if re.search(r"\b(aiogram|python-telegram-bot|pytelegrambotapi|telethon)\b", text):
                    add("telegram-bot", path)
        if (folder / "index.html").is_file() and not (folder / "package.json").is_file():
            add("static-web", folder / "index.html")
        for name in ("Dockerfile", "compose.yaml", "compose.yml", "docker-compose.yml", "docker-compose.yaml"):
            if (folder / name).is_file():
                add("docker", folder / name)
        if (folder / "go.mod").is_file():
            add("go", folder / "go.mod")
        if (folder / "AndroidManifest.xml").is_file() or (folder / "src/main/AndroidManifest.xml").is_file():
            add("android", folder / ("AndroidManifest.xml" if (folder / "AndroidManifest.xml").is_file() else "src/main/AndroidManifest.xml"))
        for path in sorted(folder.glob("*.csproj")) + sorted(folder.glob("*.sln")):
            if path.is_file():
                add("desktop", path)
        # Infer a Python script only when there is an actual project-level .py file.
        for path in sorted(folder.glob("*.py"))[:3]:
            if path.is_file():
                add("python", path)
    return {name: sorted(set(paths)) for name, paths in sorted(found.items())}


def selected_agents(values: list[str]) -> list[str]:
    if "all" in values:
        values = list(ADAPTERS)
    if set(values) - set(ADAPTERS):
        raise ValueError("Unknown agent adapter: " + ", ".join(sorted(set(values) - set(ADAPTERS))))
    return sorted(set(values))


def context_paths(tasks: list[str], skills: set[str]) -> list[str]:
    paths = ["AGENTS.md", ".manifest/AGENTS.md", ".manifest/rules/workflow.md", ".manifest/rules/context.md"]
    for task in tasks:
        if task not in TASKS:
            raise ValueError(f"Unknown task: {task}")
        for name in TASKS[task]:
            path = f".agents/skills/manifest-{name}/SKILL.md" if name in skills else f".manifest/rules/{name}.md"
            if path not in paths:
                paths.append(path)
    return paths


def git(root: Path, *args: str) -> bytes:
    return subprocess.check_output(["git", *args], cwd=root)


def upstream_catalog(source: Path) -> dict:
    lock = json.loads((source / "skills.lock").read_text(encoding="utf-8"))
    return {x["name"]: x for x in lock["upstream"]}


def checked_names(source: Path, names: list[str]) -> list[str]:
    unknown = set(names) - set(upstream_catalog(source))
    if unknown:
        raise ValueError(f"Unknown original skills: {sorted(unknown)}")
    return sorted(set(names))


def blob_sha(raw: bytes) -> str:
    return hashlib.sha1(f"blob {len(raw)}\x00".encode() + raw).hexdigest()


def verify_upstream(source: Path, names: list[str], *, initialize=False, require_initialized=False) -> None:
    catalog = upstream_catalog(source)
    for name in checked_names(source, names):
        entry = catalog[name]
        vendor_name = entry.get("vendor", name)
        if not re.fullmatch(r"[a-z][a-z0-9-]*", vendor_name):
            raise ValueError(f"Invalid original vendor: {vendor_name}")
        owner = catalog.get(vendor_name)
        if owner is None or owner.get("vendor", vendor_name) != vendor_name or owner["commit"] != entry["commit"] or owner.get("repository") != entry.get("repository"):
            raise ValueError(f"Original vendor pin differs: {name}")
        rel = f"vendor/{vendor_name}"
        line = git(source, "ls-tree", "HEAD", "--", rel).decode().strip()
        if line != f"160000 commit {entry['commit']}\t{rel}":
            raise ValueError(f"Gitlink differs from lock: {name}")
        vendor = source / rel
        if vendor.is_symlink():
            raise ValueError(f"Symlinked submodule: {name}")
        if initialize:
            subprocess.run(["git", "submodule", "update", "--init", "--depth", "1", "--", rel], cwd=source, check=True)
        if not (vendor / ".git").exists():
            if require_initialized:
                raise ValueError(f"Initialize selected submodule first: {name}")
            print(f"{name}: pinned gitlink verified; original not initialized")
            continue
        if git(vendor, "rev-parse", "HEAD").decode().strip() != entry["commit"]:
            raise ValueError(f"Submodule checkout differs from lock: {name}")
        raw = git(vendor, "show", f"{entry['commit']}:{entry['path']}")
        if blob_sha(raw) != entry["blobSha"]:
            raise ValueError(f"Original skill blob differs from lock: {name}")
        print(f"{name}: gitlink, checkout and skill blob verified")


def original_files(source: Path, names: list[str]) -> dict[str, bytes]:
    """Read reviewed Git objects, never execute downloaded files or copy untracked data."""
    catalog = upstream_catalog(source)
    result = {}
    verify_upstream(source, names, require_initialized=True)
    for name in checked_names(source, names):
        entry = catalog[name]
        vendor = source / "vendor" / entry.get("vendor", name)
        parent = PurePosixPath(entry["path"]).parent
        # Root-level skills keep SKILL.md and, when explicitly cataloged, references/.
        # Nested skills retain their complete tracked directory. Licenses live separately.
        entries = [(entry["path"], "100644")] if str(parent) == "." else []
        directory = "references" if str(parent) == "." and entry.get("rootReferences") else (str(parent) if str(parent) != "." else None)
        if directory is not None:
            listing = git(vendor, "ls-tree", "-r", "-z", entry["commit"], "--", directory)
            for record in listing.split(b"\x00"):
                if not record:
                    continue
                meta, path = record.decode("utf-8").split("\t", 1)
                mode, kind, _ = meta.split()
                if kind != "blob" or mode not in {"100644", "100755"}:
                    raise ValueError(f"Unsupported original skill entry: {path}")
                entries.append((path, mode))
        for path, _ in entries:
            relative = PurePosixPath(path).relative_to(parent).as_posix()
            if ".." in PurePosixPath(relative).parts or "\\" in relative or ":" in relative:
                raise ValueError(f"Unsafe original path: {relative}")
            result[f".manifest/originals/{name}/{relative}"] = git(vendor, "show", f"{entry['commit']}:{path}")
    return result
