$ErrorActionPreference = "Stop"

# FynePDF's standalone converter is MIT-licensed, has no trial mode or export
# watermark, and is shipped with its runtime libraries and font notices.
# This script runs during the Windows packaging build, not on end-user machines.
$tag = "v0.1.2"
$releaseApi = "https://api.github.com/repos/fynepdf/fynepdf-pdfa/releases/tags/$tag"
$headers = @{ "Accept" = "application/vnd.github+json"; "User-Agent" = "Quillora-PDF-Studio-build" }
$release = Invoke-RestMethod -Uri $releaseApi -Headers $headers
$archiveAsset = $release.assets | Where-Object {
    $_.name -match '(?i)(win32|windows).*x64.*\.zip$'
} | Select-Object -First 1
$checksumsAsset = $release.assets | Where-Object {
    $_.name -match '(?i)^SHA256SUMS$'
} | Select-Object -First 1

if (!$archiveAsset) {
    throw "FynePDF $tag has no Windows x64 release archive. Refusing to guess a download URL."
}
if (!$checksumsAsset) {
    throw "FynePDF $tag has no SHA256SUMS release asset. Refusing an unverified binary download."
}

$root = $env:GITHUB_WORKSPACE
if (!$root) { $root = Split-Path -Parent $PSScriptRoot }
$vendor = Join-Path $root "vendor"
$work = Join-Path ([System.IO.Path]::GetTempPath()) ("quillora-fynepdf-" + [guid]::NewGuid())
New-Item -ItemType Directory -Force -Path $work | Out-Null
try {
    $archive = Join-Path $work $archiveAsset.name
    $checksums = Join-Path $work "SHA256SUMS"
    Invoke-WebRequest -Uri $archiveAsset.browser_download_url -OutFile $archive -Headers $headers
    Invoke-WebRequest -Uri $checksumsAsset.browser_download_url -OutFile $checksums -Headers $headers

    $checksumLine = Get-Content $checksums | Where-Object {
        $_ -match ([regex]::Escape($archiveAsset.name) + '$')
    } | Select-Object -First 1
    if (!$checksumLine -or $checksumLine -notmatch '^\s*([a-fA-F0-9]{64})\s+') {
        throw "No SHA-256 checksum entry found for $($archiveAsset.name)."
    }
    $expected = $Matches[1].ToLowerInvariant()
    $actual = (Get-FileHash -Path $archive -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actual -ne $expected) {
        throw "FynePDF archive SHA-256 mismatch. Download rejected."
    }

    $extract = Join-Path $work "extract"
    Expand-Archive -Path $archive -DestinationPath $extract -Force
    $exe = Get-ChildItem $extract -Recurse -File | Where-Object {
        $_.Name -match '^fynepdf-pdfa(\.exe)?$'
    } | Select-Object -First 1
    if (!$exe) { throw "FynePDF archive did not contain its expected CLI executable." }

    $target = Join-Path $vendor "fynepdf-pdfa"
    if (Test-Path $target) { Remove-Item $target -Recurse -Force }
    New-Item -ItemType Directory -Force -Path $target | Out-Null
    Copy-Item (Join-Path $exe.Directory.FullName "*") $target -Recurse -Force
    $installedExe = Join-Path $target $exe.Name
    if (!(Test-Path $installedExe)) { throw "FynePDF executable was not copied into vendor." }

    $version = [ordered]@{
        name = "fynepdf-pdfa"
        version = $tag
        license = "MIT"
        source = "https://github.com/fynepdf/fynepdf-pdfa"
        archive = $archiveAsset.name
        sha256 = $actual
        capabilities = @("PDF/A-1b", "PDF/A-2b", "PDF/A-3b")
        limitations = @("No PDF/A-a or PDF/A-u conversion", "No PDF/A-4 conversion")
    } | ConvertTo-Json -Depth 5
    Set-Content -Path (Join-Path $target "quillora-engine.json") -Value $version -Encoding UTF8

    & $installedExe --help | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "Bundled FynePDF CLI failed its startup check." }
    Write-Host "Free MIT-licensed FynePDF converter installed and verified in vendor/fynepdf-pdfa."
}
finally {
    Remove-Item $work -Recurse -Force -ErrorAction SilentlyContinue
}
