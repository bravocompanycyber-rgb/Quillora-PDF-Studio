# QUILLORA PDF STUDIO

**Bravo Company | Local-first PDF productivity for Windows**

Quillora PDF Studio is a Windows desktop application for viewing, organizing, converting, OCR-processing and protecting PDF documents. The 1.1 development line adds a modern workspace, background processing, safer output handling, first-run setup and automated Windows CI.

## Portable Windows release (recommended)

The portable Windows package is built with the Python runtime and native utilities bundled inside its application folder. On a supported 64-bit Windows 10/11 computer, unzip the complete release folder and run `Quillora PDF Studio.exe`. Python, Tesseract, Ghostscript, LibreOffice, Java and veraPDF do not need to be installed separately. Keep the application folder together; do not move the executable out of it.

## Source-development requirements

- Windows 10 or Windows 11, 64-bit
- Python 3.11 or 3.12, 64-bit, with the Python Launcher
- Internet connection for first-time package installation
- Tesseract OCR is bundled in the portable release; source developers may install it separately

## Run from source (developer setup)

The portable release does not require Python. The following steps are only for people modifying the source code:

1. Install 64-bit Python 3.11 or 3.12 and enable the Python Launcher.
2. Clone or download this repository.
3. Double-click setup.bat once. It creates a local virtual environment, installs runtime packages and verifies required imports.
4. Double-click start.bat whenever you want to launch the source version.

The runtime package list is in requirements.txt. Test and build tools are in requirements-dev.txt and are only needed when developing from source. The portable release bundles the native tools used by OCR, Office conversion and standards validation.

## Run manually

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe main.py
```

## Test and package

```powershell
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m pytest tests -v --cov=core
.venv\Scripts\pyinstaller.exe --clean --noconfirm Quillora.spec
```

The packaged application is created in dist\Quillora PDF Studio. Test it on a clean Windows computer before distribution.

## Implemented local capabilities

- PDF open, page rendering, page count and text extraction
- Merge, split, rotate, reorder and delete pages
- PDF-to-PNG and image-to-PDF conversion
- Smart compression that compares lossless and opt-in lossy image candidates, selects the smallest verified output and reports the actual size change
- Document health inspection, two-engine best-effort repair (PyMuPDF plus Ghostscript fallback), selectable-text comparison and rendered visual comparison with difference images
- Style-aware searchable-text replacement (approximate font/size/colour), embedded image resource replacement, AcroForm creation/filling (text, multiline, checkbox, combo, list and radio groups) and JSON-driven multi-field forms with safe validation/calculation rules
- PDF-to-editable-DOCX reconstruction and Office/ODF-to-PDF conversion and tagged PDF/UA candidate export through bundled LibreOffice
- Local-only document processing; no cloud workspace, uploads, telemetry or remote collaboration features
- PKCS#12 certificate-backed PDF signing and signature integrity/trust verification, with optional RFC 3161 timestamps from an explicitly selected HTTPS timestamp authority
- PDF/A-1b/2b/3b conversion through bundled FynePDF/Ghostscript plus veraPDF validation; optional pdftopdfa engine adds PDF/A-2a/2u/3a/3u and PDF/UA-1 dual output from PDF/A-2a/3a. PDF/A-4 conversion remains unsupported
- AES-256 password-protected PDF output
- Local Tesseract image OCR and searchable-PDF creation
- Background task execution for document rendering and processing
- Safe output replacement, input validation and non-persistent diagnostics
- Drag-and-drop PDF opening, page thumbnails and page reordering (recent-document history is disabled for privacy)
- In-app Help & FAQ and Font Awesome vector icons

See docs/FEATURE_MATRIX.md for feature coverage, docs/FAQ.md for troubleshooting, and docs/OPTIONAL_TOOLS.md for bundled tools and local setup.

## Data and privacy

Quillora processes PDFs locally and sends no telemetry. Documents are never uploaded by Quillora; remote sharing features are not included in the desktop application. Document names, file paths and processing history are not persisted. Legacy SQLite databases and sidecars are purged at startup where the operating system permits, and application log files are disabled and legacy logs purged. Quillora does not maintain a persistent document database or recent-file history. Generated files are written only to the destination you choose (the default output folder is Documents\\Quillora Output). Temporary processing files are cleaned up after operations, and the self-repair tool only cleans Quillora's own temporary directory. Windows, antivirus, backup software and other programs may independently index or copy files; keep sensitive documents in folders controlled by you.

## OCR dependency

The lightweight PySide6-Essentials package supplies the Qt Widgets runtime without installing the optional Qt WebEngine stack. This reduces first-install download size. The portable release includes Tesseract and English language data. Source developers may install Tesseract separately for local development. OCR output should always be reviewed against the source scan.

## Third-party licensing checkpoint

PyMuPDF is offered under AGPLv3 or a commercial licence, and community PySide6 uses LGPLv3/GPLv3 or commercial terms. Review docs/THIRD_PARTY_NOTICES.md before distributing binaries, especially if Quillora will be proprietary or commercially distributed. Tesseract OCR uses Apache 2.0. A public repository does not by itself resolve dependency redistribution obligations.

## Reliability

No application can honestly be guaranteed crash-proof. Quillora uses background jobs, validation, atomic output writes, non-persistent diagnostics, self-repair and regression tests. GitHub Actions tests Python 3.11 and 3.12 on Windows and attempts a packaged build. A final manual smoke test on your own Windows computer is still required.

## Feature roadmap

Quillora includes certificate signing and signature inspection, JSON-driven advanced form authoring, improved searchable-text replacement, per-placement image replacement, two-engine best-effort PDF recovery and smart compression. These are not a claim of pixel-perfect editing or automatic PDF/UA compliance: complex font shaping, line flow and exact layout may change; image replacement modifies only the output copy; PDF/UA preflight now checks table structure, figure alternatives and form labels, but semantic tagging, header associations and reading order still need human review. PDF/A conversion remains limited to PDF/A-1b/2b/3b; veraPDF validation covers additional profiles but validation is not conversion. The portable release bundles Ghostscript, its ICC profile, veraPDF, Java, LibreOffice and Tesseract. PDF-to-DOCX is a reconstruction, not a fidelity-guaranteed round trip. See the feature matrix.


## Optional extended PDF/A and PDF/UA-1 engine

Python 3.12+ source environments can install the free MPL-2.0-or-later `pdftopdfa` engine to enable PDF/A-2a/2u/3a/3u and PDF/UA-1 dual output. It is optional because its dependency footprint is substantially larger than the base editor and it is not compatible with the Python 3.11 source environment.

Run in PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\install_extended_standards.ps1
```

Restart Quillora after installation. The engine submits candidates to veraPDF and withholds rejected candidates. Automated tagging still requires author review. PDF/A-4 and PDF/UA-2 are not offered. Details: [docs/EXTENDED_STANDARDS_ENGINE.md](docs/EXTENDED_STANDARDS_ENGINE.md).
