"""Build both Windows launchers and stage only the verified 2.4.2 runtime assets."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "Sources"
BASE_SHA = "6d33a599e46d780beaf664d53b9a3ea5dc5ba10dfca9b021f1be553f0a97ab61"


def main():
    if len(sys.argv) != 2 or sys.platform != "win32":
        raise SystemExit("Usage on Windows: python build_release.py path-to-original-2.4.2-zip")
    package = Path(sys.argv[1]).resolve()
    with package.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != BASE_SHA:
            raise SystemExit("Expected the original 2.4.2 Windows release asset")
    dest = ROOT / "release"
    if dest.exists():
        raise SystemExit("Choose a clean checkout. An existing release directory will not be overwritten.")
    subprocess.run([sys.executable, "-B", "tests/test_library.py"], cwd=ROOT, check=True)
    subprocess.run([sys.executable, "-m", "PyInstaller", "--distpath", str(dest),
                    "--workpath", str(ROOT / "build"), "release.spec"], cwd=SRC, check=True)
    out = dest / "我是文献大王"
    with zipfile.ZipFile(package) as archive:
        for member in archive.namelist():
            if not member.startswith("LiteratureKing-2.4.2/tools/") or member.endswith("/"):
                continue
            path = out / member.split("/", 1)[1]
            if not path.resolve().is_relative_to((out / "tools").resolve()):
                raise ValueError(member)
            path.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(member) as source, path.open("xb") as target:
                shutil.copyfileobj(source, target)
    for item in ("Install.cmd", "Codex.cmd", "NOTICE.txt", "LICENSE", "metadata_fields.py"):
        shutil.copyfile(ROOT / item, out / item)
    for item in ("article.pdf", "note.png", "note.pptx"):
        (out / "Example").mkdir(exist_ok=True)
        shutil.copyfile(ROOT / "Example" / item, out / "Example" / item)
    shutil.copyfile(ROOT / "docs/guide-zh-CN.pdf", out / "使用说明.pdf")
    (out / "Sources").mkdir()
    for pattern in ("*.py", "*.txt", "*.ico", "schema.json", "ui.html", "release.spec"):
        for entry in SRC.glob(pattern):
            shutil.copyfile(entry, out / "Sources" / entry.name)
    shutil.copytree(SRC / "assets243", out / "Sources/assets243")
    shutil.copytree(ROOT / "docs/examples", out / "examples")
    shutil.copyfile(ROOT / "docs/plugins.md", out / "plugins.md")
    shutil.copyfile(ROOT / "docs/2.5.0.md", out / "2.5.0.md")
    shutil.copyfile(ROOT / "docs/2.5.1.md", out / "2.5.1.md")
    shutil.copyfile(ROOT / "docs/2.5.2.md", out / "2.5.2.md")
    shutil.copyfile(ROOT / "docs/2.5.3.md", out / "2.5.3.md")
    shutil.copyfile(ROOT / "docs/2.5.4.md", out / "2.5.4.md")
    shutil.copyfile(ROOT / "docs/projects-and-undo.md", out / "projects-and-undo.md")
    shutil.copyfile(ROOT / "docs/history-import.md", out / "history-import.md")
    shutil.copytree(SRC / "Licenses", out / "Sources/Licenses")
    shutil.copyfile(ROOT / "docs/upgrade.md", out / "upgrade.md")
    print("Local build:", out)


if __name__ == "__main__":
    main()
