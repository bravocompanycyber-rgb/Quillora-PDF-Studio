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
| Review annotations (highlight regions and sticky notes) | Implemented; coordinates are entered in PDF points and annotations are saved to a separate copy |
| Permanent redaction of searchable text | Implemented with limitations; scanned-only text requires OCR and manual review |
| Local Tesseract OCR and searchable PDF creation | Implemented; bundled in portable Windows release, source development may provide native Tesseract |
| Document health inspection | Implemented: encryption, page count, text availability, images, forms, file size and common warnings |
| Safe repair attempt | Implemented as best-effort two-engine recovery: PyMuPDF rewrite with bundled Ghostscript fallback; verifies output and preserves source; cannot recover every damaged file |
| PDF text comparison | Implemented: page-by-page selectable-text diff; not pixel/layout comparison |
| Basic searchable-text replacement | Partial: uses embedded-font reuse and style approximation; estimates flat-colour backgrounds and refuses non-uniform artwork/photo backgrounds rather than painting a white patch; complex font shaping, kerning and exact layout are not guaranteed |
| Basic AcroForm creation and filling | Implemented for text, multiline text, checkbox, combo-box, list-box and grouped radio controls; supports required/read-only flags, max lengths, unique choices and saved-value verification; geometry currently entered in PDF points |
| Layout-aware text and image editing | Partial: embedded font reuse, style/size/colour approximation, flat-background reconstruction and refusal on non-uniform backgrounds; per-placement image replacement removes the selected image paint operation and preserves other placements; complex-font shaping, kerning, vector/background reconstruction and full layout fidelity remain unsupported |
| Advanced form authoring and rules | Implemented: JSON-driven multi-field AcroForms, multiline and grouped radio/list controls, embedded declarative validation rules and safe numeric calculations; arbitrary PDF JavaScript is intentionally not executed |
| Digital certificate signing and signature validation | Implemented with PKCS#12 certificates and pyHanko; supports reason/location metadata, optional RFC 3161 timestamps through an explicitly entered HTTPS TSA, and trust checks against user-supplied CA roots; needs real certificate/TSA and Windows integration testing |
| PDF/A conversion and validation | Partial: bundled FynePDF/Ghostscript provide PDF/A-1b/2b/3b. Optional pdftopdfa (MPL-2.0-or-later, Python 3.12+) adds PDF/A-2a/2u/3a/3u. PDF/A-4 conversion remains unavailable; veraPDF validation alone is not conversion |
| PDF/UA remediation | Partial: existing semantic-tree editing remains available. Optional pdftopdfa (Python 3.12+) can generate/repair semantic structure for PDF/A-2a/3a and request dual PDF/UA-1 validation; inferred tags, MCID/ParentTree mappings, reading order and figure descriptions require author review. PDF/UA-2 is not supported |
| PDF/A and PDF/UA conformance validation | Implemented through bundled veraPDF and Java in portable release; source builds may provide them on PATH; a passing automated report is not a substitute for manual accessibility review |
| Portable Windows runtime and native toolchain | Build pipeline bundles the Python runtime plus Tesseract, Ghostscript, LibreOffice, Java and veraPDF; clean-machine integration testing is still required |
| Tagged PDF/UA export from Word/Writer | Implemented as a candidate export using LibreOffice tagged-PDF and PDF/UA options; source headings, language, table semantics and image alternatives must be authored correctly, then validate with veraPDF and human review |
| Office documents to PDF | Implemented through bundled LibreOffice in the portable release for DOCX/DOC/ODT/RTF/PPTX/PPT/XLSX/XLS/ODS; source builds may provide it on PATH |
| PDF to editable Word | Implemented as text/image reconstruction to DOCX; columns, tables, fonts and exact page layout require review |
| Remote shared workspace | Not included by design; the desktop application exposes local-only processing |
| Cloud real-time co-editing | Not implemented: no live simultaneous editing, hosted identity/permissions service or conflict-free collaborative editor |
| Visual/pixel PDF comparison | Implemented: renders corresponding pages, measures changed-pixel area and saves difference PNGs; inspect rendering noise |
| Lossy image downsampling and JPEG recompression | Implemented as a separate workflow; smart compression compares verified lossless and optional lossy candidates and selects the smallest; skips soft-mask images and reports processed/skipped counts; review quality |
| Batch jobs with per-file reports and cancellation | Implemented for PDF-to-image conversion, smart compression, PDF repair and form filling; cancellation stops before the next file and preserves completed outputs |
| Automatic recovery from unreadable/corrupt PDFs | Best-effort only; no tool can guarantee recovery of every damaged file |
| Office document round-trip editing | Partial: Office-to-PDF and PDF-to-DOCX are available; fidelity-guaranteed PDF-to-Office round trips are not |
| Cloud collaboration and hosted e-sign workflows | Not included; Quillora is a local-only desktop application |

