# Quillora PDF Studio — finish restore, commit, merge to main
# Run in PowerShell from a folder that contains the downloaded fix files
# OR place quillora-fixes.zip next to this script.
#
# Requires: git, and push access to your repo.

$ErrorActionPreference = "Stop"
$RepoUrl = "https://github.com/bravocompanycyber-rgb/Quillora-PDF-Studio.git"
$WorkDir = Join-Path $env:TEMP "quillora-finish-$(Get-Date -Format yyyyMMddHHmmss)"
$Branch = "fix/responsive-scrollable-ui"

Write-Host "Cloning $Branch ..." -ForegroundColor Cyan
git clone --branch $Branch $RepoUrl $WorkDir
Set-Location $WorkDir

# Locate fix files: same folder as this script, or extracted zip
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$FixRoot = $null
if (Test-Path (Join-Path $ScriptDir "quillora-fixes\core\smart_tools.py")) {
    $FixRoot = Join-Path $ScriptDir "quillora-fixes"
} elseif (Test-Path (Join-Path $ScriptDir "smart_tools.py")) {
    # Loose files from earlier download
    New-Item -ItemType Directory -Force -Path (Join-Path $ScriptDir "_fixes\core"), (Join-Path $ScriptDir "_fixes\tests"), (Join-Path $ScriptDir "_fixes\ui") | Out-Null
    Copy-Item (Join-Path $ScriptDir "smart_tools.py") (Join-Path $ScriptDir "_fixes\core\") -ErrorAction SilentlyContinue
    Copy-Item (Join-Path $ScriptDir "form_builder.py") (Join-Path $ScriptDir "_fixes\core\") -ErrorAction SilentlyContinue
    Copy-Item (Join-Path $ScriptDir "test_smart_tools.py") (Join-Path $ScriptDir "_fixes\tests\") -ErrorAction SilentlyContinue
    Copy-Item (Join-Path $ScriptDir "test_form_builder.py") (Join-Path $ScriptDir "_fixes\tests\") -ErrorAction SilentlyContinue
    $FixRoot = Join-Path $ScriptDir "_fixes"
} elseif (Test-Path (Join-Path $ScriptDir "quillora-fixes.zip")) {
    Expand-Archive (Join-Path $ScriptDir "quillora-fixes.zip") -DestinationPath $ScriptDir -Force
    $FixRoot = Join-Path $ScriptDir "quillora-fixes"
}

if (-not $FixRoot) {
    throw "Could not find fix files. Put quillora-fixes.zip or the .py files next to this script."
}

Write-Host "Applying fixes from $FixRoot ..." -ForegroundColor Cyan
Copy-Item (Join-Path $FixRoot "core\smart_tools.py") "core\smart_tools.py" -Force
Copy-Item (Join-Path $FixRoot "core\form_builder.py") "core\form_builder.py" -Force
Copy-Item (Join-Path $FixRoot "tests\test_smart_tools.py") "tests\test_smart_tools.py" -Force
Copy-Item (Join-Path $FixRoot "tests\test_form_builder.py") "tests\test_form_builder.py" -Force
if (Test-Path (Join-Path $FixRoot "ui\main_window.py")) {
    Copy-Item (Join-Path $FixRoot "ui\main_window.py") "ui\main_window.py" -Force
}
if (Test-Path (Join-Path $FixRoot "installer")) {
    New-Item -ItemType Directory -Force -Path "installer" | Out-Null
    Copy-Item (Join-Path $FixRoot "installer\*") "installer\" -Force
}

# Sanity: files must not be empty
foreach ($f in @("core\smart_tools.py", "tests\test_smart_tools.py", "ui\main_window.py")) {
    $len = (Get-Item $f).Length
    if ($len -lt 1000) { throw "$f is too small ($len bytes) — restore failed." }
    Write-Host "  OK $f ($len bytes)"
}

Write-Host "Running form tests ..." -ForegroundColor Cyan
python -m pip install -q -r requirements-dev.txt
python -m pytest tests/test_form_builder.py tests/test_smart_tools.py::test_text_form_fill_enforces_field_maximum_length -q
if ($LASTEXITCODE -ne 0) { throw "Tests failed — not committing." }

git add core/smart_tools.py core/form_builder.py tests/test_smart_tools.py tests/test_form_builder.py ui/main_window.py installer
git status
git commit -m @"
Restore form engines, fix UI text clipping, Inno Setup installer

- Radio groups set parent /V and kid /AS (exactly one selected)
- Text fill enforces MaxLen from parent field dictionary
- Sidebar/brand/page titles no longer crop
- installer/quillora.iss for Inno Setup 6 customer builds
"@

git push origin $Branch

Write-Host "Merging into main ..." -ForegroundColor Cyan
git fetch origin main
git checkout main
git pull origin main
git merge --no-ff $Branch -m "Merge $Branch: form fixes, UI text fit, Inno installer"
git push origin main

Write-Host ""
Write-Host "Done. main is updated." -ForegroundColor Green
Write-Host "Next: open the GitHub Actions run and download the Windows artifact,"
Write-Host "then compile the installer:"
Write-Host '  & "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe" installer\quillora.iss'
Write-Host "Working copy: $WorkDir"
