"""Run in an independent process. All papers, prompts and PDFs are synthetic."""
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
import pymupdf

tmp=tempfile.TemporaryDirectory()
root=Path(tmp.name)
src=root/"Sources"
src.mkdir()
for f in (Path(__file__).resolve().parents[1]/"Sources").glob("*.py"):
    shutil.copyfile(f,src/f.name)
sys.path.insert(0,str(src))
os.environ["CODEX_HOME"]=str(root/"mock")
os.environ.pop("LK_ASSISTANT_SOURCE",None)
import library as L, history_import as H, king, hook, king_state, assist243, archive250 as ar, bridge


def history(q="原始问题",**values):
    sample=dict(at="2021-02-03 12:18:25",project="Alpha",question=q,source="codex",
                purpose="目的",keywords=["甲","乙"],chat="文献整理 (2)",confirmed=True,
                papers=[dict(doi="10.9999/original",reasons=["原来的用途"])])
    sample.update(values)
    return sample


class HistoryTest(unittest.TestCase):
    def setUp(self):
        self.box=Path(self.enterContext(tempfile.TemporaryDirectory()))
        db=self.box/"Database/library.sqlite3"
        self.enterContext(patch.multiple(L,ROOT=self.box,DB=db))
        self.enterContext(patch.multiple(king_state,ROOT=self.box,DB=db,KEY=self.box/"Database/answer.key"))
        self.enterContext(patch.object(assist243,"PREFS",self.box/"Database/assistant.json"))
        L.init()
        king_state.KEY.write_bytes(os.urandom(32))
        self.a=L.put(dict(title="Original title",doi="10.9999/original"),"Alpha")["id"]
        self.b=L.put(dict(title="另一篇文献"),"Other")["id"]
        self.r=H.Review()
        with L.db() as c:c.execute("update papers set note='保留已有笔记' where id=?",(self.a,))

    def write(self,rows,**kwargs):
        one=self.r.run(rows,**kwargs)
        args={k:v for k,v in kwargs.items() if k!="fetch_pdf"}
        return self.r.run(preview_id=one["preview_id"],**args)

    def test_two_answers_three_links_retry(self):
        extra=dict(title="A synthetic title",year="2021",zh_title="演示论文",reasons=["调查"])
        a=history()
        a["papers"].extend([extra,dict(paper_id=self.a,reasons=["第二处引用","原来的用途"])])
        b=history("另一问",source="work",at="2020-11-20",chat="文献整理（3）")
        before=L.stats()
        p=self.r.run([a,b])
        self.assertEqual(before,L.stats())
        self.assertEqual(king.api("history",{}),[])
        r=self.r.run(preview_id=p["preview_id"])
        self.assertEqual([r[k] for k in ("new","existing","events","links","unique","missing")],[1,1,2,3,2,2])
        self.assertEqual(king.api("history",{"imported":True})[0]["at"],"2021-02-03T12:18:25")
        self.assertEqual(self.write([b,a])["events"],0)
        self.assertEqual(self.write([a,b])["links"],0)
        self.assertEqual(L.stats()["extras"][2],2)
        self.assertIn(["Alpha","文献整理",2],L.stats()["chats"])
        self.assertEqual(L.detail(self.a)["note"],"保留已有笔记")
        t=L.detail(self.a)["trail"]
        self.assertEqual([x["at"] for x in t],["2021-02-03T12:18:25","2020-11-20"])
        self.assertEqual(t[0]["reason"],"原来的用途；第二处引用")
        self.assertEqual(t[1]["client"],"work")
        self.assertTrue(t[0]["imported"])
        with L.db() as c:
            self.assertEqual(sorted(x[0] for x in c.execute("select day from activity23 where k=3")),["2020-11-20","2021-02-03"])
            self.assertEqual(c.execute("select count(*) from search_events").fetchone()[0],2)
        self.assertEqual(len(L.search("第二处引用",field="检索足迹")),1)

    def test_atomic_preview_and_expired(self):
        a=history(papers=[dict(title="本应回滚",reasons=["实际用途"])])
        self.assertRaises(ValueError,self.r.run,[a,history("失败",project="Missing")])
        self.assertEqual(L.stats()["counts"][0],2)
        self.assertFalse((self.box/"Projects"/"Missing").exists())
        k=self.r.run([a])["preview_id"]
        self.assertRaises(ValueError,self.r.run,[a],k)
        with patch.object(H.time,"monotonic",return_value=10**12):
            self.assertRaises(ValueError,self.r.run,preview_id=k)
        self.assertEqual(L.stats()["extras"][2],0)

    def test_reject_unsafe_and_wrong(self):
        for change in (dict(confirmed=False),dict(at=""),dict(at="2038-01-01"),dict(at="2021-02-29"),
                       dict(source="fabricated"),dict(chat="https://private.example"),dict(purpose="手动收录"),
                       dict(answer="do not save private data"),dict(papers=[]),dict(question=""),
                       dict(papers=[dict(doi="10.9999/new",paper_id=self.a,reasons=["甲"])]),
                       dict(papers=[dict(doi="10.9999/original",title="Different work",reasons=["甲"])]),
                       dict(papers=[dict(title="Untrusted",local_pdf="secret.pdf",reasons=["甲"])])):
            row=history()|change
            with self.subTest(keys=set(change)):self.assertRaises(ValueError,self.r.run,[row])
        self.assertEqual(L.stats()["extras"][2],0)

    def test_merge_automatic_and_skip_redo(self):
        ev=dict(question="原始问题",token="final123",client="codex",purpose="真实提问",keywords="旧词",reasons=["原记录"])
        L.put(dict(doi="10.9999/original"),"Alpha",event=ev)
        when=L.detail(self.a)["trail"][0]["at"]
        r=self.write([history(at=when)])
        self.assertEqual((r["events"],r["links"]),(0,0))
        self.assertEqual(king.api("history",{"imported":True}),[])
        self.assertEqual(L.detail(self.a)["trail"][0]["purpose"],"真实提问")
        self.assertEqual(L.detail(self.a)["trail"][0]["reason"],"原记录；原来的用途")
        self.assertEqual(L.stats()["extras"][2],1)

    def test_identity_conflicts_and_forbidden_content(self):
        a=history("原问题 https://example.invalid/secret person@example.invalid",source="unknown")
        a["papers"][0]["reasons"]=["原因 https://example.invalid/secret"]
        b=history("问题二",at=a["at"],project="Other",sequence=2)
        self.write([a,b])
        self.assertNotIn("example.invalid",str(L.detail(self.a)))
        self.assertEqual(len(L.detail(self.a)["trail"]),2)
        self.assertIn("Other",L.detail(self.a)["projects"])
        self.assertEqual(L.stats()["counts"][0],2)

    def test_project_permissions(self):
        scope=dict(project="Alpha",record=True)
        good=dict(at="2021-09-01",source="work",confirmed=True,project="Alpha",
                  papers=[dict(paper_id=self.a,reasons=["依据"])])
        for bad in [dict(project="Other"),dict(question="个人问题"),dict(chat="私有"),
                    dict(papers=[dict(paper_id=self.b,reasons=["依据"])]),dict(papers=history()["papers"])]:
            self.assertRaises(ValueError,self.r.run,[good|bad],scope=scope)
        k=self.r.run([good],scope=scope)["preview_id"]
        self.assertRaises(ValueError,self.r.run,preview_id=k,scope=None)
        r=self.write([good],scope=scope)
        self.assertEqual((r["new"],r["events"],r["links"]),(0,1,1))
        self.assertEqual(L.detail(self.b)["trail"],[])

    def test_backfill_chat_names_across_original_answers(self):
        event=dict(question="原始问题",token="final42",client="codex",purpose="调研",
                   keywords="主题",at="2021-02-03T12:18:25",reasons=["原来的用途"])
        L.put(dict(doi="10.9999/original"),"Alpha",event=event)
        before=L.detail(self.a)
        rows=[history(chat="选题调研 (2)"),
              history("第二问",chat="选题调研（3）",at="2021-02-04"),
              history("第三问",chat="方法讨论",at="2021-02-05")]
        self.assertEqual(self.write(rows[:1])["events"],0)
        self.assertEqual(self.write(rows)["events"],2)
        self.assertEqual(self.write(rows[::-1])["links"],0)
        after=L.detail(self.a)
        self.assertEqual(len(after["trail"]),3)
        self.assertEqual(after["projects"],before["projects"])
        self.assertEqual(after["extra"],before["extra"])
        self.assertEqual(after["note"],before["note"])
        self.assertCountEqual(after["chats"],[["Alpha","选题调研"],["Alpha","方法讨论"]])
        self.assertCountEqual(L.stats()["chats"],[["Alpha","选题调研",1],["Alpha","方法讨论",1]])
        for label in ("选题调研","方法讨论"):
            self.assertEqual([r["id"] for r in L.search(label,field="对话标签")],[self.a])

    def test_concurrent_replay(self):
        tickets=[self.r.run([history()])["preview_id"] for _ in range(2)]
        def write(t):
            try:return self.r.run(preview_id=t)["events"]
            except ValueError:return -1
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(write,tickets)),[-1,1])
        self.assertEqual(self.write([history()])["events"],0)
        self.assertRaises(ValueError,self.r.run,preview_id=tickets[0])

    def test_real_pdf_used_supplement(self):
        f=self.box/"file.pdf"
        with pymupdf.open() as d:
            d.new_page().insert_text((60,80),"Original title   DOI 10.9999/original")
            d.save(f)
        extra=self.box/"table.txt"
        extra.write_text("sample","utf8")
        a=history()
        a["papers"][0].update(local_pdf=str(f),used_attachments=[dict(used=True,local_file=str(extra),reason="核对表格")])
        bad=history()
        bad["papers"][0].update(used_attachments=[dict(used=False,local_file=str(extra),reason="仅下载")])
        self.assertRaises(ValueError,self.r.run,[bad],allow_files=True)
        r=self.write([a],allow_files=True)
        self.assertEqual((r["saved_pdf"],r["attachments"],r["missing"]),(1,1,0),r)
        self.assertEqual(self.write([a],allow_files=True)["saved_pdf"],0)
        self.assertEqual(len(L.detail(self.a)["attachments"]),1)
        self.assertTrue(f.is_file() and extra.is_file())

    def test_download_only_after_preview(self):
        with patch.object(bridge,"resolve",return_value=None) as fetch:
            p=self.r.run([history()],fetch_pdf=True,allow_files=True)
            self.assertFalse(fetch.called)
            got=self.r.run(preview_id=p["preview_id"],allow_files=True)
            self.assertEqual((got["events"],got["missing"],len(got["warnings"])),(1,1,1))
            self.assertEqual(fetch.call_count,1)

    def test_history_turn_is_not_a_live_answer(self):
        cfg=assist243.config(dict(assist243.DEFAULT,finishRefs=True))
        (self.box/"Database/full-access.enabled").touch()
        payload=dict(hook_event_name="UserPromptSubmit",turn_id="t",prompt="请回忆以前检索过的文献，补录历史足迹")
        extra=hook.full_response(payload,cfg)["hookSpecificOutput"]["additionalContext"]
        self.assertIn("import_history",extra)
        b=king_state.batch("t")
        self.write([history()],batch=b)
        self.assertRaises(ValueError,ar.route,b,"Alpha")
        self.assertIsNone(hook.full_response(dict(hook_event_name="Stop",turn_id="t",last_assistant_message="参考文献\n10.9999/just_history"),cfg))
        self.assertEqual(L.stats()["extras"][2],1)
        self.assertEqual(king_state.linked_count(b),0)
        self.assertNotIn("import_history",assist243.instruction(cfg,"帮我检索今天的新论文"))
        self.assertEqual(assist243.instruction(cfg,"科研调研","abc"),assist243.RULE+"本轮及重试共用保密 batch=abc")

    def test_prompt_only_swaps_for_historical_import(self):
        cfg=assist243.config()
        script=(Path(__file__).resolve().parents[1]/"Sources/assets243/history.js").read_text("utf8")
        message=script.split("const message='",1)[1].split("'",1)[0]
        ordinary=assist243.RULE+"本轮及重试共用保密 batch=abc"
        for q in ("检索过去三年发表的论文并入库","查2020年以前的论文，检索后入库",
                  "查找论文并入库","检索以前发表的论文并收录","开发历史检索足迹导入功能"):
            self.assertEqual(assist243.instruction(cfg,q,"abc"),ordinary)
        for q in (message,"请按以前检的记录帮我入库","import historical citations","把以前对话中引用过的文献补录"):
            self.assertTrue(assist243.history_request(q),q)
            self.assertFalse(ar.BLOCK.search(q))
            ctx=assist243.instruction(cfg,q,"abc")
            self.assertLess(len(ctx),len(ordinary))
            self.assertIn("import_history",ctx)
            self.assertNotIn("record_citations",ctx)
        self.assertEqual(assist243.instruction(dict(cfg,mode="off"),message,"abc"),"")

    def test_answer_identity_and_precision(self):
        a=history("Which    papers？")
        self.write([a])
        self.assertEqual(self.write([history("which papers?")])["events"],0)
        self.assertEqual(self.write([history("which papers",at="2021-02-03")])["events"],0)
        self.assertRaises(ValueError,self.r.run,[history("疑似改写，要求核实")])
        b=history(at="2021-05-06",sequence=2)
        self.assertEqual(self.write([b,b|{"sequence":1}])["events"],2)
        self.assertEqual(self.write([b|{"sequence":1},b])["events"],0)
        self.assertEqual(len(L.detail(self.a)["trail"]),3)

    def test_supplement_missing_links_and_retain_original_notes(self):
        self.write([history()])
        retry=history(papers=[dict(paper_id=self.b,reasons=["补漏"])])
        r=self.write([retry])
        self.assertEqual((r["links"],r["events"],r["new"]),(1,0,0))
        self.assertEqual(len(king.api("history",{})[0]["papers"]),2)
        self.assertEqual(L.detail(self.a)["note"],"保留已有笔记")
        with L.db() as c:c.execute("update papers set authors='Smith' where id=?",(self.a,))
        conflict=history(papers=[dict(title="Original title",authors="Brown",reasons=["待确认"])])
        self.assertRaises(ValueError,self.r.run,[conflict])

if __name__=="__main__":
    unittest.main()
