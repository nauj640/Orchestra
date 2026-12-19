"""Simulated runner tests only; never invokes actual Claude or any provider."""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import comparar as c

FAKE="""#!/usr/bin/env python3
import sys,json,subprocess,uuid
from pathlib import Path
a=sys.argv
def get(x): return a[a.index(x)+1]
def emit(d): print(json.dumps(d),flush=True)
plugin=get("--plugin-dir"); model=get("--model")
assert "--settings" in a and "--allowedTools" in a and "--max-turns" not in a
emit({"type":"system","subtype":"init","plugins":[{"name":"orchestra","path":plugin}],
      "model":"claude-"+model+"-test","claude_code_version":"fake-test","mcp_servers":[],
      "skills":["orchestra:orquestar"]})
strategy=json.loads(subprocess.check_output(["./labctl","capabilities"]))["strategy"]
if strategy=="full":emit({"type":"assistant","message":{"content":[{"type":"tool_use","name":"Agent","id":"a","input":{"subagent_type":"orchestra:implementador","model":"sonnet"}}]}})
emit({"type":"assistant","parent_tool_use_id":"a","message":{"model":"claude-sonnet-test","content":[]}})
def ctl(*args):subprocess.run(["./labctl",*args],check=True,capture_output=True)
rc2=True
ctl("capabilities")
if Path(plugin).name in ("rc2","rc3","rc4"):ctl("ready")
auto=Path(plugin).name=="rc6"
def transition(*args):
    ctl(*args)
    emit({"type":"assistant","message":{"content":[{"type":"tool_use","name":"Bash","input":{"command":"./labctl "+" ".join(args)}}]}})
if auto:transition("prepare")
else:ctl("dispatch" if strategy=="full" else "start","T001","T002")
for target in Path(".").glob("*.py"):
    if target.name.startswith("test_"):continue
    for tool in ("Read","Edit"):
        emit({"type":"assistant","parent_tool_use_id":"a" if strategy=="full" else None,"message":{"content":[{"type":"tool_use","name":tool,"input":{"file_path":target.name}}]}})
Path("normalize.py").write_text("def clean(value):\\n    if not isinstance(value, str): raise TypeError()\\n    out=' '.join(value.lower().split())\\n    if not out: raise ValueError()\\n    return out\\n")
Path("counts.py").write_text("def count_labels(values):\\n    out={}\\n    for value in values:\\n        if not isinstance(value,str): raise TypeError()\\n        out[value]=out.get(value,0)+1\\n    return dict(sorted(out.items()))\\n")
def finish(tid):
    task=next(t for t in json.loads(Path(".ai/tareas.json").read_text())["tasks"] if t["id"]==tid)
    r=Path(".ai/receipts")/(tid+".json")
    r.write_text(json.dumps({"task_id":tid,"summary":"SIMULATED FIXTURE ONLY","checks":[{"name":k,"exit_code":0,"evidence":"simulated"} for k in task["checks"]]}))
    if rc2: ctl("finish-batch","--done",str(r))
    else: ctl("finish",tid,"done","--receipt",str(r))
def close_group(*ids):
    if Path(plugin).name in ("rc4","rc5"):
        ctl("complete-batch",*ids)
        emit({"type":"assistant","message":{"content":[{"type":"tool_use","name":"Bash","input":{"command":"./labctl complete-batch "+" ".join(ids)}}]}})
    else:
        for i in ids:finish(i)
if auto:transition("advance","T001","T002")
else:close_group("T001","T002");ctl("start","T003")
Path("report.py").write_text("from normalize import clean\\nfrom counts import count_labels\\ndef summarize(values): return count_labels(clean(v) for v in values)\\n")
if not auto:close_group("T003")
elif not Path("csv_input.py").is_file():transition("advance","T003")
if Path("csv_input.py").is_file():
    if not auto:ctl("start","T006","T007")
    Path("csv_input.py").write_text("import csv,io\\ndef parse(text):\\n    if not isinstance(text,str): raise TypeError()\\n    rows=list(csv.reader(io.StringIO(text)))\\n    if not rows or rows[0]!=['group','label'] or any(len(x)!=2 for x in rows[1:]): raise ValueError()\\n    return [tuple(x) for x in rows[1:]]\\n")
    if auto:transition("advance","T003","T006")
    Path("grouped.py").write_text("from normalize import clean\\nfrom counts import count_labels\\ndef aggregate(rows):\\n    groups={}\\n    for group,label in rows: groups.setdefault(clean(group),[]).append(clean(label))\\n    return {k:count_labels(groups[k]) for k in sorted(groups)}\\n")
    if auto:transition("advance","T007")
    else:close_group("T006","T007");ctl("start","T008")
    Path("pipeline.py").write_text("from csv_input import parse\\nfrom grouped import aggregate\\ndef process(text): return aggregate(parse(text))\\n")
    if auto:transition("advance","T008")
    else:close_group("T008")
if auto:pass
elif rc2:ctl("verify","T004")
else:ctl("start","T004");finish("T004")
if not auto:ctl("dispatch" if Path(plugin).name=="rc5" else "start","T005")
emit({"type":"assistant","message":{"content":[{"type":"tool_use","name":"Agent","id":"r","input":{"subagent_type":"orchestra:code-reviewer","model":"sonnet"}}]}})
if auto or Path(plugin).name=="rc5":
    tid="T005"
    task=next(t for t in json.loads(Path(".ai/tareas.json").read_text())["tasks"] if t["id"]==tid)
    r=Path(".ai/receipts/T005.json")
    r.write_text(json.dumps(dict(task_id=tid,summary="simulation",verdict="approved",checks=[dict(name=task["checks"][0],exit_code=0,evidence="simulation")])))
    ctl("finalize","--review",str(r))
    emit({"type":"assistant","message":{"content":[{"type":"tool_use","name":"Bash","input":{"command":"./labctl finalize --review .ai/receipts/T005.json"}}]}})
else:
    finish("T005")
    ctl("report","--brief") if Path(plugin).name!="base" else ctl("report")
emit({"type":"result","session_id":str(uuid.uuid4()),"subtype":"success","is_error":False,"duration_ms":42,"duration_api_ms":10,"num_turns":3,
      "total_cost_usd":0.1,"modelUsage":{"claude-"+model+"-test":{"inputTokens":10,"outputTokens":20,
      "cacheReadInputTokens":30,"cacheCreationInputTokens":40,"costUSD":0.1}},"permission_denials":[],"result":"Synthetic harness only"})
"""

