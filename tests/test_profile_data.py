"""Profile format version, the copy made before migrating, and a real update."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "global/skills/orquestar")]
import mission
import orchestra as app
import panel
import profile_data

spec = importlib.util.spec_from_file_location("release_tool", REPO / "scripts/release.py")
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)


def snapshot(folder):
    return {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.rglob("*")) if p.is_file()}


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def fill(profile, project):
    """What a 2.9 panel leaves behind, plus a project it manages."""
    write(profile / "projects.json", json.dumps({"abc": dict(name="Web", root=str(project))}).encode())
    write(profile / "routes29.json", b'{"active": "personalizado", "profiles": {}}\r\n')
    write(profile / "level0-models.json", b"[]")
    write(profile / "templates29/one.json", b'{"items": {}, "undo": null}')
    write(profile / "contracts28/two.json", b"{}")
    write(profile / "changes/abc/T001.json", b"{}")
    write(profile / "logs/T001.log", b"salida\n")
    write(profile / "paused", b"")
    write(project / ".ai/tareas.json", b'{"version": 1, "tasks": []}')
    write(project / "index.html", "<h1>Campaña</h1>\n".encode())


class Profile(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.home, self.project = self.base / "profile", self.base / "project"
        env = patch.dict(os.environ, ORCHESTRA_HOME=str(self.home))
        env.start()
        self.addCleanup(env.stop)

    def marker(self):
        return json.loads((self.home / "schema.json").read_text(encoding="utf-8"))

    def config(self):
        return {k: v for k, v in snapshot(self.home).items() if k.split("/")[0] in profile_data.CONFIG}

    def test_new_profile(self):
        self.assertIsNone(profile_data.prepare())
        self.assertEqual(self.marker(), dict(version=1))
        self.assertFalse((self.home / "backups").exists())

    def test_profile_from_2_9_is_copied_once_and_left_as_it_was(self):
        fill(self.home, self.project)
        before, project, config = snapshot(self.home), snapshot(self.project), self.config()
        copy = profile_data.prepare()
        self.assertEqual(snapshot(copy), config)
        after = snapshot(self.home)
        self.assertEqual({k: after[k] for k in before}, before)
        added = set(after) - set(before)
        self.assertEqual({k for k in added if not k.startswith("backups/")}, {"schema.json"})
        self.assertEqual(snapshot(self.project), project)
        self.assertIsNone(profile_data.prepare())
        self.assertEqual(len(list((self.home / "backups").iterdir())), 1)

    def test_failed_migration_puts_everything_back(self):
        fill(self.home, self.project)
        before = self.config()

        def broken(root):
            (root / "projects.json").write_bytes(b"half")
            (root / "templates29/one.json").unlink()
            raise KeyError("boom")

        with patch.dict(profile_data.MIGRATIONS, {0: broken}), self.assertRaises(KeyError):
            profile_data.prepare()
        self.assertEqual(self.config(), before)
        self.assertEqual(self.marker(), dict(version=0))
        profile_data.prepare()
        self.assertEqual(self.marker(), dict(version=1))

    def test_interrupted_migration_restarts_from_its_copy(self):
        fill(self.home, self.project)
        before = self.config()
        copy = profile_data.backup(self.home, 0)
        (self.home / "projects.json").write_bytes(b"half")
        (self.home / "schema.json").write_text(json.dumps(dict(version=0, copy=copy.name)))
        profile_data.prepare()
        self.assertEqual(self.config(), before)
        # What was there before restoring is kept as well.
        self.assertIn(b"half", [p.read_bytes() for p in (self.home / "backups").glob("*/projects.json")])

    def test_interrupted_migration_without_its_copy_changes_nothing(self):
        fill(self.home, self.project)
        (self.home / "schema.json").write_text('{"version": 0, "copy": "gone"}')
        before = snapshot(self.home)
        with self.assertRaisesRegex(ValueError, "falta su copia"):
            profile_data.prepare()
        self.assertEqual(snapshot(self.home), before)

    def test_newer_or_unreadable_data_is_not_touched(self):
        for content, message in ((b'{"version": 2}', "más nueva"), (b"{", "No se puede leer"),
                                 (b'{"version": "1"}', "No se puede leer")):
            write(self.home / "schema.json", content)
            write(self.home / "projects.json", b"{}")
            before = snapshot(self.home)
            with self.assertRaisesRegex(ValueError, message):
                profile_data.prepare()
            self.assertEqual(snapshot(self.home), before)

    def test_both_panel_entries_prepare_the_profile(self):
        with patch.object(sys, "argv", ["mission.py", "list"]), patch("builtins.print"):
            mission.main()
        self.assertEqual(self.marker(), dict(version=1))
        (self.home / "schema.json").unlink()
        with patch.object(sys, "argv", ["panel.py", "--serve"]), patch.object(mission, "serve"):
            self.assertEqual(panel.main(), 0)
        self.assertEqual(self.marker(), dict(version=1))


class Update(unittest.TestCase):
    """orchestra.py from an older release to this code, using a local Git origin."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.origin = self.base / "origin"
        self.origin.mkdir()
        config = patch.multiple(app, HOME=self.base / "local", REMOTE=self.origin.as_uri())
        config.start()
        self.addCleanup(config.stop)
        self.git("init", "-q")
        self.git("config", "user.name", "Local")
        self.git("config", "user.email", "local@example.invalid")
        self.git("config", "core.autocrlf", "false")

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.origin), *args], check=True, capture_output=True)

    def publish(self, version):
        (self.origin / "VERSION").write_bytes(version.encode())
        (self.origin / f"v{version}-manifest.json").write_bytes(release.encoded(release.manifest(self.origin)))
        self.git("add", "-A")
        self.git("commit", "-qm", version)
        self.git("tag", "-a", "v" + version, "-m", version)

    def manager(self, action):
        with patch.object(sys, "argv", ["orchestra.py", action]), patch("builtins.print"):
            self.assertEqual(app.main(), 0)

    def test_update_keeps_profile_and_projects_byte_for_byte(self):
        # An older release: a panel that knows nothing about profile versions.
        for name in ("agents/a.md", "project-template/a.md", "skills/orquestar/mission.py",
                     ".claude-plugin/plugin.json"):
            write(self.origin / "global" / name, b"old")
        write(self.origin / "LICENSE", b"license")
        self.publish("2.9.0")
        self.manager("instalar")
        profile, project = app.HOME / "perfil", self.base / "project"
        fill(profile, project)
        before, files = snapshot(profile), snapshot(project)

        # The new release is the code in this checkout.
        shutil.rmtree(self.origin / "global")
        shutil.copytree(REPO / "global", self.origin / "global",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        self.publish("9.0.0")
        self.manager("actualizar")
        self.assertEqual(snapshot(profile), before)
        installed = app.HOME / "9.0.0/global/skills/orquestar/mission.py"
        subprocess.run([sys.executable, "-B", str(installed), "list"], check=True, capture_output=True,
                       cwd=app.HOME, env=dict(os.environ, ORCHESTRA_HOME=str(profile)))

        after = snapshot(profile)
        self.assertEqual({k: after[k] for k in before}, before)
        self.assertEqual(json.loads((profile / "schema.json").read_bytes()), dict(version=1))
        self.assertEqual(snapshot(project), files)


if __name__ == "__main__":
    unittest.main()
