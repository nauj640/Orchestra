import json, tempfile, unittest
from pathlib import Path
import auditar_orchestra as audit

class Local(unittest.TestCase):
    def test_size_and_privacy(self):
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/"20261218-F-xx"/"claude.jsonl"
            f.parent.mkdir()
            events=[]
            for n in range(11):
                blocks=[] if n<10 else [dict(type="tool_use",name="Read",id="s",input={"file_path":"/secret/.ai/tareas.json"})]
                events.append(dict(type="assistant",parent_tool_use_id=None,message=dict(id=str(n),content=blocks)))
            events.append(dict(type="user",message=dict(content=[dict(type="tool_result",tool_use_id="s",content="secret"+"ñ"*4782)])))
            f.write_text("\n".join(map(json.dumps,events)))
            body=audit.reading_report([f])
            self.assertIn("9570 bytes · mensaje 11 · Principal · Registro de tareas",body)
            self.assertNotIn("secret",body)
            self.assertNotIn("secret",audit.report([f]))
            f.write_text("invalid\n"+"\n".join(map(json.dumps,events[:-1])))
            self.assertIn("Sin medida",audit.reading_report([f]))
