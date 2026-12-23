# 第三方组件、资源与源码

LiteratureKing 自有代码采用 [GNU AGPL-3.0-only](../LICENSE)。保留随附的版权、来源和许可声明。各组件和资源按各自许可提供，项目名称只用于说明实际依赖或互操作关系。

## 源码与构建入口

- [此发布版的源码](https://github.com/BioPeach/LiteratureKing/tree/v2.4.3) · [打包脚本](../build_release.py) · [构建说明](build.md) · [主要依赖版本](../Sources/requirements.txt) · [随包许可文本](../Sources/Licenses)
- 主程序使用 PyMuPDF 2.3。独立解析进程使用 PyMuPDF 1.28.2 和 PyMuPDF4LLM 0.0.27。这些组件采用其 GNU AGPL 路径。可在 [PyMuPDF 2.3 源码发行页](https://pypi.org/project/PyMuPDF/2.3/#files)、[PyMuPDF 1.28.2](https://pypi.org/project/PyMuPDF/1.28.2/#files)、[PyMuPDF4LLM 0.0.27](https://pypi.org/project/pymupdf4llm/0.0.27/#files) 及 [MuPDF 源码](https://mupdf.com/releases/) 中取得上游版本。请按相应源包内构建文件指定的 MuPDF 版本取用。
- 其他 Python 依赖可按清单中的包名和精确版本从 [PyPI](https://pypi.org/) 的项目 Files 页面获取。Launcher 使用 [PyInstaller](https://github.com/pyinstaller/pyinstaller) 的标准引导程序，遵循其随附许可和例外条款。

## 随包提供

| 用途 | 组件和来源 | 说明 |
| --- | --- | --- |
| PDF 渲染 | [PDF.js 4.10.38](https://github.com/mozilla/pdf.js/tree/v4.10.38) | [Apache-2.0](../Sources/PDFjs-LICENSE.txt)。标准字体和 CMap 另见对应资源目录中的许可 |
| 分栏 | [Split Grid](https://github.com/nathancahill/split) | [MIT](../Sources/Split-Grid-LICENSE.txt) |
| OCR | [RapidOCR](https://github.com/RapidAI/RapidOCR) 和 [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) PP-OCR 模型 | Apache-2.0，模型文件随 rapidocr-onnxruntime 分发 |
| 推理与图像 | [ONNX Runtime](https://github.com/microsoft/onnxruntime/tree/v1.20.1)、[OpenCV](https://github.com/opencv/opencv-python) | 对应许可和上游第三方声明保存在 Licenses 中 |
| 英文题名 | [Argos 英中模型 1.9](https://github.com/argosopentech/argospm-index)、[CTranslate2](https://github.com/OpenNMT/CTranslate2)、[SentencePiece](https://github.com/google/sentencepiece) | 模型说明见下方。运行库分别采用 MIT、Apache-2.0 |
| 表格及办公文件 | [openpyxl](https://openpyxl.readthedocs.io/)、et_xmlfile、[olefile](https://github.com/decalage2/olefile) | 许可见 Licenses 及运行包内的 tools/parse240 |
| Python 与本机依赖 | [CPython](https://www.python.org/downloads/)、[zstandard](https://github.com/indygreg/python-zstandard)、[GEOS](https://libgeos.org/)、[Shapely](https://github.com/shapely/shapely) | 独立 Python 包含运行时许可。GEOS 以独立动态库随 Shapely 分发，保留其 LGPL 条款 |

Argos 英中 1.9 模型基于 OPUS-MT。作者 Jörg Tiedemann、Santhosh Thottingal，*OPUS-MT — Building open translation services for the World*，EAMT 2020。据上游模型说明，原模型按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 提供。本项目使用已转换的模型作本地推理，未重新训练。详见安装包 tools/translate240/README.md。

示例论文由 Marco Pautasso 于 2013 年在 PLOS Computational Biology 发表。[原文及许可](https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1003149)。保留原始 PDF 和作者署名，中文练习笔记和单页幻灯片另行制作，截图仅演示操作。

## 外部软件与兼容性

不随安装包提供 WPS Office、Microsoft PowerPoint 或 Codex 客户端。幻灯片功能调用已安装的办公软件，Codex 集成使用项目自身的 MCP 服务与用户可选的本地钩子。题录编辑表单由本项目独立定义，保留可互操作的字段标识。项目不包含 Zotero 应用、Zotero Reader、Zotero 的原始 schema.json、GROBID 服务或全文翻译程序。

## 2.4.3 本地前端依赖

[分发文件、许可及 npm 完整性记录](../Sources/assets243) 随源代码和 Windows 包提供，渲染时不需要访问 CDN。

| 组件 | 版本及用途 | 许可与出处 |
| --- | --- | --- |
| [markdown-it](https://github.com/markdown-it/markdown-it) | 14.1.1，解析笔记 | [MIT](../Sources/assets243/markdown-it-LICENSE.txt) |
| [KaTeX](https://github.com/KaTeX/KaTeX) | 0.19.1，数学公式与字体 | [MIT](../Sources/assets243/katex-LICENSE.txt) |
| [citeproc-js](https://github.com/Juris-M/citeproc-js) | npm citeproc 2.5.0，格式化题录 | [选用 AGPL 分支](../Sources/assets243/citeproc-LICENSE.txt) |
| [CSL 样式](https://github.com/citation-style-language/styles) 和 [语言文件](https://github.com/citation-style-language/locales) | 9 个样式、3 个语言文件 | 保留各 XML 内的作者和许可声明，样式按 [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) 等相应许可分发 |

参考 [PubMed 的引用与保存选项](https://pubmed.ncbi.nlm.nih.gov/help/#cite-an-article)。导出由本地元数据生成，标点、刊名缩写与 PubMed 显示可能有差异。DeepSeek Harness 通过 [MCP 接口](https://github.com/deepseek-ai/deepseek-harness) 对接，未捆绑客户端。
