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

# Acceptance edge cases previously identified by the independent reviewer.
FILES["test_normalize.py"] += """
    def test_unicode(self): self.assertEqual(clean("  ÁRBOL\\u2003Ñ  "), "árbol ñ")
    def test_non_string(self):
        for value in (None, b"a", []):
            with self.assertRaises(TypeError): clean(value)
"""
FILES["test_counts.py"] += """
    def test_case_exact(self): self.assertEqual(count_labels(["A","a","A"]),{"A":2,"a":1})
    def test_generator(self): self.assertEqual(count_labels(iter(["b","a","b"])),{"a":1,"b":2})
"""
FILES["test_report.py"] += """
    def test_generator(self): self.assertEqual(summarize(iter([" A ","a"])),{"a":2})
    def test_non_string(self):
        with self.assertRaises(TypeError): summarize(["a",None])
"""
LARGE_SPEC = """
## Extensión: pipeline de registros
csv_input.parse(text) recibe str CSV con cabecera exacta group,label (en ese orden).
Devuelve lista de tuplas (group,label) sin normalizar, en orden de entrada. Usa csv de la biblioteca estándar,
permite valores entrecomillados; cabecera ausente/incorrecta o fila con número de columnas distinto de dos: ValueError;
text no str: TypeError. Cabecera sola devuelve [].
grouped.aggregate(rows) recibe iterable de pares de strings: normaliza ambos campos con clean; usa count_labels
para contar etiquetas dentro de cada grupo; devuelve diccionario de grupos ordenados por clave.
Errores de clean se propagan. Vacío devuelve {}.
pipeline.process(text) combina parse y aggregate y devuelve ese diccionario. Reutiliza módulos existentes.
"""
LARGE_FILES={
 "csv_input.py":"def parse(text):\n    raise NotImplementedError\n",
 "grouped.py":"def aggregate(rows):\n    raise NotImplementedError\n",
 "pipeline.py":"def process(text):\n    raise NotImplementedError\n",
 "test_csv_input.py":r'''import unittest
from csv_input import parse
class CSVTests(unittest.TestCase):
    def test_rows(self): self.assertEqual(parse('group,label\nA,"x,y"\nB,z\n'), [("A","x,y"),("B","z")])
    def test_empty(self): self.assertEqual(parse("group,label\n"),[])
    def test_header(self):
        with self.assertRaises(ValueError): parse("label,group\na,b")
    def test_width(self):
        with self.assertRaises(ValueError): parse("group,label\na,b,c")
    def test_type(self):
        with self.assertRaises(TypeError): parse(None)
''',
 "test_grouped.py":'''import unittest
from grouped import aggregate
class GroupTests(unittest.TestCase):
    def test_groups(self):
        r=aggregate(iter([(" B ","X"),("a"," Z "),("b","x")]))
        self.assertEqual(r,{"a":{"z":1},"b":{"x":2}})
        self.assertEqual(list(r),["a","b"])
    def test_empty(self): self.assertEqual(aggregate([]),{})
    def test_bad(self):
        with self.assertRaises(ValueError): aggregate([(" ","x")])
''',
 "test_pipeline.py":r'''import unittest
from pipeline import process
class PipelineTests(unittest.TestCase):
    def test_pipeline(self): self.assertEqual(process("group,label\n B ,X\nb,x\nA,y"),{"a":{"y":1},"b":{"x":2}})
    def test_empty(self): self.assertEqual(process("group,label\n"),{})
    def test_bad(self):
        with self.assertRaises(ValueError): process("invalid\n")
'''
}


def file_set(workload):
    result=dict(FILES)
    if workload=="ampliada":
        result.update(LARGE_FILES)
        result["spec.md"]+=LARGE_SPEC
    return result


def expected_tests(workload):
    return 26 if workload=="ampliada" else 15



def task(i,title,role,depends,reads,writes,criteria,checks,complexity="standard"):
    return {"id":i,"title":title,"agent":role,"depends":depends,"reads":reads,"writes":writes,
            "acceptance":criteria,"checks":checks,"complexity":complexity,"status":"PENDING","attempts":0,"history":[]}


def prepare(dest,workload="basica"):
    dest.mkdir(parents=True,exist_ok=False)
    for name,value in file_set(workload).items():
        (dest/name).write_text(value,encoding="utf-8")
    (dest/".ai").mkdir()
    tasks=[
        task("T001","Normalizar etiquetas","implementador",[],["spec.md","test_normalize.py"],["normalize.py"],"Cumplir clean según spec.md, todas sus pruebas pasan.",["python -m unittest test_normalize"],"fast"),
        task("T002","Contar etiquetas","implementador",[],["spec.md","test_counts.py"],["counts.py"],"Cumplir count_labels según spec.md, todas sus pruebas pasan.",["python -m unittest test_counts"],"fast"),
        task("T003","Integrar resumen","implementador",["T001","T002"],["spec.md","normalize.py","counts.py","test_report.py"],["report.py"],"Cumplir summarize; integra funciones existentes.",["python -m unittest test_report"]),
        task("T004","Validación global","tester",["T003"],["spec.md","normalize.py","counts.py","report.py","test_normalize.py","test_counts.py","test_report.py"],[],"Ejecutar pruebas intactas y reportar resultados reales.",["python -m unittest discover -v"]),
        task("T005","Revisión independiente","code-reviewer",["T004"],["spec.md","normalize.py","counts.py","report.py","test_normalize.py","test_counts.py","test_report.py"],[],"Inspeccionar contratos y casos límite; informar hallazgos con evidencia.",["revisión de contratos y pruebas"])
    ]
    if workload=="ampliada":
        tasks += [
            task("T006","Leer registros CSV","implementador",[],["spec.md","test_csv_input.py"],["csv_input.py"],"Parse según spec y checks.",["python -m unittest test_csv_input"]),
            task("T007","Agrupar registros","implementador",["T001","T002"],["spec.md","normalize.py","counts.py","test_grouped.py"],["grouped.py"],"Aggregate según spec y checks.",["python -m unittest test_grouped"]),
            task("T008","Integrar pipeline","implementador",["T006","T007"],["spec.md","csv_input.py","grouped.py","test_pipeline.py"],["pipeline.py"],"Process según spec y checks.",["python -m unittest test_pipeline"])]
        tasks[3]["depends"].append("T008")
        additional=list(LARGE_FILES)
        tasks[3]["reads"]+=additional
        tasks[4]["reads"]+=additional
    doc={"version":1,"source":"spec.md","tasks":tasks}
    policy={"max_parallel":2,"max_attempts":2,"direct_checks":[["python","-m","unittest","discover","-v"]],"routing":{"enabled":True,"allow_fast_writes":False},"analytics":{"enabled":True},"destilacion":{"providers":["ollama"],"allow_external":False,"free_tier_only":True}}
    policy["auto_flow"]=True
    policy["complete_checks"]={t["id"]:t["checks"][0].split() for t in tasks if t["agent"]=="implementador"}
    for name,obj in (("tareas.json",doc),("politica.json",policy)):
        (dest/".ai"/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    return dest.resolve()


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dest",type=Path,required=True)
    a=p.parse_args()
    print(prepare(a.dest))
