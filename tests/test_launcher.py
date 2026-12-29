"""The installed launcher against this code: one instance, assistant, close, update and go back."""
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "installer"), str(REPO / "global/skills/orquestar"),
                str(REPO / "tests")]
import app_mode
import launcher
import orchestra as app

spec = importlib.util.spec_from_file_location("release_tool", REPO / "scripts/release.py")
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)
BROKEN = b"import json,os,pathlib\n" \
         b"p=pathlib.Path(os.environ['ORCHESTRA_HOME'])/'projects.json'\n" \
         b"p.write_text('broken by the new version')\nraise SystemExit('boom')\n"


def git(where, *args):
    subprocess.run(["git", "-C", str(where), *args], check=True, capture_output=True)


def api(url, op, **extra):
    base = url.rsplit("/", 1)[0]
    page = urllib.request.urlopen(url, timeout=10).read().decode()
    token = re.search(r"'X-Orchestra-Token': '([^']+)'", page)[1]
    request = urllib.request.Request(base + "/api/app", json.dumps(dict(op=op, **extra)).encode(),
        {"X-Orchestra-Token": token, "Content-Type": "application/json", "Origin": base})
    try:
        with urllib.request.urlopen(request, timeout=60) as answer:
            return json.load(answer)
    except urllib.error.HTTPError as error:
        return json.load(error)


