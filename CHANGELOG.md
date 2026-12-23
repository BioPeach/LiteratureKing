# 版本记录

## 2.5.0 · Windows

- 三来源选择与足迹来源、明确 DOI 可选补录、Harness 伴随插件。
- 模型扩展词与本地检索，新增单项目只读插件契约 v1。感谢 @zdWang04 在 #7 的建议。
- 扩充附件索引、题录信息和重复审核。Word 导入审核上限提高至每份 300 段，笔记追加前校验预览。
- WebDAV 可尝试合并不同已有文献的独立编辑。更新完整图文手册与示例客户端。

## v2.4.3 · Windows x64

- 在应用里切换 Codex 全库、单项目与关闭。精简每轮提示，可选按需触发、暂停核验及精简工具返回。另可配置 DeepSeek Harness MCP。
- PDF 按屏幕像素重绘，Ctrl + 滚轮只缩放当前文献。Ctrl + F 按界面查找。支持悬停跨页预览与手动指定页码。
- Markdown 编辑与 KaTeX 实时预览，保留 Word 和幻灯片笔记。新增 9 种引文样式、10 种导出格式及批量操作。
- 可手动通过 WebDAV 同步整库快照，上传缺少的文件，拉取前备份，发生冲突时手动选定一端。
- 丰富外观选项，窗口图标响应主题色和 DPI。文献概览使用随主题变化的半透明插图。
- Windows 并排升级前备份并核验旧库。加入 macOS 源码与构建工具，本次未发布 Mac 安装包。

[安装与使用指南](docs/2.4.3.md) · [升级与回退](docs/upgrade.md)

感谢 [@YenningC](https://github.com/YenningC) 提交代码，带来了[单项目授权与可选自动归档](https://github.com/BioPeach/LiteratureKing/pull/2)、[升级前完整备份与迁移校验](https://github.com/BioPeach/LiteratureKing/pull/3)以及 [macOS 原生窗口、Vision OCR 和构建脚本](https://github.com/BioPeach/LiteratureKing/pull/4)。感谢 [@zdWang04](https://github.com/zdWang04) 提出 [Markdown 与公式](https://github.com/BioPeach/LiteratureKing/issues/5)和 [WebDAV 同步](https://github.com/BioPeach/LiteratureKing/issues/6)需求。

## v2.4.2 · Windows x64 分享版

本页记录首个 GitHub 发布快照的能力和边界，便于后续版本比较。

- **阅读**　连续滚动、目录和缩略图、多个文章标签、可拖动分栏、命中上下文、页内标记与批注。
- **检索**　中英文题名、指定章节、附件与演示文稿文字检索。支持优先题名或摘要、按命中次数降序排列。
- **归档**　PDF 和补充材料拖放核对、多级项目与收藏夹、对话附属项目、同名题录人工审核。
- **笔记**　保留基础文字样式、Word 批量预览、相似内容检查、单页 PPT、HTML 与 Markdown 导出。
- **处理**　本机版面提取、选择性 OCR、离线英文题名翻译、后台进度和失败重试。
- **统计**　首次入库文献去重、日历及周月年图表、用户导入的年度期刊表。
- **集成**　可选 MCP 与两条用户级钩子，提供独立配置和移除入口。
- **分享**　安装时选择空库或公开示例。本机历史引用核对只在用户主动触发时运行。
- **GitHub 发布整理**　独立维护 37 类题录字段和中文标签，保留现有类型键。补充第三方许可、构建脚本和测试。此发行包与早期本地分享 ZIP 的校验值不同。

### 已知边界

- 仅面向 Windows x64。请使用本地可写 NTFS 目录。
- PDF 的可下载性取决于原文授权、网络和元数据匹配。OCR 与章节识别会有误差。
- 演示文稿自动化依赖本机办公软件。复杂 Word 布局、图片与嵌入对象无法完整保留。
- 不内置年度期刊评分数据。未提供全文翻译服务或文字处理软件内的引文插件。
