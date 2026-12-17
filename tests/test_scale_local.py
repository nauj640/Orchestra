import importlib.util
import unittest
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"global/skills/orquestar"))
spec=importlib.util.spec_from_file_location("plan_scale",Path(__file__).resolve().parents[1]/"global/skills/orquestar/planificar.py")
plan=importlib.util.module_from_spec(spec);spec.loader.exec_module(plan)

def task(i,deps):
    return {"id":f"T{i}","title":"Synthetic","agent":"implementador","depends":[f"T{x}" for x in deps],"reads":[],"writes":[f"file{i}"],"acceptance":"Check","checks":["check"],"status":"PENDING","attempts":0,"history":[]}

class ScaleTests(unittest.TestCase):
    def test_long_chain(self):
        doc={"version":1,"source":"synthetic","tasks":[task(i,[i-1] if i>0 else []) for i in range(1500)]}
        tasks=plan.validate(doc); states=plan.effective_states(tasks)
        self.assertEqual(len(states),1500)
        self.assertEqual(states["T1499"],"PENDING")
        tasks["T0"].update(status="FAILED",attempts=1)
        self.assertEqual(plan.effective_states(tasks)["T1499"],"BLOCKED")

    def test_stable_waves(self):
        tasks=plan.validate({"version":1,"source":"synthetic","tasks":[task(4,[2]),task(3,[1]),task(1,[]),task(2,[])]})
        self.assertEqual(plan.dependency_waves(tasks),[["T1","T2"],["T4","T3"]])
