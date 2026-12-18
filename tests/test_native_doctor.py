import importlib.util
import tempfile
import unittest
from pathlib import Path
import subprocess
import sys
import json
import contextlib
import io
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("installer_native",ROOT/"install.py")
install=importlib.util.module_from_spec(spec);spec.loader.exec_module(install)

class NativeDoctor(unittest.TestCase):
    def test_standalone_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);project=root/"project";project.mkdir();glob=root/"global"
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(install.install(project,glob,"global",False,True),0)
            self.assertFalse((glob/"skills/doctor/SKILL.md").exists())
            alias=glob/"skills/orchestra-doctor/SKILL.md"
            self.assertIn("name: orchestra-doctor",alias.read_text())
            result=subprocess.check_output([sys.executable,str(glob/"skills/doctor/doctor.py"),"--project",str(project),"--audit"],text=True)
            data=json.loads(result)
            self.assertEqual(data["audit"]["counts"]["ERROR"],0)
    def test_custom_legacy_is_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);project=root/"project";project.mkdir();glob=root/"global"
            old=glob/"skills/doctor/SKILL.md";old.parent.mkdir(parents=True)
            old.write_text("custom old doctor")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(install.install(project,glob,"global",False,True,True),2)
            self.assertEqual(old.read_text(),"custom old doctor")
    def test_known_legacy_archived(self):
        # RC4 stock is available in the working workspace, but a packaged known V2.4 fixture is sufficient.
        prior=ROOT.parent/"Orchestra-2.5.0-rc.4/global/skills/doctor/SKILL.md"
        if not prior.is_file():
            prior=ROOT.parent/"Orchestra-2.5.0-rc.3/global/skills/doctor/SKILL.md"
        if not prior.is_file():self.skipTest("Previous source not present in isolated archive")
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);project=root/"project";project.mkdir();glob=root/"global"
            old=glob/"skills/doctor/SKILL.md";old.parent.mkdir(parents=True);old.write_bytes(prior.read_bytes())
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(install.install(project,glob,"global",False,True,True),0)
            self.assertFalse(old.exists())
            self.assertTrue(any(p.read_bytes()==prior.read_bytes() for p in (project/".ai/backup-v2").rglob("SKILL.md")))
