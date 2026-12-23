"""Integration checks in a disposable library. Run this test module separately."""
import io
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
import zipfile
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch

tmp = tempfile.TemporaryDirectory()
root = Path(tmp.name)
src = root / "Sources"
src.mkdir()
for file in (Path(__file__).resolve().parents[1] / "Sources").glob("*.py"):
    shutil.copyfile(file, src / file.name)
sys.path.insert(0, str(src))
os.environ["CODEX_HOME"] = str(root / "mock")
os.environ.pop("LK_ASSISTANT_SOURCE", None)
import library as L
import king, archive250 as ar, assist243, hook, king_state, bridge
import plugins250 as plugins, smart250 as smart, similar23, documents250, suite240
import pymupdf

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        assert L.ROOT == root
        L.init()
        king_state.KEY.write_bytes(os.urandom(32))
        cls.a = L.put(dict(title="Fresh sample", zh_title="实验标题", doi="10.9999/demo"), "Alpha")["id"]
        cls.b = L.put(dict(title="Other sample"), "Beta")["id"]

    def setUp(self):
        self.cfg = assist243.config(dict(assist243.DEFAULT, harness=True, dshAuto=True, work=True))
        self.item = dict(title="Fresh sample", doi="10.9999/demo", reasons=["used in the final answer"])

    def start(self, name, question="请查论文", client="codex"):
        msg = dict(hook_event_name="UserPromptSubmit", turn_id=name, surface=client, prompt=question)
        return hook.full_response(msg, self.cfg), king_state.batch(name)

    def test_fallback_only_with_project_and_explicit_references(self):
        self.cfg=assist243.config(dict(self.cfg,finishRefs=True))
        marker=root/"Database/full-access.enabled"
        marker.touch()
        try:
            response="## 参考文献\n[1] Demo. 10.9999/localfallback"
            for i,(question,answer,count) in enumerate([("检索论文",response,0),("所属项目：Beta。举例",response,0),
                    ("所属项目：Beta。综述","看看 10.9999/localfallback",0),("所属项目：Beta。综述",response,1)]):
                _,b=self.start("recover"+str(i),question,client="ChatGPT Work")
                payload=dict(hook_event_name="Stop",turn_id="recover"+str(i),last_assistant_message=answer)
                for _ in range(2):hook.full_response(payload,self.cfg)
                self.assertEqual(king_state.linked_count(b),count)
            with patch.object(bridge,"resolve",return_value=None) as call:
                ar.fill_one()
                ar.fill_one()
                self.assertEqual(call.call_count,1)
        finally:marker.unlink()

    def test_three_sources(self):
        c, w = self.start("c"), self.start("w", client="ChatGPT Work")
        for reply, batch in (c, w):
            self.assertIn(batch, reply["hookSpecificOutput"]["additionalContext"])
        packet = dict(complete=False, completed=True, project="Alpha", batch="answer", question="研究进展",
                      final="### 参考文献\n1. DOI 10.9999/demo\n2. DOI 10.9999/demo")
        def write(b):
            if b == "d":
                return ar.automatic(packet)
            return bridge.cited("Alpha", "资料 https://example.invalid/path", "查论文", "sample", [self.item]*2, b)
        with patch.object(bridge, "resolve", return_value=None), ThreadPoolExecutor(3) as pool:
            rows = list(pool.map(write, [c[1], w[1], "d"]))
            self.assertEqual([x["events"] for x in rows], [1]*3, rows)
            self.assertEqual([write(x)["events"] for x in (c[1], w[1])], [0, 0])
            self.assertEqual(write("d")["status"], "already-linked")
        answer = [x for x in king.api("history", {}) if x["project"]=="Alpha"]
        self.assertEqual({x["client"] for x in answer}, set(ar.LABELS))
        self.assertEqual(len(answer), 3)
        self.assertTrue(all(len(x["papers"]) == 1 for x in answer))
        self.assertNotIn("example.invalid", str(answer))
        self.assertEqual({x["client"] for x in L.detail(self.a)["trail"]}, set(ar.LABELS))
        self.assertEqual(len(L.search("Fresh sample")), 1)
        self.assertEqual(len([x for x in king.api("history", {}) if x["project"]=="Alpha"]), 3)

    def test_filters(self):
        self.cfg = assist243.config(dict(self.cfg, work=False, dshAuto=False))
        self.assertIsNone(self.start("disabled", client="work")[0])
        self.assertEqual(ar.automatic({})["status"], "disabled")
        self.assertIsNone(self.start("no", "不要入库")[0])
        for name in ("disabled", "no"):
            with self.assertRaises(ValueError):
                ar.route(king_state.batch(name), "Alpha")
        _, b = self.start("tag", "所属项目：Beta。请查论文")
        with self.assertRaises(ValueError):
            ar.route(b, "Alpha")
        self.assertEqual(ar.route(b, "Beta"), "codex")
        self.assertNotIn("Beta", str(ar.state(b)))
        self.assertTrue(ar.suggest("Smith et al. An illustrative example. J Testing (2024)"))
        self.assertNotIn("example.org", ar.clean("补充资料 user@example.org"))
        self.assertEqual(ar.resolve({}, {"fallbackWork": True}), "work")

    def test_never_archive_incomplete_or_uncertain(self):
        obj = dict(completed=True, project="Alpha", batch="ignore", question="综述", final="资料 10.9999/demo")
        self.assertEqual(ar.automatic(obj)["status"], "no-explicit-references")
        obj["final"] = "References\n10.9999/demo"
        for edit in [dict(completed=False), dict(question="仅查库"), dict(question="不要归档")]:
            self.assertEqual(ar.automatic(obj | edit)["status"], "skipped")
        self.assertEqual(ar.automatic(obj | dict(project="unknown"))["status"], "review-project")

    def test_plugin(self):
        m = plugins.DEMO
        with self.assertRaises(ValueError):
            plugins.manifest(m | {"command": "not-allowed"})
        key = plugins.setup(dict(op="install", project="Alpha", confirm=True, manifest=m))["key"]
        self.assertNotIn(key, plugins.path().read_text("utf8"))
        req = dict(id=m["id"], api=1, key=key, method="library.search", params={"query": "实验"})
        self.assertEqual([r["id"] for r in plugins.dispatch(req)["result"]], [self.a])
        self.assertNotIn("note", str(plugins.dispatch(req)))
        self.assertEqual(plugins.dispatch(req | dict(method="paper.metadata", params={"paper_id": self.b}))["result"], [])
        for bad in [dict(key=""), dict(method="write"), dict(api=True), dict(params=dict(query="x", project="Beta"))]:
            with self.assertRaises(ValueError):
                plugins.dispatch(req | bad)
        plugins.setup(dict(op="revoke", id=m["id"]))
        with self.assertRaises(ValueError):
            plugins.dispatch(req)

    def test_model(self):
        sent = []
        class Server(BaseHTTPRequestHandler):
            def log_message(self, *args): pass
            def do_POST(self):
                content = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                sent.append((self.path, content, self.headers.get("Authorization")))
                self.send_response(401 if len(sent) == 2 else 200)
                self.end_headers()
                self.wfile.write(json.dumps({"choices":[{"message":{"content":json.dumps(
                    {"terms":["SAMPLE", "Sample", "实验", "https://example.org"]})}}]}).encode() if len(sent)<3 else b"bad")
        with HTTPServer(("127.0.0.1", 0), Server) as server:
            t = threading.Thread(target=server.serve_forever, daemon=True)
            t.start()
            try:
                key = os.urandom(10).hex()
                remember = sys.platform == "win32"
                smart.save(dict(model="demo", endpoint="http://127.0.0.1:%d/v1"%server.server_port, remember=remember, key=key))
                self.assertNotIn(key, smart.path().read_text("utf8"))
                self.assertEqual(smart.expand("测试", "" if remember else key), ["测试", "SAMPLE", "实验"])
                self.assertEqual(sent[0][2], "Bearer "+key)
                self.assertEqual(sent[0][0], "/v1/chat/completions")
                self.assertEqual(sent[0][1]["messages"][1]["content"], "测试")
                self.assertNotIn("Fresh sample", str(sent))
                for msg in ("401", "未返回有效"):
                    with self.assertRaisesRegex(ValueError, msg):
                        smart.expand("测试")
            finally:
                server.shutdown()
                t.join()
        with self.assertRaisesRegex(ValueError, "连接失败"):
            smart.expand("测试")
        smart.save(dict(clear=True))
        for url in ("http://example.org", "https://example.org?access=secret", "https://a:b@example.org"):
            with self.assertRaises(ValueError):
                smart.address(url)

    def test_archive_text_and_numbers(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf,"w") as z:
            z.writestr("sample.tsv","a\tb")
            z.writestr("../bad.txt","skip")
            z.writestr("archive.zip","skip")
        self.assertEqual(documents250.zip_text(buf), [("sample.tsv","a\tb")])
        s = "The total amount was 15 mg in the control group during the final observation."
        self.assertTrue(similar23.duplicate(s,s))
        self.assertFalse(similar23.duplicate(s,s.replace("mg","kg")))

    def test_alternate_pdf(self):
        ids = []
        for k in range(2):
            title = "Archive validation example variant "+str(k)
            with pymupdf.open() as pdf:
                page = pdf.new_page()
                page.insert_text((60,80),title)
                ids.append(L.put(dict(title=title), "Alpha", pdf.tobytes())["id"])
        with L.db() as c:
            c.executemany("update papers set extra=? where id=?", [(json.dumps(dict(pmid="123490876")), i) for i in ids])
            suite240.merge(c, *ids)
            original = c.execute("select file from papers where id=?", (ids[0],)).fetchone()[0]
            second = c.execute("select path from paper_versions where pid=?", (ids[0],)).fetchone()[0]
            self.assertNotEqual(original, second)
            self.assertTrue(all((root / f).is_file() for f in [original, second]))
            self.assertFalse(c.execute("pragma foreign_key_check").fetchall())

if __name__ == "__main__":
    unittest.main()
