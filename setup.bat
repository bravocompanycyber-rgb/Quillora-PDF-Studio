@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title Quillora PDF Studio - First Time Setup

where py >nul 2>nul
if errorlevel 1 (
  echo Python 3.11 or 3.12 64-bit is required.
  echo Install Python from https://www.python.org/downloads/windows/
  echo Ensure the Python Launcher is selected during installation.
  pause
  exit /b 1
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

".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install -r requirements-dev.txt
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pytest tests -v
if errorlevel 1 goto failed

echo.
echo Setup and tests completed successfully.
echo Use start.bat to launch Quillora.
pause
exit /b 0

:failed
echo Setup failed. Review the error above before continuing.
pause
exit /b 1
