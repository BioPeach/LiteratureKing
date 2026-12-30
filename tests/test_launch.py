# Adapted from Yeeast1, LiteratureKing #9.
"""Run with Python 3.10+ from the patched repository root. No browser is launched."""
import ast
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

src = (Path(__file__).resolve().parents[1] / "Sources/king.py").read_text(encoding="utf-8-sig")
compile(src, "king.py", "exec")
launch = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "launch")
proc, browser, appearance = Mock(), Mock(), Mock()
ns = dict(sys=sys, Path=Path, ROOT=Path("demo"), subprocess=proc, webbrowser=browser, appearance243=appearance)
exec(compile(ast.Module(body=[launch], type_ignores=[]), "launch", "exec"), ns)
url = "http://127.0.0.1:12345/demo/"
env = {"ProgramFiles": "Apps", "ProgramFiles(x86)": "Apps32"}
with patch.dict(sys.modules, {"ctypes": Mock()}), patch.dict(os.environ, env, clear=True), patch.object(Path, "is_file", return_value=True) as present, patch.object(Path, "exists", return_value=True) as edge:
    for args, want in [([], "edge"), (["--chrome"], "app"), (["--chrome-tab"], "tab")]:
        proc.reset_mock()
        with patch.object(sys, "argv", ["king.py", *args]):
            ns["launch"](url)
        cmd = proc.Popen.call_args.args[0]
        assert Path(cmd[0]).name == ("msedge.exe" if want == "edge" else "chrome.exe")
        assert cmd[1] == (url if want == "tab" else "--app=" + url)
        if want != "edge":
            assert len(cmd) == 2
    present.return_value = False
    with patch.object(sys, "argv", ["king.py", "--chrome"]):
        ns["launch"](url, primary=False)
        assert Path(proc.Popen.call_args.args[0][0]).name == "msedge.exe"
        edge.return_value = False
        ns["launch"](url)
        browser.open.assert_called_once_with(url)
print("Chrome launch selection and fallbacks OK")
