# QUILLORA PDF STUDIO

**Bravo Company | Local-first PDF productivity for Windows**

Quillora PDF Studio is a Windows desktop application for viewing, organizing, converting, OCR-processing and protecting PDF documents. The 1.1 development line adds a modern workspace, background processing, safer output handling, first-run setup and automated Windows CI.

## Requirements

- Windows 10 or Windows 11, 64-bit
- Python 3.11 or 3.12, 64-bit, with the Python Launcher
- Internet connection for first-time package installation
- Tesseract OCR for OCR features (optional native dependency, installed separately)

## Install on a new computer

1. Install 64-bit Python 3.11 or 3.12 from https://www.python.org/downloads/windows/. Enable the Python Launcher.
2. Download or clone this repository.
3. Double-click setup.bat once. It creates a local virtual environment, installs runtime packages and verifies required imports.
4. Double-click start.bat whenever you want to launch Quillora.

The runtime package list is in requirements.txt. Test and build tools are in requirements-dev.txt and are only needed by developers. Tesseract is a separate Windows application and is not installed by pip.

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
- Smart lossless structural compression plus optional lossy embedded-image downsampling/recompression with measured size-change reports
- Document health inspection, best-effort repair, selectable-text comparison and rendered visual comparison with difference images
- Basic searchable-text replacement, AcroForm text/checkbox/choice field creation and existing form filling
- AES-256 password-protected PDF output
- Local Tesseract image OCR and searchable-PDF creation
- Background task execution for document rendering and processing
- Safe output replacement, input validation and rotating logs
- Drag-and-drop PDF opening, page thumbnails, page reordering and recent files
- In-app Help & FAQ and Font Awesome vector icons

See docs/FEATURE_MATRIX.md for implemented/planned feature boundaries and docs/FAQ.md for troubleshooting.

## Data and privacy

Quillora processes documents locally. User data, database and logs are stored under %LOCALAPPDATA%\Bravo Company\Quillora PDF Studio. The default output folder is Documents\Quillora Output. Do not commit private documents, passwords, databases or logs.

## OCR dependency

The lightweight PySide6-Essentials package supplies the Qt Widgets runtime without installing the optional Qt WebEngine stack. This reduces first-install download size. The Python package pytesseract calls the separate Tesseract OCR executable. Install Tesseract for Windows and the desired language data. Restart Quillora after installing it. OCR output should always be reviewed against the source scan.

## Third-party licensing checkpoint

PyMuPDF is offered under AGPLv3 or a commercial licence, and community PySide6 uses LGPLv3/GPLv3 or commercial terms. Review docs/THIRD_PARTY_NOTICES.md before distributing binaries, especially if Quillora will be proprietary or commercially distributed. Tesseract OCR uses Apache 2.0. A public repository does not by itself resolve dependency redistribution obligations.

## Reliability

No application can honestly be guaranteed crash-proof. Quillora uses background jobs, validation, atomic output writes, rotating logs and regression tests. GitHub Actions tests Python 3.11 and 3.12 on Windows and attempts a packaged build. A final manual smoke test on your own Windows computer is still required.

## Feature roadmap

Full layout-preserving text/image editing, advanced form design and scripting, certificate-backed digital signatures, PDF/A and PDF/UA conversion and conformance validation, accessibility remediation, Office round-trip conversion and cloud collaboration are not represented as complete until implemented and validated. Current searchable-text replacement is a basic redaction-and-insertion workflow, not in-place typography editing; current comparison checks selectable text only. See the feature matrix.
