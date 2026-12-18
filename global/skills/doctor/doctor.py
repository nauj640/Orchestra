#!/usr/bin/env python3
"""Local diagnostic, without network or secrets."""
import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(Path(__file__).resolve().parent))
import prompt_audit


def inspect(project):
    project = Path(project).absolute()
    ai = project / ".ai"
    policy = ai / "politica.json"
    result = {
        "python": {"version": sys.version.split()[0], "supported": sys.version_info >= (3, 11)},
        "claude_cli": bool(shutil.which("claude")),
        "git": bool(shutil.which("git")),
        "rtk": bool(shutil.which("rtk")),
        "plugin_manifest": (ROOT / ".claude-plugin/plugin.json").is_file(),
        "agents": sorted(p.stem for p in (ROOT / "agents").glob("*.md")),
        "skills": sorted(p.parent.name for p in (ROOT / "skills").glob("*/SKILL.md")),
        "project_files": {name: (project / name).is_file() for name in
                          ("CLAUDE.md", ".ai/politica.json", ".ai/tareas.json", ".ai/handoff.md")},
        "distillation": "policy missing or unsafe",
        "provider_connectivity": "not tested",
    }
    if policy.is_file() and not any(p.is_symlink() for p in (policy, *policy.parents)):
        try:
            if policy.stat().st_size > 65536:
                raise ValueError("policy too large")
            data = json.loads(policy.read_text(encoding="utf-8"))
            dist = data.get("destilacion", {})
            known = {"ollama", "llamacpp", "lmstudio", "groq", "gemini"}
            result["distillation"] = {
                "providers": [name for name in dist.get("providers", []) if isinstance(name, str) and name in known],
                "external_enabled_by_policy": dist.get("allow_external") is True
            }
        except (OSError, ValueError, TypeError, AttributeError):
            result["distillation"] = "invalid policy"
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, default=Path("."))
    parser.add_argument("--audit",action="store_true",help="read-only prompt audit")
    parser.add_argument("--global-dir",type=Path,help="optional global scope for stock-copy checks")
    args = parser.parse_args()
    result=inspect(args.project)
    if args.audit:result["audit"]=prompt_audit.report(args.project,global_dir=args.global_dir)
    print(json.dumps(result, ensure_ascii=False, indent=2))