## Smart maintenance principles

- The original input is never overwritten by repair, compression, text replacement or form creation.
- Repair is best-effort. A file that cannot be opened or has missing objects may not be recoverable.
- Smart structural compression is lossless. Separate image compression is lossy and may reduce image clarity; images with transparency masks are skipped. Some PDFs are already optimized and may not shrink.
- Text comparison only sees selectable text. It does not compare visual appearance, scanned text, images, handwriting or layout.
- Style-aware text replacement covers the old searchable text area and approximates the source style. Original embedded fonts, kerning, text shaping and line wrapping are not guaranteed; review every edited page.
- Replacing an embedded image resource retains its placement geometry, but every use of a shared image xref is changed together. Per-placement replacement removes the selected image painting operation from the output before inserting the replacement; other placements sharing the image remain. It now refuses rotated/sheared images and placements overlapping text, vector artwork, annotations or other images rather than silently covering those elements. The source PDF is never modified.
- Advanced form rules are stored as JSON in a PDF attachment. Quillora deliberately does not execute arbitrary PDF JavaScript. Supported operations include required/format/length/range/choice checks and sum/subtract/multiply/divide calculations.
- Certificate signatures are cryptographic signatures, not a drawn signature. A mathematically intact signature can still be untrusted; configure trusted CA roots separately. Any post-signing modification may invalidate the signature.
- FynePDF/Ghostscript conversion targets PDF/A conformance level B for versions 1–3. The optional pdftopdfa engine adds PDF/A-2a/2u/3a/3u and PDF/UA-1 with PDF/A-2a/3a. PDF/A-4 remains unsupported. Run the validator and review the evidence; metadata alone is not proof of conformance.
- PDF/UA remediation cannot be reliably automated from visual appearance alone. Existing semantic-tree editing is available. The optional pdftopdfa engine can build or repair structure trees and submit PDF/A-2a/3a plus PDF/UA-1 candidates to veraPDF; author review remains mandatory for inferred headings, order, labels and figure descriptions. See docs/ACCESSIBILITY_REMEDIATION.md and docs/EXTENDED_STANDARDS_ENGINE.md.
- PDF/A and PDF/UA validation uses bundled veraPDF/Java in the portable release. Validation is not conversion; PDF/UA automated checks do not replace human accessibility review.

## Licensing and release readiness

PyMuPDF is offered under AGPLv3 or a commercial license. A proprietary/commercial distribution must resolve that license or replace the dependency. Review `docs/THIRD_PARTY_NOTICES.md` before publishing binaries. Certificate signing, Ghostscript conversion and veraPDF validation require Windows integration testing with real certificates, ICC profiles and representative PDFs before commercial release.



## Privacy and local data handling

- No document upload or telemetry is performed by local processing workflows.
- Document names, absolute paths, extracted text and operation history are not written to persistent application storage.
- Startup removes the legacy SQLite database, including document/history tables and its WAL/SHM sidecars; no persistent document database is used.
- Application logging uses a non-persistent NullHandler; diagnostic exception details are not written to Quillora log files.
- Self-repair clears only the application-owned temporary directory. It does not delete source PDFs or files in user-selected output folders.
- Windows, antivirus, backup, indexing and third-party applications may independently retain copies or metadata outside Quillora's control.
