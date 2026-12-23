"""Test Codex mode changes with fake global settings and an empty temporary library."""
from pathlib import Path
from unittest.mock import patch
import json, os, sys, tempfile, tomllib, unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Sources'))
import library as L, assist243, access243, private_mcp, hook

class AccessTests(unittest.TestCase):
    def setUp(self):
        self.base=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.root=self.base/'Test library'
        self.root.mkdir()
        self.home=self.base/'mock'
        self.home.mkdir()
        self.enterContext(patch.dict(os.environ, CODEX_HOME=str(self.home)))
        self.enterContext(patch.multiple(L,ROOT=self.root,DB=self.root/'Database/library.sqlite3'))
        self.enterContext(patch.object(assist243,'PREFS',self.root/'Database/assistant.json'))
        self.enterContext(patch.object(sys,'platform','win32'))
        L.init()
        (self.root/'Database/answer.key').write_bytes(b'x'*32)
        (self.root/'KingTools.exe').touch()
        L.put(dict(title='Included'),'Allowed')
        L.put(dict(title='Private'),'Other')
        self.cfg=self.home/'config.toml'
        self.other='[mcp_servers.unrelated]\ncommand = "example"\n'
        self.cfg.write_text(self.other,'utf8')
        self.hooks=self.home/'hooks.json'
        self.hooks.write_text(json.dumps({'hooks':{'Stop':[{'hooks':[{'type':'command','command':'untouched'}]}]}}))
    def apply(self,mode,**flags):
        return access243.manage(dict(op='apply',mode=mode,project='Allowed',confirm=True,
                               revision=access243.status()['revision'],flags={k:flags.get(k,False) for k in access243.FLAGS}))
    def test_switch(self):
        self.assertEqual(access243.status()['mode'],'off')
        self.assertEqual(self.apply('full')['mode'],'full')
        self.assertIn('literature_king',tomllib.loads(self.cfg.read_text('utf8'))['mcp_servers'])
        state=self.apply('project',auto=True)
        self.assertEqual(tomllib.loads(self.cfg.read_text('utf8')),tomllib.loads(self.other))
        self.assertEqual(json.loads(self.hooks.read_text('utf8'))['hooks']['Stop'][0]['hooks'][0]['command'],'untouched')
        self.assertNotIn('binding',state)
        cfg=tomllib.loads(access243.manage(dict(op='copy',revision=state['revision']))['text'])
        self.assertEqual(set(cfg['hooks']),{'UserPromptSubmit','Stop'})
        args=cfg['mcp_servers']['literature_king']['args']
        with patch.object(sys,'argv',['app',*args]):
            self.assertEqual(private_mcp.library_search()['count'],1)
            self.assertEqual(self.apply('off')['mode'],'off')
            with self.assertRaises(ValueError):private_mcp.library_search()
            with self.assertRaises(ValueError):access243.manage(dict(op='copy',revision=state['revision']))
        self.assertEqual(self.apply('full')['mode'],'full')
        self.assertFalse((self.root/'Database/codex.disabled').exists())
    def test_conflicts(self):
        self.cfg.write_text('[mcp_servers.literature_king]\ncommand = "other"\n')
        before=self.cfg.read_bytes(),self.hooks.read_bytes()
        with self.assertRaises(ValueError):self.apply('full')
        self.assertEqual((self.cfg.read_bytes(),self.hooks.read_bytes()),before)
        assist243.config(dict(assist243.DEFAULT,harness=True))
        with self.assertRaises(ValueError):self.apply('project')
    def test_legacy(self):
        (self.root/'KingTools.exe').unlink()
        for path in ('app/bridge.py','app/hook.py','.venv/Scripts/python.exe'):
            p=self.root/path
            p.parent.mkdir(parents=True,exist_ok=True)
            p.touch()
        self.cfg.write_text(access243.block(self.root)+self.other,'utf8')
        self.assertEqual(access243.status()['mode'],'full')
        self.apply('project',record=True,context=True)
        self.assertFalse(access243.status()['flags']['context'])
        self.assertEqual(tomllib.loads(self.cfg.read_text('utf8')),tomllib.loads(self.other))
        self.apply('full')
        self.assertEqual(access243.status()['mode'],'full')
    def test_hints(self):
        opt=dict(assist243.DEFAULT,mode='related',project=False)
        q=dict(hook_event_name='UserPromptSubmit',prompt='hello')
        self.assertIsNone(hook.full_response(q,opt))
        text=hook.full_response(dict(q,prompt='保存笔记'),opt)['hookSpecificOutput']['additionalContext']
        self.assertIn('append_notes',text)
        self.assertIsNone(hook.full_response(dict(q,prompt='保存笔记'),dict(opt,mode='off')))

if __name__=='__main__':unittest.main()
