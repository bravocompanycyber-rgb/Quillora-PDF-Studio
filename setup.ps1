# Quillora PDF Studio PowerShell setup entry point.
# setup.bat is the single source of truth for dependency installation.
$ErrorActionPreference = "Stop"
$Batch = Join-Path $PSScriptRoot "setup.bat"
if (!(Test-Path -LiteralPath $Batch)) { throw "setup.bat was not found. Re-download the complete project." }
& $Batch
if ($LASTEXITCODE -ne 0) { throw "Quillora setup failed with exit code $LASTEXITCODE." }
Write-Host "Quillora PDF Studio setup completed." -ForegroundColor Green
