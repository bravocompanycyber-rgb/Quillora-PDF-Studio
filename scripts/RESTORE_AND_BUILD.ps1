# Restore Quillora to a working tree and rebuild the Windows app.
$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot\..

Write-Host "Restoring critical files from origin/main..."
git fetch origin
git checkout origin/main -- ui/main_window.py main.py Quillora.spec
git pull origin main

if (-not (Test-Path "ui\main_window.py")) {
  throw "ui/main_window.py is still missing after restore."
}

Write-Host "Checking Python can import the UI module..."
if (-not (Test-Path ".venv\Scripts\python.exe")) {
  py -3.12 -m venv .venv
}
.\.venv\Scripts\Activate.ps1
python -c "from ui.main_window import MainWindow; print('UI import OK')"

Write-Host "Building with PyInstaller..."
python -m PyInstaller --clean --noconfirm Quillora.spec

$exe = ".\dist\Quillora PDF Studio\Quillora PDF Studio.exe"
if (-not (Test-Path $exe)) {
  throw "Build finished but EXE was not found."
}
Write-Host "SUCCESS: $exe"
Write-Host "Launch with:"
Write-Host "  & '$exe'"
