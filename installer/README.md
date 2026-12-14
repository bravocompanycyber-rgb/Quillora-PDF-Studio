# Windows installer (Inno Setup 6)

## Prerequisites

1. Build the self-contained app first (GitHub Actions artifact or local):

```powershell
python -m pip install -r requirements-dev.txt
./scripts/prepare_portable_tools.ps1
python -m PyInstaller --clean --noconfirm Quillora.spec
```

2. Confirm this file exists:

`dist\\Quillora PDF Studio\\Quillora PDF Studio.exe`

## Compile the installer

With Inno Setup 6 installed (e.g. `C:\\Users\\bntcl\\AppData\\Local\\Programs\\Inno Setup 6`):

```powershell
& "$env:LOCALAPPDATA\\Programs\\Inno Setup 6\\ISCC.exe" installer\\quillora.iss
```

Output:

`dist\\installer\\Quillora-PDF-Studio-Setup-1.1.0.exe`

The installer installs under `%LOCALAPPDATA%\\Programs\\Quillora PDF Studio` (no admin required) and does not require a system Python, Java, Ghostscript, Tesseract, or LibreOffice install.
