<div align="center">

<img src="docs/brand.svg" width="100%" alt="LiteratureKing">

**A local Windows library that remembers why you cited a paper.**

[Windows x64 release](https://github.com/BioPeach/LiteratureKing/releases/latest) · [中文](README.md) · [Illustrated guide in Chinese](docs/guide-zh-CN.pdf) · [AGPL-3.0](LICENSE)

</div>

![Per-paper matches, page navigation and reading notes in the sample library](docs/screens/hits.png)

## What’s new in 2.5.0

Choose Codex, local ChatGPT Work sessions with command hooks, or DeepSeek Harness with its optional companion. Citation history records the client for new batches. Shared clients with no source marker require a default. Cloud sessions cannot run the local hook.

An optional Chat Completions endpoint suggests bilingual terms. Only the submitted question goes to that endpoint. Review the terms, then search the local index. [Plugin API v1](docs/plugins.md) offers project-scoped read-only calls through a single dispatcher. Thanks to @zdWang04 for the suggestion in #7.

Set Codex access to one project, your full personal library on Windows, or off. The assistant panel also offers shorter reminders, compact tool results and an opt-in MCP configuration for DeepSeek Harness. Use Ctrl + F to search, hover over internal PDF links to preview another page and Ctrl + scroll to zoom just the current document.

Notes now support live Markdown and KaTeX alongside existing formatted content. Export single or multiple references in nine citation styles and ten file formats. Optional WebDAV sync transfers changed files and a library snapshot after confirmation. Use a private server you trust. With a common base, edits to different existing records can be merged. Conflicting changes require review.

[Setup and detailed guide in Chinese](docs/2.5.0.md) · [Upgrade instructions](docs/upgrade.md)

![Theme preview with a temporary sample library](docs/screens/243-dark.png)

## macOS

This release provides macOS source and build instructions. Only the Windows package was built and tested here.

See the [Mac guide](docs/macos.md) for the native app, building, and transferring data. The following setup steps are for Windows.

## Try it with one paper

1. Download the asset ending in `Windows-x64.zip` from Releases, extract the entire archive, and run `Install.cmd`.
2. Accept the default location or choose a new writable folder on a local NTFS drive. The program stores its library under the installation folder.
3. Choose **Y** for a public sample paper, a highlight, a reading note and a slide, or **n** for an empty library.
4. Launch **我是文献大王**. Press **Ctrl + K**, enter **review**, and double-click the sample result. Choose a match to jump to the relevant page.

The interface and guide are in Chinese. Basic reading and search work locally without Codex. Desktop presentation software is needed to edit slides.

## Workflows

- **Organize** one PDF under multiple projects using hard links. Favorites create independent reading lists. Drop a file on an existing row to check its metadata before attaching it.
- **Search** original and translated titles, abstracts, authors, sections, notes, indexed supplements and slides. Combine up to eight rules. Choose title/abstract priority or order by occurrence count.
- **Read** continuously with tabs, a resizeable results list, a match panel, page thumbnails, four highlight colors and anchored comments. OCR and section recognition are approximate.
- **Write** rich notes, append supported DOCX content after review, and keep editable single-slide PPTX copies. Complex Word layouts and embedded objects may not transfer. Refresh and copy operations rely on WPS.
- **Review** intake counts by day, week, month and year. Counts use the first import date of each retained paper. Journal metrics require a separately supplied annual table.
- **Back up** before upgrading. Use the complete snapshot option to include PDFs and attachments. Restore to a separate copy before switching libraries.

## Optional Codex integration

Choose **AI 助手与用量** in the app and apply the desired scope. The Windows command-line alternative is Codex.cmd. Options 1 and 3 generate a per-workspace project configuration, 2 revokes it, 4 installs the full-library server and global hooks and 5 removes that global setup. Review the commands and restart Codex. [Setup and validation](docs/codex.md).

Full access includes notes, attachments, online retrieval and question history. Project mode defaults to bibliographic fields. Review tool calls and receipts. Never publish private configuration, backups or user data.

Thanks to [YenningC](https://github.com/YenningC) for project controls, verified migration and the native macOS implementation, and to [zdWang04](https://github.com/zdWang04) for suggesting Markdown and WebDAV.

[Build notes](docs/build.md) · [Privacy](PRIVACY.md) · [Release notes](CHANGELOG.md) · [Third-party notices](NOTICE.txt)

Original project code is available under [GNU AGPL version 3](LICENSE). Third-party components and sample material retain their respective licenses.
