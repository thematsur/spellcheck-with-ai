<p align="center">
  <img src="spellcheck-logo.png" alt="SpellCheck with AI application icon" width="112">
</p>

<h1 align="center">SpellCheck with AI</h1>

<p align="center"><strong>Multilingual spell checking, AI-assisted proofreading and OCR cleanup for macOS.</strong></p>
<p align="center">Prepare accurate, publication-ready books and documents — with every correction under your control.</p>

<p align="center">
  <a href="https://github.com/thematsur/spellcheck-with-ai/releases/latest"><strong>Latest release</strong></a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#ai-assisted-proofreading">AI review guide</a> ·
  <a href="#keyboard-shortcuts">Keyboard shortcuts</a> ·
  <a href="https://github.com/thematsur/spellcheck-with-ai/issues">Report an issue</a>
</p>

<p align="center">
  <img alt="Latest release" src="https://img.shields.io/github/v/release/thematsur/spellcheck-with-ai?style=flat-square">
  <img alt="Platform: macOS" src="https://img.shields.io/badge/platform-macOS-465668?style=flat-square">
  <img alt="Documents: DOCX and TXT" src="https://img.shields.io/badge/documents-DOCX%20%7C%20TXT-2869b0?style=flat-square">
  <img alt="Languages: 4" src="https://img.shields.io/badge/languages-AZ%20%7C%20RU%20%7C%20TR%20%7C%20EN-278071?style=flat-square">
  <img alt="Local-first workflow" src="https://img.shields.io/badge/workflow-local--first-64748b?style=flat-square">
</p>

---

## Overview

**SpellCheck with AI** is a desktop proofreading application designed for editors, translators, researchers, digitization projects, and digital libraries. Originally developed to support Azerbaijani book editing, it now supports Russian, Turkish and English.

It brings together dictionary-based spelling, OCR error detection, an editable document, and human-reviewed AI recommendations in a single workspace. It is particularly useful after converting scanned or digital PDF books into Microsoft Word documents, before preparing an EPUB or publishing an edited book.

You can work locally with your dictionaries and documents. AI-assisted review is optional: generate an Excel report using an AI service of your choice, import the report into the application, and decide which suggestions to accept. **No built-in paid AI API subscription or API key is required.** External AI services may have their own costs and privacy policies.

## What's new in 3.1.7

- Simplified toolbar and six organized menus; review mode selector, panel visibility controls and document zoom in the status bar.
- Improved find/replace and persistent word-list filtering; duplicate entries removed from OCR audit reports.
- Expanded bulk correction eligibility, with ambiguous or manually reviewed items preserved.
- In-app update status, optional startup checks, and updated help in all four interface languages.

## Features

| Feature | What it does |
| --- | --- |
| Offline spelling | Hunspell dictionaries plus custom word lists; suggestions, manual replacements, skip and add-to-dictionary actions. |
| AI review | Import structured XLSX reports, highlight each issue in the book, and accept, reject, skip or manually revise it. |
| OCR cleanup | Detect common recognition artifacts, punctuation problems, repeated words, mixed alphabets and invisible characters. |
| Document editor | Edit DOCX and TXT directly, find and replace text, undo or redo changes, and save to the original file or a copy. |
| Document structure | Review main text, headings, tables, footnotes, endnotes, headers and footers. Navigate with the table of contents. |
| Batch review | Review several books in the same language, apply recurring spelling corrections across selected documents and save them individually or together. |
| Original PDF | Attach the source PDF in a resizable upper pane and edit the text below; navigate or compare the original without altering the PDF. |
| Review progress | Track decisions, filter unresolved or skipped items, and resume a previously reviewed document. |
| Focused interface | Light/dark appearance, collapsible side panels, reading mode, zoom controls, keyboard shortcuts and multilingual menus. |
| Updates | Check GitHub releases from the Help menu; download verified update packages and keep local backup copies. |

## Supported languages

