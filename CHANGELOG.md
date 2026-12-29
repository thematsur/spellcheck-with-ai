# Changelog

## 3.1.10 — AI report fragment recovery

- Resolve repeated exact excerpts using explicit paragraph numbers only after independent unique contextual matches verify the numbering.
- Recover clipped excerpts with verified context for manual review; exclude them from automatic and bulk corrections.
- Show the original report location and identify clipped excerpts. Migrate saved report positions with a backup, retaining decisions and the selected row.
- Preserve the large-book performance improvements from 3.1.9. No changes to document files or personal dictionaries during update.
- 46 automated tests passed. macOS GUI validation still requires testing on the target Mac.

## 3.1.9 — Large-book performance

- Reuse paragraph formatting tags and merge adjacent identical ranges; preserve original paragraph settings and headings.
- Open the document before running full spelling/OCR checks in a separate worker. Show determinate progress while scanning and painting in small UI batches; allow cancellation and restart via Check.
- Faster direct text offsets for BMP text; original index convention retained for supplementary characters.
- Test cancellation, stale results, language and OCR filters, and grouped paragraph formatting. Existing documents, dictionaries and report data remain unchanged.
- macOS GUI installation still needs on-device validation.

## 3.1.8 — legal documentation and source availability (2026-12-27)

- Added or clarified license, third-party notices, privacy, responsible-use and vulnerability-reporting documentation.
- Updated the optional PDF path to PDFium, retaining the macOS CoreGraphics fallback.
- Public source/build excludes supplemental dictionary files without confirmed redistribution rights; existing installed dictionaries are not deleted.
- This is a source revision; the binary update is published separately only after packaging and verification.

See [release history](https://github.com/thematsur/spellcheck-with-ai/releases) and repository history for earlier releases.
