"""Integration tests for manual classification and one-step undo. Synthetic data only."""
import json, os, shutil, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import pymupdf

box=tempfile.TemporaryDirectory()
root=Path(box.name)
src=root/'Sources'
src.mkdir()
for f in (Path(__file__).resolve().parents[1]/'Sources').glob('*.py'):shutil.copyfile(f,src/f.name)
sys.path.insert(0,str(src))
os.environ['CODEX_HOME']=str(root/'test-config')
import library as L, king, sync243, bridge, undo250, assist243, appearance243

api=king.api
def project(op,**args):return api('projects',dict(op=op,**args))
def previous():return api('undo',{})
def undo():
    state=previous()
    assert state.get('ticket')
    api('undo',dict(ticket=state['ticket'],confirm=True))
    assert not previous()


def pdf():
    with pymupdf.open() as doc:
        doc.new_page().insert_text((40,80),'Example only. A synthetic paper for automated tests.')
        return doc.tobytes()


class ProjectsUndo(unittest.TestCase):
    def setUp(self):
        self.home=Path(self.enterContext(tempfile.TemporaryDirectory()))
        db=self.home/'Database'
        self.enterContext(patch.multiple(L,ROOT=self.home,DB=db/'library.sqlite3'))
        self.enterContext(patch.multiple(king,ROOT=self.home,DB=db/'library.sqlite3'))
        import phase
        self.enterContext(patch.multiple(phase,ROOT=self.home,DB=db/'library.sqlite3'))
        self.enterContext(patch.object(assist243,'PREFS',db/'assistant.json'))
        self.enterContext(patch.object(appearance243,'PREFS',db/'appearance.json'))
        L.init()
        self.ev=dict(token='synthetic',question='问题',purpose='用途',reasons=['引用'],keywords='关键词',chat='旧标题')
        self.i=L.put(dict(title='临时文章甲',doi='10.9999/alpha'),'Alpha',pdf(),self.ev)['id']
        self.j=L.put(dict(title='临时文章乙',doi='10.9999/beta'),'Alpha',event=self.ev)['id']
        self.k=L.put(dict(title='临时文章丙'),'Beta')['id']

    def test_batch_create_and_move_and_collect(self):
        before=self.rows()
        old=L.detail(self.i)['chats'][0][1]
        ids=[self.i,self.j]
        project('assign',ids=ids,create=['Alpha','合并阅读'],
                sub=[['Alpha',old,False],['Alpha','合并阅读',True]])
        self.assertEqual(set(L.search(scope='~["Alpha","合并阅读"]',ids_only=True)),set(ids))
        self.assertEqual(L.search(scope='~'+L.enc(['Alpha',old]),ids_only=True),[])
        undo()
        self.assertEqual(before,self.rows())
        fav=api('fav',dict(op='create',name='保留'))
        api('fav',dict(op='add',ids=[self.i],fid=fav))
        before=self.rows(),self.files()
        api('fav',dict(op='collect',ids=ids,name='精读',add=[fav]))
        self.assertEqual([v['n'] for v in api('fav',{})],[2,2])
        self.assertEqual(self.files(),before[1])
        undo()
        self.assertEqual((self.rows(),self.files()),before)
        with self.assertRaises(ValueError):
            api('fav',dict(op='collect',ids=ids,remove=[fav]))
        with self.assertRaises(ValueError):
            project('assign',ids=ids,create=['Alpha','不应创建'],
                    sub=[['Alpha','不存在',False],['Alpha','不应创建',True]])
        self.assertEqual((self.rows(),self.files()),before)

    def rows(self):
        with L.db() as c:
            return {t:sorted(map(str,[tuple(r) for r in c.execute('select * from '+t)])) for t in undo250.TABLES}
    def groups(self,i):return L.detail(i)['chats']
    def files(self):return {str(p.relative_to(self.home)) for n in ('Projects','Attachments','Library') for p in (self.home/n).rglob('*') if p.is_file()}

    def test_manual(self):
        project('createGroup',project='Beta',name='空分类')
        self.assertIn(['Beta','空分类',0],L.stats()['chats'])
        before=self.rows(),self.files()
        project('assign',ids=[self.i],sub=[['Alpha','旧标题',False],['Beta','空分类',True]])
        self.assertEqual(self.groups(self.i),[['Beta','空分类']])
        self.assertEqual(self.groups(self.j),[['Alpha','旧标题']])
        self.assertEqual(L.stats()['projects']['Beta'],2)
        self.assertEqual(L.search(scope='~["Beta","空分类"]')[0]['id'],self.i)
        self.assertEqual(L.search('空分类',field='对话标签')[0]['id'],self.i)
        self.assertEqual(api('history',{})[0]['chat'],'旧标题')
        L.init()
        self.assertTrue(previous())
        undo()
        self.assertEqual(before,(self.rows(),self.files()))

    def test_bulk_and_rename(self):
        project('createGroup',project='Beta',name='分组')
        project('assign',ids=[self.i,self.j],main=[['Alpha',False]],sub=[['Beta','分组',True]])
        self.assertEqual(L.stats()['projects'],dict(Alpha=0,Beta=3))
        before=self.rows(),self.files()
        project('renameMain',old='Beta',name='资料/汇总')
        self.assertTrue(list((self.home/'Projects/资料/汇总').glob('*.pdf')))
        self.assertEqual(self.groups(self.i),[['资料/汇总','分组']])
        self.assertIn(['资料/汇总','分组',2],L.stats()['chats'])
        undo()
        self.assertEqual(before,(self.rows(),self.files()))
        self.assertFalse((self.home/'Projects/资料').exists())

    def test_alias(self):
        before=self.rows()
        project('renameGroup',old='旧标题',project='Alpha',name='讨论')
        self.assertEqual(self.groups(self.i),[['Alpha','讨论']])
        self.assertEqual(api('history',{})[0]['chat'],'旧标题')
        undo()
        self.assertEqual(self.rows(),before)
        project('renameGroup',old='旧标题',project='Alpha',name='其他',target='Beta')
        self.assertEqual(self.groups(self.i),[['Beta','其他']])
        self.assertCountEqual(L.detail(self.i)['projects'],['Alpha','Beta'])
        undo()
        self.assertEqual(before,self.rows())
        project('removeGroup',old='旧标题',project='Alpha',name='旧标题')
        self.assertEqual(self.groups(self.i),[])
        self.assertEqual(len(api('history',{})),1)
        undo()
        self.assertEqual(self.rows(),before)

    def test_noop_failure_and_conflict(self):
        api('update',dict(id=self.i,values=dict(year='2021')))
        old=previous()
        api('search',dict(q='甲'))
        with self.assertRaises(ValueError):project('assign',ids=[self.i,1000],main=[['Beta',True]])
        project('assign',ids=[self.i],main=[['Alpha',True]])
        self.assertEqual(previous(),old)
        api('update',dict(id=self.i,values=dict(year='2022')))
        with self.assertRaises(ValueError):api('undo',old)
        with L.db() as c:c.execute("update papers set year='2023' where id=?",(self.i,))
        with self.assertRaises(ValueError):undo()
        self.assertEqual(L.detail(self.i)['year'],'2023')

    def test_preserve_background(self):
        before=self.rows(),self.files()
        project('assign',ids=[self.i,self.j],main=[['Beta',True],['Alpha',False]])
        with L.db() as c:c.execute("update papers set status='已索引' where id=?",(self.i,))
        undo()
        self.assertEqual(L.detail(self.i)['status'],'已索引')
        self.assertEqual(self.files(),before[1])
        self.assertEqual(L.stats()['projects'],dict(Alpha=2,Beta=1))
        self.assertIn(['Alpha','旧标题',2],L.stats()['chats'])

    def test_data_actions(self):
        api('zh240',dict(id=self.i,value='中文题名',title='临时文章甲',before=''))
        for a,x in [('update',dict(id=self.i,values={'title':'另一标题','year':'2002','extra':{'kind':'book'}})),
                    ('update',dict(id=self.i,values={'trash':1})),
                    ('mark',dict(id=self.i,page=1,color=1,comment='批注',rect=[[0,0,.2,.2]])),
                    ('batch',dict(ids=[self.i,self.j],op='add',value='标签')),
                    ('create',dict(project='New',meta=dict(title='题录测试'))),
                    ('fav',dict(op='create',name='收藏夹一')),
                    ('folder',dict(name='多级/新项目'))]:
            with self.subTest(a=a):
                before=self.rows(),self.files()
                api(a,x)
                undo()
                self.assertEqual(before,(self.rows(),self.files()))

    def test_notes(self):
        for text in ['保留原笔记','变更格式与内容']:
            d=api('get',dict(id=self.j))
            before=self.rows()
            x=dict(id=self.j,revision=d['revision'],note=text,body='<b>'+text+'</b>')
            api('richSave',x)
            undo()
            self.assertEqual(self.rows(),before)
            api('richSave',x)

    def test_favorites_cascade(self):
        f=api('fav',dict(op='create',name='收藏'))
        child=api('fav',dict(op='create',fid=f,name='子项'))
        api('fav',dict(op='add',fid=child,ids=[self.i]))
        before=self.rows()
        api('fav',dict(op='delete',fid=f))
        undo()
        self.assertEqual(self.rows(),before)

    def test_import(self):
        x=dict(at='2022-09-12',project='Alpha',confirmed=True,source='codex',chat='归档 (3)',
               question='历史问题',purpose='复核',keywords=['主题'],
               papers=[dict(doi='10.9999/beta',reasons=['依据']),dict(title='新题录',reasons=['复查'])])
        before=self.rows()
        ticket=api('importHistory',dict(records=[x]))['preview_id']
        self.assertFalse(previous())
        api('importHistory',dict(preview_id=ticket))
        self.assertIn(['Alpha','归档'],self.groups(self.j))
        undo()
        self.assertEqual(before,self.rows())

    def test_multi_pdf(self):
        before=self.rows(),self.files()
        for i in range(2):
            with undo250.desktop('upload',dict(gesture='d'*32)):
                L.put(dict(title='测试 PDF '+str(i)),'New',pdf())
        undo()
        self.assertEqual(before,(self.rows(),self.files()))

    def test_sync(self):
        project('createGroup',project='Beta',name='独立分类')
        project('assign',ids=[self.j],sub=[['Beta','独立分类',True]])
        with L.db() as c:
            data=json.loads(sync243.snapshot(c)[1])
            sync243.validate(data,c)
            self.assertEqual(len(data['rows']['group_choices']),1)
            self.assertFalse(set(data['rows'])&{'undo_step250','undo_rows250'})

    def test_settings(self):
        v=api('appearanceRead',{})
        api('appearance243',dict(v,color='#468147'))
        self.assertEqual(api('appearanceRead',{})['color'],'#468147')
        undo()
        self.assertEqual(api('appearanceRead',{}),v)
        api('widths242',dict(values=dict(projects=300)))
        undo()
        self.assertEqual(api('widths242',{}),{})

    def test_project_exception(self):
        # A user file with a colliding name prevents a relink. Both SQL and
        # any already removed project links must return to their original state.
        prior=next((self.home/'Projects/Alpha').glob('*.pdf'))
        other=self.home/'Projects/Beta'/prior.name
        other.write_bytes(b'unrelated')
        before=self.rows(),self.files()
        with self.assertRaises(ValueError):
            project('assign',ids=[self.i],main=[['Alpha',False],['Beta',True]])
        self.assertEqual(before,(self.rows(),self.files()))
        self.assertEqual(other.read_bytes(),b'unrelated')

    def test_history_respects_manual_edit(self):
        x=dict(at='2021-06-10',project='Alpha',confirmed=True,source='codex',chat='分组 (2)',
               question='问题甲',purpose='核对',keywords=['方法'],
               papers=[dict(doi='10.9999/beta',reasons=['讨论'])])
        def record():
            p=api('importHistory',dict(records=[x]))
            return api('importHistory',dict(preview_id=p['preview_id']))
        record()
        project('assign',ids=[self.j],main=[['Beta',True],['Alpha',False]])
        before=previous()
        self.assertEqual(record()['events'],0)
        self.assertEqual(L.detail(self.j)['projects'],['Beta'])
        self.assertEqual(self.groups(self.j),[])
        self.assertEqual(before,previous())
        undo()
        self.assertIn(['Alpha','分组'],self.groups(self.j))

    def test_empty_main(self):
        project('createMain',name='空目录/子项目')
        project('removeMain',project='空目录/子项目')
        self.assertNotIn('空目录/子项目',L.stats()['projects'])
        undo()
        self.assertTrue((self.home/'Projects/空目录/子项目').is_dir())
        with self.assertRaises(ValueError):project('removeMain',project='Alpha')

    def test_merge(self):
        with L.db() as c:
            c.executemany("update papers set extra=?,doi='' where id=?",
                          [(json.dumps(dict(pmid='123490876')),i) for i in [self.i,self.j]])
        project('createGroup',project='Alpha',name='分组')
        project('assign',ids=[self.j],sub=[['Alpha','分组',True]])
        before=self.rows()
        api('merge240',dict(main=self.i,other=self.j))
        self.assertIn(['Alpha','分组'],self.groups(self.i))
        undo()
        self.assertEqual(before,self.rows())

    def test_multipage_annotation(self):
        before=self.rows()
        api('mark',dict(id=self.i,color=1,parts=[dict(page=n,rect=[],comment='内容') for n in (1,2)]))
        self.assertEqual(len(self.rows()['marks']),2)
        undo()
        self.assertEqual(before,self.rows())

    def test_group_parallel_import(self):
        before=self.rows()
        with undo250.step('多篇归档'):
            from concurrent.futures import ThreadPoolExecutor
            def add(i):
                L.put(dict(title='新文献'+str(i)),'Alpha')
            with ThreadPoolExecutor(max_workers=3) as ex:list(ex.map(undo250.inherit(add),range(8)))
        undo()
        self.assertEqual(before,self.rows())

    def test_restore_sync(self):
        with L.db() as c:
            old=json.loads(sync243.snapshot(c)[1])
        project('createGroup',project='Beta',name='重现')
        project('assign',ids=[self.j],sub=[['Beta','重现',True]])
        with L.db() as c:h=sync243.snapshot(c)[0]
        before=self.rows(),self.files()
        with undo250.step('拉取'):
            sync243.apply(old,h,None,{},self.home)
        self.assertNotIn(['Beta','重现'],self.groups(self.j))
        undo()
        self.assertEqual(before,(self.rows(),self.files()))


if __name__=='__main__':unittest.main()
