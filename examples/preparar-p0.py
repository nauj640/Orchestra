#!/usr/bin/env python3
"""Create a fresh, synthetic P0 project. Never overwrite an existing folder."""
import argparse
import json
from pathlib import Path

SPEC = """# P0: Normalización y resumen de etiquetas

Proyecto sintético aprobado para probar exclusivamente Orchestra. Sin red, instalaciones, servicios externos ni commits.
Implementa normalize.clean(value): str -> str. Quita espacios externos, colapsa espacios internos (incluidos tabuladores),
convierte a minúsculas; ValueError si no queda texto y TypeError si no es str.
Implementa counts.count_labels(values): cuenta etiquetas EXACTAS ya normalizadas y devuelve dict ordenado por clave;
rechaza elementos no str con TypeError.
Implementa report.summarize(values): aplica clean a cada valor y devuelve count_labels.
No modifiques las pruebas de aceptación. Ejecuta las comprobaciones exactas planificadas.
La revisión final es de solo lectura y cubre casos límite, contrato y pruebas.
"""

FILES = {
 "spec.md":SPEC,
 "CLAUDE.md":"# Laboratorio P0\nUsa solo los archivos de este laboratorio. Respeta spec.md y .ai/tareas.json. No red, instalaciones, commits ni cambios a tests de aceptación.\n",
 "normalize.py":"def clean(value):\n    raise NotImplementedError\n",
 "counts.py":"def count_labels(values):\n    raise NotImplementedError\n",
 "report.py":"def summarize(values):\n    raise NotImplementedError\n",
 "test_normalize.py":'''import unittest
from normalize import clean
class NormalizeTests(unittest.TestCase):
    def test_spaces(self): self.assertEqual(clean("  Foo\t BAR  "), "foo bar")
    def test_empty(self):
        with self.assertRaises(ValueError): clean(" \t ")
    def test_type(self):
        with self.assertRaises(TypeError): clean(12)
'''.replace('Foo\t BAR','Foo\\t BAR').replace('" \t "','" \\t "'),
 "test_counts.py":'''import unittest
from counts import count_labels
class CountsTests(unittest.TestCase):
    def test_sorted(self):
        result=count_labels(["z","a","z"])
        self.assertEqual(result,{"a":1,"z":2})
        self.assertEqual(list(result),["a","z"])
    def test_empty(self): self.assertEqual(count_labels([]),{})
    def test_type(self):
        with self.assertRaises(TypeError): count_labels(["a",5])
''',
 "test_report.py":'''import unittest
from report import summarize
class ReportTests(unittest.TestCase):
    def test_integration(self): self.assertEqual(summarize([" A ","a","B"]),{"a":2,"b":1})
    def test_invalid(self):
        with self.assertRaises(ValueError): summarize(["  "])
    def test_empty(self): self.assertEqual(summarize([]),{})
''',
 ".gitignore":"__pycache__/\n.ai/\n",
}


def task(i,title,role,depends,reads,writes,criteria,checks,complexity="standard"):
    return {"id":i,"title":title,"agent":role,"depends":depends,"reads":reads,"writes":writes,
            "acceptance":criteria,"checks":checks,"complexity":complexity,"status":"PENDING","attempts":0,"history":[]}


def prepare(dest):
    dest.mkdir(parents=True,exist_ok=False)
    for name,value in FILES.items():
        (dest/name).write_text(value,encoding="utf-8")
    (dest/".ai").mkdir()
    tasks=[
        task("T001","Normalizar etiquetas","implementador",[],["spec.md","test_normalize.py"],["normalize.py"],"Cumplir clean según spec.md, todas sus pruebas pasan.",["python -m unittest test_normalize"],"fast"),
        task("T002","Contar etiquetas","implementador",[],["spec.md","test_counts.py"],["counts.py"],"Cumplir count_labels según spec.md, todas sus pruebas pasan.",["python -m unittest test_counts"],"fast"),
        task("T003","Integrar resumen","implementador",["T001","T002"],["spec.md","normalize.py","counts.py","test_report.py"],["report.py"],"Cumplir summarize; integra funciones existentes.",["python -m unittest test_report"]),
        task("T004","Validación global","tester",["T003"],["spec.md","normalize.py","counts.py","report.py","test_normalize.py","test_counts.py","test_report.py"],[],"Ejecutar pruebas intactas y reportar resultados reales.",["python -m unittest discover -v"]),
        task("T005","Revisión independiente","code-reviewer",["T004"],["spec.md","normalize.py","counts.py","report.py","test_normalize.py","test_counts.py","test_report.py"],[],"Inspeccionar contratos y casos límite; informar hallazgos con evidencia.",["revisión de contratos y pruebas"])
    ]
    doc={"version":1,"source":"spec.md","tasks":tasks}
    policy={"max_parallel":2,"max_attempts":2,"routing":{"enabled":True,"allow_fast_writes":False},"analytics":{"enabled":True},"destilacion":{"providers":["ollama"],"allow_external":False,"free_tier_only":True}}
    for name,obj in (("tareas.json",doc),("politica.json",policy)):
        (dest/".ai"/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    return dest.resolve()


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dest",type=Path,required=True)
    a=p.parse_args()
    print(prepare(a.dest))
