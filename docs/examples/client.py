"""Run with Python 3 in the installed Windows examples directory."""
from pathlib import Path
import getpass
import json
import subprocess

def main():
    cmd = Path(__file__).resolve().parents[1] / "KingTools.exe"
    if not cmd.is_file():
        raise SystemExit("请在 Windows 安装目录的 examples 子目录运行")
    query = input("检索中英文题名，留空则返回篇数　").strip()
    request = {
        "api": 1, "id": "demo.titles", "key": getpass.getpass("插件授权密钥　"),
        "method": "library.search" if query else "library.count",
        "params": {"query": query} if query else {}
    }
    data = json.dumps(request, ensure_ascii=False).encode("utf8") + b"\n"
    proc = subprocess.run([str(cmd), "--plugin"], input=data, capture_output=True, check=True, timeout=25)
    reply = json.loads(proc.stdout)
    if reply.get("error"):
        raise SystemExit("调用未获准，请核对密钥、项目和权限")
    print(json.dumps(reply["result"], ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