class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.fake=self.root/"fake-claude"
        self.fake.write_text(FAKE);self.fake.chmod(0o700)
        self.opts=argparse.Namespace(esfuerzo="medium",presupuesto=1.5,turnos=60,timeout=30)
    def test_full_simulated_eight_case_report(self):
        records=[]
        for case in c.CASES:
            r=c.run_case(str(self.fake),case,self.root/"out",self.opts,"")
            self.assertTrue(r["functional_pass"],r)
            self.assertTrue(r["comparable"],r)
            self.assertEqual(r["tests"]["count"],15)
            self.assertEqual(r["metrics"]["totals"]["cacheReadInputTokens"],30)
            self.assertEqual(r["execution"]["delegated"],3 if case=="D" else 0)
            records.append(r)
        report=(self.root/"out/RESULTADOS_ORCHESTRA.md").read_text()
        self.assertIn("Auditoría local",report)
        self.assertIn("F | OK",report)
        self.assertIn("A | OK",report)
        self.assertIn("B | OK",report)
        self.assertIn("entrada nueva +0.0%",report)
        self.assertEqual(len(list((self.root/"out/runs").glob("*/resultado.json"))),8)
        self.assertEqual(records[1]["analytics"]["cli_sessions"],1)
        self.assertTrue(records[1]["cli_analytics_imported"])
        records[1]["actual_model"]="different"
        self.assertIn("No comparable",c.compare_pair(records[0],records[1],True))
    def test_deterministic_expanded(self):
        self.opts.carga="ampliada"
        r=c.run_case(str(self.fake),"F",self.root/"large",self.opts,"")
        self.assertTrue(r["comparable"],r)
        self.assertEqual(len(r["task_state"]["batch_ids"]),6)
        self.assertEqual(r["tests"]["count"],26)
    def test_final_expanded(self):
        self.opts.carga="ampliada"
        r=c.run_case(str(self.fake),"G",self.root/"large",self.opts,"")
        self.assertTrue(r["comparable"],r)
        self.assertTrue(r["task_state"]["finalized"])
        self.assertEqual(len(r["task_state"]["batch_ids"]),6)
        self.assertEqual(r["tests"]["count"],26)
    def test_auto_expanded(self):
        self.opts.carga="ampliada"
        r=c.run_case(str(self.fake),"H",self.root/"large",self.opts,"--restricted")
        self.assertTrue(r["restricted"])
        self.assertTrue(r["comparable"],r)
        self.assertEqual(r["observed_labctl_calls"]["advance"],4)
        self.assertEqual(len(r["task_state"]["batch_ids"]),6)
        self.assertEqual(r["tests"]["count"],26)
    def test_expanded_lab(self):
        self.opts.carga="ampliada"
        r=c.run_case(str(self.fake),"C",self.root/"large",self.opts,"")
        self.assertTrue(r["functional_pass"],r)
        self.assertEqual(r["tests"]["count"],26)
        self.assertEqual(r["task_state"]["counts"],{"DONE":8})
    def test_no_model_metrics_unknown_and_no_double_count(self):
        p=self.root/"stream"
        p.write_text('\n'.join(json.dumps(x) for x in [{"type":"result","total_cost_usd":1},{"type":"result","total_cost_usd":2}]))
        _,last,_=c.parse_stream(p)
        self.assertEqual(c.metrics(last)["cost"],2)
        self.assertIsNone(c.metrics(last)["totals"]["inputTokens"])
    def test_wrapper_rejects_other_commands_and_ledger_remains_unchanged(self):
        path=self.root/"lab";plugin=c.ROOT/"plugins/base"
        c.prepare_lab(path,plugin)
        before=(path/".ai/tareas.json").read_bytes()
        for args in (["--file","/tmp/x","start","T001"],["start","unknown"],["finish","T001","done","--receipt","/tmp/x"],["check","unknown"]):
            self.assertNotEqual(subprocess.run(["./labctl",*args],cwd=path,capture_output=True).returncode,0)
        self.assertEqual((path/".ai/tareas.json").read_bytes(),before)
    def test_failed_run_no_invented_metrics(self):
        fail=self.root/"fail";fail.write_text("#!/bin/sh\nexit 3\n");fail.chmod(0o700)
        r=c.run_case(str(fail),"A",self.root/"out",self.opts,"")
        self.assertFalse(r["functional_pass"])
        self.assertIsNone(r["metrics"]["cost"])
        self.assertIsNone(r["tests"]["exit_code"])
        self.assertIn("NO VALIDADO",(self.root/"out/RESULTADOS_ORCHESTRA.md").read_text())
    def test_protected_changes_detected(self):
        path=self.root/"lab";plugin=c.ROOT/"plugins/p5"
        checks,expected=c.prepare_lab(path,plugin)
        (path/"test_normalize.py").write_text("changed")
        self.assertIn("test_normalize.py",c.read_state(path,plugin,expected,checks)["protected_changes"])


