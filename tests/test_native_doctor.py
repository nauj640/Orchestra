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
        prior=ROOT/"tests/fixtures/doctor-rc4.md"
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);project=root/"project";project.mkdir();glob=root/"global"
            old=glob/"skills/doctor/SKILL.md";old.parent.mkdir(parents=True);old.write_bytes(prior.read_bytes())
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(install.install(project,glob,"global",False,True,True),0)
            self.assertFalse(old.exists())
            self.assertTrue(any(p.read_bytes()==prior.read_bytes() for p in (project/".ai/backup-v2").rglob("SKILL.md")))
