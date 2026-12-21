"""Run in a disposable copy, never next to a working library."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import shutil
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sandbox = TemporaryDirectory()
home = Path(sandbox.name)
source = home / "Sources"
source.mkdir()
for module in (ROOT / "Sources").glob("*.py"):
    shutil.copyfile(module, source / module.name)
os.environ["CODEX_HOME"] = str(home / "empty-config")
sys.path.insert(0, str(source))
import library as lib
import chat240
import collections23
import king_state


class LibraryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        assert lib.ROOT == home.resolve()
        lib.init()

    def test_project_identity(self):
        title = dict(title="Repeated across projects", doi="10.9999/test-only")
        first = lib.put(title, "Alpha/Methods")
        second = lib.put({**title, "doi": "https://doi.org/10.9999/test-only"}, "Beta")
        self.assertEqual(first["id"], second["id"])
        self.assertFalse(second["new"])
        self.assertEqual(set(lib.detail(first["id"])["projects"]), {"Alpha/Methods", "Beta"})

    def test_invalid_project_names(self):
        for name in ("../escape", "Alpha//Beta", "CON", "a:b"):
            with self.assertRaises(ValueError):
                lib.project(name)

    def test_title_alias_and_search(self):
        paper = lib.put(dict(title="A synthetic observation", zh_title="示例观察报告"), "Tests")
        before = lib.stats()["extras"][2]
        self.assertEqual(lib.search("示例观察", field="题名")[0]["id"], paper["id"])
        self.assertEqual(lib.stats()["extras"][2], before)

    def test_one_event_per_answer(self):
        event = dict(token=king_state.event("synthetic-batch"), question="Test",
                     keywords="sample", purpose="Example", reasons=["Check"])
        before = lib.stats()["extras"][2]
        for number in (1, 2, 1):
            lib.put(dict(title=f"Event item {number}", doi=f"10.9999/sample-{number}"),
                    "Tests", event=event)
        self.assertEqual(lib.stats()["extras"][2], before + 1)
        with lib.db() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM citation_links WHERE eid=?",
                                       (event["token"],)).fetchone()[0], 2)

    def test_favorite_keeps_membership(self):
        item = lib.put(dict(title="A saved paper"), "Reading")["id"]
        folder = collections23.action(dict(op="create", name="Revisit"))
        collections23.action(dict(op="add", ids=[item], fid=folder))
        self.assertEqual(collections23.action(dict(op="get", id=item)), [folder])
        collections23.action(dict(op="delete", fid=folder))
        self.assertEqual(lib.detail(item)["projects"], ["Reading"])

    def test_chat_suffixes(self):
        for name in ("Topic (2)", "Topic（3）", "Topic (2)（4）"):
            self.assertEqual(chat240.group(name), "Topic")
        self.assertEqual(chat240.group("Topic (review)"), "Topic (review)")

    def test_no_user_data_in_checkout(self):
        for name in ("Database", "Backups", "Attachments", "Projects", "Library", "WindowProfile"):
            self.assertFalse((ROOT / name).exists(), name)


def tearDownModule():
    sandbox.cleanup()


if __name__ == "__main__":
    unittest.main()
