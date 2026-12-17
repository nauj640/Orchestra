#!/usr/bin/env python3
"""Preview or add missing Orchestra project templates, never overwrite."""
import argparse
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parents[2] / "project-template"


def initialize(project, apply=False):
    project = project.absolute()
    if not project.is_dir() or not TEMPLATE.is_dir():
        raise ValueError("Existing project and bundled template required")
    planned = []
    conflicts = 0
    for src in sorted(TEMPLATE.rglob("*")):
        if not src.is_file():
            continue
        dest = project / src.relative_to(TEMPLATE)
        if any(p.is_symlink() for p in (dest, *dest.parents)):
            raise ValueError(f"Symlink destination rejected: {dest}")
        if dest.exists():
            if not dest.is_file() or src.read_bytes() != dest.read_bytes():
                print(f"PRESERVE (manual merge): {dest}")
                conflicts += 1
        else:
            if any(p.exists() and not p.is_dir() for p in dest.parents):
                raise ValueError(f"Invalid destination: {dest}")
            planned.append((src, dest))
            print(f"CREATE: {dest}")
    if apply:
        for src, dest in planned:
            if any(p.is_symlink() for p in (dest, *dest.parents)):
                raise ValueError(f"Symlink destination rejected: {dest}")
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as file:
                file.write(src.read_bytes())
    print(f"{'APPLY' if apply else 'PREVIEW'}: {len(planned)} new, {conflicts} preserved")
    return 2 if conflicts else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, default=Path("."))
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    try:
        raise SystemExit(initialize(args.project, args.apply))
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Stopped: {exc}\n")
