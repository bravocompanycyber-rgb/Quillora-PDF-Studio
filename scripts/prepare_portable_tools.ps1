$ErrorActionPreference = "Stop"

$root = $env:GITHUB_WORKSPACE
$vendor = Join-Path $root "vendor"
New-Item -ItemType Directory -Force -Path $vendor | Out-Null

# Build-time downloads only. The installed folders are copied into the portable
# application; the end user's Windows installation is not modified.
choco install tesseract --version=5.5.3.20260724 -y --no-progress
choco install ghostscript --version=10.7.1 -y --no-progress
choco install libreoffice-fresh --version=26.2.3 -y --no-progress

$tesseractSource = Join-Path $env:ProgramFiles "Tesseract-OCR"
if (!(Test-Path (Join-Path $tesseractSource "tesseract.exe"))) {
    throw "Tesseract installation was not found at $tesseractSource"
}
Copy-Item $tesseractSource (Join-Path $vendor "tesseract") -Recurse -Force

$gsRoot = Join-Path $env:ProgramFiles "gs"
$gsInstall = Get-ChildItem $gsRoot -Directory | Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (!$gsInstall) { throw "Ghostscript installation directory was not found." }
Copy-Item $gsInstall.FullName (Join-Path $vendor "ghostscript") -Recurse -Force
$iccSource = Get-ChildItem $gsInstall.FullName -Recurse -Filter "default_rgb.icc" | Select-Object -First 1
if (!$iccSource) { throw "Ghostscript default sRGB ICC profile was not found." }
$iccTarget = Join-Path $vendor "ghostscript\iccprofiles"
New-Item -ItemType Directory -Force -Path $iccTarget | Out-Null
Copy-Item $iccSource.FullName (Join-Path $iccTarget "default_rgb.icc") -Force

$officeSource = Join-Path $env:ProgramFiles "LibreOffice"
if (!(Test-Path (Join-Path $officeSource "program\soffice.exe"))) {
    throw "LibreOffice installation was not found at $officeSource"
}
Copy-Item $officeSource (Join-Path $vendor "libreoffice") -Recurse -Force

# Download the portable Temurin JRE directly instead of relying on a
# Chocolatey package/version pin that can disappear from the community feed.
$javaZip = Join-Path $env:RUNNER_TEMP "temurin-21-jre.zip"
$javaExtract = Join-Path $env:RUNNER_TEMP "temurin-21-jre"
$javaTarget = Join-Path $vendor "java"
Invoke-WebRequest -Uri "https://api.adoptium.net/v3/binary/latest/21/ga/windows/x64/jre/hotspot/normal/eclipse" -OutFile $javaZip
Expand-Archive -Path $javaZip -DestinationPath $javaExtract -Force
$jreRoot = Get-ChildItem $javaExtract -Directory | Select-Object -First 1
if (!$jreRoot -or !(Test-Path (Join-Path $jreRoot.FullName "bin\java.exe"))) {
    throw "The downloaded Temurin 21 JRE archive did not contain bin\java.exe."
}
Copy-Item $jreRoot.FullName $javaTarget -Recurse -Force

$javaBin = Join-Path $vendor "java\bin"
$env:JAVA_HOME = $javaTarget
$env:PATH = "$javaBin;$env:PATH"

# Install veraPDF unattended into the vendor folder, selecting the CLI only.
$veraZip = Join-Path $env:RUNNER_TEMP "verapdf-installer.zip"
$veraExtract = Join-Path $env:RUNNER_TEMP "verapdf-installer"
Invoke-WebRequest -Uri "https://software.verapdf.org/releases/1.30/verapdf-greenfield-1.30.2-installer.zip" -OutFile $veraZip
Expand-Archive -Path $veraZip -DestinationPath $veraExtract -Force
$installer = Get-ChildItem $veraExtract -Recurse -File | Where-Object {
    $_.Name -match '^(vera|verapdf)-install\.bat$'
} | Select-Object -First 1
$installerJar = $null
if (!$installer) {
    $installerJar = Get-ChildItem $veraExtract -Recurse -File -Filter "verapdf-izpack-installer-*.jar" | Select-Object -First 1
    if (!$installerJar) { throw "veraPDF installer batch file and installer JAR were not found in the downloaded package." }
}

