#!/usr/bin/env python3
"""Read-only, bounded project inventory; commands are candidates, never executed."""
import argparse
import json
import os
import re
import tomllib
from pathlib import Path

SKIP = {".git", ".claude", ".ai", ".venv", "venv", "node_modules", "dist", "build", "target", "__pycache__", "secrets", "credentials", "backups"}
MANIFESTS = {"pyproject.toml", "requirements.txt", "setup.py", "environment.yml", "environment.yaml", "package.json", "Cargo.toml", "go.mod", "Dockerfile", "compose.yaml", "docker-compose.yml"}
LIBS = {"flask", "fastapi", "django", "sqlalchemy", "sqlmodel", "alembic", "wxpython", "pandas", "pytest", "ruff", "mypy", "pyinstaller", "react", "vue", "next", "phaser", "vite", "typescript", "vitest", "express"}


def read(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 512_000:
        return ""
    return path.read_text(encoding="utf-8", errors="replace")


def inspect(path, names, root):
    stack, commands, evidence, warnings = set(), {}, [], []
    def add(key, cmd, source):
        commands.setdefault(key, []).append({"candidate": cmd, "source": source, "verified": False})
    if names & {"pyproject.toml", "requirements.txt", "setup.py", "environment.yml", "environment.yaml"}:
        stack.add("Python")
        text = " ".join(read(path / n) for n in ("pyproject.toml", "requirements.txt", "environment.yml", "environment.yaml")).lower()
        stack.update(lib for lib in LIBS if re.search(r"(?<![\w-])" + re.escape(lib) + r"(?![\w-])", text))
        prefix = "uv run " if "uv.lock" in names else "poetry run " if "poetry.lock" in names else ""
        if "pytest" in stack or "pytest.ini" in names:
            add("test", prefix + "pytest", "manifest/pytest.ini")
        if "ruff" in stack or "ruff.toml" in names:
            add("lint", prefix + "ruff check .", "manifest/ruff.toml")
        if "mypy" in stack or "mypy.ini" in names:
            add("typecheck", prefix + "mypy .", "manifest/mypy.ini")
        if prefix:
            stack.add(prefix.split()[0])
        if names & {"environment.yml", "environment.yaml"}:
            stack.add("conda")
        if "pyproject.toml" in names:
            try:
                tomllib.loads(read(path / "pyproject.toml"))
            except ValueError:
                warnings.append("invalid or unreadable pyproject.toml")
    if "package.json" in names:
        stack.add("Node.js")
        try:
            pkg = json.loads(read(path / "package.json"))
            deps = set(pkg.get("dependencies", {})) | set(pkg.get("devDependencies", {}))
            stack.update(deps & LIBS)
            declared = str(pkg.get("packageManager", "")).split("@")[0]
            mgr = declared if declared in {"npm", "pnpm", "yarn", "bun"} else next((m for lock, m in [("pnpm-lock.yaml", "pnpm"),("yarn.lock","yarn"),("bun.lock","bun"),("bun.lockb","bun"),("package-lock.json","npm")] if lock in names), "npm")
            stack.add(mgr)
            for k, v in pkg.get("scripts", {}).items():
                if isinstance(k,str) and isinstance(v,str) and re.fullmatch(r"[\w:.-]+",k):
                    add(k, mgr + " run " + k, "package.json scripts")
        except (ValueError, TypeError, AttributeError) as exc:
            warnings.append(f"invalid package.json: {exc}")
    if "Cargo.toml" in names:
        stack.add("Rust")
        add("test", "cargo test", "Cargo.toml (convention)")
    if "go.mod" in names:
        stack.add("Go")
        add("test", "go test ./...", "go.mod (convention)")
    if names & {"Dockerfile","compose.yaml","docker-compose.yml"}:
        stack.add("Docker")
    evidence = sorted(names & MANIFESTS)
    return {"path": path.relative_to(root).as_posix(), "stack": sorted(stack), "commands": commands, "evidence": evidence, "warnings": warnings}


def detect(root):
    root = root.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("project must be a directory")
    components, warnings = [], []
    count = 0
    for folder, dirs, files in os.walk(root, followlinks=False):
        path = Path(folder)
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in SKIP and not (path/d).is_symlink())
        count += 1
        if count > 1000:
            warnings.append("directory visit limit reached")
            break
        if len(path.relative_to(root).parts) >= 3:
            dirs[:] = []
        names = {n for n in files if not (path/n).is_symlink()}
        if names & MANIFESTS:
            components.append(inspect(path, names, root))
    ci = [p for p in (".github/workflows", ".gitlab-ci.yml", "azure-pipelines.yml", "Jenkinsfile") if (root/p).exists()]
    return {"project":root.name,"components":components,"ci":ci,"warnings":warnings,"note":"Candidates only; inspect real configuration and approve commands."}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", nargs="?", default=".")
    try:
        print(json.dumps(detect(Path(p.parse_args().root)), ensure_ascii=True, indent=2))
    except (OSError, ValueError) as exc:
        p.exit(1, f"{exc}\n")
