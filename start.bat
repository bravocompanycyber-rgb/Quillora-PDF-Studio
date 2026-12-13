@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title Quillora PDF Studio - Bravo Company

echo.
echo  QUILLORA PDF STUDIO
echo  BRAVO COMPANY
echo  --------------------------------------------

where py >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python Launcher was not found.
    echo Install 64-bit Python 3.11 or 3.12 and enable the Python Launcher.
    echo Then run this file again.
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
    echo [SETUP] Creating isolated Python environment...
    py -3.12 -m venv .venv 2>nul
    if errorlevel 1 py -3.11 -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Could not create the environment. Install Python 3.11 or 3.12.
        pause
        exit /b 1
    )
)

echo [SETUP] Checking required libraries...
".venv\Scripts\python.exe" -c "import fitz, PIL, pytesseract, qtawesome, docx, requests, keyring, pyhanko; from PySide6.QtWidgets import QApplication" >nul 2>nul
if errorlevel 1 (
    echo [SETUP] Installing missing runtime libraries...
    ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --upgrade pip
    if errorlevel 1 goto install_error
    ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
    if errorlevel 1 goto install_error
)

echo.
echo [CHECK] Checking optional OCR engine...
where tesseract >nul 2>nul
if errorlevel 1 (
    echo [NOTICE] Tesseract was not detected. PDF viewing and editing remain available.
    echo          Install Tesseract separately to enable OCR.
) else (
    tesseract --version
)

echo.
echo [LAUNCH] Starting Quillora PDF Studio...
".venv\Scripts\python.exe" main.py
if errorlevel 1 (
    echo.
    echo Quillora closed with an error. Check logs\quillora.log for details.
    pause
)
exit /b 0

:install_error
echo.
echo [ERROR] Dependency installation failed.
echo Check your internet connection, Python installation and requirements.txt.
pause
exit /b 1
