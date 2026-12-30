<div align="center">

<img src="https://gcore.jsdelivr.net/gh/BioPeach/LiteratureKing@4577c4a62b608074e09a402ba2d3a19bdd3bd4a9/Sources/assets243/cat.png" width="180" alt="戴着皇冠、用放大镜读论文的猫">

# 我是文献大王 · LiteratureKing

**把助手引用的论文收进本地文献库，保留当时的问题和引用理由。**

[下载 Windows x64](https://github.com/BioPeach/LiteratureKing/releases/latest)　 ·　 [2.5.4 升级说明](docs/2.5.4.md)　 ·　 [助手接入](docs/codex.md)　 ·　 [44 页图文手册](docs/guide-zh-CN.pdf)　 ·　 [隐私说明](PRIVACY.md)　 ·　 [English](README.en.md)

</div>

> **Windows 2.5.4 · 相比 2.5.3**　修复部分 PDF 难以划词、复制的问题。新增五种取词视图，支持双栏重排、上下标识别和可选的 Chrome 启动方式。[查看用法](docs/2.5.4.md)

## 从一次提问找回原文

写综述时，有时只记得当初问过什么。打开**检索足迹**，找到那次回答，就能看到引用了哪些论文、各自用来说明什么。点击题名回到文献详情，打开 PDF 后还可以在“讨论”或“方法”里查找关键词，回到原文核对。

| 核心功能 | 在 2.5.4 里可以做什么 |
| --- | --- |
| [自动入库与检索足迹](#记录为什么引用) | 按需接入 Codex、ChatGPT Work 本地会话和 DeepSeek Harness。收录最终回答实际引用的论文，尝试补齐可获取的 PDF。一次回答记一条足迹，本地查阅不计 |
| [全文与章节检索](#从关键词回到具体段落) | 搜中英文题名、摘要、正文、笔记、附件和 PPT。限定章节，查看命中次数与上下文，点击正文命中跳转到所在页 |
| [PDF 阅读与笔记](#让笔记和证据放在一起) | [划词取词](docs/2.5.4.md)、双栏重排、跨页预览图表、高亮和批注。追加 Word 笔记和可编辑的单页 PPT，用 Markdown 写公式，实时预览 KaTeX 排版 |
| [智能检索与插件](#智能检索与插件) | 用自己的模型生成双语检索词，确认后在本地查找。给插件单独授权一个科研项目，允许只读检索或读取题录 |
| [收录与整理](#收录与归类) | 拖入 PDF 核对题录，按项目和对话归类。用收藏夹整理精读清单，跨项目共用原文，审核重复条目 |
| 引用与导出 | 单篇或批量导出，提供 9 种引文样式、10 种文件格式，含 GB/T 7714、AMA、NLM、NBIB 和 RIS |
| [备份与多设备同步](#统计与备份) | 在本机做完整快照，也可连接自己的 WebDAV 目录，检查差异后手动同步 |

> 基础阅读和检索可离线使用。助手接入、模型 API、插件和同步均可选。自动入库需要客户端提供相应工具或事件，建议核对入库回执。[查看 2.5.1 核验范围与限制](docs/verification-2.5.1.md)

![演示库中三次回答的检索足迹，展开可查看原问题、软件来源、引用论文和理由](https://gcore.jsdelivr.net/gh/BioPeach/LiteratureKing@4577c4a62b608074e09a402ba2d3a19bdd3bd4a9/docs/screens/251-trail.png)

[收录](#收录与归类) · [智能检索与插件](#智能检索与插件) · [检索](#从关键词回到具体段落) · [阅读](#让笔记和证据放在一起) · [助手与足迹](#记录为什么引用) · [备份](#统计与备份) · [外观](#自定义主题色与阅读布局) · [安装](#安装与试用) · [来时路](#我们的来时路) · [开发](#开发与复现) · [致谢](#许可与致谢)

## 收录与归类

把 PDF 拖到列表空白处可按项目导入。已有题录时，**拖到那篇文献所在的行**，核对题名、作者、DOI 和文件节选。若文件对应另一篇文章，可以改选已有文献或新建条目。补充材料请选择“已使用的补充文件”并写明用途。

| 入口 | 适合做什么 | 同一篇文章再次出现时 |
| --- | --- | --- |
| 科研项目 | 用 `综述/筛选/方法` 这样的路径分层管理 | 关联多个项目，项目目录用硬链接共享正文 |
| 对话附属项目 | 按引用时可读取的对话名追溯 | 同名对话末尾的 `(2)` 和 `（3）` 会合并分组 |
| 收藏夹 | 拖入“本周精读”等自定义多级目录 | 只增加关联，原项目与文件位置保持不变 |
| 个人标签 | 跨项目标记研究方法、阅读状态 | 与原始关键词、自动标签、对话标签分开 |
| 重复题录审核 | 查看同名候选，确认合并方向 | 仅允许共同标识明确且符合条件的副本合入主记录 |

### 从“待整理”中挑出三篇精读

勾选论文后，列表上方就会出现操作条。图中分组共有 9 篇，当前勾选了 3 篇。点击 **更改附属项目**，选“待整理”作为原分组，目标选“重点精读”。确认后，其余 6 篇仍在原处。

![选中 3 篇论文后，列表上方出现更改附属项目、加入收藏夹和调整主项目](https://gcore.jsdelivr.net/gh/BioPeach/LiteratureKing@4577c4a62b608074e09a402ba2d3a19bdd3bd4a9/docs/screens/251-bar.png)

- **只想再加一个归属**　选“不移出，只加入新项目”。批量加入收藏夹也会保留原有收藏。
- **想处理整个分组**　点“全选该附属项目”。它包括其他页和被搜索暂时隐藏的论文。只处理当前页就点“全选本页”，也可跨页逐篇勾选。
- **想恢复刚才的操作**　点击顶部“撤销”，或在编辑框外按 **Ctrl + Z**。批量归类或收藏可整步恢复。请核对提示中的操作名和时间。[归属和撤销范围](docs/projects-and-undo.md)

<details>
<summary>查看更改附属项目与批量收藏的确认界面</summary>

| 移到另一个附属项目 | 加入收藏夹，保留原项目 |
| --- | --- |
| ![确认原分组、目标和篇数](https://gcore.jsdelivr.net/gh/BioPeach/LiteratureKing@4577c4a62b608074e09a402ba2d3a19bdd3bd4a9/docs/screens/251-move.png) | ![勾选收藏夹或直接新建](https://gcore.jsdelivr.net/gh/BioPeach/LiteratureKing@4577c4a62b608074e09a402ba2d3a19bdd3bd4a9/docs/screens/251-fav.png) |

</details>

还可以手动添加题录、编辑贡献者及扩展字段、导入 BibTeX。点击列表右上方的 **更多操作** 可以批量处理标签或导出引用。给整个项目改名时，点左栏对应项目旁的 **⋯**。

## 智能检索与插件

点顶部 **智能检索**，用兼容 Chat Completions 的模型从问题中生成检索词。你可以取消无关的扩展词，限定讨论、笔记或其他字段。密钥可选用 Windows 账户加密保存在本机。离线时直接使用本地关键词。

外部工具在 **设置 → 插件中心** 申请权限。先核对清单和目标项目，再授权。

| 确认检索词后再查本地库 | 审核单个项目的插件权限 |
| --- | --- |
| ![模拟模型返回的检索词](https://gcore.jsdelivr.net/gh/BioPeach/LiteratureKing@4577c4a62b608074e09a402ba2d3a19bdd3bd4a9/docs/screens/251-terms.png) | ![示例插件权限](https://gcore.jsdelivr.net/gh/BioPeach/LiteratureKing@4577c4a62b608074e09a402ba2d3a19bdd3bd4a9/docs/screens/251-plugins.png) |

感谢 [@zdWang04](https://github.com/zdWang04) 在 [#7](https://github.com/BioPeach/LiteratureKing/issues/7) 提出统一路由和插件契约的建议。v1 仅提供只读入口，外部程序通过标准输入输出调用，用户可随时撤销。

## 从关键词回到具体段落

- **普通搜索**　支持原题名、中文译名、作者与单位、期刊、DOI、摘要、标签、笔记、足迹、附件、PPT 和正文。结果列出次数、首次命中位置和上下文。
- **排序**　可优先看题名或摘要命中的文章，也可以单独按命中次数、年份或入库时间排序。
- **高级搜索**　选择一个项目，组合最多八个条件，用“全部满足”或“任一满足”限定结果。可指定引言、方法、结果、讨论和结论。
- **阅读器**　保留文献列表和本篇命中栏。按来源过滤并跳页，支持连续滚动、目录、缩略图、多标签、缩放和 **Ctrl + F** 文内查找。拖动栏间分隔线调整宽度，双击恢复默认。

<details>
<summary>查看高级搜索的实际界面</summary>

![选择检索字段、匹配方式与作者条件](https://gcore.jsdelivr.net/gh/BioPeach/LiteratureKing@4577c4a62b608074e09a402ba2d3a19bdd3bd4a9/docs/screens/251-advanced.png)

</details>

导入后在本机解析版面，文字过少、扫描或乱码页按需运行 OCR。扫描页和跨行断词可能只能定位到页或上下文。附件与 PPT 根据可提取文字检索，图片中的文字不一定能命中。

## 让笔记和证据放在一起

打开 PDF，右栏默认是 **阅读笔记**。想看摘要、附件或当初为什么引用这篇论文，切到 **文献详情**。这里也能收藏当前论文、修改项目归属。再点“阅读笔记”就能接着写，原文仍停在刚才的位置。

![同一篇 PDF 保持打开，右侧切换到文献详情，可直接收藏或改归属](https://gcore.jsdelivr.net/gh/BioPeach/LiteratureKing@4577c4a62b608074e09a402ba2d3a19bdd3bd4a9/docs/screens/251-details.png)

| 操作 | 保存内容 |
| --- | --- |
| 选区 → 高亮 / 批注 | 四色高亮和锚定选区的批注。点击页内标签回看原句与想法 |
| 选区 → 摘录 | 按页码追加到本篇阅读笔记。图表可用“框选截图”复制 |
| 追加 Word / 批量导入 | 先预览分段和匹配结果，检查相似段落、数字差异，再追加所选内容 |
| 粘贴 WPS / PowerPoint 单页 | 保存独立 PPTX 和预览，可插入笔记光标处，双击编辑副本 |
| 导出富文本 / Markdown | 另存 HTML 或文字笔记。编辑器显示字符数、大小和表格等统计 |

打开 **阅读笔记 → Markdown**，左边输入文字、列表和公式，右边同步预览。双击已有 Markdown 段即可再编辑，同一篇笔记里的 Word 段落和幻灯片会保留。

![演示库里的 Markdown 编辑和 KaTeX 数学公式预览](https://gcore.jsdelivr.net/gh/BioPeach/LiteratureKing@4577c4a62b608074e09a402ba2d3a19bdd3bd4a9/docs/screens/251-md.png)

<details>
<summary>查看原文、富文本笔记与单页 PPT 并排阅读</summary>

![示例论文、富文本笔记与独立的演示文稿单页](https://gcore.jsdelivr.net/gh/BioPeach/LiteratureKing@4577c4a62b608074e09a402ba2d3a19bdd3bd4a9/docs/screens/251-slide.png)

</details>

Word 支持基础样式、表格和部分内嵌 PNG、JPEG，复杂图表与浮动排版请保留原文档。插入幻灯片需要桌面演示软件，刷新与复制功能使用 WPS 自动化接口。

## 记录为什么引用

在左栏点 **设置 → AI 助手与用量 → Codex 访问范围**，选择模式后点 **应用访问范围**。全新安装默认关闭。可在下方单独调节每轮提示、结束检查和工具返回。[配置、核对与撤销 →](docs/codex.md)

- **仅限单项目**　先选项目，可只开放题录检索。读取 PDF 单页、写入、联网、保存提问和关联对话名各自授权。复制配置到受信任项目的本地配置文件，别把配置提交到 Git。
- **个人全库**　适用于自己的可信 Windows 设备。可访问全库笔记、正文和附件，自动补原文并保留提问、对话名与引用理由。确认启用后会备份和更新用户级 Codex 配置。
- **关闭接入**　撤销 Codex 权限，保留文献库。切换后请移除旧工作区中手动粘贴的配置，重启 Codex 并核对命令。

> 先检索本地文献库。只收录最终回答实际引用的论文，同一回答按一条检索足迹计。笔记仅在明确要求时追加。

助手优先用 MCP 记录最终引用。个人全库可选在回答结束时补录明确的 DOI。Work 需要能运行本机命令钩子，云端会话不适用。DeepSeek 需单独配置官方客户端与本地伴随插件。无明确来源的共用宿主需要指定默认值。请核对回执，单纯查库和阅读不会增加足迹。

<details>
<summary>查看来源开关与单项目授权界面</summary>

![分别设置三种助手的入库来源](https://gcore.jsdelivr.net/gh/BioPeach/LiteratureKing@4577c4a62b608074e09a402ba2d3a19bdd3bd4a9/docs/screens/251-sources.png)
![按项目授权并控制是否联网及保存上下文](https://gcore.jsdelivr.net/gh/BioPeach/LiteratureKing@4577c4a62b608074e09a402ba2d3a19bdd3bd4a9/docs/screens/251-access.png)

</details>

### 以前引用过的论文也能补录

在 **检索足迹 → 导入历史足迹** 复制给助手的指令，请它核对能看到的原回答。也可以手动载入 JSON，先检查原问题、日期、对话名和论文，再确认导入。重复导入只补缺项，整理过程不新增一次检索。[历史足迹导入示例](docs/history-import.md)

<details>
<summary>查看导入前的核对界面</summary>

<img src="https://gcore.jsdelivr.net/gh/BioPeach/LiteratureKing@4577c4a62b608074e09a402ba2d3a19bdd3bd4a9/docs/screens/251-history.png" width="600" alt="按过去的最终回答预览新增题录、已有文献和足迹数量">

</details>

## 统计与备份

- 日历、周月年折线与柱状图按**首次入库的在库文献**计数。添加笔记、附件或多项目关联不重复加篇数。
- **按影响因子排序**。在文献列表或搜索结果里选择「影响因子降序」或「影响因子升序」。跨页排序，缺失值排在最后。点击详情中的评分可看各学科分区和数据年份。
- **设置 → 期刊分区与影响因子**。缺少年度表时默认联网下载 SciencePub 整理的 JCR 2026 预设，保留已有评分。每月核对一次 Clarivate 公告，也能立即检查、导入 CSV 或 Excel，或用授权的 Journals API 更新。详情见 [数据来源与设置](docs/2.5.3.md)。
- **补原文**。优先复用本轮可核实的本地文件。缺 PDF 时可用开放 XML 或 HTML，带 PMCID 的条目支持打开 PMC 并粘贴完整正文。重排版支持检索，图表、公式和分页请对照出版版。
- **设置 → WebDAV 同步** 支持自定义地址和账号。先检查差异，再选择上传或拉取。有共同快照、文件集相同且两端修改了不同的已有文献时，可尝试合并。服务端能读取上传内容，请使用可信的私人目录。
- 安装器选 2 可[并排升级及回退](docs/upgrade.md)，保留旧库并自动制作完整快照。每日数据库备份不含全部原件。迁移前用“备份与校验 → 完整快照”，另存到安全磁盘。恢复生成独立副本，先核验再切换。

<details>
<summary>查看入库统计与任务中心</summary>

![示例库首次入库统计](https://gcore.jsdelivr.net/gh/BioPeach/LiteratureKing@4577c4a62b608074e09a402ba2d3a19bdd3bd4a9/docs/screens/251-calendar.png)
![入库中心与历史核对](https://gcore.jsdelivr.net/gh/BioPeach/LiteratureKing@4577c4a62b608074e09a402ba2d3a19bdd3bd4a9/docs/screens/251-center.png)

</details>

### 一个入口管理五项设置

左栏的 **设置** 集中了外观与主题色、AI 助手与用量、软件与钩子更新、插件中心、WebDAV 同步。在任一面板点 **返回设置**，就能切换到下一项。

| 设置首页 | 软件与钩子更新 |
| --- | --- |
| ![五个可直接进入的设置面板](https://gcore.jsdelivr.net/gh/BioPeach/LiteratureKing@4577c4a62b608074e09a402ba2d3a19bdd3bd4a9/docs/screens/251-settings.png) | ![自动检查、自动安装、钩子跟随三个开关的初始状态](https://gcore.jsdelivr.net/gh/BioPeach/LiteratureKing@4577c4a62b608074e09a402ba2d3a19bdd3bd4a9/docs/screens/251-updates.png) |

新安装的 Windows 版默认每天检查一次 GitHub 正式版，自动下载并校验更新。任务完成后，点击左侧「退出应用」，程序会先备份再安装。可在「设置 → 软件与钩子更新」关闭。**钩子跟随更新默认关闭**，已有的更新偏好会保留。[更新和回退](docs/upgrade.md)

## 自定义主题色与阅读布局

在左侧打开 **设置 → 外观与主题色**，可以边调边看效果，满意后点 **保存外观**。下面是同一个演示库的两种配色。

| 浅色 · 海蓝 | 深色 · 青竹 |
| :---: | :---: |
| ![浅色界面与海蓝强调色](https://gcore.jsdelivr.net/gh/BioPeach/LiteratureKing@4577c4a62b608074e09a402ba2d3a19bdd3bd4a9/docs/screens/251-home.png) | ![深色界面与青竹强调色](https://gcore.jsdelivr.net/gh/BioPeach/LiteratureKing@4577c4a62b608074e09a402ba2d3a19bdd3bd4a9/docs/screens/251-dark.png) |

- **配色**　选择浅色、深色或跟随系统。可用 8 款预设色，也能用取色器或输入十六进制色值，例如 #7350B1。按钮、选中项和应用内图标底色随之变化。
- **字号与间距**　界面字号可在 12–19 px 之间调整。文献列表想多看几行可选“紧凑”，长时间阅读可试“宽松”。
- **阅读布局**　拖动分隔线调整文献列表、命中栏和笔记栏的宽度，双击恢复默认。Ctrl + 滚轮只缩放当前 PDF，清晰度可选自适应、高清或节省内存。

<details>
<summary>查看外观与主题色设置</summary>

<img src="https://gcore.jsdelivr.net/gh/BioPeach/LiteratureKing@4577c4a62b608074e09a402ba2d3a19bdd3bd4a9/docs/screens/251-theme.png" width="440" alt="主题色、字号、间距、插图对比色与 PDF 清晰度的设置面板">

</details>

## 安装与试用

[2.5.1 快速上手](docs/2.5.1.md) · [助手设置](docs/codex.md) · [插件开发示例](docs/plugins.md) · [升级和迁移](docs/upgrade.md)

1. 在 **[Releases](https://github.com/BioPeach/LiteratureKing/releases)** 的 **Assets** 下载文件名含 `Windows-x64.zip` 的安装包。GitHub 自动生成的 *Source code* 只适合看代码。
2. 完整解压，双击 `Install.cmd`，选择 1 新建或 2 升级。按回车接受默认目录，或输入一个尚不存在的本地 NTFS 目录，例如 `D:\Papers\King`。
3. 首次安装可选 `Y` 导入公开示例，或输入 `n` 从空库开始。迁移旧库请先备份，退出旧版和已接入的助手，按[并排升级步骤](docs/upgrade.md)保留旧目录。安装完成后双击桌面图标。
4. 如果装了示例，按 **Ctrl + F** 搜索 `review`，双击结果，点左侧任一正文命中。尝试在第一页划词批注，再打开右侧的单页幻灯片。

> 只做本地阅读无需 Codex、API 密钥或单独安装 Python。接入对话前请阅读 [Codex 配置与数据范围](docs/codex.md)。升级前请先做完整快照。

本次只提供 Windows x64 安装包。macOS 用户可参考[源码构建说明](docs/macos.md)，本版尚未在 Mac 上实机核验。

![在示例文献中查找 review，左侧查看逐条命中，右侧定位原文](https://gcore.jsdelivr.net/gh/BioPeach/LiteratureKing@4577c4a62b608074e09a402ba2d3a19bdd3bd4a9/docs/screens/251-hits.png)

## 我们的来时路

最初，我们想解决一个很具体的问题。**一篇论文存下来几个月后，还能想起当时为什么查它吗？** 于是有了按回答整理的检索足迹。后来，大家希望能从问题跳回原文，在旁边记笔记，再把一批相关论文一起归类。文献大王就这样一点点长了起来。

| 时间（北京时间） | 版本 | 这一版带来了什么 |
| --- | --- | --- |
| 2026 年 12 月 20 日 | 本地初版、1.1 | 保存 PDF、题录与项目。把一次最终回答中的多篇引用归成一条足迹。 |
| 12 月 21 日 | 2.0 至 2.4.1 | 加入桌面阅读器、富文本笔记、命中定位、收藏夹、中文题名与对话分组。 |
| 12 月 22 日 | [2.4.2](https://github.com/BioPeach/LiteratureKing/releases/tag/v2.4.2) | 首次公开 Windows 版，带示例库和图文手册。导入后自动解析版面、按需 OCR，搜索可跳到命中页。 |
| 12 月 23 日 | [2.4.3](https://github.com/BioPeach/LiteratureKing/releases/tag/v2.4.3) | 可选单项目或全库授权。加入跨页预览、Markdown 公式、引用导出、WebDAV 同步和升级前校验。 |
| 12 月 24 日 | [2.5.0](https://github.com/BioPeach/LiteratureKing/releases/tag/v2.5.0) | 区分 Codex、ChatGPT Work 本地会话和 DeepSeek Harness。新增智能检索与插件接口，随后补上历史足迹导入、项目调整和一步撤销。 |
| 12 月 24 日 | [2.5.1](https://github.com/BioPeach/LiteratureKing/releases/tag/v2.5.1) | 跨页多选、整组移动和收藏。阅读器可切换笔记与详情，设置集中管理，软件与钩子可分别选择更新方式。 |
| 12 月 27 日 | [2.5.2](https://github.com/BioPeach/LiteratureKing/releases/tag/v2.5.2) | 统一 Windows 启动程序、阅读窗口和快捷方式的任务栏标识，修复重复图标。感谢 [#8](https://github.com/BioPeach/LiteratureKing/issues/8) 的反馈。 |
| 12 月 28 日 | [2.5.3](docs/2.5.3.md) | 修复空期刊表、旧题录评分缺失和结束钩子打断对话。加入 JCR 预设、月度检查、年度表导入和跨页 IF 排序。原文归档支持本地复用、PMC 网页重排、机构入口、版本升级与缺失原因。新安装默认开启软件自动更新。 |
| 12 月 30 日 | [2.5.4](docs/2.5.4.md) | 感谢 [Yeeast1 在 #9 提交补丁与测试](https://github.com/BioPeach/LiteratureKing/issues/9)。恢复原生划词，新增五种浮窗视图、独立翻页、上下标识别和 Chrome 启动参数。修正原版对照缩放后文字层错位，适配深浅主题。 |

<details>
<summary>展开 12 月 21 日的本地迭代记录，逐版查看</summary>

| 版本 | 主要变化 |
| --- | --- |
| 2.0 | 文献概览、列表排序和可调整的分栏。 |
| 2.1 | 多篇论文用标签切换，支持页内查找、摘录与截图。 |
| 2.2 | 连续滚动、选区批注、高级搜索和入库中心。 |
| 2.2.1 | 阅读笔记保留字体、字号和常见 Word 样式。 |
| 2.2.2 | 统一图标、补充侧栏计数，结果显示首次命中的位置和上下文。 |
| 2.3.0 | 按命中次数整理结果，拖入正文或附件时核对题录，新增多级收藏夹。 |
| 2.3.1 | 题名或摘要命中的论文优先显示。 |
| 2.3.2 | 自定义主题色、入库趋势图和更短的足迹预览。 |
| 2.3.3 | 记录入库时的期刊分区、影响因子与指标年份。 |
| 2.4.0 | 中文译名参与题名检索，对话名可作为附属项目。 |
| 2.4.1 | 入库统计按文献去重，同篇论文的附件和笔记不重复计数。 |

早期日期按本地开发记录整理。从 2.4.2 起采用 GitHub 正式发布日。更多变化见[版本记录](CHANGELOG.md)。

</details>

## 开发与复现

[构建与项目结构](docs/build.md) · [版本记录](CHANGELOG.md) · [2.5.1 核验范围](docs/verification-2.5.1.md) · [隐私边界](PRIVACY.md) · [第三方组件和示例署名](NOTICE.txt)

从源码构建时，请按平台使用 Python 3.12 依赖锁文件。[Windows x64](Sources/requirements.lock) · [macOS](macos/requirements.lock)

本仓库提供 Windows 分享版的源码、安装入口、测试与公开示例。模型和运行环境随 Release 分发。请在独立副本中开发，避免将实际文献库放进 Git 工作区。反馈问题时请使用示例库复现，并删去私人路径、原始提问与密钥。

## 许可与致谢

感谢在 [#8](https://github.com/BioPeach/LiteratureKing/issues/8) 中反馈 Windows 任务栏图标重复问题并提供技术说明的用户。

感谢 [@YenningC](https://github.com/YenningC) 提交代码，带来了[单项目授权与可选自动归档](https://github.com/BioPeach/LiteratureKing/pull/2)、[升级前完整备份与迁移校验](https://github.com/BioPeach/LiteratureKing/pull/3)以及 [macOS 原生窗口、Vision OCR 和构建脚本](https://github.com/BioPeach/LiteratureKing/pull/4)。感谢 [@zdWang04](https://github.com/zdWang04) 提出 [Markdown 与公式](https://github.com/BioPeach/LiteratureKing/issues/5)和 [WebDAV 同步](https://github.com/BioPeach/LiteratureKing/issues/6)需求。

项目自有代码采用 [GNU AGPL 第 3 版](LICENSE)。[组件清单与源码入口](docs/third-party.md) 说明随包分发的依赖、字体、模型和示例各自的许可。公开版用[独立字段定义](metadata_fields.py)生成 37 种条目编辑表单。WPS、PowerPoint 和 Codex 由用户另行安装，项目与这些产品没有官方隶属关系。

---

欢迎大家在 [GitHub Issues](https://github.com/BioPeach/LiteratureKing/issues) 提问、反馈使用体验或建议新功能。我会认真听取大家的意见，持续改进「我是文献大王」。