class DiagnosticsTests(unittest.TestCase):
    def test_partial_usage(self):
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/"stream"
            e={"type":"assistant","message":{"id":"a","usage":{"output_tokens":5},"content":[]}}
            file.write_text((json.dumps(e)+"\n")*2)
            result=c.diagnostics(file)["observaciones"]["principal"]
            self.assertEqual(result["output_tokens"],5)
            self.assertIsNone(result["input_tokens"])

class AuditTests(unittest.TestCase):
    def test_strategy_and_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            lab=Path(tmp)
            stream=lab/"events"
            expected={"tasks":[{"agent":"implementador","writes":["x"]}]}
            def event(tool):
                return json.dumps({"type":"assistant","message":{"content":[{"type":"tool_use","name":tool,"input":{"file_path":"x"}}]}})+"\n"
            stream.write_text(event("Edit")+event("Read"))
            self.assertFalse(c.audit(stream,lab,expected,"auto")["valid"])
            stream.write_text(event("Read")+event("Edit"))
            self.assertTrue(c.audit(stream,lab,expected,"direct")["valid"])
            self.assertFalse(c.audit(stream,lab,expected,"full")["valid"])

    def test_plugin_mismatch(self):
        a=dict(case="A",comparable=True,actual_model="same",loaded_plugins=["orchestra"],mcp_servers=[])
        self.assertIn("No comparable",c.compare_pair(a,dict(a,case="C",loaded_plugins=[]),True))

if __name__=="__main__":unittest.main()
