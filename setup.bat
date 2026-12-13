@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title Quillora PDF Studio - First Time Setup

echo.
echo  QUILLORA PDF STUDIO
echo  BRAVO COMPANY
echo  --------------------------------------------
echo  Installing only the application runtime.
echo  Developer and test packages are not required.
echo.

where py >nul 2>nul
if errorlevel 1 (
  echo Python 3.11 or 3.12 64-bit is required.
  echo Install Python from https://www.python.org/downloads/windows/
  echo Enable the Python Launcher during installation.
  pause
  exit /b 1
)

if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -c "import sys; raise SystemExit(0 if sys.version_info[:2] in ((3,11),(3,12)) else 1)"
  if errorlevel 1 (
    echo [SETUP] Existing environment uses an unsupported Python version.
    echo [SETUP] Rebuilding it with supported Python 3.12 or 3.11...
    rmdir /s /q ".venv"
  )
)

if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv 2>nul
  if errorlevel 1 py -3.11 -m venv .venv
  if errorlevel 1 (
    echo Failed to create the virtual environment.
    pause
    exit /b 1
  )
)

".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --upgrade pip
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto failed

".venv\Scripts\python.exe" -c "import fitz, PIL, pytesseract, qtawesome, docx, requests, keyring, pyhanko; from PySide6.QtWidgets import QApplication; print('Runtime libraries verified.')"
if errorlevel 1 goto failed

echo.
echo Setup completed successfully.
echo Optional: install Tesseract for OCR and LibreOffice for Office conversion.
echo Ghostscript, an ICC profile and veraPDF are needed for PDF/A workflows.
echo An HTTPS WebDAV account is needed for remote sharing.
echo Use start.bat to launch Quillora.
pause
exit /b 0

:failed
echo.
echo Setup failed. Review the error above and check your internet connection.
pause
exit /b 1
