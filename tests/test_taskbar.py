"""Windows shell integration tests. No Explorer pins or desktop links are changed."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'Sources'))
import taskbar

if sys.platform == 'win32':
    import pythoncom
    import win32gui
    from win32com.propsys import propsys, pscon
    from win32com.shell import shell


@unittest.skipUnless(sys.platform == 'win32', 'Windows Shell required')
class TaskbarTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.exe = self.root / '新 目录' / (taskbar.NAME + '.exe')
        self.exe.parent.mkdir()
        self.exe.touch()
        self.path = self.root / (taskbar.NAME + '.lnk')
        self.enterContext(patch.object(taskbar, 'desktop', return_value=self.root))

    def shell_link(self):
        return pythoncom.CoCreateInstance(shell.CLSID_ShellLink, None,
                                         pythoncom.CLSCTX_INPROC_SERVER, shell.IID_IShellLink)

    def legacy(self, path, target, args=''):
        link = self.shell_link()
        link.SetPath(str(target))
        link.SetDescription('保留原说明')
        link.SetArguments(args)
        link.QueryInterface(pythoncom.IID_IPersistFile).Save(str(path), 1)

    def read_link(self, path):
        link = self.shell_link()
        link.QueryInterface(pythoncom.IID_IPersistFile).Load(str(path))
        self.assertEqual(Path(link.GetPath(shell.SLGP_RAWPATH)[0]), self.exe)
        store = link.QueryInterface(propsys.IID_IPropertyStore)
        app_id = store.GetValue(pscon.PKEY_AppUserModel_ID)
        self.assertEqual(app_id.vt, pythoncom.VT_LPWSTR)
        self.assertEqual(app_id.GetValue(), 'BioPeach.LiteratureKing.Desktop')
        return link

    def test_install_and_in_place_repair(self):
        taskbar.repair_desktop(self.exe)
        self.assertFalse(self.path.exists())
        self.assertTrue(taskbar.shortcut(self.path, self.exe, create=True))
        self.assertEqual(Path(self.read_link(self.path).GetWorkingDirectory()), self.exe.parent)
        old = self.root / (taskbar.NAME + ' 2.5.1.lnk')
        self.legacy(old, self.exe)
        taskbar.repair_desktop(self.exe)
        self.assertEqual(self.read_link(old).GetDescription(), '保留原说明')
        self.assertFalse(taskbar.shortcut(old, self.exe))

    def test_preserve_foreign_and_custom_links(self):
        self.legacy(self.path, Path(sys.executable))
        self.legacy(self.root / (taskbar.NAME + ' 2.4.3.lnk'), self.exe, '--test')
        self.legacy(self.root / (taskbar.NAME + ' custom.lnk'), self.exe)
        before = {p: p.read_bytes() for p in self.root.glob('*.lnk')}
        self.assertFalse(taskbar.shortcut(self.path, self.exe, create=True))
        taskbar.repair_desktop(self.exe)
        for p, raw in before.items():
            self.assertEqual(p.read_bytes(), raw)

    def test_edge_process_reuse_is_scoped_to_exact_profile(self):
        profile = self.root / 'WindowProfile'
        with patch('psutil.Process') as proc:
            browser = proc.return_value
            browser.name.return_value = 'msedge.exe'
            arg = '--user-data-dir=' + str(profile)
            for args in ([], [arg + '-other'], [arg, '--type=renderer']):
                browser.cmdline.return_value = args
                self.assertFalse(taskbar.app_process(10, profile))
            browser.cmdline.return_value = [arg]
            self.assertTrue(taskbar.app_process(11, profile))
            browser.name.return_value = 'other.exe'
            self.assertFalse(taskbar.app_process(11, profile))

    def test_window_matches_shortcut_and_recovers_after_edge_reset(self):
        taskbar.shortcut(self.path, self.exe, create=True)
        self.read_link(self.path)
        hwnd = win32gui.CreateWindow('Static', taskbar.NAME, 0, 0, 0, 1, 1, 0, 0, 0, None)
        self.addCleanup(win32gui.DestroyWindow, hwnd)
        store = propsys.SHGetPropertyStoreForWindow(hwnd, propsys.IID_IPropertyStore)
        for key in (pscon.PKEY_AppUserModel_ID, pscon.PKEY_AppUserModel_RelaunchCommand,
                    pscon.PKEY_AppUserModel_RelaunchDisplayNameResource,
                    pscon.PKEY_AppUserModel_RelaunchIconResource):
            self.addCleanup(store.SetValue, key, propsys.PROPVARIANTType(None, pythoncom.VT_EMPTY))
        for _ in range(2):
            taskbar.identify_window(hwnd, self.exe)
            self.assertEqual(store.GetValue(pscon.PKEY_AppUserModel_ID).GetValue(), taskbar.APP_ID)
            command = store.GetValue(pscon.PKEY_AppUserModel_RelaunchCommand).GetValue()
            self.assertEqual(command, f'"{self.exe}"')
            store.SetValue(pscon.PKEY_AppUserModel_ID, taskbar._string('Other.App'))


if __name__ == '__main__':
    unittest.main()
