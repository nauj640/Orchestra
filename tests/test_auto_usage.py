import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"global/skills/orquestar"))
import analytics
spec=importlib.util.spec_from_file_location("usage_metrics",ROOT/"global/hooks/usage_metrics.py")
hook=importlib.util.module_from_spec(spec)
spec.loader.exec_module(hook)

class AutoUsage(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        base=Path(self.temp.name)
        self.root=base/"work"
        (self.root/".ai").mkdir(parents=True)
        self.policy=self.root/".ai/politica.json"
        self.policy.write_text(json.dumps({"max_parallel":2,"analytics":{"enabled":True}}))
        self.config=base/"claude"
        self.log=self.config/"projects"/"work"/"session.jsonl"
        self.log.parent.mkdir(parents=True)
        self.env=patch.dict(os.environ,{"CLAUDE_CONFIG_DIR":str(self.config)})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.event={"cwd":str(self.root),"hook_event_name":"Stop","transcript_path":str(self.log)}
    def append(self,ident="msg_example",out=2,model="claude-sonnet-4",cache=True):
        usage={"input_tokens":10,"output_tokens":out}
        if cache:usage.update(cache_read_input_tokens=20,cache_creation_input_tokens=0)
        row={"type":"assistant","message":{"role":"assistant","model":model,"id":ident,"usage":usage,"content":"PRIVATE_TEXT_123"}}
        with self.log.open("a") as f:f.write(json.dumps(row)+"\n")
    def test_opt_in_and_dedup(self):
        self.append()
        self.assertFalse(hook.collect(self.event))
        self.assertFalse(analytics.location(self.root).exists())
        analytics.set_auto(self.root,True)
        self.assertEqual(json.loads(self.policy.read_text())["max_parallel"],2)
        self.assertTrue(hook.collect(self.event))
        self.append(out=7)
        self.append("msg_second",3,cache=False)
        self.append("msg_synthetic",100,"<synthetic>")
        hook.collect(self.event)
        hook.collect(dict(self.event,hook_event_name="SubagentStop",agent_transcript_path=str(self.log)))
        stats=analytics.summary(self.root)
        obs=stats["observed"]
        self.assertEqual((obs["responses"],obs["input_tokens"],obs["output_tokens"],obs["tokens"]),(2,20,10,30))
        self.assertIsNone(obs["cache_read_tokens"])
        self.assertIsNone(stats["tokens"])
        db=analytics.location(self.root).read_bytes()
        self.assertNotIn(b"PRIVATE_TEXT_123",db)
        self.assertNotIn(b"msg_example",db)
        analytics.set_auto(self.root,False)
        self.append("msg_third")
        self.assertFalse(hook.collect(self.event))
        self.assertEqual(analytics.summary(self.root)["observed"]["responses"],2)
    def test_outside_and_traversal(self):
        analytics.set_auto(self.root,True)
        self.append()
        outside=self.config/"else.jsonl"
        outside.write_bytes(self.log.read_bytes())
        for path in [outside,self.config/"projects"/".."/"else.jsonl"]:
            self.assertFalse(hook.collect(dict(self.event,transcript_path=str(path))))
        link=self.log.with_name("link.jsonl")
        link.symlink_to(outside)
        with self.assertRaises((ValueError,OSError)):
            hook.collect(dict(self.event,transcript_path=str(link)))
        self.assertFalse(analytics.location(self.root).exists())
    def test_separate_cli(self):
        analytics.set_auto(self.root,True)
        self.append()
        hook.collect(self.event)
        analytics.record_usage(self.root,"afc8723b-d317-4660-85c1-bc1b07cd77a1","sonnet",10,2)
        stats=analytics.summary(self.root)
        self.assertEqual(stats["tokens"],12)
        self.assertEqual(stats["observed"]["tokens"],12)