$veraTarget = Join-Path $vendor "verapdf"
$escapedTarget = [System.Security.SecurityElement]::Escape($veraTarget)
$xml = @"
<AutomatedInstallation langpack="eng">
  <com.izforge.izpack.panels.htmlhello.HTMLHelloPanel id="welcome"/>
  <com.izforge.izpack.panels.target.TargetPanel id="install_dir">
    <installpath>$escapedTarget</installpath>
  </com.izforge.izpack.panels.target.TargetPanel>
  <com.izforge.izpack.panels.packs.PacksPanel id="sdk_pack_select">
    <pack index="0" name="veraPDF GUI" selected="false"/>
    <pack index="1" name="veraPDF CLI" selected="true"/>
    <pack index="2" name="veraPDF Documentation" selected="false"/>
    <pack index="3" name="veraPDF Sample Plugins" selected="false"/>
  </com.izforge.izpack.panels.packs.PacksPanel>
  <com.izforge.izpack.panels.install.InstallPanel id="install"/>
  <com.izforge.izpack.panels.finish.FinishPanel id="finish"/>
</AutomatedInstallation>
"@
$xmlPath = Join-Path $env:RUNNER_TEMP "verapdf-auto-install.xml"
Set-Content -Path $xmlPath -Value $xml -Encoding UTF8
if ($installer) {
    & $installer.FullName $xmlPath
} else {
    & (Join-Path $vendor "java\bin\java.exe") -jar $installerJar.FullName $xmlPath
}
if ($LASTEXITCODE -ne 0) { throw "veraPDF unattended installation failed with exit code $LASTEXITCODE" }

$veraCli = Get-ChildItem $veraTarget -Recurse -Filter "verapdf.bat" | Select-Object -First 1
if (!$veraCli) { throw "veraPDF CLI was not installed." }
& $veraCli.FullName --version
if ($LASTEXITCODE -ne 0) { throw "Bundled veraPDF CLI could not start." }

# Configure the copied tools exactly as the portable application will.
$env:JAVA_HOME = Join-Path $vendor "java"
$env:TESSDATA_PREFIX = Join-Path $vendor "tesseract\tessdata"
$gsRootBundled = Join-Path $vendor "ghostscript"
$env:GS_LIB = @(
    (Join-Path $gsRootBundled "lib"),
    (Join-Path $gsRootBundled "Resource\Init"),
    (Join-Path $gsRootBundled "Resource\Font"),
    (Join-Path $gsRootBundled "Resource\ColorSpace")
) -join ";"
$toolPaths = @(
    (Join-Path $vendor "tesseract"),
    (Join-Path $vendor "ghostscript\bin"),
    (Join-Path $vendor "libreoffice\program"),
    (Join-Path $vendor "libreoffice\URE\bin"),
    (Join-Path $vendor "libreoffice\URE\lib"),
    (Join-Path $vendor "java\bin"),
    (Join-Path $vendor "java\bin\server"),
    $veraCli.DirectoryName
)
$env:PATH = (($toolPaths -join ";") + ";" + $env:PATH)

# Confirm every bundled executable and profile before packaging.
$required = @(
    (Join-Path $vendor "tesseract\tesseract.exe"),
    (Join-Path $vendor "libreoffice\program\soffice.exe"),
    (Join-Path $vendor "ghostscript\bin\gswin64c.exe"),
    (Join-Path $vendor "ghostscript\iccprofiles\default_rgb.icc"),
    $veraCli.FullName,
    (Join-Path $vendor "java\bin\java.exe")
)
foreach ($path in $required) {
    if (!(Test-Path $path)) { throw "Required bundled tool is missing: $path" }
}

& (Join-Path $vendor "tesseract\tesseract.exe") --version
if ($LASTEXITCODE -ne 0) { throw "Bundled Tesseract failed its startup check." }
$langs = & (Join-Path $vendor "tesseract\tesseract.exe") --list-langs 2>&1
if ($LASTEXITCODE -ne 0 -or ($langs -notmatch "(?m)^eng$")) {
    throw "Bundled Tesseract English language data is unavailable."
}
& (Join-Path $vendor "ghostscript\bin\gswin64c.exe") --version
if ($LASTEXITCODE -ne 0) { throw "Bundled Ghostscript failed its startup check." }
& (Join-Path $vendor "libreoffice\program\soffice.exe") --version
if ($LASTEXITCODE -ne 0) { throw "Bundled LibreOffice failed its startup check." }
& (Join-Path $vendor "java\bin\java.exe") -version
if ($LASTEXITCODE -ne 0) { throw "Bundled Java failed its startup check." }
& $veraCli.FullName --version
if ($LASTEXITCODE -ne 0) { throw "Bundled veraPDF failed its startup check." }

# Add the free, MIT-licensed PDF/A converter. No trial binaries or watermarks.
& (Join-Path $PSScriptRoot "install_free_pdf_engines.ps1")

Write-Host "Portable native tools prepared successfully."

} | Select-Object -First 1
if (!$installer) {
    $installerJar = Get-ChildItem $veraExtract -Recurse -File -Filter "verapdf-izpack-installer-*.jar" | Select-Object -First 1
    if (!$installerJar) { throw "veraPDF installer batch file and installer JAR were not found in the downloaded package." }
}

