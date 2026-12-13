# Release readiness and verification contract

This document defines the minimum evidence required before Quillora can be called complete. A feature is not release-ready merely because a button exists or a backend function returns a file.

## Current engineering boundaries

- PDF/A conversion currently uses Ghostscript and advertises only PDF/A-1b, PDF/A-2b and PDF/A-3b. veraPDF is a validator, not a converter. PDF/A-1a/2a/3a require correct semantic structure; 2u/3u require reliable Unicode mapping; PDF/A-4/4e/4f require a PDF 2.0-aware converter. Do not label a file conformant unless veraPDF reports the exact requested profile as compliant.
- PDF/UA editing can inspect and edit an existing structure tree: Figure alternative text, ActualText, element language, TH scope and IDs, TD header associations, and a complete sequence of direct semantic children. It does not generate missing StructTreeRoot, ParentTree, MCID mappings, or infer semantics from page geometry. Screen-reader review remains mandatory.
- Text replacement is a conservative reconstruction workflow, not arbitrary glyph-level editing. Fonts, kerning, line wraps, complex shaping, vector backgrounds and non-uniform artwork must be tested; unsafe cases should be refused rather than silently damaged.
- Image replacement must be tested with shared xrefs, transparency/soft masks, clipping, rotation, inline images, overlapping content and repeated placements. The original document must remain unchanged.
- Repair is best effort. A recovered file must reopen, preserve recoverable page count/content, pass structural checks, and be compared against the original. Never claim all corrupted PDFs can be recovered.
- Compression may increase size or reduce image quality when lossy mode is selected. Keep the original and report measured before/after sizes and the chosen profile.
- Form support must test field types, choice options, appearances, calculations, required/format/length/range rules, duplicate names, malformed values, XFA and signature interactions. Unsupported XFA must be clearly identified.
- Batch work must isolate failures per file, support cancellation between files, avoid filename collisions, write atomic outputs and report every success/failure.

## Required release gates

### 1. Accessibility
- UI inspector lists the existing structure hierarchy and roles.
- Every edit validates element role and object reference.
- Reading-order changes require the complete direct-child sequence and refuse mixed MCID arrays.
- Test nested structure elements, multiple pages, dictionaries, OBJR/MCID content, malformed ParentTree, encrypted files and unusual role maps.
- Validate representative outputs with veraPDF PDF/UA profiles and at least one screen reader; human review cannot be replaced by automated tests.

### 2. Text and image editing
- Use a corpus containing embedded/subset fonts, CID fonts, ligatures, RTL, Arabic shaping, Indic scripts, CJK, rotated text, columns, tables, gradients, transparency, clipping paths, masks and shared image resources.
- Compare rasterized before/after pages and inspect extracted text, font resources, annotations, links, forms, signatures and tags.
- Refuse edits where reconstruction would erase unrelated content or produce uncertain visual output.

### 3. PDF/A
- Keep conversion profiles separate from validation profiles in both API and UI.
- Run veraPDF against every output and retain a machine-readable validation report.
- Test RGB/CMYK/gray ICC profiles, embedded fonts, transparency, annotations, metadata, attachments, Unicode maps, tagged content and encrypted inputs.
- Do not advertise PDF/A levels A/U or PDF/A-4 until a real converter backend supports them and a representative conformance corpus passes.
- Evaluate a PDF 2.0-aware conversion SDK/backend for PDF/A-4 and a semantic-preserving authoring/conversion backend for level A. Review licensing and redistribution before bundling.

### 4. Repair
- Use scripts/run_repair_corpus.py to run the privacy-conscious corpus harness against a local directory. It stores no extracted text or repaired PDF copies; its JSON report records source hashes, page counts, text-fingerprint matches, statuses and error types. Matching text fingerprints are not visual-equivalence proof.
- Keep a versioned corpus of synthetic and user-consented real-world files: truncated xref, wrong startxref, missing trailer entries, damaged object streams, broken page trees, malformed streams, damaged fonts, encrypted files, incremental updates and hybrid-reference PDFs.
- For each fixture record the original SHA-256, expected recoverable properties, engine path, output SHA-256 and manual review result.
- Test parser auto-recovery, Ghostscript fallback, timeout, cancellation, disk-full/permission failure and invalid converter output.
- Do not overwrite source files. A failed repair must leave no partial destination.

### 5. Compression and forms
- Verify output opens and page count is unchanged.
- Test images with soft masks, alpha, CMYK, ICC profiles, large dimensions and duplicate resources.
- Verify lossy output visually and expose quality settings before processing.
- Test AcroForm appearances and values in independent PDF viewers. Detect unsupported XFA and signed forms before modifying them.

### 6. Privacy and security
- Run tests with outbound network disabled; document-processing code must not initiate uploads or telemetry.
- Keep logs free of document contents, absolute paths, passwords, certificate private-key material and form values.
- Use per-job temporary directories, restrictive permissions where supported, atomic destination writes and cleanup on success/failure/cancellation.
- Never overwrite source PDFs. Do not persist document history unless the user explicitly enables it.
- Test malicious PDFs, decompression bombs, oversized images, path traversal names, symlink destinations, malformed ICC files and external converter timeouts.
- Treat antivirus, OS indexing, backup and third-party software as outside the application's control. Deleting files or running SQLite secure-delete/VACUUM is not a guaranteed forensic erase on SSDs, snapshots or backups.

### 7. Portable Windows release
- Build on clean Windows x64 runners for Python 3.11 and 3.12.
- Verify bundled Python runtime, Qt plugins, PyMuPDF native modules, Tesseract plus language data, Ghostscript plus ICC profile, Java, veraPDF CLI, LibreOffice and all required DLLs.
- Launch with system PATH reduced to Windows system folders; no system Python, Java or external tools may be required.
- Smoke-test opening, editing, saving, OCR, conversion, validation, repair and batch operations in the packaged build.
- Verify installer upgrade/uninstall behavior, non-ASCII usernames/paths, spaces in paths, standard-user permissions, low disk space and offline operation.
- Generate an SBOM and exact version/license inventory; include required notices and resolve PyMuPDF/Qt distribution licensing before publishing proprietary binaries.

## Definition of done

A release candidate is complete only when all mandatory tests and clean-machine installer tests pass, the supported feature matrix matches actual behavior, unsupported cases fail safely with clear explanations, the license inventory is approved, and the release artifact is reproducible. No software can honestly guarantee zero bugs or every possible PDF edge case; the goal is measured coverage, safe failure, transparent limitations and repeatable verification.
