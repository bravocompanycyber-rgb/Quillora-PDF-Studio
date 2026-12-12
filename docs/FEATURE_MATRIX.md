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
| Local Tesseract OCR and searchable PDF creation | Implemented; native Tesseract required |
| Document health inspection | Implemented: encryption, page count, text availability, images, forms, file size and common warnings |
| Safe repair attempt | Implemented: rewrites a separate copy and verifies that it reopens; cannot recover every damaged file |
| PDF text comparison | Implemented: page-by-page selectable-text diff; not pixel/layout comparison |
| Basic searchable-text replacement | Implemented as redaction plus standard-font insertion; not typographic/in-place editing and may alter layout |
| Basic AcroForm creation and filling | Implemented for text, checkbox and choice fields; existing fields can be inspected and filled by name; geometry currently entered in PDF points |
| Layout-aware text and image editing | Partial: embedded font reuse is attempted for searchable-text replacement with style/size/colour approximation and overflow fitting; per-placement image replacement removes the selected image paint operation from the output and preserves other placements; complex-font/layout fidelity still needs review |
| Advanced form authoring and rules | Implemented: JSON-driven multi-field AcroForms, embedded declarative validation rules and safe numeric calculations; arbitrary PDF JavaScript is intentionally not executed |
| Digital certificate signing and signature validation | Implemented with PKCS#12 certificates and pyHanko; cryptographic integrity is reported separately from trust against user-supplied CA roots; needs real certificate and Windows integration testing |
| PDF/A conversion and validation | Partial: Ghostscript conversion to PDF/A-1b/2b/3b with an ICC output intent, followed by optional veraPDF validation; level A/U and level 4 conversion are not supported by this converter |
| PDF/UA remediation | Partial: accessibility preflight flags title/language/outline/image-only pages and provides actions; semantic tagging, reading order, table semantics and meaningful alt text still require an accessible authoring workflow and human review |
| PDF/A and PDF/UA conformance validation | Implemented through optional veraPDF CLI integration; a passing automated report is not a substitute for manual accessibility review |
| Tagged PDF/UA export from Word/Writer | Implemented as a candidate export using LibreOffice tagged-PDF and PDF/UA options; source headings, language, table semantics and image alternatives must be authored correctly, then validate with veraPDF and human review |
| Office documents to PDF | Implemented through optional LibreOffice for DOCX/DOC/ODT/RTF/PPTX/PPT/XLSX/XLS/ODS; LibreOffice must be installed |
| PDF to editable Word | Implemented as text/image reconstruction to DOCX; columns, tables, fonts and exact page layout require review |
| Remote shared workspace | Implemented WebDAV client with OS-keyring credentials, HTTPS-only transport, ETag conflict checks, downloads and shared review-comment sidecars; requires a WebDAV account/server |
| Cloud real-time co-editing | Not implemented: no live simultaneous editing, hosted identity/permissions service or conflict-free collaborative editor |
| Visual/pixel PDF comparison | Implemented: renders corresponding pages, measures changed-pixel area and saves difference PNGs; inspect rendering noise |
| Lossy image downsampling and JPEG recompression | Implemented as a separate workflow; skips soft-mask images and reports processed/skipped counts; review quality |
| Batch jobs with per-file reports and cancellation | Implemented for batch PDF-to-image conversion and compression; cancellation stops before the next file and preserves completed outputs |
| Automatic recovery from unreadable/corrupt PDFs | Best-effort only; no tool can guarantee recovery of every damaged file |
| Office document round-trip editing | Partial: Office-to-PDF and PDF-to-DOCX are available; fidelity-guaranteed PDF-to-Office round trips are not |
| Real-time cloud co-editing and hosted e-sign workflows | Not implemented; WebDAV sharing and review-comment sidecars are available, but there is no live co-authoring or hosted identity service |

## Smart maintenance principles

- The original input is never overwritten by repair, compression, text replacement or form creation.
- Repair is best-effort. A file that cannot be opened or has missing objects may not be recoverable.
- Smart structural compression is lossless. Separate image compression is lossy and may reduce image clarity; images with transparency masks are skipped. Some PDFs are already optimized and may not shrink.
- Text comparison only sees selectable text. It does not compare visual appearance, scanned text, images, handwriting or layout.
- Style-aware text replacement covers the old searchable text area and approximates the source style. Original embedded fonts, kerning, text shaping and line wrapping are not guaranteed; review every edited page.
- Replacing an embedded image resource retains its placement geometry, but every use of a shared image xref is changed together. Per-placement visual replacement is also available; it overlays a white cover and does not securely erase the original image bytes.
- Advanced form rules are stored as JSON in a PDF attachment. Quillora deliberately does not execute arbitrary PDF JavaScript. Supported operations include required/format/length/range/choice checks and sum/subtract/multiply/divide calculations.
- Certificate signatures are cryptographic signatures, not a drawn signature. A mathematically intact signature can still be untrusted; configure trusted CA roots separately. Any post-signing modification may invalidate the signature.
- Ghostscript conversion only targets PDF/A conformance level B for versions 1–3. Run veraPDF against the output; metadata alone is not proof of conformance.
- PDF/UA remediation cannot be reliably automated from visual appearance alone. Correct semantic structure, language, reading order, table headers, form labels and image alternatives require human review.
- PDF/A and PDF/UA validation uses veraPDF when separately installed. Validation is not conversion; PDF/UA automated checks do not replace human accessibility review.

## Licensing and release readiness

PyMuPDF is offered under AGPLv3 or a commercial license. A proprietary/commercial distribution must resolve that license or replace the dependency. Review `docs/THIRD_PARTY_NOTICES.md` before publishing binaries. Certificate signing, Ghostscript conversion and veraPDF validation require Windows integration testing with real certificates, ICC profiles and representative PDFs before commercial release.

- WebDAV sharing requires an HTTPS server, an account, server support for WebDAV methods and ETags, and a working OS credential store. Conditional uploads detect concurrent changes; they do not merge simultaneous edits.


## Privacy and local data handling

- No document upload or telemetry is performed by local processing workflows.
- Document names, absolute paths, extracted text and operation history are not written to persistent application storage.
- Startup removes the legacy SQLite database, including document/history tables and its WAL/SHM sidecars; no persistent document database is used.
- Application logging uses a non-persistent NullHandler; diagnostic exception details are not written to Quillora log files.
- Self-repair clears only the application-owned temporary directory. It does not delete source PDFs or files in user-selected output folders.
- WebDAV sharing remains an explicit user-initiated feature; it is not used by background processing or startup.
- Windows, antivirus, backup, indexing and third-party applications may independently retain copies or metadata outside Quillora's control.
