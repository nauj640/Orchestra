#!/usr/bin/env python3
"""Deterministic release preparation and validation. Does not publish or call AI."""
import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import zipfile
from datetime import date
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
VER = re.compile(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-rc\.([1-9]\d*))?")
MANIFEST = re.compile(r"v(?:[2-9]|[1-9]\d+)(?:\.\d+){0,2}(?:-rc\.?\d+)?-manifest\.json")
PLUGIN = "global/.claude-plugin/plugin.json"
MARKET = ".claude-plugin/marketplace.json"
BASELINE = "global/skills/doctor/prompt-baseline.json"
STATUS = "release-status.json"
HEADER = re.compile(r"^## (?:\[)?(\d+\.\d+\.\d+(?:-rc\.\d+)?)(?:\])?(?:\s|$)", re.M)


def ensure(ok, message):
    if not ok:
        raise ValueError(message)


def parse_version(value):
    m = VER.fullmatch(value)
    ensure(m is not None, "Expected X.Y.Z or X.Y.Z-rc.N")
    return tuple(int(x) for x in m.groups()[:3]) + (int(m[4]) if m[4] else float("inf"),)


def read(root, rel):
    path = root / rel
    ensure(path.is_file() and not path.is_symlink() and not any(p.is_symlink() for p in path.parents), "Unsafe/missing file: " + rel)
    return path.read_bytes()


def obj(root, rel):
    return json.loads(read(root, rel))


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def current_version(root):
    v = read(root, "VERSION").decode().strip()
    parse_version(v)
    return v


def manifest(root, overlay=None):
    """Stock standalone source hashes; extra alias matches the installed skill path."""
    overlay = overlay or {}
    result = {}
    for folder, prefix in (("global/agents", "global/agents"), ("global/skills", "global/skills"),
                           ("global/project-template", "project-template")):
        base = root / folder
        for p in sorted(base.rglob("*")):
            if "__pycache__" in p.parts or p.suffix in {".pyc", ".pyo"}:
                continue
            ensure(not p.is_symlink(), "Symlink in stock assets: " + str(p.relative_to(root)))
            if p.is_dir():
                continue
            rel = p.relative_to(root).as_posix()
            raw = overlay[rel] if rel in overlay else read(root, rel)
            result[prefix + "/" + p.relative_to(base).as_posix()] = digest(raw)
    if "global/skills/doctor/STANDALONE.md" in result:
        result["global/skills/orchestra-doctor/SKILL.md"] = result["global/skills/doctor/STANDALONE.md"]
    return result


def baseline(root, version):
    keys = sorted([p.relative_to(root / "global").as_posix() for p in (root / "global/agents").glob("*.md")] +
                  [p.relative_to(root / "global").as_posix() for p in (root / "global/skills").glob("*/SKILL.md")])
    current = {k: digest(read(root, "global/" + k)) for k in keys}
    old = obj(root, BASELINE)
    prev = {k: set(old.get("previous", {}).get(k, [])) for k in keys}
    for path in sorted(root.glob("v*-manifest.json")):
        if path.name != "v1-manifest.json" and not MANIFEST.fullmatch(path.name):
            continue
        data = obj(root, path.name)
        for k in keys:
            for alt in ("global/" + k, ".claude/" + k):
                if alt in data:
                    prev[k].add(data[alt])
    for k in keys:
        prev[k].discard(current[k])
    return {"version": version, "current": current, "previous": {k: sorted(v) for k,v in prev.items()},
            "standalone": {"skills/orchestra-doctor/SKILL.md": digest(read(root, "global/skills/doctor/STANDALONE.md"))}}


def notes(root, version):
    s = read(root, "CHANGELOG.md").decode()
    hits = list(HEADER.finditer(s))
    match = [h for h in hits if h.group(1) == version]
    ensure(len(match) == 1, "CHANGELOG needs one heading for " + version)
    start = match[0].end()
    start = s.find("\n", start - 1) + 1
    end = next((h.start() for h in re.finditer(r"^## ", s, re.M) if h.start() >= start), len(s))
    body = s[start:end].strip()
    ensure(bool(body), "Empty release notes")
    return body


def check(root, tag=None, publishing=False):
    version = current_version(root)
    ensure(obj(root, PLUGIN).get("version") == version, "VERSION and plugin manifest disagree")
    market = obj(root, MARKET)
    plugins = [p for p in market["plugins"] if p.get("name") == "orchestra"]
    ensure(len(plugins) == 1 and plugins[0].get("source") == "./global", "Marketplace source missing or ambiguous")
    ensure("version" not in plugins[0], "Do not duplicate plugin.version in marketplace entry")
    if tag is not None:
        ensure(tag == "v" + version, "Tag does not match VERSION")
    ensure(obj(root, BASELINE) == baseline(root, version), "Doctor baseline stale")
    ensure(obj(root, f"v{version}-manifest.json") == manifest(root), "Stock manifest stale")
    status = obj(root, STATUS)
    ensure(status.get("version") == version, "Release evidence version mismatch")
    for key in ("claude_code_real", "comparative_tokens"):
        ensure(type(status.get(key)) is bool, "Invalid release evidence flag")
    ensure(isinstance(status.get("evidence"), str) and status["evidence"].strip(), "Missing validation evidence")
    ensure("## Unreleased" in read(root, "CHANGELOG.md").decode(), "CHANGELOG missing Unreleased section")
    body = notes(root, version)
    if publishing and "-rc." not in version:
        ensure(status["claude_code_real"], "Stable release blocked: real Claude validation required")
        if not status["comparative_tokens"]:
            print("WARNING: Controlled token comparison pending", file=sys.stderr)
    return version, status, body


