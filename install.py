#!/usr/bin/env python3
"""Non-destructive installer. Preview by default, --apply to write."""
import argparse
import hashlib
import json
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

PACKAGE = Path(__file__).resolve().parent


def files(root):
    return {p.relative_to(root).as_posix(): p for p in sorted(root.rglob("*")) if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"}


def same(a,b):
    return a.is_file() and a.read_bytes() == b.read_bytes()


def safe_target(path):
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError(f"symlink destination rejected: {path}")
    if path.exists() and not path.is_file():
        raise ValueError(f"destination not a file: {path}")


def install(project, global_dir, scope, upgrade, apply, upgrade_v2=False):
    if upgrade and upgrade_v2:
        raise ValueError("choose a single upgrade mode")
    project = project.absolute()
    global_dir = global_dir.absolute()
    if not project.is_dir():
        raise ValueError("project directory must already exist")
    desired = {project / rel: src for rel,src in files(PACKAGE/"global"/"project-template").items()}
    prefix = global_dir if scope == "global" else project/".claude"
    for component in ("agents", "skills"):
        for rel,src in files(PACKAGE/"global"/component).items():
            if component=="skills" and rel=="doctor/SKILL.md":continue
            if component=="skills" and rel=="doctor/STANDALONE.md":
                desired[prefix/"skills/orchestra-doctor/SKILL.md"]=src
            else:desired[prefix/component/rel]=src
    legacy = json.loads((PACKAGE/"v1-manifest.json").read_text(encoding="utf-8")) if upgrade else {}
    old = {}
    expected = {}
    legacy_conflicts = []
    for rel, digest in legacy.items():
        dest = project/rel
        safe_target(dest)
        if dest.is_file():
            if hashlib.sha256(dest.read_bytes()).hexdigest() == digest:
                old[dest] = rel
                expected[dest] = digest
            elif rel.startswith((".claude/commands/", ".claude/skills/", ".claude/agents/")):
                legacy_conflicts.append(str(dest))
                print(f"REVIEW legacy customized (not removed): {dest}")
    if upgrade_v2:
        manifest_names=sorted(p.name for p in PACKAGE.glob("v*-manifest.json") if re.fullmatch(r"v(?:[2-9]|[1-9]\d+)(?:\.\d+){0,2}(?:-rc\.?\d+)?-manifest\.json",p.name))
        for manifest in manifest_names:
            legacy = json.loads((PACKAGE/manifest).read_text(encoding="utf-8"))
            for rel,digest in legacy.items():
                kind,sep,sub = rel.partition("/")
                parts=PurePosixPath(sub)
                if (not sep or kind not in {"project-template","global"} or not sub or parts.is_absolute()
                    or "\\" in sub or ":" in sub or ".." in parts.parts or parts.as_posix()!=sub
                    or not isinstance(digest,str) or not re.fullmatch(r"[a-f0-9]{64}",digest)):
                    raise ValueError("invalid V2 manifest")
                if kind=="global" and sub=="skills/doctor/STANDALONE.md":
                    sub="skills/orchestra-doctor/SKILL.md"
                dest = (project if kind == "project-template" else prefix)/sub
                safe_target(dest)
                if dest.is_file() and hashlib.sha256(dest.read_bytes()).hexdigest() == digest:
                    old[dest] = rel
                    expected[dest] = digest
    operations, conflicts = [], legacy_conflicts.copy()
    for dest, src in desired.items():
        safe_target(dest)
        if dest.exists():
            if same(dest,src):
                continue
            if dest in old:
                operations.append(("replace",dest,src))
            else:
                if str(dest) not in conflicts:
                    conflicts.append(str(dest))
        else:
            operations.append(("create",dest,src))
    # Do not keep a second /doctor slash skill in standalone installations.
    former_doctor=prefix/"skills/doctor/SKILL.md"
    safe_target(former_doctor)
    if former_doctor.is_file():
        if former_doctor in old:
            operations.append(("archive",former_doctor,None))
        else:
            conflicts.append(str(former_doctor))
            print("REVIEW legacy /doctor skill may conflict with Claude native /doctor; preserve custom file for manual review.")
    if upgrade:
        # Only known v1 assets; keep project docs/settings if not replaced.
        for dest,rel in old.items():
            if dest!=former_doctor and dest not in desired and (rel.startswith(".claude/") or rel in {".mcp.json","LEEME.md"}):
                # Remove obsolete stock files only. Keep existing per-project settings/rules.
                if rel.startswith(".claude/rules/") and rel != ".claude/rules/niveles-de-agentes.md":
                    continue
                if rel==".claude/settings.json":
                    continue
                operations.append(("archive",dest,None))
    print("APPLY" if apply else "PREVIEW")
    for action,dest,src in operations:
        print(f"{action.upper()}: {dest}")
    for dest in conflicts:
        print(f"PRESERVE (manual merge required): {dest}")
    if not upgrade and not upgrade_v2 and (project/".claude/commands").is_dir():
        print("NOTICE: legacy commands may conflict. Review or use --upgrade-v1 for unmodified v1.")
    if not apply:
        return 2 if conflicts else 0
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    backup = project/".ai"/("backup-v2" if upgrade_v2 else "backup-v1")/stamp
    for action,dest,src in operations:
        safe_target(dest)
        if action in {"replace","archive"}:
            # Recheck original digest just before archiving.
            rel = old[dest]
            if hashlib.sha256(dest.read_bytes()).hexdigest() != expected[dest]:
                raise ValueError(f"changed during installation: {dest}")
            target = backup/rel
            safe_target(target)
            target.parent.mkdir(parents=True,exist_ok=True)
            with target.open("xb") as f:
                f.write(dest.read_bytes())
            if action=="archive":
                dest.unlink()
            else:
                shutil.copyfile(src,dest)
        else:
            dest.parent.mkdir(parents=True,exist_ok=True)
            with dest.open("xb") as f:
                f.write(src.read_bytes())
    print(f"Installed {len(operations)} operations; {len(conflicts)} preserved conflicts.")
    return 2 if conflicts else 0


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project",default=".")
    parser.add_argument("--scope",choices=["project","global"],default="project")
    parser.add_argument("--global-dir",default=str(Path.home()/".claude"))
    upgrades = parser.add_mutually_exclusive_group()
    upgrades.add_argument("--upgrade-v1",action="store_true",help="archive only unchanged original v1 assets")
    upgrades.add_argument("--upgrade-v2",action="store_true",help="upgrade unchanged V2.0 through V2.5 RC4 files in the chosen scope")
    parser.add_argument("--apply",action="store_true")
    args=parser.parse_args()
    try:
        return install(Path(args.project),Path(args.global_dir),args.scope,args.upgrade_v1,args.apply,args.upgrade_v2)
    except (OSError,ValueError) as exc:
        print(f"Installation stopped: {exc}; inspect any completed operations.",file=sys.stderr)
        return 1


if __name__=="__main__":
    sys.exit(main())
