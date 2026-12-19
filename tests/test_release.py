import contextlib
import io
import importlib.util
import json
import shutil
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("release", ROOT / "scripts/release.py")
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)


class ReleaseTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "repo"
        shutil.copytree(ROOT, self.root, ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc"))

    def test_strict_versions_and_tag(self):
        v = release.current_version(self.root)
        self.assertEqual(release.check(self.root, "v" + v)[0], v)
        for invalid in ("2.5", "02.5.0", "2.5.0-rc.0", "2.5.0-rc1", "v2.5.0"):
            with self.assertRaises(ValueError):
                release.parse_version(invalid)
        with self.assertRaisesRegex(ValueError, "Tag"):
            release.check(self.root, "v0.0.0")

    def test_manifest_detects_tampering(self):
        p = next((self.root / "global/agents").glob("*.md"))
        p.write_text(p.read_text() + "\nchanged\n")
        with self.assertRaisesRegex(ValueError, "baseline|manifest"):
            release.check(self.root)

    def test_duplicate_marketplace_version(self):
        p = self.root / release.MARKET
        data = json.loads(p.read_text())
        data["plugins"][0]["version"] = release.current_version(self.root)
        p.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            release.check(self.root)

    def test_prepare_preview_and_historical_immutability(self):
        v = release.current_version(self.root)
        new = ".".join(v.split(".")[:2]) + "." + str(release.parse_version(v)[2]+1) + "-rc.1"
        p = self.root / "CHANGELOG.md"
        p.write_text(p.read_text().replace("## Unreleased\n", "## Unreleased\n\n- Fixture change\n", 1))
        previous = self.root / f"v{v}-manifest.json"
        original = previous.read_bytes()
        changes = release.prepare(self.root, new, False, "2026-12-18")
        self.assertIn(f"v{new}-manifest.json", changes)
        self.assertEqual(release.current_version(self.root), v)
        release.prepare(self.root, new, True, "2026-12-18")
        self.assertEqual(previous.read_bytes(), original)
        self.assertEqual(release.check(self.root)[0], new)
        with self.assertRaises(ValueError):
            release.prepare(self.root, new, True, "2026-12-18")

    def test_stable_requires_real_validation(self):
        v = release.current_version(self.root)
        major, minor, patch, _ = release.parse_version(v)
        new = f"{major}.{minor}.{patch+1}"
        p = self.root / "CHANGELOG.md"
        p.write_text(p.read_text().replace("## Unreleased\n", "## Unreleased\n\n- Test stable\n", 1))
        release.prepare(self.root, new, True, "2026-12-18")
        with self.assertRaisesRegex(ValueError, "Stable release blocked"):
            release.check(self.root, "v"+new, publishing=True)

        with self.assertRaisesRegex(ValueError, "Stable release blocked"):
            release.package(self.root, Path(self.temp.name), "v"+new)

        status_path = self.root / release.STATUS
        status = json.loads(status_path.read_text())
        status["comparative_tokens"] = True
        status_path.write_text(json.dumps(status))
        with self.assertRaisesRegex(ValueError, "Stable release blocked"):
            release.check(self.root, "v"+new, publishing=True)
        status["claude_code_real"] = True
        status["comparative_tokens"] = False
        status_path.write_text(json.dumps(status))
        warning = io.StringIO()
        with contextlib.redirect_stderr(warning):
            self.assertEqual(release.check(self.root, "v"+new, publishing=True)[0], new)
        self.assertIn("Controlled token comparison pending", warning.getvalue())
        self.assertFalse(json.loads(status_path.read_text())["comparative_tokens"])

    def test_archive_excludes_untracked_and_rejects_dirty(self):
        # Exercise archive mechanics on a temporary candidate independently
        # of the live stable release's validation status.
        major, minor, patch, _ = release.parse_version(release.current_version(self.root))
        candidate = f"{major}.{minor}.{patch+1}-rc.1"
        notes = self.root / "CHANGELOG.md"
        notes.write_text(notes.read_text().replace("## Unreleased\n", "## Unreleased\n\n- Archive fixture\n", 1))
        release.prepare(self.root, candidate, True, "2026-12-19")

        def git(*args):
            subprocess.run(["git", *args], cwd=self.root, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        git("init")
        git("add", ".")
        git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-m", "fixture")
        (self.root / "PRIVATE.txt").write_text("untracked fixture")
        out = Path(self.temp.name) / "out"
        out.mkdir()
        v = release.current_version(self.root)
        archive = release.package(self.root, out, "v"+v)
        with zipfile.ZipFile(archive) as z:
            self.assertIsNone(z.testzip())
            self.assertNotIn(f"Orchestra-{v}/PRIVATE.txt", z.namelist())
            self.assertEqual(z.read(f"Orchestra-{v}/VERSION").decode().strip(), v)
        self.assertTrue((out / "SHA256SUMS.txt").read_text().startswith(release.digest(archive.read_bytes())))
        (self.root / "README.md").write_text("dirty")
        with self.assertRaisesRegex(ValueError, "Tracked changes"):
            release.package(self.root, out, "v"+v)
