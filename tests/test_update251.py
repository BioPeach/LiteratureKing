"""Offline update policy, verification, rollback and independent hook choices."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Sources'))
import update251 as u


class Updates(unittest.TestCase):
    def setUp(self):
        self.home=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.ver='99.1.0'
        self.name='LiteratureKing-'+self.ver+'-Windows-x64.zip'
        self.base=f'https://github.com/{u.REPO}/releases/download/v{self.ver}/'
        self.pack=self.home/self.name
        self.enterContext(patch.multiple(u,busy=False,message='',live=None,progress=0))
        self.raw=b'Test data'
        self.sha=hashlib.sha256(self.raw).hexdigest()
        self.sums=(self.sha+'  '+self.name+'\n').encode()
        def asset(name,data):
            return dict(name=name,browser_download_url=self.base+name,size=len(data),state='uploaded',
                        digest='sha256:'+hashlib.sha256(data).hexdigest())
        self.meta=dict(tag_name='v'+self.ver,prerelease=False,draft=False,
                       assets=[asset(self.name,self.raw),asset('SHA256SUMS.txt',self.sums)])

    def test_only_official_stable_releases(self):
        self.assertEqual(u.release(self.meta)['version'],self.ver)
        self.assertNotIn('name',u.release(dict(self.meta,tag_name='v2.4.3')))
        self.assertNotIn('name',u.release(dict(self.meta,tag_name='v'+u.vb.VERSION)))
        self.assertGreater(u.semver('2.10.0'),u.semver('2.9.9'))
        for val in ('http://github.com','https://github.com.fake.invalid','https://evil@github.com',
                    'file:///tmp','https://other.invalid/asset'):
            with self.assertRaises(ValueError):u.remote_url(val)
        for change in (dict(prerelease=True),dict(draft=True),dict(tag_name='v99.1.0-preview'),dict(assets=[])):
            with self.assertRaises(ValueError):u.release(dict(self.meta,**change))
        self.meta['assets'][0]['browser_download_url']='https://github.com/elsewhere/release.zip'
        with self.assertRaises(ValueError):u.release(self.meta)

    def test_check_only_auto_and_corrupt_download(self):
        self.assertEqual(u.prefs(self.home),dict(check=True,autoInstall=True,autoHook=False))
        u.api(self.home,dict(op='save',check=True,autoInstall=False,autoHook=False))
        def remote(url,limit,sink=None):
            if url==u.LATEST:return json.dumps(self.meta).encode()
            if url==self.base+'SHA256SUMS.txt':return self.sums
            self.assertEqual(url,self.base+self.name)
            sink(self.raw)
        with patch.object(u,'fetch',side_effect=remote) as spy:
            u.run_check(self.home)
            self.assertEqual(spy.call_count,1)
            u.start(self.home)
            self.assertEqual(spy.call_count,1)
            self.assertTrue(u.status(self.home)['available'])
            self.assertFalse(u.status(self.home)['ready'])
            with patch.object(u,'start') as start:
                u.api(self.home,dict(op='save',check=True,autoInstall=True,autoHook=False))
                start.assert_called_once_with(self.home,'download')
            u.run_check(self.home)
            self.assertTrue(u.status(self.home)['ready'])
            self.assertEqual((self.home/'Updates'/self.name).read_bytes(),self.raw)
            self.raw=b'wrong data'
            with self.assertRaises(ValueError):u.download(self.home,u.release(self.meta))
            self.assertEqual((self.home/'Updates'/self.name).read_bytes(),b'Test data')
            self.assertFalse(list((self.home/'Updates').glob('*.part')))
            self.sums=b'wrong'
            with self.assertRaises(ValueError):u.download(self.home,u.release(self.meta))

    def test_disabled_does_not_contact_github(self):
        u.api(self.home,dict(op='save',check=False,autoInstall=False,autoHook=True))
        with patch.object(u.threading,'Thread') as thread:
            u.start(self.home)
            thread.assert_not_called()
        with self.assertRaises(ValueError):
            u.api(self.home,dict(op='save',check=False,autoInstall=True,autoHook=True))

    def test_archive(self):
        def archive(extra=''):
            with zipfile.ZipFile(self.pack,'w') as a:
                for rel in u.REQUIRED:
                    a.writestr('LiteratureKing-'+self.ver+'/'+rel,"VERSION = '"+self.ver+"'\n")
                if extra:a.writestr('LiteratureKing-'+self.ver+'/'+extra,'invalid')
            return u.vb.digest(self.pack)
        u.extract(self.pack,self.home/'ok',self.ver,archive())
        with self.assertRaises(ValueError):u.extract(self.pack,self.home/'bad',self.ver,'0'*64)
        for i,rel in enumerate(('../escape','Database/other','_runtime/../../file',
                                'Sources/con.txt','Sources/x:other','_runtime/UI.HTML','app/entry')):
            with self.assertRaises(ValueError):
                u.extract(self.pack,self.home/str(i),self.ver,archive(rel))

    def test_full_rollback_and_hook_pin(self):
        src=self.home/'Sources';src.mkdir()
        stage=self.home/'stage';stage.mkdir()
        backup=self.home/'Backups';backup.mkdir()
        (stage/'Sources').mkdir()
        for file in ('hook.py','assist243.py'):
            (src/file).write_bytes(b'original')
            (stage/'Sources'/file).write_bytes(b'updated')
        items=u.plan(self.home,stage,self.ver)
        def fail():raise RuntimeError('simulated postcheck')
        with self.assertRaises(RuntimeError):u.promote(self.home,stage,items,backup,fail)
        self.assertFalse((self.home/'PinnedHook').exists())
        self.assertEqual((src/'hook.py').read_bytes(),b'original')
        u.promote(self.home,stage,items,backup,lambda:None)
        self.assertEqual((src/'hook.py').read_bytes(),b'updated')
        self.assertEqual((self.home/'PinnedHook/hook.py').read_bytes(),b'original')
        u.api(self.home,dict(op='save',check=True,autoInstall=False,autoHook=True))
        self.assertIsNone(u.run_pinned(self.home))


if __name__=='__main__':unittest.main()
