"""Verified, independent copies for upgrades. Never migrate the original install."""
import datetime
import hashlib
import json
import re
import shutil
import sqlite3
import uuid
from contextlib import closing, ExitStack
from pathlib import Path

VERSION = '2.5.1'
DATA = ('Library', 'Attachments', 'Translations', 'Inbox')
SETTINGS = ('answer.key', 'theme-color.txt', 'column-widths.json', 'appearance.json')
DATABASES = ('library.sqlite3', 'journal-editions.sqlite3')


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def check_db(conn):
    if conn.execute('pragma integrity_check').fetchone() != ('ok',):
        raise ValueError('数据库完整性检查失败')
    if conn.execute('pragma foreign_key_check').fetchone():
        raise ValueError('数据库关联检查失败')


def check_files(root, database):
    """Ensure a complete, usable library, including trashed entries."""
    with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as conn:
        check_db(conn)
        if conn.execute('pragma user_version').fetchone()[0] > 11:
            raise ValueError('数据库版本较新，不能降级')
        checks = [('Library', "select file,sha from papers where file!=''")]
        if conn.execute("select 1 from sqlite_master where name='attachments'").fetchone():
            checks.append(('Attachments', 'select path,sha from attachments'))
        if conn.execute("select 1 from sqlite_master where name='paper_versions'").fetchone():
            checks.append(('Library','select path,sha from paper_versions'))
        for folder, sql in checks:
            for name, sha in conn.execute(sql):
                path = (root / name).resolve()
                if not path.is_relative_to(root / folder) or not path.is_file() or digest(path) != sha:
                    raise ValueError('原件或附件缺失、已修改，请在旧库核对：' + name)
        for sid, in conn.execute('select id from slides'):
            if not re.fullmatch('[0-9a-f]{32}', sid) or not (root / 'Attachments' / (sid + '.pptx')).is_file():
                raise ValueError('缺少 PPT 笔记，请检查旧库')


def inventory(root):
    def walk(folder):
        for entry in folder.iterdir():
            if entry.is_symlink() or entry.is_junction():
                raise ValueError('请先核对数据目录中的符号链接或目录联接')
            if entry.is_dir():
                yield from walk(entry)
            elif entry.is_file():
                yield entry
    for name in DATA:
        base = root / name
        if base.is_symlink() or base.is_junction():
            raise ValueError('数据目录不能使用符号链接或目录联接')
        if base.exists():
            yield from walk(base)
    for name in SETTINGS:
        path = root / 'Database' / name
        if path.is_symlink():
            raise ValueError('设置文件不能使用符号链接')
        if path.is_file():
            yield path


def snapshot(source, target):
    """Use the existing full-snapshot format. Publish only after verifying copies."""
    source, target = source.resolve(), target.resolve()
    db = source / 'Database'
    if db.is_symlink() or db.is_junction() or not (db / DATABASES[0]).is_file():
        raise ValueError('请选择包含 Database/library.sqlite3 的旧安装目录')
    backups = target / 'Backups'
    backups.mkdir(exist_ok=True)
    temp = backups / ('.pending-' + uuid.uuid4().hex)
    temp.mkdir()
    try:
        with ExitStack() as stack:
            manifest = {}
            for name in DATABASES:
                old = db / name
                if not old.exists():
                    continue
                if old.is_symlink():
                    raise ValueError('数据库不能使用符号链接')
                # Reserve the writer slot on a separate connection during backup.
                lock = stack.enter_context(closing(sqlite3.connect(old.as_uri() + '?mode=rw', uri=True, timeout=3)))
                lock.execute('begin immediate')
                new = temp / name if name == DATABASES[0] else temp / 'Database' / name
                new.parent.mkdir(exist_ok=True)
                with closing(sqlite3.connect(old.as_uri() + '?mode=ro', uri=True)) as src, closing(sqlite3.connect(new)) as dst:
                    src.backup(dst)
                    dst.execute('pragma journal_mode=delete')
                    check_db(dst)
                manifest[new.relative_to(temp).as_posix()] = digest(new)
            files = {p.relative_to(source): p.stat().st_mtime_ns for p in inventory(source)}
            for rel in files:
                dest = temp / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source / rel, dest)
                value = digest(source / rel)
                if digest(dest) != value:
                    raise ValueError('备份校验失败：' + str(rel))
                manifest[rel.as_posix()] = value
            check_files(temp, temp / DATABASES[0])
            if files != {p.relative_to(source): p.stat().st_mtime_ns for p in inventory(source)}:
                raise ValueError('文件在备份期间有变化，请退出编辑程序后重试')
            (temp / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False), 'utf8')
            dest = backups / ('完整-' + datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
            temp.rename(dest)
            return dest
    finally:
        if temp.exists():
            shutil.rmtree(temp)


def before_init(root):
    """An existing unmarked 2.4.2 install also needs a pre-migration copy."""
    db = root / 'Database'
    marker = db / 'app-version.txt'
    old = marker.read_text('ascii').strip() if marker.exists() else ''
    if old and tuple(map(int, old.split('.'))) > tuple(map(int, VERSION.split('.'))):
        raise ValueError('不支持用旧程序打开新版文献库')
    if old != VERSION and (db / 'library.sqlite3').is_file():
        snapshot(root, root)
    return old != VERSION


def mark(root):
    path = root / 'Database/app-version.txt'
    tmp = path.with_suffix('.' + uuid.uuid4().hex + '.tmp')
    tmp.write_text(VERSION, 'ascii')
    tmp.replace(path)


def import_install(old, stage):
    """Caller supplies a private staging directory, never an existing install."""
    import phase
    if any((stage / name).exists() for name in (*DATA, 'Database', 'Projects', 'Backups')):
        raise ValueError('迁移目标必须为空')
    if not (old / 'Database/answer.key').is_file():
        raise ValueError('缺少旧版 answer.key，请检查安装目录')
    backup = snapshot(old, stage)
    restored = stage / 'restore-temp'
    phase.restore_into(backup, restored)
    check_files(restored, restored / 'Database/library.sqlite3')
    for item in restored.iterdir():
        item.rename(stage / item.name)
    restored.rmdir()
    return backup.name
