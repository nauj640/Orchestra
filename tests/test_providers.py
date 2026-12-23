import importlib.util
import json
import os
import tempfile
import time
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
import unittest
import urllib.error
import io
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"global/skills/orquestar"))
spec=importlib.util.spec_from_file_location("distillation",ROOT/"global/skills/orquestar/destilar-gratis.py")
d=importlib.util.module_from_spec(spec)
spec.loader.exec_module(d)


class ProviderTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        (self.root/".ai").mkdir()
        self.material="\n### src.py\n1: print(1)"
        self.env=patch.dict(os.environ,{},clear=True)
        self.env.start()
        self.addCleanup(self.env.stop)

    def policy(self,providers,**extra):
        v={"providers":providers,**extra}
        (self.root/".ai/politica.json").write_text(json.dumps({"destilacion":v}))
        return d.settings(self.root)

    def test_default_external_skipped(self):
        p=d.settings(self.root)
        with patch.object(d,"request_provider",side_effect=d.ProviderUnavailable("offline")) as call:
            with self.assertRaises(d.ProviderUnavailable):
                d.distill(self.root,self.material,p)
        self.assertEqual([x.args[0] for x in call.call_args_list],["ollama","llamacpp"])

    def test_fallback_local(self):
        p=self.policy(["ollama","llamacpp","lmstudio"])
        with patch.object(d,"request_provider",side_effect=[d.ProviderUnavailable("timeout"),"summary"]) as call:
            self.assertEqual(d.distill(self.root,self.material,p),("summary","llamacpp",False))
        self.assertEqual(call.call_count,2)

    def test_cache_hit_skips_all_models(self):
        p=self.policy(["ollama","llamacpp"])
        with patch.object(d,"request_provider",side_effect=[d.ProviderUnavailable("offline"),"summary"]):
            d.distill(self.root,self.material,p)
        with patch.object(d,"request_provider") as call:
            self.assertEqual(d.distill(self.root,self.material,p),("summary","llamacpp",True))
        call.assert_not_called()

    def test_cache_invalidated_by_content_model_revision(self):
        p=self.policy(["ollama"])
        with patch.object(d,"request_provider",return_value="summary") as call:
            d.distill(self.root,self.material,p)
            d.distill(self.root,self.material+"x",p)
            p["provider_options"]["ollama"]["model"]="qwen2.5-coder:3b"
            d.distill(self.root,self.material,p)
            p["cache_revision"]="2"
            d.distill(self.root,self.material,p)
        self.assertEqual(call.call_count,4)

    def test_cache_ttl_and_corruption(self):
        p=self.policy(["ollama"],cache_ttl_days=1)
        with patch.object(d,"request_provider",return_value="summary") as call:
            d.distill(self.root,self.material,p)
            f=next((self.root/".ai/contexto/cache").glob("*.json"))
            v=json.loads(f.read_text()); v["created"]=time.time()-172800
            f.write_text(json.dumps(v))
            d.distill(self.root,self.material,p)
            f.write_text("invalid json")
            d.distill(self.root,self.material,p)
        self.assertEqual(call.call_count,3)

    def test_cache_contains_no_material_or_api_key(self):
        p=self.policy(["groq"],allow_external=True,provider_options={"groq":{"free_account_confirmed":True}})
        os.environ["GROQ_FREE_API_KEY"]="dummy-key"
        with patch.object(d,"request_provider",return_value="summary"):
            d.distill(self.root,self.material,p,True)
        f=next((self.root/".ai/contexto/cache").glob("*.json"))
        self.assertNotIn("dummy-key",f.read_text())
        self.assertNotIn("print(1)",f.read_text())
        self.assertEqual(set(json.loads(f.read_text())),{"key","created","summary"})

    def test_external_triple_gate(self):
        os.environ["GROQ_FREE_API_KEY"]="dummy"
        for policy,flag,confirmed in [(False,True,True),(True,False,True),(True,True,False)]:
            p=self.policy(["groq"],allow_external=policy,provider_options={"groq":{"free_account_confirmed":confirmed}})
            with self.subTest(policy=policy,flag=flag,confirmed=confirmed),patch.object(d,"request_provider") as call:
                with self.assertRaises(d.ProviderUnavailable):
                    d.distill(self.root,self.material,p,flag)
                call.assert_not_called()

    def test_no_external_key_no_call(self):
        p=self.policy(["groq"],allow_external=True,provider_options={"groq":{"free_account_confirmed":True}})
        with patch.object(d,"request_provider") as call:
            with self.assertRaises(d.ProviderUnavailable):
                d.distill(self.root,self.material,p,True)
        call.assert_not_called()

    def test_remote_fallback_and_cache_requires_permission(self):
        p=self.policy(["groq","gemini"],allow_external=True,provider_options={"groq":{"free_account_confirmed":True},"gemini":{"model":"gemini-test","free_account_confirmed":True}})
        os.environ.update(GROQ_FREE_API_KEY="dummy",GEMINI_FREE_API_KEY="dummy")
        with patch.object(d,"request_provider",side_effect=[d.ProviderUnavailable("HTTP 429"),"summary"]) as call:
            self.assertEqual(d.distill(self.root,self.material,p,True),("summary","gemini",False))
        self.assertEqual(call.call_count,2)
        with patch.object(d,"request_provider") as call:
            with self.assertRaises(d.ProviderUnavailable):
                d.distill(self.root,self.material,p,False)
        call.assert_not_called()

    def test_budget_skip_and_no_cache(self):
        p=self.policy(["ollama","llamacpp"],provider_options={"ollama":{"max_chars":1}})
        with patch.object(d,"request_provider",return_value="summary") as call:
            d.distill(self.root,self.material,p,no_cache=True)
            d.distill(self.root,self.material,p,no_cache=True)
        self.assertEqual([x.args[0] for x in call.call_args_list],["llamacpp","llamacpp"])
        self.assertFalse((self.root/".ai/contexto/cache").exists())
        self.assertFalse((self.root/".ai/contexto/locks").exists())

    def test_identical_concurrent_cache_misses(self):
        p=self.policy(["ollama","llamacpp"])
        start=threading.Barrier(8)
        def request(*args):
            time.sleep(0.03)
            if args[0]=="ollama":
                raise d.ProviderUnavailable("offline")
            return "summary"
        def run(_):
            start.wait(timeout=3)
            return d.distill(self.root,self.material,p)
        with patch.object(d,"request_provider",side_effect=request) as call:
            with ThreadPoolExecutor(max_workers=8) as pool:
                results=list(pool.map(run,range(8)))
            self.assertEqual(call.call_count,2)
            self.assertEqual(sum(not r[2] for r in results),1)
            self.assertTrue(all(r[:2]==("summary","llamacpp") for r in results))

    def test_distinct_requests_are_not_serialized(self):
        p=self.policy(["ollama"])
        simultaneous=threading.Barrier(2)
        def request(*args):
            simultaneous.wait(timeout=3)
            return "summary"
        with patch.object(d,"request_provider",side_effect=request) as call:
            with ThreadPoolExecutor(max_workers=2) as pool:
                results=list(pool.map(lambda material:d.distill(self.root,material,p),["a","b"]))
            self.assertEqual(call.call_count,2)
            self.assertEqual(results,[("summary","ollama",False)]*2)

    def test_lock_timeout_across_processes_and_release_on_exit(self):
        directory=d.safe_dir(self.root,".ai/contexto/locks")
        script=(
            "import importlib.util,sys; from pathlib import Path\n"
            "sys.path.insert(0,str(Path(sys.argv[1]).parent))\n"
            "spec=importlib.util.spec_from_file_location('d',sys.argv[1])\n"
            "d=importlib.util.module_from_spec(spec); spec.loader.exec_module(d)\n"
            "try:\n"
            "    with d.cache_lock(Path(sys.argv[2]),'test',0.15): pass\n"
            "except d.ProviderUnavailable: sys.exit(7)\n"
        )
        args=[sys.executable,"-c",script,str(Path(d.__file__)),str(directory)]
        with d.cache_lock(directory,"test",1):
            self.assertEqual(subprocess.run(args,timeout=5).returncode,7)
        self.assertEqual(subprocess.run(args,timeout=5).returncode,0)
        self.assertTrue((directory/"test.lock").exists())

    def test_failed_requests_are_not_cached(self):
        p=self.policy(["ollama"])
        with patch.object(d,"request_provider",side_effect=[d.ProviderUnavailable("offline"),"summary"]) as call:
            with self.assertRaises(d.ProviderUnavailable):
                d.distill(self.root,self.material,p)
            self.assertEqual(d.distill(self.root,self.material,p),("summary","ollama",False))
            self.assertEqual(call.call_count,2)

    def test_bad_policy_rejected(self):
        for conf in [{"providers":["unknown"]},{"providers":["ollama","ollama"]},{"free_tier_only":False},{"allow_external":"true"},{"provider_options":{"ollama":{"url":"https://elsewhere.test"}}},{"provider_options":{"ollama":{"model":"remote-cloud"}}}]:
            with self.subTest(conf=conf):
                (self.root/".ai/politica.json").write_text(json.dumps({"destilacion":conf}))
                with self.assertRaises(ValueError):
                    d.settings(self.root)

    def test_v2_policy_compatible(self):
        (self.root/".ai/politica.json").write_text('{"destilacion":{"provider":"ollama","allow_external":false,"max_chars":60000}}')
        self.assertEqual(d.settings(self.root)["providers"],["ollama"])

    def test_request_endpoints_and_payloads(self):
        for name in ["ollama","llamacpp","lmstudio","groq","gemini"]:
            options={**d.DEFAULTS[name],"model":"test-model"}
            response=({"done":True,"done_reason":"stop","response":"ok"} if name=="ollama" else
                {"candidates":[{"finishReason":"STOP","content":{"parts":[{"text":"ok"}]}}]} if name=="gemini" else
                {"choices":[{"finish_reason":"stop","message":{"content":"ok"}}]})
            key="fake" if name in d.EXTERNAL else None
            with self.subTest(name=name),patch.object(d,"post",return_value=response) as post:
                self.assertEqual(d.request_provider(name,options,self.material,key),"ok")
                url,payload,headers,timeout=post.call_args.args
                self.assertIn("127.0.0.1" if name in d.LOCAL else "https://",url)
                self.assertNotIn("tools",payload)
                if name=="gemini": self.assertEqual(headers["x-goog-api-key"],"fake")
                if name=="groq": self.assertEqual(headers["Authorization"],"Bearer fake")
                if name in d.LOCAL: self.assertEqual(headers,{})

    def test_truncation_or_tool_call_rejected(self):
        for response in [{"choices":[{"finish_reason":"length","message":{"content":"partial"}}]},{"choices":[{"finish_reason":"stop","message":{"content":"x","tool_calls":[{}]}}]},{"choices":[]}]:
            with self.subTest(response=response),patch.object(d,"post",return_value=response):
                with self.assertRaises(d.ProviderUnavailable):
                    d.request_provider("llamacpp",d.DEFAULTS["llamacpp"],self.material)

    def test_http_error_is_sanitized_and_no_redirects(self):
        error=urllib.error.HTTPError("https://api.example.test/private",429,"secret",{},io.BytesIO(b"sensitive response"))
        with patch.object(d.urllib.request,"build_opener") as factory:
            factory.return_value.open.side_effect=error
            with self.assertRaisesRegex(d.ProviderUnavailable,"^HTTP 429$"):
                d.post("https://api.example.test",{"text":"synthetic"},{},30)
            handlers=factory.call_args.args
            self.assertEqual(handlers[0].proxies,{})
            self.assertIsNone(handlers[1].redirect_request(None,None,None,None,None,None))

    def test_generic_agent_and_openrouter_privacy_hint(self):
        # Groq answers 403 to urllib's default agent.
        with patch.object(d.urllib.request,"build_opener") as factory:
            factory.return_value.open.return_value.__enter__.return_value.read.return_value=b"{}"
            d.post("https://api.example.test",{},{"Authorization":"Bearer fake"},30)
            request=factory.return_value.open.call_args.args[0]
            self.assertEqual(request.get_header("User-agent"),"Orchestra")
            self.assertEqual(request.get_header("Authorization"),"Bearer fake")
        options=d.DEFAULTS["openrouter"]
        with patch.object(d,"post",side_effect=d.ProviderUnavailable("HTTP 404")) as post:
            with self.assertRaisesRegex(d.ProviderUnavailable,"data_collection=deny"):
                d.request_provider("openrouter",options,self.material,"fake")
            self.assertEqual(post.call_args.args[1]["provider"]["data_collection"],"deny")
            with self.assertRaisesRegex(d.ProviderUnavailable,"^HTTP 404$"):
                d.request_provider("groq",d.DEFAULTS["groq"],self.material,"fake")

    def test_post_response_cap(self):
        with patch.object(d.urllib.request,"build_opener") as factory:
            factory.return_value.open.return_value.__enter__.return_value.read.return_value=b"x"*(d.MAX_RESPONSE_BYTES+1)
            with self.assertRaisesRegex(d.ProviderUnavailable,"response limit exceeded"):
                d.post("http://127.0.0.1:1234",{}, {},1)

    def test_no_fallback_on_sensitive_input(self):
        f=self.root/"credentials.py"
        f.write_text('password = "syntheticxyz"')
        with patch.object(d,"request_provider") as call:
            with self.assertRaises(ValueError):
                d.collect(self.root,[f.name],1000)
        call.assert_not_called()


if __name__=="__main__":
    unittest.main()
