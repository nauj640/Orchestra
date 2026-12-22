"""Offline update and rollback using a temporary local Git remote."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import orchestra as app


class Manager(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.repo = base / "remote"
        self.repo.mkdir()
        config = patch.multiple(app, HOME=base / "local", REMOTE=self.repo.as_uri())
        config.start()
        self.addCleanup(config.stop)
        self.git("init", "-q")
        self.git("config", "user.name", "Local")
        self.git("config", "user.email", "local@example.invalid")
        for key in ("agents", "skills/orquestar", "project-template", ".claude-plugin"):
            (self.repo / "global" / key).mkdir(parents=True)
        for key in ("LICENSE", "global/.claude-plugin/plugin.json", "global/agents/a.md",
                    "global/project-template/a.md"):
            (self.repo / key).write_bytes(b"{}")
        self.release("2.7.0")

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.repo), *args], check=True, capture_output=True)

    def release(self, tag, invalid=False):
        (self.repo / "VERSION").write_bytes(tag.encode())
        (self.repo / app.PANEL).write_bytes(tag.encode())
        manifest = {}
        for rel in (str(app.PANEL.as_posix()), "global/agents/a.md", "global/project-template/a.md"):
            key = rel.replace("global/project-template/", "project-template/")
            manifest[key] = hashlib.sha256((self.repo / rel).read_bytes()).hexdigest()
        if invalid:
            manifest[app.PANEL.as_posix()] = "invalid"
        (self.repo / f"v{tag}-manifest.json").write_text(json.dumps(manifest))
        self.git("add", ".")
        self.git("commit", "-qm", tag)
        self.git("tag", "-a", "v" + tag, "-m", tag)

    def run_command(self, *args):
        with patch.object(sys, "argv", ["orchestra.py", *args]):
            return app.main()

    def test_update_and_rollback(self):
        self.run_command("instalar")
        profile = app.HOME / "perfil"
        profile.mkdir()
        registry = profile / "projects.json"
        registry.write_bytes(b'{"keep":true}')
        self.release("2.9.0")
        self.release("2.10.0")
        self.release("3.0.0-rc.2")
        self.run_command("comprobar")
        self.assertEqual(app.state(), ("2.7.0", None))
        self.run_command("actualizar")
        self.assertEqual(app.state(), ("2.10.0", "2.7.0"))
        self.run_command("volver")
        self.assertEqual(app.state(), ("2.7.0", "2.10.0"))
        self.assertEqual(registry.read_bytes(), b'{"keep":true}')

    def test_bad_download(self):
        self.run_command("instalar")
        self.release("2.8.0", invalid=True)
        with self.assertRaises(ValueError):
            self.run_command("actualizar")
        self.assertEqual(app.state(), ("2.7.0", None))

    def test_local_candidate(self):
        self.release("2.8.0-rc.5")
        self.run_command("instalar", "--desde", str(self.repo))
        self.run_command("actualizar")
        self.assertEqual(app.state(), ("2.8.0-rc.5", None))
        self.release("2.8.0")
        self.run_command("actualizar")
        self.assertEqual(app.state(), ("2.8.0", "2.8.0-rc.5"))
