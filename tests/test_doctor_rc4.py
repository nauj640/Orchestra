import json
import re
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
import urllib.request
import urllib.error
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"global/skills/orquestar"))
import panel
import doctor
import prompt_audit

class DoctorRC4(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        (self.root/".ai").mkdir()
        self.policy=self.root/".ai/politica.json"
        self.policy.write_text('{"analytics":{"enabled":true},"do_not_change":"sentinel"}')
    def test_reference_and_custom(self):
        d=prompt_audit.report(self.root)
        self.assertEqual(d["counts"],{"OK":18,"REVIEW":0,"STALE":0,"ERROR":0})
        folder=self.root/".claude/skills/doctor"
        folder.mkdir(parents=True)
        (folder/"SKILL.md").write_text("---\nname: doctor\ndescription: Personalizado\n---\nPRIVATE_SENTINEL\n")
        d=prompt_audit.report(self.root)
        row=next(r for r in d["rows"] if r["scope"]=="Proyecto")
        self.assertEqual(row["status"],"REVIEW")
        self.assertNotIn("PRIVATE_SENTINEL",json.dumps(d))
        # Historical stock hash is distinguished from unknown custom content.
        rc3=ROOT.parent/"Orchestra-2.5.0-rc.3/global/skills/doctor/SKILL.md"
        if rc3.is_file():
            (folder/"SKILL.md").write_bytes(rc3.read_bytes())
            self.assertEqual(next(r for r in prompt_audit.report(self.root)["rows"] if r["scope"]=="Proyecto")["status"],"STALE")
        (folder/"SKILL.md").unlink()
        (folder/"SKILL.md").symlink_to(self.policy)
        self.assertEqual(next(r for r in prompt_audit.report(self.root)["rows"] if r["scope"]=="Proyecto")["status"],"ERROR")
    def test_missing_stock(self):
        d=prompt_audit.report(self.root,root=self.root)
        self.assertEqual(d["counts"]["ERROR"],18)
    def test_http_config_authorization_and_no_plan(self):
        source=self.root/".ai/tareas.json"
        server=ThreadingHTTPServer(("127.0.0.1",0),panel.make_handler(source,self.policy,self.root,False))
        t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
        self.addCleanup(server.server_close);self.addCleanup(server.shutdown)
        url=f"http://127.0.0.1:{server.server_port}"
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        def get(rel):
            with opener.open(url+rel,timeout=4) as r:return r.read().decode()
        cfg=json.loads(re.search(r'<script type="application/json" id="panel-data">(.*?)</script>',get("/"),re.S)[1])
        self.assertTrue(cfg["token"])
        self.assertGreaterEqual(len(cfg["commands"]),13)
        self.assertEqual(json.loads(get("/api/doctor"))["audit"]["reference"],"2.5.0-rc.5")
        self.assertFalse(json.loads(get("/api/analytics-config"))["enabled"])
        def post(body,origin=url,token=cfg["token"],route="/api/analytics-config",kind="application/json"):
            req=urllib.request.Request(url+route,data=json.dumps(body).encode(),method="POST",
                headers={"Content-Type":kind,"Origin":origin,"X-Orchestra-Token":token})
            with opener.open(req,timeout=4) as r:return json.load(r)
        original=self.policy.read_bytes()
        for body,origin,token,route,code in [
            ({"enabled":True},"https://example.com",cfg["token"],"/api/analytics-config",403),
            ({"enabled":True},url,"bad","/api/analytics-config",403),
            ({"enabled":"yes"},url,cfg["token"],"/api/analytics-config",400),
            ({"enabled":True,"other":1},url,cfg["token"],"/api/analytics-config",400),
            ({"enabled":True},url,cfg["token"],"/api/state",405)]:
            with self.assertRaises(urllib.error.HTTPError) as err:post(body,origin,token,route)
            self.assertEqual(err.exception.code,code)
        self.assertEqual(self.policy.read_bytes(),original)
        self.assertTrue(post({"enabled":True})["enabled"])
        self.assertEqual(json.loads(self.policy.read_text())["do_not_change"],"sentinel")
        self.assertFalse(post({"enabled":False})["enabled"])
        self.assertFalse(source.exists())
        self.policy.write_text('{"analytics":{"enabled":false}}')
        with self.assertRaises(urllib.error.HTTPError) as err:post({"enabled":True})
        self.assertEqual(err.exception.code,409)
        self.assertFalse(json.loads(self.policy.read_text())["analytics"]["enabled"])
    def test_static_has_no_secret_token(self):
        page=panel.html_page(live=False,token="dont-leak")
        self.assertNotIn("dont-leak",page)
        commands=json.loads((ROOT/"global/skills/orquestar/dashboard/commands.json").read_text())
        self.assertEqual({r["skill"] for r in commands if not r.get("native")},{p.parent.name for p in (ROOT/"global/skills").glob("*/SKILL.md")})
