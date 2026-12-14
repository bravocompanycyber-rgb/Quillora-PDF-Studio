@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title Quillora PDF Studio - Installer

echo.
echo  QUILLORA PDF STUDIO
echo  BRAVO COMPANY
echo  --------------------------------------------
echo  Installing the self-contained Quillora application.
echo  Python and native PDF engines are included in the release.
echo.

set "SOURCE=%~dp0dist\Quillora PDF Studio"
set "TARGET=%LOCALAPPDATA%\Programs\Quillora PDF Studio"

if not exist "%SOURCE%\Quillora PDF Studio.exe" (
  echo [ERROR] The self-contained Windows release files are not beside this installer.
  echo.
  echo This is the source-code checkout, not the customer release package.
  echo Build the Windows portable release in GitHub Actions, then run this installer
  echo from the extracted release folder. Customers do not install Python or engines.
  pause
  exit /b 1
)

if not exist "%LOCALAPPDATA%\Programs" mkdir "%LOCALAPPDATA%\Programs"
if exist "%TARGET%" rmdir /s /q "%TARGET%"
xcopy "%SOURCE%" "%TARGET%" /E /I /H /Y >nul
if errorlevel 1 goto failed
if not exist "%TARGET%\Quillora PDF Studio.exe" goto failed

set "SHORTCUT=%USERPROFILE%\Desktop\Quillora PDF Studio.lnk"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut('%SHORTCUT%'); $s.TargetPath='%TARGET%\Quillora PDF Studio.exe'; $s.WorkingDirectory='%TARGET%'; $s.Save()"
if errorlevel 1 goto failed

echo.
echo Installation completed.
echo Quillora is installed at:
echo %TARGET%
echo.
echo A desktop shortcut has been created.
start "" "%TARGET%\Quillora PDF Studio.exe"
exit /b 0

:failed
echo.
echo [ERROR] Installation did not complete. The extracted release was not changed.
pause
exit /b 1