The interface language and spelling dictionary are selected independently.

| Language | Native name | Interface | Spelling dictionary |
| --- | --- | :---: | --- |
| Azerbaijani | Azərbaycan dili | Yes | Included in full installation |
| Russian | Русский | Yes | Download or install |
| Turkish | Türkçe | Yes | Download or install |
| English | English | Yes | Included in full installation |

A language-specific personal dictionary can be imported and exported. Azerbaijani spelling is designed for the Latin alphabet; OCR detection can flag mixed alphabets, but this is not a Cyrillic-to-Latin transcription tool.

## Quick start

### System requirements

- **macOS 11 (Big Sur) or later** is the declared minimum for the application bundle.
- Compatible Python 3 installation with Tkinter and the Hunspell library. MacPorts or a compatible Homebrew installation can supply Hunspell.
- Supported document formats: **DOCX, TXT**. Older binary Word DOC files must first be converted to DOCX.
- PDF viewing uses PyMuPDF when available, or macOS native rendering fallback.
- Designed around macOS; Intel Mac compatibility has been a development priority. Other macOS versions and hardware configurations may require individual testing.

### Installation and updates

> [!IMPORTANT]
The named **Update ZIP** under GitHub Releases is an update for an existing installation, not a standalone installer. The named **Source ZIP** is the complete build tree for a fresh local build.