def write_changes(root, changes):
    # Preflight all destinations; stage all bytes before replacing individual files.
    for rel in changes:
        path = root / rel
        ensure(not any(p.is_symlink() for p in (path, *path.parents)), "Unsafe destination " + rel)
        ensure(path.parent.is_dir() and (not path.exists() or path.is_file()), "Invalid destination " + rel)
    with tempfile.TemporaryDirectory(dir=root) as temp:
        for i, raw in enumerate(changes.values()):
            (Path(temp) / str(i)).write_bytes(raw)
        for i, rel in enumerate(changes):
            (Path(temp) / str(i)).replace(root / rel)


def prepare(root, version, apply, day):
    old = current_version(root)
    ensure(parse_version(version) > parse_version(old), "Version must increase")
    ensure(not (root / f"v{version}-manifest.json").exists(), "Manifest already exists; never rewrite release history")
    # Published manifests are historical snapshots, not the current working tree.
    previous = f"v{old}-manifest.json"
    changes = {}
    ensure((root / previous).is_file(), "Import the known previous stock manifest before preparing a new release")
    changes["VERSION"] = (version + "\n").encode()
    plugin = obj(root, PLUGIN)
    plugin["version"] = version
    changes[PLUGIN] = encoded(plugin)
    # Marketplaces sourced from the plugin directory inherit plugin.json version.
    market = obj(root, MARKET)
    for entry in market["plugins"]:
        if entry.get("name") == "orchestra":
            entry.pop("version", None)
    if market != obj(root, MARKET):
        changes[MARKET] = encoded(market)
    changes[STATUS] = encoded({"version": version, "claude_code_real": False, "comparative_tokens": False,
                               "evidence": "Validation of real Claude Code and equivalent token workloads pending."})
    log = read(root, "CHANGELOG.md").decode()
    m = re.search(r"^## Unreleased\s*\n", log, re.M)
    ensure(m is not None, "Add ## Unreleased with notes first")
    end = next((h.start() for h in re.finditer(r"^## ", log, re.M) if h.start() >= m.end()), len(log))
    body = log[m.end():end].strip()
    ensure(bool(body) and not body.startswith("<!--"), "Unreleased notes are empty")
    changes["CHANGELOG.md"] = (log[:m.start()] + "## Unreleased\n\n## " + version + " — " + day + "\n" + body + "\n\n" + log[end:]).encode()
    changes[BASELINE] = encoded(baseline(root, version))
    changes[f"v{version}-manifest.json"] = encoded(manifest(root, changes))
    if apply:
        write_changes(root, changes)
        check(root)
    return changes


def package(root, out, tag):
    version, status, body = check(root, tag, publishing=True)
    ensure(out.is_dir(), "Output directory must exist")
    # git archive only ships tracked files; no local credentials, caches or .git.
    clean = subprocess.check_output(["git","status","--porcelain","--untracked-files=no"],cwd=root,text=True)
    ensure(not clean.strip(), "Tracked changes present; commit the candidate first")
    sha = subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip()
    name = f"Orchestra-{version}.zip"
    target = out / name
    ensure(not target.exists(), "Asset already exists")
    subprocess.run(["git","archive","--format=zip","--prefix=Orchestra-"+version+"/","-o",str(target),"HEAD"],cwd=root,check=True)
    with zipfile.ZipFile(target) as z:
        ensure(z.testzip() is None, "Invalid ZIP")
    (out/"SHA256SUMS.txt").write_text(f"{digest(target.read_bytes())}  {name}\n",encoding="utf-8")
    (out/"RELEASE_NOTES.md").write_text(f"# Orchestra {version}\n\n{body}\n\nCommit: `{sha}`\n\nValidation: {status['evidence']}\n- Real Claude Code: {status['claude_code_real']}\n- Comparative token measurement: {status['comparative_tokens']}\n",encoding="utf-8")
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="action",required=True)
    p=subs.add_parser("prepare");p.add_argument("version");p.add_argument("--apply",action="store_true")
    p=subs.add_parser("check");p.add_argument("--tag");p.add_argument("--publishing",action="store_true")
    p=subs.add_parser("package");p.add_argument("--tag",required=True);p.add_argument("--out",type=Path,required=True)
    a=parser.parse_args()
    try:
        if a.action=="prepare": print(("APPLY" if a.apply else "PREVIEW"),*prepare(ROOT,a.version,a.apply,date.today().isoformat()),sep="\n")
        elif a.action=="check": print("OK",check(ROOT,a.tag,a.publishing)[0])
        else: print(package(ROOT,a.out.resolve(),a.tag))
    except (OSError,ValueError,TypeError,KeyError,subprocess.CalledProcessError) as e:
        print("Release check failed:",e,file=sys.stderr);return 1
    return 0
if __name__=="__main__":
    sys.exit(main())
