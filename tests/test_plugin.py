import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "global"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class PluginTests(unittest.TestCase):
    def test_manifest_version_components_and_source(self):
        manifest = json.loads((PLUGIN / ".claude-plugin/plugin.json").read_text())
        market = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text())
        entry = market["plugins"][0]
        self.assertEqual((ROOT / entry["source"]).resolve(), PLUGIN)
        self.assertEqual(entry["name"], manifest["name"])
        self.assertEqual(manifest["version"], (ROOT / "VERSION").read_text().strip())
        self.assertEqual(len(list((PLUGIN / "agents").glob("*.md"))), 6)
        self.assertEqual(len(list((PLUGIN / "skills").glob("*/SKILL.md"))), 12)
        self.assertTrue((PLUGIN / "skills/crear-agente/crear_agente.py").is_file())
        self.assertTrue((PLUGIN / "skills/flujo/SKILL.md").is_file())

    def test_bootstrap_preview_apply_preserves_existing(self):
        boot = load("init_project", PLUGIN / "skills/bootstrap/init_project.py")
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "CLAUDE.md").write_text("custom")
            self.assertEqual(boot.initialize(root), 2)
            self.assertFalse((root / ".ai").exists())
            self.assertEqual(boot.initialize(root, True), 2)
            self.assertEqual((root / "CLAUDE.md").read_text(), "custom")
            self.assertTrue((root / ".ai/politica.json").is_file())
            self.assertFalse((root / ".claude/agents").exists())
            self.assertEqual(boot.initialize(root, True), 2)

    def test_migration_from_v22_preserves_custom_and_excludes_plugin_metadata(self):
        installer = load("inst", ROOT / "install.py")
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            project = root / "project"
            project.mkdir()
            glob = root / "global"
            # Stock v2.2 skill unchanged, customized CLAUDE instructions.
            old = '---\nname: resume\ndescription: Retoma el trabajo verificando estado, Git y tareas pendientes.\ndisable-model-invocation: true\n---\nLee .ai/handoff.md, fuente aprobada y .ai/tareas.json si existen; si solo hay handoff.md antiguo, léelo y ofrece migrarlo. Contrasta rama/HEAD, diff, archivos y checks. Si algo no coincide, informa antes de editar. Nunca relances tareas RUNNING sin verificar que no hay un agente vivo; coordina recuperación con /orquestar. No repitas intentos fallidos sin una estrategia diferente. Pregunta antes de aplicar cambios permanentes propuestos y continúa el paso autorizado.\n'
            target = glob / "skills/resume/SKILL.md"
            target.parent.mkdir(parents=True)
            target.write_text(old, encoding="utf-8")
            (project / "CLAUDE.md").write_text("custom")
            self.assertEqual(installer.install(project, glob, "global", False, True, True), 2)
            self.assertEqual((project / "CLAUDE.md").read_text(), "custom")
            self.assertTrue((glob / "skills/panel/SKILL.md").is_file())
            self.assertIn("/orchestra:orquestar", target.read_text())
            self.assertTrue(list((project / ".ai/backup-v2").rglob("SKILL.md")))
            self.assertFalse((glob / ".claude-plugin").exists())
            self.assertFalse((glob / "project-template").exists())
            self.assertFalse((glob / "hooks").exists())

    def test_migration_from_v23_replaces_stock_but_preserves_custom(self):
        installer = load("inst23", ROOT / "install.py")
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            project=root/"project"; project.mkdir()
            glob=root/"global"
            target=glob/"skills/resume/SKILL.md"; target.parent.mkdir(parents=True)
            old='---\nname: resume\ndescription: Retoma el trabajo verificando estado, Git y tareas pendientes.\ndisable-model-invocation: true\n---\nLee .ai/handoff.md, fuente aprobada y .ai/tareas.json si existen; si solo hay handoff.md antiguo, léelo y ofrece migrarlo. Contrasta rama/HEAD, diff, archivos y checks. Si algo no coincide, informa antes de editar. Nunca relances tareas RUNNING sin verificar que no hay un agente vivo; coordina recuperación con /orchestra:orquestar (plugin) o /orquestar (standalone). No repitas intentos fallidos sin una estrategia diferente. Pregunta antes de aplicar cambios permanentes propuestos y continúa el paso autorizado.\n'
            target.write_text(old,encoding="utf-8")
            custom=glob/"skills/orquestar/destilar-gratis.py"; custom.parent.mkdir(parents=True)
            custom.write_text("# custom user changes",encoding="utf-8")
            self.assertEqual(installer.install(project,glob,"global",False,True,True),2)
            self.assertIn("planificar.py",target.read_text())
            self.assertEqual(custom.read_text(),"# custom user changes")
            self.assertTrue(list((project/".ai/backup-v2").rglob("SKILL.md")))

    def test_start_hook_read_only(self):
        hook = load("session", PLUGIN / "hooks/session_start.py")
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.assertIsNone(hook.notice({"cwd": temp}))
            (root / ".ai").mkdir()
            (root / ".ai/politica.json").write_text("{}")
            self.assertIsNone(hook.notice({"cwd": temp}))
            (root / ".ai/tareas.json").write_text("private")
            self.assertIn("/orchestra:resume", hook.notice({"cwd": temp}))
            self.assertEqual((root / ".ai/tareas.json").read_text(), "private")

    def test_doctor_does_not_expose_policy_options(self):
        doctor = load("doctor", PLUGIN / "skills/doctor/doctor.py")
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / ".ai").mkdir()
            (root / ".ai/politica.json").write_text(json.dumps({"destilacion": {"providers":["ollama"],"key":"private"}}))
            self.assertNotIn("private", json.dumps(doctor.inspect(root)))
            self.assertEqual(doctor.inspect(root)["distillation"]["providers"], ["ollama"])

    def test_theme_demos_match_and_offer_h(self):
        demo = (ROOT / "examples/control-center-demo.html").read_text()
        self.assertEqual(demo, (ROOT / "docs/monitor/index.html").read_text())
        home = (ROOT / "docs/index.html").read_text(encoding="utf-8")
        self.assertIn("Mission Control", home)
        for link in ("monitor/", "studio/"):
            self.assertIn(f'href="{link}"', home)
            self.assertTrue((ROOT / "docs" / link / "index.html").is_file())
        self.assertIn('<option value="h">H</option>', demo)
        self.assertIn(':root[data-theme=h]', demo)
        self.assertIn('localStorage.setItem("orchestra-theme",theme)', demo)