1. If the full package is already installed, open SpellCheck with AI.
2. The official GitHub repository is preconfigured in 3.1.7. In older installations, choose **Help → Configure GitHub…** and enter **thematsur/spellcheck-with-ai**.
3. Choose **Help → Check for updates**, then confirm the installation when a newer release is offered.
4. Alternatively, download a trusted update ZIP from [Releases](https://github.com/thematsur/spellcheck-with-ai/releases) and use **Help → Install from ZIP…**.

Update manifests include a SHA-256 checksum for the downloaded package. The updater keeps a backup of replaced application files. Back up your own documents and custom dictionaries separately.

### Local spelling review

1. Open a DOCX or TXT document.
2. In **Review → Document language**, choose the appropriate dictionary.
3. Select **Spelling** in the right-hand review mode selector to see suspicious words and their occurrence counts.
4. Click a word in the list or in the document to see it in context. Select a suggestion or type your own correction.
5. Correct one or all relevant occurrences, skip a word, or add it to your custom dictionary. Accepted spelling replacements can also extend the custom dictionary if the replacement is not already recognized.
6. Press **Command + S** to save to the original document.

## A book editing workflow

| Step | Task |
| :---: | --- |
| 1 | Convert a digital PDF to DOCX or use your preferred OCR software for a scanned book. |
| 2 | Open the DOCX in SpellCheck with AI and review spelling and OCR warnings. |
| 3 | Request an AI proofreading report in the supplied Excel format; import and review it. |
| 4 | Attach the original PDF for passages requiring verification. |
| 5 | Save the corrected DOCX, verify its final formatting in Word or LibreOffice, and export to EPUB using your preferred external tool. |

SpellCheck with AI is a proofreading and review tool, not an OCR engine, PDF-to-DOCX converter or EPUB generator.

## AI-assisted proofreading

The AI report workflow separates **error detection** from **editorial decisions**. This allows you to use ChatGPT or another capable AI service without granting it permission to edit your original book automatically.

1. In the application, use **Help → Excel template** and **Help → Copy AI prompt**. The full package includes language-specific prompts and a universal prompt.
2. Send your document, Excel template and prompt to the external AI service.
3. Ask for a real XLSX file containing the required **REPORT** worksheet.
4. Open the unchanged matching document in SpellCheck with AI. Choose **AI report → Import Excel…**, or use **Review → Import AI report**.
5. Read the issue in the document, then choose **Correct**, **Reject**, **Skip** or enter your own correction.

### Excel report format

The REPORT sheet must have these exact nine column names in this order:

| id | original | replacement | context | category | reason | document_part | location | action |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 001 | teh | the | Please check teh document. | spelling | Transposed letters. | body | | replace |

This is a synthetic example. Use the exact text from the actual document, including capitalization, punctuation and diacritics. Context should contain the original fragment exactly once within the same paragraph, with enough surrounding words to distinguish repeated occurrences.

- **category:** spelling, grammar, punctuation, ocr, typography, consistency, fact, other.
- **document_part:** body, heading, footnote, endnote, table, header, footer, unknown.
- **action:** replace, delete, review.
- Use a unique ID per row. For delete or review, leave replacement empty. Use review when uncertain.
- Use an explicit one-based paragraph number (for example, `paragraph 1659`) only when it is verified against the same DOCX text. Version 3.1.10 uses such numbers to distinguish repeated excerpts only after independently checking the numbering against multiple unique contexts. Clipped excerpts with verified context can be reviewed manually, not auto-corrected. Previously imported reports are migrated with a progress backup and retain their decisions. Leave location blank if it cannot be verified. Do not include formulas, merged cells, extra columns or duplicate recommendations.

### Example prompt to copy into your AI service

> Proofread the attached book in its original language. Preserve the author's style, names, historical quotations, religious or technical terminology, and intentional spelling variants. Check spelling, grammar, punctuation, OCR errors, typography and consistency in the main text, headings, footnotes, endnotes, tables, headers and footers where accessible. Do not rewrite the book or invent errors.
>
> Return an actual XLSX file using the supplied template, with a REPORT worksheet and exactly these columns: id, original, replacement, context, category, reason, document_part, location, action. Each original and context must occur verbatim in the document. Context must be distinctive and contain original exactly once. Use one unique ID and one recommendation per issue. Use replace, delete or review for action; leave replacement empty for delete or review. Use review when unsure. Before returning the file, verify exact matches and the required schema. Do not directly modify the DOCX.

### Review status and navigation

| Color | Status |
| --- | --- |
| Red | Pending — needs a decision |
| Green | Corrected |
| Gray | Rejected |
| Yellow | Skipped — available for later review |

The currently selected issue uses a stronger background. The Unprocessed filter includes pending and skipped items; navigation remains within the chosen filter. View → AI highlights allows viewport-only, whole-document or current-issue highlighting.

If no concrete recommendation is offered, the manual-review warning lets you press Enter to skip, edit the correction yourself or view the original PDF. When the last pending remark is processed, the application saves the book and review progress automatically. Skipped items remain available. Always verify important corrections before publication.

### Bulk and sequential corrections

Choose **Fix all safe suggestions** for a preview of technically verified, non-overlapping replacements. Version 3.1.7 also includes explicit grammar, consistency and other replacement recommendations when their original occurrence can still be uniquely verified. Manual review, fact checks, deletions and ambiguous matches remain for individual review. Command + Z undoes the batch. Technical matching does not guarantee linguistic correctness.

Alternatively, choose **Auto-correct** to process recommendations sequentially at a selected interval. Pause at any time. Neither option makes additional AI API calls.

## Original PDF comparison

Click **PDF** or **View → Attach PDF…** and select the matching original file. The upper part of the editor displays the PDF and the lower part remains editable. PDF navigation and zoom are independent.

Documents from a compatible OCR script may contain source-page bookmarks that allow the viewer to follow the selected issue. For older documents, the application can attempt approximate matching from the original PDF text layer or an existing local OCR cache. If a reliable match is unavailable, select the page manually. The application does not modify the source PDF or send it to an AI service.

## Keyboard shortcuts

| Shortcut | Action |
| --- | --- |
| Return / Enter | Accept the correction in the review panel |
| Command + Return | Accept from the document editor |
| Option + R | Reject an AI recommendation |
| Option + S | Skip |
| Option + D | Add to custom dictionary in spelling mode |
| Option + Up / Down | Previous / next issue |
| F6 | Return focus to the review panel |
| Command + S | Save the current document |
| Command + Shift + S | Save as |
| Command + Z / Command + Shift + Z | Undo / redo |
| Command + C / V / X / A | Copy / paste / cut / select all |
| Command + O / Command + F | Open / find |

Plain Enter in the editable document creates a new paragraph. Use Command + Return or F6 when reviewing from the editor. See **Help → Shortcuts and colors** for the in-app reference.

## Document safety and privacy

- Documents, dictionary entries and saved review decisions are processed locally by the application. The spelling engine does not require an internet connection once its dictionaries are installed.
- Internet access is used when checking updates or downloading dictionaries; the optional external AI workflow is governed by the AI service you select.
- The app edits original DOCX XML and aims to retain formatting, ordinary bookmarks, links and footnote references. It blocks unsafe structural edits rather than deliberately remove hidden Word elements.
- The editor is not a full WYSIWYG Microsoft Word layout engine. Verify final pagination, complex formatting, fields, and tracked changes separately.
- Unsure or outdated AI matches should be reviewed manually. AI can make mistakes, particularly in specialized writing.
- Personal books, reports and custom dictionaries are not included in the public update repository.
- Local application data is kept under the user's Library/Application Support/AzeriSpellCheck directory. The original folder name is retained for continuity between releases.

## Large books

Version 3.1.9 opens the book first, reuses identical paragraph styles, and performs the initial spelling/OCR scan in a background worker. The progress bar shows scanning and highlighting. You can scroll and read while checking; editing is available once the check finishes or you press **Stop check**. Press **Check** to restart a stopped scan. The book is not automatically modified.

## Releases and support

See the [latest release](https://github.com/thematsur/spellcheck-with-ai/releases/latest) for the current version, update ZIP and release notes, or browse the [release history](https://github.com/thematsur/spellcheck-with-ai/releases).

This repository is the official update and documentation home. Release packages are not a complete public source distribution or initial installer.

Have a reproducible problem or a suggestion? Open a [GitHub issue](https://github.com/thematsur/spellcheck-with-ai/issues) with your app version, macOS version, steps to reproduce and expected behavior. Share only sanitized examples; never post private documents, credentials, or personal dictionaries.

---

<p align="center"><strong>SpellCheck with AI</strong><br>Built for careful editing, multilingual books and digital publishing.</p>



## Source and licensing

The current v3.1.10 source is licensed under [MIT](LICENSE), except independently licensed third-party materials and the legacy v3.1.7 source (included in the complete source ZIP), which is provided under AGPL v3. Version 3.1.8 replaced the optional PyMuPDF import; that change remains in this release. Existing personal dictionaries remain on the user's device; supplemental Azerbaijani word lists without confirmed redistribution rights are excluded from this public build.

### Build or run the development source on macOS

Use Python 3 with Tk and a separately installed Hunspell library (MacPorts: `sudo port install hunspell`). Download and extract the [complete source ZIP](SpellCheck-with-AI-3.1.10-Source.zip). Run `python3 app.py` from the extracted source directory; the verified Azerbaijani and English base dictionaries are included. The PDF viewer uses CoreGraphics on macOS; install optional `pypdfium2` and `Pillow` in the same Python environment for PDFium-based preview and text indexing. On macOS, `bash Build-DMG.command` builds a local DMG. Please review the source, check dependency compatibility, and test on your Mac before relying on a development build. The named Update ZIP under GitHub Releases can be applied in the installed app.

Run the public tests with `python3 -m unittest discover -s tests`. Private test fixtures are not included.

- [Privacy and local data](PRIVACY.md)
- [Third-party licenses and notices](THIRD_PARTY_NOTICES.md)
- [Responsible use and limitations](DISCLAIMER.md)
- [Security reporting](SECURITY.md)
- [Contributing](CONTRIBUTING.md)
- [Changelog](CHANGELOG.md)
