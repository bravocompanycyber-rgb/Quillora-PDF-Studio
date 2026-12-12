# QUILLORA PDF STUDIO

Bravo Company desktop PDF and OCR application.

Version: 1.0.0

## Technology

- Python
- PySide6
- PyMuPDF
- Tesseract OCR
- Pillow
- SQLite
- PyInstaller

## Requirements

Windows 10 or Windows 11.
Python 3.10 or newer.

Python 3.11 or 3.12 recommended.

## Launch

.venv\Scripts\python.exe main.py

## Tests

.venv\Scripts\python.exe -m pytest tests -v

## Build

.venv\Scripts\pyinstaller.exe Quillora.spec

## OCR

Install Tesseract OCR separately.
The OCR engine uses the local Tesseract executable.

## Data

Database: data/quillora.db
Logs: logs/quillora.log
Output: output/

Document processing is local.