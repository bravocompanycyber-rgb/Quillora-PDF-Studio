# Portable Windows dependency inventory

The intended user experience is one Quillora installer. Users should not need to install Python, Java, Ghostscript, OCR or Office conversion tools separately.

## Runtime and Python packages

| Component | Role | Packaging path/status |
|---|---|---|
| CPython 3.11/3.12 x64 | Application runtime | PyInstaller build; CI matrix |
| PySide6 / Qt runtime plugins | Desktop UI | PyInstaller collected binaries/data; verify on clean Windows |
| PyMuPDF / MuPDF | PDF parsing, rendering, editing | Python dependency; licensing gate applies |
| Pillow | Image conversion | Python dependency |
| pytesseract | OCR bridge | Python dependency; requires native Tesseract |
| pyHanko | Certificate signatures | Python dependency |
| python-docx | DOCX reconstruction | Python dependency |
| qtawesome / Markdown | UI icons and help rendering | Python dependencies |

## Native components intended for the portable vendor directory

| Component | Expected location | Role | Current pipeline |
|---|---|---|---|
| Tesseract | vendor/tesseract/tesseract.exe + tessdata/eng.traineddata | OCR | Downloaded/copied and smoke-tested |
| Ghostscript | vendor/ghostscript/bin/gswin64c.exe | PDF rewrite and fallback PDF/A-1b/2b/3b conversion | Downloaded/copied and smoke-tested |
| ICC profile | vendor/ghostscript/iccprofiles/default_rgb.icc | PDF/A output intent | Copied and presence-checked |
| Temurin JRE 21 | vendor/java/bin/java.exe | Runs veraPDF | Downloaded directly from Adoptium |
| veraPDF CLI | vendor/verapdf/**/verapdf.bat (resolved recursively) | Independent PDF/A and PDF/UA validation | Installed and smoke-tested |
| FynePDF CLI | vendor/fynepdf-pdfa/fynepdf-pdfa.exe | Preferred MIT-licensed PDF/A-1b/2b/3b conversion; preserves document objects | Downloaded from pinned release, SHA-256 verified and smoke-tested |
| LibreOffice | vendor/libreoffice/program/soffice.exe | Office conversion and tagged PDF export | Downloaded/copied and smoke-tested |

The veraPDF installer may choose a nested installation folder. The build script accepts the official installer batch filename variants or falls back to the installer JAR, runs an unattended CLI-only installation, and verifies the resulting CLI. The runtime resolver searches below vendor/verapdf and selects the shallowest matching CLI. FynePDF is preferred for PDF/A conversion; Ghostscript remains a fallback. FynePDF supports only PDF/A-1b, 2b and 3b. Neither engine is advertised as converting PDF/A-a/u or PDF/A-4.

## Components not currently bundled as independent tools

- qpdf: not currently part of the bundle contract or repair pipeline. Add only if a concrete feature uses it and its redistribution terms are reviewed.
- Poppler/PDFium: not currently required by the primary PyMuPDF rendering pipeline.
- OpenSSL: cryptographic libraries required by Python/pyHanko are collected through the Python dependency build; do not add a second independent executable without a use case.
- Hunspell/Noto fonts: not currently required runtime dependencies; Windows font fallback and application font rendering need separate multilingual testing.
- Additional Tesseract language packs: only English is currently verified by the build script. Additional languages must be included explicitly and tested.

## Critical packaging checks

1. Confirm the veraPDF CLI install destination exactly matches the resolver path, or change the resolver to discover the actual CLI path reliably.
2. Confirm LibreOffice URE DLLs and runtime dependencies work when launched from an isolated profile with no system installation.
3. Confirm Ghostscript resource and ICC paths work after PyInstaller collection.
4. Confirm Qt platform plugins and PyMuPDF native modules load on a clean Windows machine.
5. Confirm Tesseract language data is complete and TESSDATA_PREFIX points at the correct directory.
6. Verify all native versions, SHA-256 checksums and licenses; pin immutable release artifacts rather than relying on moving latest URLs.
7. Keep all runtime tools offline after installation. Build-time downloads must not become runtime network dependencies.
8. Ensure installer and self-check never modify global PATH, JAVA_HOME, registry settings or user-installed software.
