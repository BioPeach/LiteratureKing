<div align="center">

<img src="docs/brand.svg" width="100%" alt="LiteratureKing">

**A local Windows library that remembers why you cited a paper.**

[Windows x64 release](https://github.com/BioPeach/LiteratureKing/releases/latest) · [中文](README.md) · [Illustrated guide in Chinese](docs/guide-zh-CN.pdf) · [AGPL-3.0](LICENSE)

</div>

![Per-paper matches, page navigation and reading notes in the sample library](docs/screens/hits.png)

## macOS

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

Run `Codex.cmd` in the installation directory. Select **1** to search one library project, **3** to enable AI citation archiving, or **2** to revoke access. Add the generated settings to a trusted workspace and review the hooks for automatic mode. See [setup and validation](docs/codex.md).

Automatic mode relies on the model calling the citation tool. Check the receipt. Single-page PDF access, online lookup, prompt storage and chat names require separate consent. Tool results may enter model context. Keep local settings, reports and backups private.

[Build notes](docs/build.md) · [Privacy](PRIVACY.md) · [Release notes](CHANGELOG.md) · [Third-party notices](NOTICE.txt)

Original project code is available under [GNU AGPL version 3](LICENSE). Third-party components and sample material retain their respective licenses.
