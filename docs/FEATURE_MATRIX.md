# Quillora feature coverage

This matrix distinguishes implemented features from partial workflows and planned work. A visible button is not proof of a completed feature.

| Capability | Current status |
|---|---|
| Open and render PDF pages | Implemented |
| Merge, split, rotate, reorder and delete pages | Implemented |
| Lossless structural compression | Implemented; smart fast/balanced/maximum profiles report actual size change; reduction is not guaranteed |
| PDF to PNG and image to PDF | Implemented |
| AES-256 password protection | Implemented |
| Extract / insert page ranges, crop page boxes | Implemented |
| Watermarks, page numbering, metadata and bookmarks | Implemented |
| Permanent redaction of searchable text | Implemented with limitations; scanned-only text requires OCR and manual review |
| Local Tesseract OCR and searchable PDF creation | Implemented; native Tesseract required |
| Document health inspection | Implemented: encryption, page count, text availability, images, forms, file size and common warnings |
| Safe repair attempt | Implemented: rewrites a separate copy and verifies that it reopens; cannot recover every damaged file |
| PDF text comparison | Implemented: page-by-page selectable-text diff; not pixel/layout comparison |
| Basic searchable-text replacement | Implemented as redaction plus standard-font insertion; not typographic/in-place editing and may alter layout |
| Basic AcroForm creation and filling | Implemented for text, checkbox and choice fields; existing fields can be inspected and filled by name; geometry currently entered in PDF points |
| Direct rich text and image editing | Planned; current searchable-text replacement is not equivalent to full layout editing |
| Advanced form design, validation rules and JavaScript | Planned |
| Digital certificate signing and signature validation | Planned; not implemented by drawing a signature image |
| PDF/A and PDF/UA conformance validation | Implemented through optional veraPDF CLI integration; conversion/remediation is not implemented and PDF/UA still needs human accessibility review |
| Visual/pixel PDF comparison | Implemented: renders corresponding pages, measures changed-pixel area and saves difference PNGs; inspect rendering noise |
| Lossy image downsampling and JPEG recompression | Implemented as a separate workflow; skips soft-mask images and reports processed/skipped counts; review quality |
| Batch jobs with per-file reports and cancellation | Partial; batch conversion and compression are available |
| Automatic recovery from unreadable/corrupt PDFs | Best-effort only; no tool can guarantee recovery of every damaged file |
| Office document round-trip editing | Planned; faithful layout requires a dedicated conversion backend |
| Cloud collaboration and hosted e-sign workflows | Not included in the offline core |

## Smart maintenance principles

- The original input is never overwritten by repair, compression, text replacement or form creation.
- Repair is best-effort. A file that cannot be opened or has missing objects may not be recoverable.
- Smart structural compression is lossless. Separate image compression is lossy and may reduce image clarity; images with transparency masks are skipped. Some PDFs are already optimized and may not shrink.
- Text comparison only sees selectable text. It does not compare visual appearance, scanned text, images, handwriting or layout.
- Text replacement covers the old searchable text area and inserts standard-font text. Review the result for alignment, spacing and background artifacts.
- PDF/A and PDF/UA validation uses veraPDF when separately installed. Validation is not conversion; PDF/UA automated checks do not replace human accessibility review.

## Licensing and release readiness

PyMuPDF is offered under AGPLv3 or a commercial license. A proprietary/commercial distribution must resolve that license or replace the dependency. Review `docs/THIRD_PARTY_NOTICES.md` before publishing binaries. Certificate signing and standards validation also require dedicated implementation and test coverage before they can be advertised as production-ready.
