import importlib
import json
import os
import re
import sys
import tempfile
import threading
import unittest
import urllib.request
import urllib.error
from pathlib import Path
from unittest.mock import patch
from http.server import ThreadingHTTPServer

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"global/skills/orquestar"))
import model_manager as mm
import mission
d=importlib.import_module("destilar-gratis")


class ModelManagerTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        env=patch.dict(os.environ, {"ORCHESTRA_HOME":str(self.root/"home")})
        env.start()
        self.addCleanup(env.stop)
        (self.root/".ai").mkdir()

    def project(self, **conf):
        (self.root/".ai/politica.json").write_text(json.dumps({"destilacion":conf}))
        return d.settings(self.root)

    def save(self, data=None, mode="normal"):
        state=mm.snapshot()
        return mm.update(dict(revision=state["revision"],mode=mode,models=state["models"] if data is None else data))

    def mode(self, name):
        return mm.update(dict(revision=mm.snapshot()["revision"],mode=name))

    def test_initial_and_mode_only_preserve_legacy(self):
        self.assertIsNone(mm.read())
        p=self.project(providers=["ollama"],provider_options={"ollama":{"model":"legacy"}})
        self.assertEqual(p["provider_options"]["ollama"]["model"],"legacy")
        self.mode("off")
        self.assertFalse(mm.snapshot()["active"])
        with patch.object(d,"request_provider") as call:
            with self.assertRaises(d.ProviderUnavailable):
                d.distill(self.root,"test",d.settings(self.root))
            call.assert_not_called()
        self.mode("normal")
        self.assertEqual(d.eligible(d.settings(self.root),False,"x")[0][1]["model"],"legacy")

    def test_two_models_same_provider_priority_and_persistence(self):
        state=mm.snapshot()
        m=state["models"][0]
        second={**m,"id":"another","model":"qwen2.5-coder:3b","model_url":"https://ollama.com/library/qwen2.5-coder"}
        self.save([second,m])
        self.assertEqual(mm.snapshot()["models"][0],second)
        rows=d.eligible(self.project(providers=["ollama"]),False,"x")
        self.assertEqual([x[1]["model"] for x in rows],["qwen2.5-coder:3b","qwen2.5-coder:7b"])
        with patch.object(d,"request_provider",return_value="summary") as call:
            d.distill(self.root,"x",d.settings(self.root))
            self.assertEqual(call.call_args.args[1]["catalog_id"],"another")

    def test_disable_and_delete(self):
        state=mm.snapshot()
        self.save([{**state["models"][0],"enabled":False}])
        self.assertEqual(d.eligible(d.settings(self.root),False,"x"),[])
        self.save([])
        self.assertEqual(mm.snapshot()["models"],[])

    def test_external_consent_and_privacy_cache(self):
        state=mm.snapshot()
        m=next(x for x in state["models"] if x["adapter"]=="openrouter")
        self.save([{**m,"enabled":True,"free_confirmed":True}])
        p=self.project(providers=["openrouter"],allow_external=True,
                       provider_options={"openrouter":{"free_account_confirmed":True}})
        self.assertEqual(d.eligible(p,False,"x"),[])
        with patch.dict(os.environ,OPENROUTER_FREE_API_KEY="test-only"),patch.object(d,"request_provider",return_value="summary") as call:
            d.distill(self.root,"x",p,True)
            self.assertEqual(d.distill(self.root,"x",p,True)[2],True)
            self.mode("local")
            with self.assertRaises(d.ProviderUnavailable):
                d.distill(self.root,"x",d.settings(self.root),True)
            with self.assertRaises(d.ProviderUnavailable):
                d.distill(self.root,"x",p,True) # stale snapshot
            self.assertEqual(call.call_count,1)
        self.mode("normal")
        self.assertTrue(mm.snapshot()["models"][0]["enabled"])

    def test_freellmapi_is_external_even_loopback(self):
        m=next(x for x in mm.snapshot()["models"] if x["adapter"]=="freellmapi")
        self.save([{**m,"enabled":True,"free_confirmed":True}])
        self.mode("local")
        p=self.project(providers=["freellmapi"],allow_external=True,provider_options={"freellmapi":{"free_account_confirmed":True}})
        self.assertEqual(d.eligible(p,True,"x"),[])

    def test_model_ids_project_and_strict_mode(self):
        m=mm.snapshot()["models"][0]
        self.save([m])
        self.assertEqual(d.eligible(self.project(model_ids=["missing"]),False,"x"),[])
        self.assertEqual(d.eligible(self.project(mode="off"),False,"x"),[])

    def test_validation_paid_redirect_credential(self):
        m=next(x for x in mm.snapshot()["models"] if x["adapter"]=="openrouter")
        for edits in ({"model":"paid"},{"api_url":"https://evil.example/v1"},
                      {"provider_url":"javascript:alert(1)"},{"model_url":"https://user:pass@example.org"},
                      {"key_env":"sk-real-secret"}):
            with self.assertRaises(ValueError):
                self.save([{**m,**edits}])
        self.assertIsNone(mm.read())

    def test_edit_resets_confirmation_and_revision_conflict(self):
        m=next(x for x in mm.snapshot()["models"] if x["adapter"]=="openrouter")
        s=self.save([{**m,"free_confirmed":True}])
        after=self.save([{**s["models"][0],"model":"openrouter/free"}])
        self.assertFalse(after["models"][0]["free_confirmed"])
        with self.assertRaises(ValueError):
            mm.update(dict(revision=s["revision"],mode="off"))

    def test_custom_source_catalogue_only(self):
        m={**mm.snapshot()["models"][0],"id":"new-custom","adapter":"custom",
           "api_url":"https://example.test/v1","provider_url":"https://example.test","model_url":"https://example.test/model"}
        self.save([m])
        self.assertEqual(d.eligible(d.settings(self.root),True,"x"),[])

    def test_http_endpoint_permissions_and_persistence(self):
        try:
            server=ThreadingHTTPServer(("127.0.0.1",0),mission.handler())
        except OSError as exc:
            self.skipTest("Local HTTP unavailable: "+str(exc))
        self.addCleanup(server.server_close)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        self.addCleanup(server.shutdown)
        base=f"http://127.0.0.1:{server.server_port}"
        with urllib.request.urlopen(base+"/mission") as f:
            page=f.read().decode()
        token=re.search(r"'X-Orchestra-Token': '([^']+)'",page)[1]
        with self.assertRaises(urllib.error.HTTPError) as err:
            urllib.request.urlopen(base+"/api/level0")
        self.assertEqual(err.exception.code,403)
        headers={"X-Orchestra-Token":token,"Content-Type":"application/json","Origin":base}
        with urllib.request.urlopen(urllib.request.Request(base+"/api/level0",headers=headers)) as f:
            state=json.load(f)
        payload=json.dumps({"revision":state["revision"],"mode":"off"}).encode()
        with urllib.request.urlopen(urllib.request.Request(base+"/api/level0",data=payload,headers=headers)) as f:
            result=json.load(f)
        self.assertEqual(result["mode"],"off")
        self.assertEqual(mm.read()["mode"],"off")


if __name__=="__main__":
    unittest.main()