class Installed(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.origin, self.app = self.base / "origin", self.base / "app"
        self.profile = self.base / "local" / "perfil"
        for folder in (self.origin, self.app, self.profile):
            folder.mkdir(parents=True)
        for patched in (patch.multiple(app, HOME=self.base / "local", REMOTE=self.origin.as_uri()),
                        patch.object(launcher, "APP", self.app),
                        patch.dict(os.environ, ORCHESTRA_HOME=str(self.profile), ORCHESTRA_QUIET="1"),
                        patch("builtins.print")):
            patched.start()
            self.addCleanup(patched.stop)
        launcher.environment()
        git(self.origin, "init", "-q")
        git(self.origin, "config", "user.name", "Local")
        git(self.origin, "config", "user.email", "local@example.invalid")
        git(self.origin, "config", "core.autocrlf", "false")
        shutil.copytree(REPO / "global", self.origin / "global",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        (self.origin / "LICENSE").write_bytes(b"license")
        self.publish("9.0.0")
        self.payload(self.origin)

    def publish(self, version):
        (self.origin / "VERSION").write_bytes(version.encode())
        (self.origin / f"v{version}-manifest.json").write_bytes(release.encoded(release.manifest(self.origin)))
        git(self.origin, "add", "-A")
        git(self.origin, "commit", "-qm", version)
        git(self.origin, "tag", "-a", "v" + version, "-m", version)

    def payload(self, source):
        shutil.rmtree(self.app / "payload", ignore_errors=True)
        shutil.copytree(source, self.app / "payload", ignore=shutil.ignore_patterns(".git"))

    def start_launcher(self):
        result = []
        thread = threading.Thread(target=lambda: result.append(launcher.run()), daemon=True)
        thread.start()
        self.addCleanup(lambda: (launcher.stop(), thread.join(20)))
        return thread, result, self.url()

    def url(self, other_than=None):
        end = time.monotonic() + 60
        while time.monotonic() < end:
            try:
                url = json.loads(launcher.running().read_text())["url"]
                pid = json.loads(launcher.running().read_text())["pid"]
                if pid != other_than:
                    urllib.request.urlopen(url, timeout=2)
                    return url
            except (OSError, ValueError, KeyError):
                pass
            time.sleep(0.1)
        self.fail("the panel did not start: " + launcher.log_file().read_text(errors="replace")[-2000:])

    def test_setup_never_goes_back_and_replaces_a_newer_build(self):
        self.assertEqual(launcher.setup(), 0)
        self.assertEqual(app.state(), ("9.0.0", None))
        self.assertEqual(launcher.setup(), 0)
        page = self.origin / "global/skills/orquestar/mission.html"
        page.write_bytes(page.read_bytes() + b"<!-- new build -->")
        (self.origin / "v9.0.0-manifest.json").write_bytes(release.encoded(release.manifest(self.origin)))
        self.payload(self.origin)
        launcher.setup()
        self.assertTrue((app.HOME / "9.0.0/global/skills/orquestar/mission.html").read_bytes()
                        .endswith(b"<!-- new build -->"))
        (self.app / "payload/VERSION").write_text("8.0.0")
        launcher.setup()
        self.assertEqual(app.state()[0], "9.0.0")

    def test_one_instance_assistant_project_and_close(self):
        launcher.setup()
        thread, result, url = self.start_launcher()
        with patch.object(launcher, "open_browser") as opened:
            self.assertEqual(launcher.run(), 0)  # second double click
        opened.assert_called_once_with(url)
        self.assertTrue(api(url, "status")["assistant"])
        projects = self.base / "Documentos"
        with patch.dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1"):
            self.assertIn("error", api(url, "create-project", name="a/b", folder=str(projects)))
            made = api(url, "create-project", name="Mi campaña", folder=str(projects))
        self.assertIn("project", made, made)
        self.assertTrue((Path(made["root"]) / ".ai/politica.json").is_file())
        registry = json.loads((self.profile / "projects.json").read_bytes())
        self.assertNotIn("readonly", registry[made["project"]])
        self.assertIn("Ya existe", api(url, "create-project", name="Mi campaña", folder=str(projects))["error"])
        self.assertFalse(api(url, "status")["assistant"])
        self.assertEqual(api(url, "quit"), {})
        thread.join(20)
        self.assertEqual(result, [0])
        self.assertFalse(launcher.running().exists())

    def test_stop_and_uninstall_keep_profile_and_projects(self):
        launcher.setup()
        thread, result, _ = self.start_launcher()
        project = self.base / "project"
        project.mkdir()
        (project / "a.txt").write_bytes(b"mine")
        (self.profile / "projects.json").write_text(json.dumps({"a": dict(name="p", root=str(project))}))
        kept = (self.profile / "projects.json").read_bytes()
        self.assertEqual(launcher.uninstall(purge=False), 0)
        thread.join(20)
        self.assertFalse((app.HOME / "9.0.0").exists())
        self.assertFalse((app.HOME / "estado.json").exists())
        self.assertEqual((self.profile / "projects.json").read_bytes(), kept)
        shutil.rmtree(self.profile / "logs")
        with patch.object(sys, "stdout", None), patch.object(sys, "stderr", None):
            self.assertEqual(launcher.main(["--uninstall", "--purge"]), 0)  # as under pythonw
            sys.stdout.close()
        self.assertFalse(app.HOME.exists())
        self.assertEqual((project / "a.txt").read_bytes(), b"mine")

    def test_update_and_go_back(self):
        launcher.setup()
        project = self.base / "project"
        (project / ".ai").mkdir(parents=True)
        git(project, "init", "-q")
        (project / "a.txt").write_bytes(b"mine")
        (project / ".ai/tareas.json").write_bytes(b'{"version": 1, "source": "s", "tasks": []}')
        for name, content in (("projects.json", json.dumps({"a": dict(name="p", root=str(project))})),
                              ("routes29.json", '{"active": "personalizado", "profiles": {}}\r\n'),
                              ("level0-models.json", "[]"), ("templates29/x.json", '{"items": {}}'),
                              ("contracts28/y.json", "{}"), ("changes/a/T001.json", "{}")):
            (self.profile / name).parent.mkdir(parents=True, exist_ok=True)
            (self.profile / name).write_bytes(content.encode())

        def snapshot(folder):
            return {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*")
                    if p.is_file() and p.relative_to(folder).parts[0] not in
                    ("logs", ".git", "aviso.json", "schema.json", "backups")}

        config, files = snapshot(self.profile), snapshot(project)
        self.publish("9.1.0")
        process, url = launcher.update(0)
        self.addCleanup(launcher.kill, process)
        self.assertTrue(url)
        self.assertEqual(app.state(), ("9.1.0", "9.0.0"))
        self.assertIn("9.1.0", (self.profile / "aviso.json").read_text())
        self.assertEqual(snapshot(self.profile), config)
        self.assertEqual(snapshot(project), files)
        self.assertIsNone(launcher.pending())
        launcher.kill(process)

        (self.origin / "global/skills/orquestar/mission.py").write_bytes(BROKEN)
        self.publish("9.2.0")
        before = (self.profile / "projects.json").read_bytes()
        process, url = launcher.update(0)
        self.addCleanup(launcher.kill, process)
        self.assertTrue(url)
        self.assertEqual(app.state()[0], "9.1.0")
        self.assertEqual((self.profile / "projects.json").read_bytes(), before)
        self.assertIn("no arrancó", json.loads((self.profile / "aviso.json").read_bytes())["text"])

    def test_update_cut_short_is_undone_at_the_next_start(self):
        launcher.setup()
        (self.profile / "projects.json").write_bytes(b"{}")
        (self.origin / "global/skills/orquestar/mission.py").write_bytes(BROKEN)
        self.publish("9.2.0")
        launcher.copy_profile()
        launcher.mark(dict(before="9.0.0"))
        launcher.manager("actualizar")  # the computer goes off here
        process, url = launcher.conclude(0)
        self.addCleanup(launcher.kill, process)
        self.assertTrue(url)
        self.assertEqual(app.state()[0], "9.0.0")
        self.assertEqual((self.profile / "projects.json").read_bytes(), b"{}")
        self.assertIsNone(launcher.pending())

    def test_reinstall_after_an_unfinished_undo_does_not_bring_back_the_broken_version(self):
        launcher.setup()
        (self.profile / "projects.json").write_bytes(b"{}")
        (self.origin / "global/skills/orquestar/mission.py").write_bytes(BROKEN)
        self.publish("9.2.0")
        launcher.copy_profile()
        launcher.manager("actualizar")
        (self.profile / "projects.json").write_text("broken by the new version")
        launcher.mark(dict(before="9.0.0", rollback="9.2.0"))  # the computer goes off here
        shutil.copyfile(REPO / "global/skills/orquestar/mission.py",
                        self.origin / "global/skills/orquestar/mission.py")
        self.publish("9.3.0")
        self.payload(self.origin)
        self.assertEqual(launcher.setup(), 0)
        self.assertEqual(app.state(), ("9.3.0", "9.0.0"))
        self.assertIsNone(launcher.pending())
        self.assertEqual((self.profile / "projects.json").read_bytes(), b"{}")

    def test_killing_the_launcher_closes_its_panel(self):
        launcher.setup()
        code = ("import sys,pathlib; sys.path[:0]=sys.argv[1:3]; import orchestra,launcher; "
                "orchestra.HOME=pathlib.Path(sys.argv[3]); launcher.APP=pathlib.Path(sys.argv[4]); "
                "launcher.environment(); sys.exit(launcher.run())")
        process = subprocess.Popen([sys.executable, "-c", code, str(REPO), str(REPO / "installer"),
                                    str(app.HOME), str(self.app)])
        self.addCleanup(launcher.kill, process)
        url = self.url()
        process.kill()  # as from the Task Manager: the panel is not told anything
        process.wait(20)
        self.assertTrue(launcher.orphan_gone(20))
        with self.assertRaises(OSError):
            urllib.request.urlopen(url, timeout=2)

    def test_failed_copy_keeps_the_current_panel(self):
        launcher.setup()
        self.publish("9.1.0")
        with patch.object(launcher, "copy_profile", side_effect=OSError("disk full")):
            process, url = launcher.update(0)
        self.addCleanup(launcher.kill, process)
        self.assertTrue(url)
        self.assertEqual(app.state()[0], "9.0.0")

    def test_reinstalling_repairs_a_damaged_or_missing_copy(self):
        launcher.setup()
        page = app.HOME / "9.0.0/global/skills/orquestar/mission.html"
        page.unlink()
        self.assertEqual(launcher.main(["--setup"]), 0)
        self.assertTrue(page.is_file())
        shutil.rmtree(app.HOME / "9.0.0")
        self.assertEqual(launcher.main(["--setup"]), 0)
        self.assertTrue(page.is_file())

    def test_full_disk_during_an_update_keeps_the_panel_open(self):
        launcher.setup()
        self.publish("9.1.0")
        full = OSError(28, "No space left on device")
        real = Path.write_text

        def write(path, *args, **kwargs):
            if path.name == "aviso.json":
                raise full
            return real(path, *args, **kwargs)

        with patch.object(launcher.shutil, "copytree", side_effect=full), patch.object(Path, "write_text", write):
            process, url = launcher.update(0)
        self.addCleanup(launcher.kill, process)
        self.assertTrue(url)
        self.assertEqual(app.state()[0], "9.0.0")
        self.assertFalse((app.HOME / "copia-antes-de-actualizar").exists())

    def test_a_damaged_newer_version_is_not_reported_as_installed(self):
        launcher.setup()
        self.publish("9.1.0")
        launcher.manager("actualizar")
        (app.HOME / "9.1.0/global/skills/orquestar/mission.html").unlink()
        self.assertEqual(launcher.setup(), 1)
        self.assertEqual(app.state()[0], "9.1.0")

    def test_unreadable_state_is_repaired_without_going_back(self):
        launcher.setup()
        self.publish("9.1.0")
        launcher.manager("actualizar")
        for content in ("", "{}", "[1]"):
            (app.HOME / "estado.json").write_text(content)
            self.assertEqual(launcher.main(["--setup"]), 0, content)
            self.assertEqual(app.state()[0], "9.1.0")

    def test_a_damaged_registry_does_not_stop_the_panel(self):
        import mission
        for content in ("{", "[]", '{"a": {"name": "p"}}', '{"a": 1}'):
            (self.profile / "projects.json").write_text(content)
            mission.recover_orphans()
            self.assertFalse(mission.busy())

    def test_a_proxy_does_not_hide_the_local_panel(self):
        launcher.setup()
        dead = "http://127.0.0.1:9"
        with patch.dict(os.environ, HTTP_PROXY=dead, http_proxy=dead, NO_PROXY="", no_proxy=""), \
             patch.object(urllib.request, "_opener", None):
            process, url = launcher.start(0)
            self.addCleanup(launcher.kill, process)
            self.assertTrue(url)
            launcher.running().write_text(json.dumps(dict(url=url, pid=process.pid)))
            self.assertFalse(launcher.orphan_gone(1))  # it is alive, whatever the proxy says

    def test_an_interrupted_task_does_not_block_updating(self):
        import mission
        project = self.base / "project"
        project.mkdir()
        git(project, "init", "-q")
        (project / ".ai").mkdir()
        task = dict(id="T001", title="t", agent="implementador", acceptance="a", reads=[], writes=["a.txt"],
                    checks=["manual"], depends=[], references=[], attempts=1, history=[], status="RUNNING",
                    worker=dict(reserved_at=0, ticket="a" * 32, phase="active", can_pause=False))
        (project / ".ai/tareas.json").write_text(json.dumps(dict(version=1, source="s", tasks=[task])))
        (self.profile / "projects.json").write_text(json.dumps({"a": dict(name="p", root=str(project))}))
        self.assertFalse(mission.busy())
        mission.recover_orphans()
        saved = json.loads((project / ".ai/tareas.json").read_text(encoding="utf-8"))["tasks"][0]
        self.assertNotIn("worker", saved)
        self.assertEqual(saved["status"], "FAILED")

    def test_update_is_refused_while_tasks_run(self):
        with patch.object(app_mode, "enabled", return_value=True), \
             patch.object(app_mode, "check_update", return_value=dict(version="9.1.0")):
            self.assertEqual(app_mode.action(dict(op="update"), lambda: False, None)[1], launcher.UPDATE)
            with self.assertRaisesRegex(ValueError, "tareas en curso"):
                app_mode.action(dict(op="update"), lambda: True, None)


class Offline(unittest.TestCase):
    def test_no_network_is_not_an_error(self):
        app_mode.update_cache.clear()
        with patch.dict(os.environ, ORCHESTRA_MANAGER=str(REPO)), \
             patch.object(app, "latest", side_effect=ValueError("offline")):
            self.assertEqual(app_mode.check_update(), {})

    def test_news_takes_only_the_plain_section(self):
        body = json.dumps(dict(body="# Orchestra 9\n\n### Novedades\n- Uno\n\n### Detalle\n- Technical\n")).encode()
        import io
        with patch("urllib.request.urlopen", return_value=io.BytesIO(body)):
            self.assertEqual(app_mode.news("9.0.0"), "- Uno")


if __name__ == "__main__":
    unittest.main()
