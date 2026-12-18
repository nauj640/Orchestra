import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"global/skills/orquestar"))
import routing
import planificar as plan


class Selection(unittest.TestCase):
    def setUp(self):
        self.t = dict(id="A",agent="implementador",reads=["spec"],writes=["x.py"],
                      checks=["check"],attempts=0,status="PENDING",depends=[])

    def test_selective(self):
        self.assertEqual(routing.execution(self.t,{}),"direct")
        for change in (dict(skills=["s"]),dict(specialist="coder"),dict(attempts=1),
                       dict(complexity="complex"),dict(reads=["**"]),dict(writes=["a","b"]),
                       dict(agent="code-reviewer"),dict(checks=["a","b"])):
            self.assertEqual(routing.execution({**self.t,**change},{}),"delegate")

    def test_modes(self):
        self.assertEqual(routing.execution(self.t,{"execution_mode":"full"}),"delegate")
        self.t["reads"]=list("abcdef")
        self.assertEqual(routing.execution(self.t,{}),"delegate")
        self.assertEqual(routing.execution(self.t,{"execution_mode":"eco"}),"direct")
        with self.assertRaises(ValueError):
            routing.execution(self.t,{"execution_mode":"invalid"})

    def test_wave(self):
        t=dict(self.t,agent="tester",writes=[])
        args={"direct_checks":[["check"]]}
        self.assertEqual(plan.execution_wave({"A":t},args,2,2,[])["execution"],{"A":"verify_candidate"})
        self.assertEqual(plan.execution_wave({"A":t},{},2,2,[])["execution"],{"A":"delegate"})
        self.assertEqual(plan.execution_wave({"A":t},args,2,2,["A"])["execution"],{})

    def test_batch_boundaries(self):
        def batch(**changes):
            tasks={"A":self.t,"B":{**self.t,"id":"B","writes":["b.py"],**changes}}
            return plan.execution_wave(tasks,{},2,2,[]).get("direct_batch")
        self.assertEqual(batch(),["A","B"])
        for changes in (dict(depends=["A"]),dict(writes=["x.py"]),dict(reads=["other"]),
                        dict(agent="code-reviewer"),dict(specialist="coder"),dict(attempts=1)):
            self.assertIsNone(batch(**changes))
