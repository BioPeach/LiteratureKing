# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_data_files
from PyInstaller.utils.hooks import collect_dynamic_libs

datas = [('king.ico','.'),('./schema.json', '.'), ('./pdfjs', 'pdfjs'), ('./ui.html', '.')]
binaries = []
datas += collect_data_files('rapidocr_onnxruntime')

binaries += collect_dynamic_libs('onnxruntime')
binaries += collect_dynamic_libs('pymupdf')


from PyInstaller.utils.hooks import copy_metadata
for name in ['mcp','pydantic','anyio','jsonschema-specifications','mcp-types']:
    datas+=copy_metadata(name)
datas+=collect_data_files('jsonschema_specifications')
a = Analysis(
    ['king.py'],
    pathex=['.','zlib12'],
    binaries=binaries,
    datas=datas,
    hiddenimports=['version_backup','private_mcp','chat240','note_import','batchword','similar23','bridge','hook','king_state','zstandard','mcp.server.fastmcp','mcp.server.stdio','pydantic','win32timezone'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tkinter'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='我是文献大王',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    version='version.txt',
    icon=['king.ico'],
    contents_directory='_runtime',
)
tool = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='KingTools',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    version='version.txt',
    icon=['king.ico'],
    contents_directory='_runtime',
)
coll = COLLECT(
    tool,
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='我是文献大王',
)
