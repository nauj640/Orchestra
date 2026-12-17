import copy
import importlib.util
import json
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"global/skills/orquestar/panel.py"
sys.path.insert(0,str(SCRIPT.parent))
spec=importlib.util.spec_from_file_location("control_panel", SCRIPT)
panel=importlib.util.module_from_spec(spec); spec.loader.exec_module(panel)


class PanelTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        (self.root/".ai").mkdir()
        self.source=self.root/".ai/tareas.json"
        self.policy=self.root/".ai/politica.json"
        self.demo=json.loads((ROOT/"examples/demo-tareas.json").read_text())
        self.write(self.demo)

    def write(self,doc):
        self.source.write_text(json.dumps(doc),encoding="utf-8")

    def snapshot(self):
        return panel.snapshot(self.source,self.policy,self.root,False)

    def test_effective_status_and_receipt(self):
        d=self.snapshot()
        self.assertEqual(d["counts"],{"DONE":1,"RUNNING":1,"FAILED":1,"BLOCKED":1})
        t4=next(t for t in d["tasks"] if t["id"]=="T004")
        self.assertEqual(t4["raw_state"],"PENDING")
        self.assertIn("T003",t4["reason"])
        self.assertEqual(next(t for t in d["tasks"] if t["id"]=="T003")["checks"][0]["exit_code"],1)

    def test_wave_and_conflict_limit_from_planner(self):
        doc=json.loads((ROOT/"examples/tareas.json").read_text())
        doc["tasks"][0]=self.demo["tasks"][0]
        self.write(doc)
        self.policy.write_text('{"max_parallel":1,"max_attempts":2}')
        d=self.snapshot()
        self.assertEqual(d["next"],["T002"])
        self.assertEqual(d["waves"],[["T001"],["T002","T003"],["T004"]])
        self.assertIn("concurrencia",next(t for t in d["tasks"] if t["id"]=="T003")["reason"])

    def test_invalid_dependency_visible_as_error(self):
        self.demo["tasks"][3]["depends"].append("MISSING")
        self.write(self.demo)
        with self.assertRaises(ValueError):
            self.snapshot()

    def test_dirty_retry_does_not_show_old_pass_or_fail(self):
        t=self.demo["tasks"][2]
        t["status"]="PENDING"
        self.write(self.demo)
        row=next(t for t in self.snapshot()["tasks"] if t["id"]=="T003")
        self.assertIsNone(row["checks"][0]["exit_code"])

    def test_recovered_receipt_not_current(self):
        t=self.demo["tasks"][2]
        t["attempts"]=2
        t["history"].append({"event":"recover","at":"2026-12-17T06:10:00+00:00","reason":"Interrumpido"})
        self.write(self.demo)
        row=next(t for t in self.snapshot()["tasks"] if t["id"]=="T003")
        self.assertIsNone(row["checks"][0]["exit_code"])

    def test_duration_and_missing_metrics(self):
        d=self.snapshot()
        self.assertEqual(d["tasks"][0]["duration"],74)
        self.assertIsNone(d["metrics"]["tokens"])
        self.assertIsNone(d["metrics"]["cache_hits"])

    def test_large_history_preserves_order_duration_and_span(self):
        t=self.demo["tasks"][0]
        self.demo["tasks"]=[t]
        base=datetime(2026,1,1,tzinfo=timezone.utc)
        t["history"]=[{"event":"start","at":base.isoformat()}]
        t["history"] += [{"event":"DONE","at":(base+timedelta(seconds=5)).isoformat()}]
        for i in range(500):
            at=(base+timedelta(seconds=10+i%23)).isoformat()
            t["history"].append({"event":"note","at":at,"reason":str(i)})
        t["history"].insert(10,{"event":"note","at":"invalid","reason":"invalid"})
        t["history"].append(None)
        self.write(self.demo)
        data=self.snapshot()
        expected=sorted((e for e in t["history"] if isinstance(e,dict)),
                        key=lambda e:panel.parse_time(e["at"]) or datetime.min.replace(tzinfo=timezone.utc),
                        reverse=True)[:100]
        self.assertEqual([e["reason"] for e in data["events"]],[e.get("reason","") for e in expected])
        self.assertEqual(data["tasks"][0]["duration"],5)
        self.assertEqual(data["elapsed"],32)
        self.assertEqual(json.loads(self.source.read_text())["tasks"][0]["history"],t["history"])

    def test_cache_inventory_only(self):
        cache=self.root/".ai/contexto/cache";cache.mkdir(parents=True)
        (cache/"foo.json").write_text('{"summary":"SYNTHETIC_SECRET"}')
        d=self.snapshot()
        self.assertEqual(d["memory"]["cache"]["entries"],1)
        self.assertNotIn("SYNTHETIC_SECRET",json.dumps(d))

    def test_metadata_cache_does_not_cache_tasks_or_policy(self):
        cache=self.root/".ai/contexto/cache";cache.mkdir(parents=True)
        meta=panel.MetadataCache(ttl=15)
        first=panel.snapshot(self.source,self.policy,self.root,False,meta)
        (cache/"foo.json").write_text("{}")
        self.demo["tasks"][2]["status"]="PENDING"
        self.write(self.demo)
        self.policy.write_text('{"max_parallel":1,"max_attempts":2}')
        second=panel.snapshot(self.source,self.policy,self.root,False,meta)
        self.assertEqual(second["counts"].get("FAILED",0),0)
        self.assertEqual(second["max_parallel"],1)
        self.assertEqual(second["memory"]["cache"]["entries"],0)
        self.assertEqual(first["metadata_updated"],second["metadata_updated"])
        fresh=panel.snapshot(self.source,self.policy,self.root,False,meta,True)
        self.assertEqual(fresh["memory"]["cache"]["entries"],1)
        meta.expires=0
        (cache/"bar.json").write_text("{}")
        self.assertEqual(panel.snapshot(self.source,self.policy,self.root,False,meta)["memory"]["cache"]["entries"],2)

    def test_cache_inventory_ignores_symlinks_and_other_entries(self):
        cache=self.root/".ai/contexto/cache";cache.mkdir(parents=True)
        (cache/"real.json").write_text("{}")
        (cache/"other.txt").write_text("abc")
        (cache/"directory.json").mkdir()
        try:
            (cache/"link.json").symlink_to(cache/"real.json")
        except OSError:
            self.skipTest("symlinks unavailable")
        self.assertEqual(self.snapshot()["memory"]["cache"],{"entries":1,"bytes":2})

    def test_safe_export_and_markup(self):
        self.demo["source"]="</script><script>alert(1)</script>"
        self.write(self.demo)
        html=panel.html_page(self.snapshot(),False)
        self.assertNotIn("</script><script>alert(1)</script>",html)
        out=self.root/"panel.html"
        out.write_text("custom")
        with self.assertRaises(ValueError):
            panel.write_static(out,html,self.source)
        self.assertEqual(out.read_text(),"custom")
        out.unlink()
        panel.write_static(out,html,self.source)
        panel.write_static(out,html,self.source)
        self.assertTrue(out.read_text().startswith(panel.MARKER))
        with self.assertRaises(ValueError):
            panel.write_static(self.source,html,self.source)

    def test_server_live_update_read_only_and_host(self):
        class Handler(panel.make_handler(self.source,self.policy,self.root,False)):
            pass
        server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        th=threading.Thread(target=server.serve_forever,daemon=True); th.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url=f"http://127.0.0.1:{server.server_port}"
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        def get(path):
            with opener.open(url+path,timeout=3) as r:
                return json.load(r)
        self.assertEqual(get("/api/state")["counts"]["FAILED"],1)
        t=self.demo["tasks"][2]
        t["status"]="PENDING"
        self.write(self.demo)
        new=get("/api/state")
        self.assertEqual(new["counts"].get("FAILED",0),0)
        self.assertEqual(new["counts"].get("BLOCKED",0),0)
        cache=self.root/".ai/contexto/cache";cache.mkdir(parents=True)
        (cache/"foo.json").write_text("{}")
        self.assertEqual(get("/api/state")["memory"]["cache"]["entries"],0)
        self.assertEqual(get("/api/state?refresh=1")["memory"]["cache"]["entries"],1)
        original=self.source.read_bytes()
        for request,code in [(urllib.request.Request(url+"/api/state",data=b"{}",method="POST"),405),
                             (urllib.request.Request(url+"/api/state",headers={"Host":"evil.example"}),403),
                             (urllib.request.Request(url+"/.ai/tareas.json"),404)]:
            with self.assertRaises(urllib.error.HTTPError) as err:
                opener.open(request,timeout=3)
            self.assertEqual(err.exception.code,code)
        self.assertEqual(original,self.source.read_bytes())
        self.source.write_text("invalid")
        with self.assertRaises(urllib.error.HTTPError) as err: get("/api/state")
        self.assertEqual(err.exception.code,409)
        self.source.unlink()
        with self.assertRaises(urllib.error.HTTPError) as err: get("/api/state")
        self.assertEqual(err.exception.code,404)


if __name__=="__main__":
    unittest.main()
