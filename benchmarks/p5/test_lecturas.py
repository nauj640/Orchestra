import json
from pathlib import Path
import tempfile
import unittest
from analizar_lecturas import analyze


class Lecturas(unittest.TestCase):
    def test_distinct_agents_ranges_and_responses(self):
        events=[]
        for i,(parent,offset,result) in enumerate([
            (None,1,"original"),(None,1,"original"),("review",1,"original"),
            ("other",1,"original"),(None,2,"original"),(None,1,"changed"),
            (None,1,None),(None,1,"error")]):
            block=dict(type="tool_use",id=str(i),name="Read",input=dict(file_path="secret",offset=offset))
            event=dict(parent_tool_use_id=parent,message=dict(content=[block]))
            events.extend([event,event])
            if result:
                response=dict(type="tool_result",tool_use_id=str(i),content=result,is_error=result=="error")
                events.append(dict(message=dict(content=[response])))
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"events"
            path.write_text("invalid\n"+"\n".join(map(json.dumps,events)))
            self.assertEqual(analyze(path),dict(total=8,primera=2,otro_agente=2,igual=1,
                distinta=1,sin_evidencia=1,errores=1,invalidas=1))
