"""Offline regression tests. Only synthetic temporary libraries are accessed."""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock
import hashlib
import json
import os
import shutil
import sqlite3
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'Sources'))
import library as L
import private_mcp as mcp
import phase
import upgrade
import bundle


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.old = self.base / '旧版'
        self.new = self.base / '新版'
        self.new.mkdir()
        self.old.mkdir()
        self.bind(self.old)
        L.init()
        import king_state
        self.enterContext(mock.patch.multiple(king_state,ROOT=self.old,DB=L.DB,
                          KEY=self.old/'Database/answer.key',HOME=self.base/'fake'))
        self.grant = self.old / 'Database/mcp-access.json'
        self.grant.write_text(json.dumps(dict(project='A',binding='a'*32)))
        self.enterContext(mock.patch.object(sys,'argv',['KingTools','--mcp','a'*32]))
        (self.old/'Database/answer.key').write_bytes(b'k'*32)
        (self.old/'Database/theme-color.txt').write_text('#123456')
        self.meta = dict(title='Shared',doi='10.1234/work')
        self.pid = L.put(self.meta,'A')['id']
        L.put(self.meta,'B',event=dict(token='test',question='secret question',
                                      purpose='private',keywords='secret',reasons=['secret']))
        self.other = L.put(dict(title='Confidential'),'B')['id']
        self.trash = L.put(dict(title='Trashed'),'A')['id']
        with L.db() as c:
            c.execute("update papers set note='secret note' where id=?",(self.pid,))
            c.execute("update papers set trash=1 where id=?",(self.trash,))
            c.execute("insert into marks(pid,page,comment) values(?,1,'secret mark')",(self.pid,))
            c.execute("insert into event_names(eid,name) values('test','secret chat')")
        self.paper = b'Synthetic paper'
        sha = hashlib.sha256(self.paper).hexdigest()
        self.rel = 'Library/'+sha+'.pdf'
        (self.old/self.rel).write_bytes(self.paper)
        with L.db() as c:
            c.execute('update papers set file=?,sha=?,pages=1 where id=?',(self.rel,sha,self.pid))
            L.link(c,self.pid,'A')
            L.link(c,self.pid,'B')
        path=self.base/'secret.txt'
        path.write_text('secret data')
        self.attachment=upgrade.attach(self.pid,str(path),'secret reason')['path']

    def bind(self, folder):
        self.enterContext(mock.patch.multiple(L,ROOT=folder,DB=folder/'Database/library.sqlite3'))
        self.enterContext(mock.patch.object(phase,'ROOT',folder))

    def test_minimal(self):
        self.assertEqual(mcp.library_search(),{'count':1,'matches':[]})
        self.assertEqual(mcp.library_search('secret')['matches'],[])
        self.assertEqual(mcp.library_search('Confidential')['matches'],[])
        self.assertEqual(mcp.library_search('Shared')['matches'],[mcp.read_paper(self.pid)])
        self.assertEqual(set(mcp.read_paper(self.pid)),set('id title zh_title authors year journal doi pages'.split()))
        for pid in (self.other,self.trash):
            with self.assertRaises(ValueError):mcp.read_paper(pid)
        with self.assertRaises(ValueError):mcp.read_paper(self.pid,1)
        with self.assertRaises(ValueError):mcp.library_search('secret','检索足迹')
        with self.assertRaises(ValueError):mcp.record_citations([self.pid],'b'*32)

    def test_revoke_and_rotate(self):
        self.grant.write_text(json.dumps(dict(project='B',binding='b'*32)))
        with self.assertRaises(ValueError):mcp.read_paper(self.pid)
        self.grant.unlink()
        with self.assertRaises(ValueError):mcp.library_search()

    def test_citations(self):
        self.grant.write_text(json.dumps(dict(project='A',binding='a'*32,record=True)))
        for pid in (self.other,self.trash):
            with self.assertRaises(ValueError):mcp.record_citations([self.pid,pid],'b'*32)
        for n in (1,0):
            self.assertEqual(mcp.record_citations([self.pid],'b'*32),dict(events=n,links=n))
        with L.db() as c:
            self.assertEqual(tuple(c.execute("select question,keywords,reason from trail where project='A'").fetchone()),('','',''))

    def test_legacy_excel_index(self):
        path = self.base/'notes.xlsx'
        path.write_bytes(b'synthetic data')
        key='a'+str(upgrade.attach(self.pid,str(path),'check table')['id'])
        with L.db() as c:
            c.execute("insert into files240 values(?,?,?,?)",(key,self.pid,'123','old'))
            c.execute("insert into extras240 values(?,?,?,?,?)",(self.pid,'附件',key,'old','secret'))
        L.init()
        with L.db() as c:
            self.assertFalse(c.execute("select * from extras240 where asset=?",(key,)).fetchall())
            self.assertFalse(c.execute("select * from files240 where asset=?",(key,)).fetchall())

    def test_configuration(self):
        import io, tomllib
        self.enterContext(mock.patch.object(bundle,'root',self.old))
        output=io.StringIO()
        with mock.patch('builtins.input',side_effect=['1','1','','']), mock.patch('sys.stdout',output):
            bundle.configure()
        config=tomllib.loads('[mcp_servers.'+output.getvalue().split('[mcp_servers.')[1])
        args=config['mcp_servers']['literature_king']['args']
        with mock.patch.object(sys,'argv',['KingTools',*args]):
            self.assertEqual(mcp.library_search()['count'],1)
            with self.assertRaises(ValueError):mcp.record_citations([self.pid],'b'*32)
            with mock.patch('builtins.input',return_value='2'), mock.patch('sys.stdout',output):
                bundle.configure()
            with self.assertRaises(ValueError):mcp.library_search()

    def hook(self, turn='turn', **kwargs):
        import hook
        with mock.patch.object(sys,'argv',['KingTools','--hook','a'*32]):
            return hook.respond(dict({'hook_event_name':'UserPromptSubmit','turn_id':turn},**kwargs))

    def enable(self, **opts):
        import king_state
        self.grant.write_text(json.dumps(dict(project='A',binding='a'*32,auto=True,**opts)))
        batch=king_state.batch('turn')
        self.assertIn(batch,self.hook()['hookSpecificOutput']['additionalContext'])
        return batch

    def test_auto_and_audit(self):
        import bridge, king_state as k, chat240
        batch=self.enable()
        paper=dict(doi='10.1234/synthetic',title='Synthetic',reasons=['reason'])
        stop=dict(hook_event_name='Stop',last_assistant_message='DOI: '+paper['doi'])
        self.assertEqual(self.hook(**stop)['decision'],'block')
        self.assertIsNone(self.hook(**stop,stop_hook_active=True))
        with mock.patch.object(bridge,'resolve') as network, mock.patch.object(chat240,'save') as chat:
            for n in (1,0):
                result=mcp.auto_archive([paper,dict(self.meta,reasons=['R'])],batch,'secret','test','q')
                self.assertEqual((result['new'],result['events'],result['links'],result['failed']),(n,n,n*2,0))
                self.assertIsNone(self.hook(**stop))
            network.assert_not_called()
            chat.assert_not_called()
        with L.db() as c:
            self.assertEqual(tuple(c.execute('select question,purpose,keywords from search_events where eid=?',
                                             (k.event(batch),)).fetchone()),('','AI 自动归档',''))
        path=k.HOME/'sessions/test.jsonl'
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(dict(type='event_msg',timestamp='2026-12-01T00:00:00Z',
            payload=dict(type='task_complete',turn_id='turn',last_agent_message=stop['last_assistant_message'])))+'\n')
        with closing(sqlite3.connect(k.HOME/'state_5.sqlite')) as c,c:
            c.execute('create table threads(rollout_path text)')
            c.execute('insert into threads values(?)',(str(path),))
        k.scan()
        self.assertIn('本次关联已核实',(self.old/'引用核对.html').read_text('utf8'))

    def test_auto_denied(self):
        import king_state as k
        paper=dict(title='Test',reasons=['R'])
        self.assertIsNone(self.hook())
        batch=self.enable()
        for turn,kwargs in [('a',dict(prompt='本轮不要归档')),('b',dict(agent_id='sub')),('',{})]:
            self.assertIsNone(self.hook(turn,**kwargs))
            with self.assertRaises(ValueError):mcp.auto_archive([paper],k.batch(turn))
        with L.db() as c:
            c.execute("update papers set doi='10.1234/other' where id=?", (self.other,))
        self.assertEqual(mcp.auto_archive([dict(paper,file='/tmp/local'),dict(paper,doi='10.1234/other')],batch)['failed'],2)
        with closing(sqlite3.connect(self.old/'Database/archive-turns.sqlite3')) as c,c:
            c.execute('update turns set expires=0')
        with self.assertRaises(ValueError):mcp.auto_archive([paper],batch)
        phase.move('A','Renamed')
        self.assertFalse(self.grant.exists())

    def test_revoke_during_lookup(self):
        import bridge
        batch=self.enable(online=True)
        with mock.patch.object(bridge,'resolve',side_effect=lambda m:self.grant.unlink()) as fetch:
            result=mcp.auto_archive([dict(doi='10.1234/not-saved',reasons=['R'])],batch)
            fetch.assert_called_once()
        self.assertEqual(result['failed'],1)
        with L.db() as c:
            self.assertFalse(c.execute("select id from papers where doi='10.1234/not-saved'").fetchone())

    def test_automatic_configuration(self):
        import io, tomllib
        output=io.StringIO()
        with mock.patch.object(bundle,'root',self.old), mock.patch('builtins.input',side_effect=['3','1','','','','']), mock.patch('sys.stdout',output):
            bundle.configure()
        config=tomllib.loads('[mcp_servers.'+output.getvalue().split('[mcp_servers.')[1])
        access=json.loads(self.grant.read_text())
        self.assertTrue(access['auto'])
        self.assertFalse(any(access[k] for k in ('pages','online','context','chat')))
        for name in ['UserPromptSubmit','Stop']:
            self.assertIn('--hook '+access['binding'],config['hooks'][name][0]['hooks'][0]['command'])

    def test_excel(self):
        try:import openpyxl
        except ImportError:self.skipTest('openpyxl not installed')
        import engine240
        wb=openpyxl.Workbook()
        wb.active.append(['public'])
        for state in ('hidden','veryHidden'):
            sheet=wb.create_sheet(state)
            sheet.append(['secret data'])
            sheet.sheet_state=state
        path=self.base/'data.xlsx'
        wb.save(path)
        self.assertEqual(engine240.run('xlsx',path),[['Sheet','public']])


if __name__ == '__main__':
    unittest.main()
