<div align="center">

<img src="https://gcore.jsdelivr.net/gh/BioPeach/LiteratureKing@4577c4a62b608074e09a402ba2d3a19bdd3bd4a9/Sources/assets243/cat.png" width="180" alt="The crowned LiteratureKing cat reading papers through a magnifying glass">

# LiteratureKing · 我是文献大王

**Keep the papers an assistant cited, the question you asked and the reasons each paper mattered.**

[Windows x64 release](https://github.com/BioPeach/LiteratureKing/releases/latest) · [2.5.4 upgrade notes in Chinese](docs/2.5.4.md) · [中文](README.md) · [44-page illustrated guide in Chinese](docs/guide-zh-CN.pdf) · [Privacy](PRIVACY.md) · [AGPL-3.0](LICENSE)

</div>

> **Windows 2.5.4 · Changes since 2.5.3**　Select text directly in PDFs or open a floating reader with five modes, including two-column reflow and superscript recognition. [Reader and Chrome options](docs/2.5.4.md)

## From a question back to the paper

Find an earlier answer in your citation history, open a paper it referenced and search within its Discussion or Methods section. Review the surrounding text, jump to the page and save a note next to the evidence.

| What you can do in 2.5.4 | How it works |
| --- | --- |
| Trace citations | Connect Codex, local ChatGPT Work sessions with command hooks, and DeepSeek Harness with its companion. One final answer creates one history entry. Local reading and searches do not add entries. |
| Find a passage | Search original and translated titles, abstracts, individual sections, notes and indexed attachments. Review matches in context and jump to the PDF page. |
| Read and write | Preview internal PDF links, anchor comments to text, import Word notes and keep editable single slides. Preview Markdown and KaTeX equations as you type. |
| Expand a search | An optional Chat Completions service suggests bilingual terms using your question. Select terms before searching the local index. |
| Extend the library | [Plugin API v1](docs/plugins.md) offers revocable, read-only access to counts, titles and metadata in one approved project. |
| Export and sync | Export references in nine styles and ten file formats. Check differences before manually syncing with a private WebDAV server. |

Basic search and reading work offline. Citation capture depends on the client and the available identifiers. Shared hosts may need a source setting. Check your receipts. [What was tested in 2.5.1](docs/verification-2.5.1.md)

![Three example citation batches with the originating client and the reason a paper was cited](https://gcore.jsdelivr.net/gh/BioPeach/LiteratureKing@4577c4a62b608074e09a402ba2d3a19bdd3bd4a9/docs/screens/251-trail.png)

[Windows setup](#try-it-with-one-paper) · [Assistant setup](docs/codex.md) · [Upgrade instructions](docs/upgrade.md) · [Plugin examples](docs/plugins.md)

## Workflows

Select individual papers across pages, the current page, or an entire conversation group. The last option includes papers hidden by the current search. Use the selection bar to move papers, add a second group, or save them to one or more favorites folders. Check the count before confirming. **Ctrl + Z** outside the editor undoes the most recent eligible library change.

![The selection bar shows three selected papers in a group of nine](https://gcore.jsdelivr.net/gh/BioPeach/LiteratureKing@4577c4a62b608074e09a402ba2d3a19bdd3bd4a9/docs/screens/251-bar.png)

The PDF reader opens with notes on the right. Switch to **文献详情** to check the citation trail or save the current paper to a favorites folder without losing your place.

- **Organize** one PDF under multiple projects using hard links. Favorites create independent reading lists. Drop a file on an existing row to check its metadata before attaching it.
- **Search** original and translated titles, abstracts, authors, sections, notes, indexed supplements and slides. Combine up to eight rules. Choose title/abstract priority or order by occurrence count.
- **Read** continuously with tabs, a resizable results list, a match panel, page thumbnails, four highlight colors and anchored comments. OCR and section recognition are approximate.
- **Write** rich notes, append supported DOCX content after review, and keep editable single-slide PPTX copies. Complex Word layouts and embedded objects may not transfer. Refresh and copy operations rely on WPS.
- **Review** intake counts by day, week, month and year. Counts use the first import date of each retained paper. Sort all matches by impact factor. The optional SciencePub 2026 preset downloads by default when needed. Monthly checks use Clarivate announcements. Import CSV or XLSX, or use a licensed Journals API key to update the data.
- **Back up** before upgrading. Use the complete snapshot option to include PDFs and attachments. Restore to a separate copy before switching libraries.

![Markdown with a live KaTeX preview in the demo library](https://gcore.jsdelivr.net/gh/BioPeach/LiteratureKing@4577c4a62b608074e09a402ba2d3a19bdd3bd4a9/docs/screens/251-md.png)

### Settings and updates

**设置** brings appearance, assistant access, journal metrics, updates, plugins and WebDAV together. Fresh Windows installs check GitHub daily and download verified stable updates by default. Use **退出应用** after pending work finishes to back up and install. Hook upgrades remain opt-in. Existing choices are preserved.

To upgrade manually from 2.5.1, open **设置 → 软件与钩子更新** and choose **立即检查** (check now), **下载新版** (download), then **安装并重启** (install and restart). For earlier versions, use option **2** in `Install.cmd` to [migrate to a separate folder](docs/upgrade.md).

| Settings | Software and hooks |
| --- | --- |
| ![Five settings panels](https://gcore.jsdelivr.net/gh/BioPeach/LiteratureKing@4577c4a62b608074e09a402ba2d3a19bdd3bd4a9/docs/screens/251-settings.png) | ![Windows update controls](https://gcore.jsdelivr.net/gh/BioPeach/LiteratureKing@4577c4a62b608074e09a402ba2d3a19bdd3bd4a9/docs/screens/251-updates.png) |

## Theme and reading layout

Open **设置 → 外观与主题色** in the sidebar to preview changes. Choose **保存外观** to save. Both screenshots show the same demo library.

| Light · Ocean blue | Dark · Bamboo teal |
| :---: | :---: |
| ![Light interface with a blue accent](https://gcore.jsdelivr.net/gh/BioPeach/LiteratureKing@4577c4a62b608074e09a402ba2d3a19bdd3bd4a9/docs/screens/251-home.png) | ![Dark interface with a teal accent](https://gcore.jsdelivr.net/gh/BioPeach/LiteratureKing@4577c4a62b608074e09a402ba2d3a19bdd3bd4a9/docs/screens/251-dark.png) |

- **Color** — Choose light, dark or system mode. Pick one of eight presets, use the color picker or enter a hex value such as #7350B1. Buttons, selections and the in-app icon follow the accent.
- **Type and spacing** — Set interface text to 12–19 px. Choose compact, standard or relaxed spacing.
- **Reader** — Drag dividers to resize results, matches and notes. Double-click to reset. Ctrl + scroll zooms the current PDF. Choose adaptive, high-resolution or memory-saving rendering.

<details>
<summary>View the appearance settings</summary>

<img src="https://gcore.jsdelivr.net/gh/BioPeach/LiteratureKing@4577c4a62b608074e09a402ba2d3a19bdd3bd4a9/docs/screens/251-theme.png" width="440" alt="Accent color, font size, spacing, illustration contrast and PDF quality settings">

</details>

## Try it with one paper

1. Download the asset ending in `Windows-x64.zip` from Releases, extract the entire archive, and run `Install.cmd`.
2. Accept the default location or choose a new writable folder on a local NTFS drive. The program stores its library under the installation folder.
3. Choose **Y** for a public sample paper, a highlight, a reading note and a slide, or **n** for an empty library.
4. Launch **我是文献大王**. Press **Ctrl + K**, enter **review**, and double-click the sample result. Choose a match to jump to the relevant page.

The interface and guide are in Chinese. Basic reading and search work locally without Codex. Desktop presentation software is needed to edit slides.

![Per-paper matches, page navigation and reading notes in the sample library](https://gcore.jsdelivr.net/gh/BioPeach/LiteratureKing@4577c4a62b608074e09a402ba2d3a19bdd3bd4a9/docs/screens/251-hits.png)

## macOS

The 2.5.4 package is for Windows x64. The repository also includes macOS source and build instructions.

See the [Mac guide](docs/macos.md) for the native app, building, and transferring data.

## Optional Codex integration

Choose **设置 → AI 助手与用量** in the app and apply the desired scope. The Windows command-line alternative is Codex.cmd. Options 1 and 3 generate a per-workspace project configuration, 2 revokes it, 4 installs the full-library server and global hooks and 5 removes that global setup. Review the commands and restart Codex. [Setup and validation](docs/codex.md).

Full access includes notes, attachments, online retrieval and question history. Project mode defaults to bibliographic fields. Review tool calls and receipts. Never publish private configuration, backups or user data.

## How we got here

LiteratureKing started with a question. Months after saving a paper, could we still find the question that led us to it?

| December 2026, UTC+8 | Version | Milestone |
| --- | --- | --- |
| 20 | Local prototype and 1.1 | Local PDFs, projects and one citation trail per final answer. |
| 21 | 2.0 to 2.4.1 | Desktop reader, formatted notes, search locations, favorites, translated titles and conversation groups. [Early version details in Chinese](README.md#我们的来时路) |
| 22 | 2.4.2 | First public Windows release with sample data, local layout extraction, selective OCR and navigation to matches. |
| 23 | 2.4.3 | Project access, cross-page previews, Markdown math, citation styles, WebDAV and verified migration. |
| 24 | 2.5.0 | Three assistant sources, query expansion and plugins. Follow-up builds added history import, project editing and one-step undo. |
| 24 | 2.5.1 | Cross-page selection, batch moves and favorites, reader details, unified settings and optional updates. |
| 27 | 2.5.2 | Unified Windows taskbar identity and fixed duplicate icons. |
| 28 | 2.5.3 | Added journal table presets, monthly release checks and IF sorting. Added full-text reflow, source tracking, institutional access and silent end-of-turn checks. |
| 30 | 2.5.4 | Integrated [Yeeast1’s patches in #9](https://github.com/BioPeach/LiteratureKing/issues/9). Native selection, five floating reader modes, script positioning and optional Chrome launch. |

## Development

[Build notes](docs/build.md) · [Privacy](PRIVACY.md) · [Release notes](CHANGELOG.md) · [Third-party notices](NOTICE.txt)

Python 3.12 dependency locks for source builds · [Windows x64](Sources/requirements.lock) · [macOS](macos/requirements.lock)

## License and acknowledgments

Thanks to the reporter of [#8](https://github.com/BioPeach/LiteratureKing/issues/8) for flagging the duplicate Windows taskbar icons and providing technical details.

Thanks to [YenningC](https://github.com/YenningC) for project controls, verified migration and the native macOS implementation, and to [zdWang04](https://github.com/zdWang04) for suggesting Markdown, WebDAV and the [plugin system](https://github.com/BioPeach/LiteratureKing/issues/7).

Original project code is available under [GNU AGPL version 3](LICENSE). Third-party components and sample material retain their respective licenses.

---

Questions, bug reports and feature ideas are welcome on [GitHub Issues](https://github.com/BioPeach/LiteratureKing/issues). I’ll listen to your feedback and use it to improve LiteratureKing.
