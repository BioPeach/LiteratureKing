"""Offline checks for sorting, first install, version boundaries and the monthly scheduler."""
import os,sys,shutil,tempfile,unittest,datetime
from pathlib import Path
from unittest.mock import patch
sandbox=tempfile.TemporaryDirectory()
home=Path(sandbox.name)
src=home/'Sources'
src.mkdir()
for f in (Path(__file__).resolve().parents[1]/'Sources').glob('*.py'):
    shutil.copyfile(f,src/f.name)
os.environ['LOCALAPPDATA']=str(home/'test-local')
sys.path.insert(0,str(src))
import library as L, jcr253 as J, annual240 as A, ratings233 as R

class TestJournals(unittest.TestCase):
    def test_import_order(self):
        self.assertEqual(L.ROOT,home.resolve())
        L.init()
        A.ensure()
        with L.db() as c:
            for i in range(88):
                journal=['Example A','Example B','Example C','Unknown'][i%4]
                c.execute("insert into papers(title,journal,created) values(?,?,?)",('Sample '+str(i),journal,'2019-02-14'))
            R.flush(c)
        csv='title,issn,eissn,impact,category,index,quartile\nExample A,0000-0000,,12,One,SCIE,Q2\nExample A,0000-0000,,12,Two,SCIE,Q1\nExample B,0000-0001,,2.1,Two,SCIE,Q3\nExample C,0000-0002,,<0.1,Two,SCIE,Q4'
        self.assertEqual(A.apply(dict(published='2020-06-17',source='Test',csv=csv)),3)
        self.assertEqual(J.status()['matched'],66)
        self.assertEqual(L.detail(1)['rating']['quartile'],'Q1')
        self.assertTrue(L.detail(1)['rating']['later'])
        for q in ('','Sample'):
            for direction in ('升序','降序'):
                args=dict(q=q,sort='影响因子'+direction)
                rows=[r for j in (0,40,80) for r in L.search(**args,offset=j)]
                values=['<0.1','2.1','12']
                if direction=='降序':values.reverse()
                self.assertEqual([r['rating'].get('impact') for r in rows],[a for a in values+[None] for _ in range(22)])
                self.assertEqual(L.search(ids_only=True,**args),[r['id'] for r in rows])
        A.apply(dict(published='2021-06-17',source='Test',csv=csv.replace(',12,',',18,')))
        self.assertEqual(L.detail(1)['rating']['impact'],'12')
        i=L.put(dict(title='A new record',journal='Example A'),'Demo')['id']
        self.assertEqual(L.detail(i)['rating']['impact'],'18')
        with self.assertRaises(ValueError):A.apply(dict(published='2022-06-17',source='Test',csv=csv.replace('Q1','Q9')))
        self.assertEqual(J.current()['edition'],2021)
    def test_monthly(self):
        self.assertTrue(J.options()['monthly'] and J.options()['preset'])
        with patch.object(J,'release',return_value='2026-06-17') as discover,patch.object(J,'download_preset',side_effect=ValueError('test')) as preset:
            J.check()
            J.check()
            self.assertEqual(discover.call_count,1)
            self.assertEqual(preset.call_count,1)
            J.check(manual=True)
            self.assertEqual(discover.call_count,2)
            self.assertFalse((J.local()/'api.bin').exists())
        with patch.object(J,'fetch',return_value=b'modified'):
            with self.assertRaises(ValueError):J.download_preset()

if __name__=='__main__':unittest.main()
