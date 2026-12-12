# QUILLORA PDF STUDIO

**Bravo Company | Local-first document productivity for Windows**

Quillora PDF Studio is a Windows desktop application for PDF viewing, document processing and local OCR. The 1.1 development line focuses on safe file handling, predictable failures, background processing and automated regression coverage.

## Platform

- Windows 10 / Windows 11
- Python 3.10+ (Python 3.11 or 3.12 recommended)
- PySide6 desktop interface
- PyMuPDF PDF processing
- Pillow image handling
- Tesseract OCR (optional, installed separately)
- SQLite local application history

## Development setup

From the project directory in PowerShell:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -r requirements-dev.txt
```

## Run

```powershell
.venv\Scripts\python.exe main.py
```

## Test

```powershell
.venv\Scripts\python.exe -m pytest tests -v
```

## Build

```powershell
.venv\Scripts\pyinstaller.exe Quillora.spec
```

The packaged application is produced under `dist\`. Test the packaged build on a clean Windows machine before distribution.

## Current engine capabilities

- PDF page count, text extraction and page rendering
- PDF merge, split, rotate and reorder
- Page deletion with safeguards against deleting every page
- PDF-to-image and image-to-PDF conversion
- Structural PDF compression
- AES-256 PDF password protection
- Tesseract image OCR and searchable-PDF generation
- Atomic output replacement for core PDF/OCR operations
- Input validation and background task infrastructure

## OCR dependency

OCR requires a local Tesseract installation and the language data files for the selected language. Quillora does not upload documents to a cloud OCR service. The executable build must be tested with the intended Tesseract deployment strategy before release.

## Reliability design

- Generated files are written to a temporary file beside the destination and moved into place only after successful completion.
- Existing source documents are not modified by normal transformation operations.
- Invalid inputs and unsupported options fail with explicit errors.
- Long-running work has a reusable Qt worker infrastructure.
- Automated tests cover key file-safety and PDF-engine behavior.

No desktop application can honestly be guaranteed crash-proof. Quillora's release process should include automated tests, clean-install checks, large-document tests, malformed-file tests and packaged-build verification.

## Local data

- SQLite database: `data/quillora.db`
- Logs: `logs/quillora.log`
- Generated output: `output/\`

Keep user documents, passwords, database files, logs and temporary processing files out of source control.

## Release discipline

The 1.1 work is developed on `development/quillora-1.1-stability`. Merge into `main` only after the full test suite and Windows packaged-build checks pass.
