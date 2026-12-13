$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\python.exe"
if (!(Test-Path $python)) { throw "Quillora virtual environment not found. Run setup.bat first." }
$version = & $python -c "import sys; print('%d.%d' % sys.version_info[:2])"
if ($LASTEXITCODE -ne 0 -or [version]$version -lt [version]"3.12") {
    throw "The optional PDF/A A/U and PDF/UA engine requires Python 3.12 or newer. Existing Quillora environment: $version"
}
& $python -m pip install --disable-pip-version-check -r (Join-Path $root "requirements-extended-standards.txt")
if ($LASTEXITCODE -ne 0) { throw "Extended standards engine installation failed." }
& $python -c "import pdftopdfa; print('pdftopdfa', pdftopdfa.__version__)"
if ($LASTEXITCODE -ne 0) { throw "Extended standards engine import check failed." }
Write-Host "Extended PDF/A and PDF/UA-1 engine installed. Restart Quillora."
