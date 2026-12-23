import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'global/skills/orquestar'))
import agent_profiles as ap
import specialists
import desktop


class Profiles(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.user=self.root/'personal'
        env=patch.dict(os.environ,CLAUDE_CONFIG_DIR=str(self.user))
        env.start()
        self.addCleanup(env.stop)
        self.profile=dict(name='coder-demo',role='coder',model='sonnet',skills={})

    def skill(self,name,folder=None,extra=''):
        p=(folder or self.root/'.claude')/'skills'/name/'SKILL.md'
        p.parent.mkdir(parents=True)
        p.write_text(f'---\nname: {name}\n{extra}---\nprivate content')
        return p

    def preview(self):
        return ap.action(self.root,dict(op='agents-preview',profile=self.profile))

    def apply(self,view):
        return ap.action(self.root,dict(op='agents-create',confirm=view['confirm'],profile=self.profile))

    def test_empty_unchanged(self):
        self.assertEqual(self.preview()['content'],ap.creator.generar('coder-demo','coder'))
        self.assertFalse((self.root/'.claude').exists())

    def test_creation(self):
        self.skill('sql')
        self.skill('style',self.user)
        self.profile['skills']={'style':'demand','sql':'preload'}
        v=self.preview()
        self.assertNotIn('private content',str(v))
        self.assertNotIn('private content',str(ap.scan(self.root)))
        self.assertIn('skills: ["sql"]',v['content'])
        self.assertIn('/style/SKILL.md',v['content'])
        self.assertGreater(v['bytes'],0)
        self.apply(v)
        entry,text=specialists.definition(self.root,'coder-demo','implementador')
        self.assertEqual(v['content'],text)
        self.assertFalse((self.root/'.ai').exists())
        with self.assertRaises((ValueError,FileExistsError)): self.apply(v)

    def test_stale(self):
        f=self.skill('sql')
        self.profile['skills']={'sql':'preload'}
        v=self.preview()
        f.write_text(f.read_text()+'changed')
        with self.assertRaises(ValueError):self.apply(v)
        self.assertFalse((self.root/'.claude/agents').exists())

    def test_duplicate_and_disabled(self):
        self.skill('sql')
        self.skill('sql',self.user)
        self.skill('manual',extra='disable-model-invocation: true\n')
        self.assertEqual(ap.scan(self.root)[0],[])
        for skill in ('sql','manual','../outside','missing'):
            self.profile['skills']={skill:'preload'}
            with self.assertRaises(ValueError):self.preview()

    def test_readonly_and_limits(self):
        with self.assertRaises(ValueError):
            desktop.action(dict(op='agents-list',project='p'),{'p':dict(root=self.root,readonly=True)})
        self.profile['model']='haiku'
        with self.assertRaises(ValueError):self.preview()
        self.profile['model']='sonnet'
        self.profile['skills']={str(i):'preload' for i in range(9)}
        with self.assertRaises(ValueError):self.preview()

    def test_plugin_opt_in(self):
        import json
        folder=self.user/'plugins/cache/market/demo/1'
        self.skill('lint',folder)
        registry=self.user/'plugins/installed_plugins.json'
        registry.write_text(json.dumps({'plugins':{'demo@market':[dict(scope='user',installPath=str(folder))]}}))
        self.assertEqual(ap.scan(self.root)[0],[])
        (self.user/'settings.json').write_text(json.dumps({'enabledPlugins':{'demo@market':True}}))
        self.profile['skills']={'demo:lint':'preload'}
        v=self.preview()
        self.assertIn('demo:lint',v['content'])
        self.apply(v)
        specialists.definition(self.root,'coder-demo','implementador')
