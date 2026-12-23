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
import version_backup as backup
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
        self.marker = self.old / 'Database/app-version.txt'
        self.marker.unlink()  # Simulate unmarked 2.4.2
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

    def test_upgraded(self):
        with closing(sqlite3.connect(self.old/'Database/journal-editions.sqlite3')) as cat:
            cat.execute('create table editions(published text,edition integer,year integer,source text)')
        name=backup.import_install(self.old,self.new)
        self.bind(self.new)
        L.init(staged=True)
        self.assertFalse((self.new/'Database/mcp-access.json').exists())
        self.assertFalse(self.marker.exists())
        self.assertEqual((self.new/'Database/answer.key').read_bytes(),b'k'*32)
        self.assertEqual((self.new/'Database/theme-color.txt').read_text(),'#123456')
        self.assertTrue((self.new/'Database/journal-editions.sqlite3').is_file())
        self.assertEqual((self.new/self.attachment).read_text(),'secret data')
        self.assertEqual(L.detail(self.pid)['trail'][0]['question'],'secret question')
        self.assertEqual(L.detail(self.pid)['note'],'secret note')
        self.assertEqual(L.detail(self.pid)['marks'][0]['comment'],'secret mark')
        self.assertEqual(L.detail(self.trash)['trash'],1)
        for folder in ('A','B'):
            link=next((self.new/'Projects'/folder).glob('*.pdf'))
            self.assertTrue(link.samefile(self.new/self.rel))
            self.assertFalse(link.samefile(self.old/self.rel))
        (self.new/self.rel).write_bytes(b'edited')
        self.assertEqual((self.old/self.rel).read_bytes(),self.paper)
        dest=Path(phase.restore(name))
        self.assertEqual((dest/self.rel).read_bytes(),self.paper)
        self.assertEqual((dest/self.attachment).read_text(),'secret data')
        L.init()
        self.assertEqual(len(list((self.new/'Backups').glob('完整-*'))),1)

    def test_first_open_and_next_version(self):
        L.init()
        L.init()
        self.assertEqual(len(list((self.old/'Backups').glob('完整-*'))),1)
        self.assertEqual(self.marker.read_text(),backup.VERSION)
        with mock.patch.object(backup,'VERSION','2.6.0'):
            L.init()
        self.assertEqual(len(list((self.old/'Backups').glob('完整-*'))),2)
        with self.assertRaises(ValueError):L.init()

    def test_failure(self):
        (self.old/self.attachment).write_bytes(b'changed')
        with self.assertRaises(ValueError):L.init()
        self.assertFalse(self.marker.exists())
        self.assertFalse(list((self.old/'Backups').glob('完整-*')))
        with self.assertRaises(ValueError):backup.import_install(self.old,self.new)
        self.assertFalse((self.new/'Database').exists())
        self.assertTrue((self.old/'Database/library.sqlite3').exists())

    def test_partial_copy(self):
        with mock.patch.object(shutil,'copy2',side_effect=OSError('disk full')):
            with self.assertRaises(OSError):backup.import_install(self.old,self.new)
        self.assertEqual(list((self.new/'Backups').iterdir()),[])
        self.assertFalse(self.marker.exists())

    def test_tamper(self):
        snap=backup.snapshot(self.old,self.old)
        (snap/self.rel).write_bytes(b'changed')
        with self.assertRaises(ValueError):phase.restore(snap.name)
        self.assertEqual((self.old/self.rel).read_bytes(),self.paper)

    def test_staged_installer(self):
        media=self.base/'media'
        media.mkdir()
        for folder in ('Sources','tools','_runtime'):(media/folder).mkdir()
        for name in ('我是文献大王.exe','KingTools.exe','Codex.cmd','使用说明.pdf','NOTICE.txt','PRIVACY.md','upgrade.md','codex.md'):
            (media/name).touch()
        dest=self.base/'installed'
        self.enterContext(mock.patch.object(bundle,'root',media))
        self.enterContext(mock.patch.object(sys,'argv',['KingTools','--install','--no-shortcut']))
        self.enterContext(mock.patch.dict(os.environ,LOCALAPPDATA=str(self.base)))
        self.enterContext(mock.patch('builtins.print'))
        def finish(cmd,check):
            self.assertFalse(dest.exists())
            self.assertEqual(cmd[1],'--finish-upgrade')
            stage=Path(cmd[0]).parent
            with mock.patch.multiple(L,ROOT=stage,DB=stage/'Database/library.sqlite3'), mock.patch.object(bundle,'root',stage), mock.patch.object(sys,'argv',cmd):
                bundle.run()
        answers=['2',str(self.old),str(dest)]
        with mock.patch('builtins.input',side_effect=answers),mock.patch.object(bundle.subprocess,'run',side_effect=RuntimeError('failed')):
            with self.assertRaises(RuntimeError):bundle.install()
        self.assertFalse(dest.exists())
        with mock.patch('builtins.input',side_effect=answers),mock.patch.object(bundle.subprocess,'run',side_effect=finish):
            bundle.install()
        self.assertEqual((dest/self.rel).read_bytes(),self.paper)
        self.assertTrue((dest/'Database/app-version.txt').is_file())
        self.assertEqual(len(list((dest/'Backups').glob('完整-*'))),1)
        self.assertFalse(self.marker.exists())


if __name__ == '__main__':
    unittest.main()
