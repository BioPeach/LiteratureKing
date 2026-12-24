# 运行测试与构建 Windows 版

[macOS 构建方法](macos.md)不依赖 Windows 发布包。

[主页](../README.md) · [接入说明](codex.md) · [隐私边界](../PRIVACY.md)

## 安全的开发目录

在单独工作区检出代码。不要在已安装的文献库目录中执行 Git 初始化。运行 `Sources/king.py` 会在上级目录创建数据库和运行数据，日常开发建议从临时副本运行。

### 安装锁定的依赖

在 Windows x64 上使用 Python 3.12，打开仓库根目录，在 PowerShell 中运行以下命令。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --require-hashes -r Sources\requirements.lock
.\.venv\Scripts\python.exe -m pip check
```

[Windows 锁文件](../Sources/requirements.lock) 固定了[运行依赖](../Sources/requirements.txt)、打包工具、测试依赖及其间接依赖。安装时 pip 会核对下载文件的 SHA-256。

更新依赖时请同步更新锁文件，并在新环境重新安装和测试。独立解析环境和翻译模型仍由构建脚本从校验过的发布包提取。

### 使用临时库的测试

WebDAV 测试仅连接临时回环服务，文件系统测试需支持硬链接。分别运行脚本，避免在同一解释器里复用临时路径。

使用带 SQLite FTS5 的 Python 3.12，在仓库根目录运行以下命令。测试将模块复制到临时目录，使用合成题录与临时配置，覆盖跨项目去重、收藏夹关系、中文题名检索、对话名归并、一次回答的多篇引用以及项目路径校验。

```powershell
.\.venv\Scripts\python.exe -B tests/test_library.py -v
.\.venv\Scripts\python.exe -B tests/test_history.py -v
.\.venv\Scripts\python.exe -B tests/test_projects_undo.py -v
.\.venv\Scripts\python.exe -B tests/test_update251.py -v
.\.venv\Scripts\python.exe -B tests/test_privacy.py -v
.\.venv\Scripts\python.exe -B tests/test_backup.py -v
.\.venv\Scripts\python.exe -B tests/test_access.py -v
.\.venv\Scripts\python.exe -B tests/test_250.py -v
.\.venv\Scripts\python.exe -B tests/test_webdav.py
```

### 题录编辑器

公开版使用仓库内的 `metadata_fields.py` 定义字段、角色、类型与显示标签。更改后运行 `python metadata_fields.py` 生成 `Sources/schema.json`。现有条目键保持兼容，字段分组与第三方软件可能不同。

### 本地构建

安装上述锁定依赖后，下载官方 v2.4.2 Windows 发布附件，将示例路径替换为原始 ZIP 的实际位置。

```powershell
.\.venv\Scripts\python.exe build_release.py "D:\Downloads\我是文献大王-2.4.2-Windows-x64.zip"
```

构建脚本会校验原始 ZIP，运行测试，从当前源码生成桌面程序和 KingTools。它只从已校验的发布包中提取 `tools/` 下的独立运行环境、解析依赖和翻译模型，避免在仓库里重复存放大型第三方二进制资源。构建产物位于 `release/我是文献大王/`。请在新的目录运行 Install.cmd 试装。

上述流程依赖已发布的运行时资源，不能保证不同环境构建出的二进制逐字节相同。只编译主程序和命令行工具时，可进入 Sources 目录运行 `python -m PyInstaller release.spec`。省略 tools 时，独立版面解析、部分附件提取和本机译名功能会受影响。

### 源码导航

| 文件或目录 | 职责 |
| --- | --- |
| [king.py](../Sources/king.py) · [ui.html](../Sources/ui.html) | Windows 启动器、回环 HTTP 服务、界面、阅读器与笔记 |
| [library.py](../Sources/library.py) · [upgrade.py](../Sources/upgrade.py) | SQLite、项目链接、索引、迁移与附件 |
| [suite240.py](../Sources/suite240.py) · [engine240.py](../Sources/engine240.py) | 题名翻译、版面、表格与附件文字提取 |
| [hit242.py](../Sources/hit242.py) · [drop23.py](../Sources/drop23.py) | 逐处命中与拖放文件核验 |
| [bridge.py](../Sources/bridge.py) · [hook.py](../Sources/hook.py) · [king_state.py](../Sources/king_state.py) | MCP、事件规则与手动核对 |
| [note_import.py](../Sources/note_import.py) · [richnotes.py](../Sources/richnotes.py) · [batchword.py](../Sources/batchword.py) | 笔记预览、追加、样式和 DOCX 分段 |
| [phase.py](../Sources/phase.py) · [activity23.py](../Sources/activity23.py) | 项目管理、校验、快照与统计 |
| [bundle.py](../Sources/bundle.py) · [release.spec](../Sources/release.spec) | 安装、示例初始化、可选 Codex 配置、PyInstaller 构建 |

## 第三方资源

发布版保留各组件原有许可。可查看 [依赖清单](../Sources/requirements.txt)、[许可文本](../Sources/Licenses)、[示例与模型署名](../NOTICE.txt)。独立解析环境使用 PyMuPDF 1.28.2、PyMuPDF4LLM 0.0.27、openpyxl 3.1.5 和 olefile 0.47。译名环境使用 Argos 英中 1.9 模型、CTranslate2 4.5.0、SentencePiece 0.2.3 和 NumPy 1.26.4。

上游项目包括 [PyMuPDF](https://github.com/pymupdf/PyMuPDF)、[MuPDF](https://mupdf.com/releases/)、[PyMuPDF4LLM](https://github.com/pymupdf/pymupdf4llm)、[PDF.js](https://github.com/mozilla/pdf.js)、[RapidOCR](https://github.com/RapidAI/RapidOCR)、[Split Grid](https://github.com/nathancahill/split)、[Zotero Schema](https://github.com/zotero/zotero-schema) 及 [Argos 模型索引](https://github.com/argosopentech/argospm-index)。

## 2.5.1 接入与测试

- [archive250.py](../Sources/archive250.py) 处理来源、短期路由、可选结束补录和 Harness 完成事件。[伴随插件](../Sources/assets243/harness250.mjs) 只转交已完成的主会话。
- [smart250.py](../Sources/smart250.py) 生成双语候选词。[插件契约](plugins.md) 说明统一只读路由和客户端调用。
- 在 Windows 用独立进程逐个运行 tests/test_*.py。新测试包含临时库、NTFS 硬链接和回环模拟模型，联网不需要真实模型密钥。装好 Node.js 后执行 `node tests/harness250.mjs` 复测伴随插件事件。
