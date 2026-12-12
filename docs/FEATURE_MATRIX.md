# Quillora feature coverage

This matrix deliberately separates implemented local capabilities from planned work. A visible button is not proof of a completed feature.

| Capability | Current status |
|---|---|
| Open and render PDF pages | Implemented in PDF engine |
| Page count and text extraction | Implemented in PDF engine |
| Merge, split, rotate, reorder pages | Implemented in PDF engine |
| Delete selected pages | Implemented in 1.1 engine |
| Structural compression | Implemented; reduction is not guaranteed |
| PDF to PNG and image to PDF | Implemented in 1.1 engine |
| AES-256 password protection | Implemented in 1.1 engine |
| Extract selected pages / insert another PDF | Implemented in advanced engine |
| Crop page boxes | Implemented in advanced engine |
| Watermarks and page numbering | Implemented in advanced engine and tools UI |
| Read/write document metadata | Implemented in advanced engine; read UI available |
| Add bookmarks / table of contents | Implemented in advanced engine |
| Permanent redaction of searchable text | Implemented in advanced engine and tools UI; scanned-only text needs OCR/manual review |
| Local Tesseract image OCR | Implemented; native Tesseract required |
| Searchable PDF OCR | Implemented; OCR output should be reviewed |
| Atomic output writes and input validation | Implemented in 1.1 engine |
| Background task infrastructure | Implemented as reusable infrastructure; each UI operation must be integrated |
| Thumbnails, tabs and drag-and-drop | Planned / UI integration required |
| Direct text and image editing | Planned; not equivalent to full desktop publishing |
| Crop, insert, replace and extract page ranges | Planned |
| Annotation authoring and comment export | Partial / planned |
| Headers, footers and Bates numbering | Planned |
| Fillable form creation and advanced form scripting | Planned |
| Digital certificate signatures and validation | Planned; requires cryptographic and trust-store validation |
| True permanent redaction and document sanitization | Planned; must be independently tested |
| PDF/A and PDF/UA validation | Planned |
| PDF compare and OCR correction workspace | Planned |
| Office document conversion | Planned; requires fidelity testing and optional office conversion backend |
| Batch jobs with per-file reports and cancellation | Planned |
| AI summaries and semantic Q&A | Not included in the offline core |
| Cloud collaboration and hosted e-sign workflows | Not included in the offline core |

## Benchmark scope

The feature roadmap is benchmarked against publicly listed Acrobat, Foxit and PDF-XChange capabilities. Their paid offerings include combinations of advanced editing, OCR, compare, forms, redaction, signatures, accessibility and document-management workflows. Quillora aims to offer useful local-first alternatives without subscription locks, while respecting the fact that some features require specialist engineering and external trust infrastructure.

## Safety-critical document operations

Redaction, signatures, sanitization, accessibility conformance and PDF/A conformance must not be advertised as production-ready until test suites verify their actual semantics. A black rectangle over text is not redaction. The current phrase-redaction engine operates on searchable PDF text; image-only scans must be OCR-processed or manually reviewed and are not automatically redacted by phrase search. A drawn signature image is not a certificate-backed digital signature.