$veraTarget = Join-Path $vendor "verapdf"
$escapedTarget = [System.Security.SecurityElement]::Escape($veraTarget)
$xml = @"
<AutomatedInstallation langpack="eng">
  <com.izforge.izpack.panels.htmlhello.HTMLHelloPanel id="welcome"/>
  <com.izforge.izpack.panels.target.TargetPanel id="install_dir">
    <installpath>$escapedTarget</installpath>
  </com.izforge.izpack.panels.target.TargetPanel>
  <com.izforge.izpack.panels.packs.PacksPanel id="sdk_pack_select">
    <pack index="0" name="veraPDF GUI" selected="false"/>
    <pack index="1" name="veraPDF CLI" selected="true"/>
    <pack index="2" name="veraPDF Documentation" selected="false"/>
    <pack index="3" name="veraPDF Sample Plugins" selected="false"/>
  </com.izforge.izpack.panels.packs.PacksPanel>
  <com.izforge.izpack.panels.install.InstallPanel id="install"/>
  <com.izforge.izpack.panels.finish.FinishPanel id="finish"/>
</AutomatedInstallation>
"@
$xmlPath = Join-Path $env:RUNNER_TEMP "verapdf-auto-install.xml"
Set-Content -Path $xmlPath -Value $xml -Encoding UTF8
& $installer.FullName $xmlPath
if ($LASTEXITCODE -ne 0) { throw "veraPDF unattended installation failed with exit code $LASTEXITCODE" }

$veraCli = Get-ChildItem $veraTarget -Recurse -Filter "verapdf.bat" | Select-Object -First 1
if (!$veraCli) { throw "veraPDF CLI was not installed." }
& $veraCli.FullName --version
if ($LASTEXITCODE -ne 0) { throw "Bundled veraPDF CLI could not start." }

# Configure the copied tools exactly as the portable application will.
$env:JAVA_HOME = Join-Path $vendor "java"
$env:TESSDATA_PREFIX = Join-Path $vendor "tesseract\tessdata"
$gsRootBundled = Join-Path $vendor "ghostscript"
$env:GS_LIB = @(
    (Join-Path $gsRootBundled "lib"),
    (Join-Path $gsRootBundled "Resource\Init"),
    (Join-Path $gsRootBundled "Resource\Font"),
    (Join-Path $gsRootBundled "Resource\ColorSpace")
) -join ";"
$toolPaths = @(
    (Join-Path $vendor "tesseract"),
    (Join-Path $vendor "ghostscript\bin"),
    (Join-Path $vendor "libreoffice\program"),
    (Join-Path $vendor "libreoffice\URE\bin"),
    (Join-Path $vendor "libreoffice\URE\lib"),
    (Join-Path $vendor "java\bin"),
    (Join-Path $vendor "java\bin\server"),
    $veraCli.DirectoryName
)
$env:PATH = (($toolPaths -join ";") + ";" + $env:PATH)

# Confirm every bundled executable and profile before packaging.
$required = @(
    (Join-Path $vendor "tesseract\tesseract.exe"),
    (Join-Path $vendor "libreoffice\program\soffice.exe"),
    (Join-Path $vendor "ghostscript\bin\gswin64c.exe"),
    (Join-Path $vendor "ghostscript\iccprofiles\default_rgb.icc"),
    $veraCli.FullName,
    (Join-Path $vendor "java\bin\java.exe")
)
foreach ($path in $required) {
    if (!(Test-Path $path)) { throw "Required bundled tool is missing: $path" }
}

& (Join-Path $vendor "tesseract\tesseract.exe") --version
if ($LASTEXITCODE -ne 0) { throw "Bundled Tesseract failed its startup check." }
$langs = & (Join-Path $vendor "tesseract\tesseract.exe") --list-langs 2>&1
if ($LASTEXITCODE -ne 0 -or ($langs -notmatch "(?m)^eng$")) {
    throw "Bundled Tesseract English language data is unavailable."
}
& (Join-Path $vendor "ghostscript\bin\gswin64c.exe") --version
if ($LASTEXITCODE -ne 0) { throw "Bundled Ghostscript failed its startup check." }
& (Join-Path $vendor "libreoffice\program\soffice.exe") --version
if ($LASTEXITCODE -ne 0) { throw "Bundled LibreOffice failed its startup check." }
& (Join-Path $vendor "java\bin\java.exe") -version
if ($LASTEXITCODE -ne 0) { throw "Bundled Java failed its startup check." }
& $veraCli.FullName --version
if ($LASTEXITCODE -ne 0) { throw "Bundled veraPDF failed its startup check." }

# Add the free, MIT-licensed PDF/A converter. No trial binaries or watermarks.
& (Join-Path $PSScriptRoot "install_free_pdf_engines.ps1")

Write-Host "Portable native tools prepared successfully."
