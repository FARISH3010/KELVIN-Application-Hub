@echo off
setlocal
cd /d "%~dp0"

set "PYTHONNOUSERSITE=1"
set "PYTHON_CMD="

if not exist requirements.txt goto missing_files
if not exist project_tracker_ai.spec goto missing_files
if not exist run_listener.py goto missing_files
if not exist app\services\daily_pdf_service.py goto missing_files
if not exist desktop\windows_desktop.py goto missing_files

py -3.13 --version >nul 2>&1
if not errorlevel 1 set "PYTHON_CMD=py -3.13"

if not defined PYTHON_CMD (
  python -c "import sys; raise SystemExit(0 if sys.version_info[:2] == (3, 13) else 1)" >nul 2>&1
  if not errorlevel 1 set "PYTHON_CMD=python"
)

if not defined PYTHON_CMD (
  python3 -c "import sys; raise SystemExit(0 if sys.version_info[:2] == (3, 13) else 1)" >nul 2>&1
  if not errorlevel 1 set "PYTHON_CMD=python3"
)

if not defined PYTHON_CMD (
  echo Python 3.13 was not found.
  echo.
  echo This app must be built with Python 3.13.
  echo Install Python 3.13 from:
  echo https://www.python.org/downloads/windows/
  echo.
  echo IMPORTANT: tick "Add python.exe to PATH" during installation.
  echo Then close this window and run build_windows.bat again.
  echo.
  pause
  exit /b 1
)

echo Using Python:
%PYTHON_CMD% --version
if errorlevel 1 goto error
%PYTHON_CMD% -c "import sys; print(sys.executable); raise SystemExit(0 if sys.version_info[:2] == (3, 13) else 1)"
if errorlevel 1 goto python_error

echo Creating Windows build environment...
if exist .venv (
  echo Removing old build environment...
  taskkill /F /IM python.exe /FI "MODULES eq D:\KELVIN_APPLICATION\project_tracker_ai_windows_desktop\.venv\Scripts\python.exe" >nul 2>&1
  taskkill /F /FI "WINDOWTITLE eq .venv*" >nul 2>&1
  timeout /t 2 /nobreak >nul
  rmdir /s /q .venv 2>nul
  if exist .venv (
    echo Waiting for file locks to release...
    timeout /t 5 /nobreak >nul
    rmdir /s /q .venv 2>nul
  )
  if exist .venv (
    echo ERROR: Cannot delete old .venv - close any terminals or programs using it, then run this script again.
    pause
    exit /b 1
  )
)
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist

%PYTHON_CMD% -m venv .venv
if errorlevel 1 goto error

call .venv\Scripts\activate.bat
if errorlevel 1 goto error

python -m pip install --upgrade pip
if errorlevel 1 goto error

pip install --no-cache-dir -r requirements.txt pyinstaller
if errorlevel 1 goto error

echo Patching rsa/cli.py to remove module-level CLI instantiation...
python -c "import pathlib; p=pathlib.Path('.venv/Lib/site-packages/rsa/cli.py'); t=p.read_text(encoding='utf-8'); t=t.replace('encrypt = EncryptOperation()','encrypt = None  # patched').replace('decrypt = DecryptOperation()','decrypt = None  # patched').replace('sign = SignOperation()','sign = None  # patched').replace('verify = VerifyOperation()','verify = None  # patched'); p.write_text(t, encoding='utf-8'); print('rsa/cli.py patched OK')"
if errorlevel 1 goto error

python -m PyInstaller --clean --noconfirm project_tracker_ai.spec

if errorlevel 1 goto error

echo.
echo Build complete:
echo dist\Project Tracker AI.exe
echo.
pause
exit /b 0

:error
echo.
echo Build failed. Read the message above, fix it, then run build_windows.bat again.
pause
exit /b 1

:python_error
echo.
echo Build stopped because the selected Python is not Python 3.13.
echo Install Python 3.13, delete the old extracted app folder, extract the latest zip, and run this again.
pause
exit /b 1

:missing_files
echo.
echo Build files are missing from this folder.
echo.
echo This usually happens when build_windows.bat is run directly from the ZIP preview/compressed folder.
echo Windows then runs the batch file from a temporary folder without requirements.txt and the app files.
echo.
echo Automatic fix:
echo Searching Downloads, Desktop, and Documents for project_tracker_ai_windows_desktop*.zip...
echo If found, the script will extract it to your Desktop and continue the build automatically.
echo.
powershell -NoProfile -ExecutionPolicy Bypass -Command "$homeDir=[Environment]::GetFolderPath('UserProfile'); $desktop=[Environment]::GetFolderPath('Desktop'); $search=@((Join-Path $homeDir 'Downloads'),$desktop,(Join-Path $homeDir 'Documents')) | Where-Object { Test-Path $_ }; $zip=Get-ChildItem -Path $search -Filter 'project_tracker_ai_windows_desktop*.zip' -File -Recurse -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 1; if($null -eq $zip){ Write-Host 'Could not find project_tracker_ai_windows_desktop*.zip in Downloads, Desktop, or Documents.'; exit 2 }; Write-Host ('Found zip: ' + $zip.FullName); $out=Join-Path $desktop 'ProjectTrackerAI_Build'; if(Test-Path $out){ Remove-Item $out -Recurse -Force }; New-Item -ItemType Directory -Force -Path $out | Out-Null; Expand-Archive -LiteralPath $zip.FullName -DestinationPath $out -Force; $bat=Get-ChildItem -Path $out -Filter 'build_windows.bat' -Recurse | Select-Object -First 1; if($null -eq $bat){ Write-Host 'build_windows.bat was not found inside the zip.'; exit 1 }; Set-Location $bat.DirectoryName; & $bat.FullName; exit $LASTEXITCODE"
if not errorlevel 1 exit /b 0
echo.
echo Automatic extraction failed because the zip was not found or could not be extracted.
echo.
echo Manual fix:
echo 1. Right-click project_tracker_ai_windows_desktop.zip.
echo 2. Click Extract All.
echo 3. Open the extracted project_tracker_ai_windows folder.
echo 4. Run build_windows.bat from that extracted folder.
echo.
echo Current folder:
echo %CD%
echo.
echo Expected files beside this script:
echo requirements.txt
echo project_tracker_ai.spec
echo run_listener.py
echo app\services\daily_pdf_service.py
echo desktop\windows_desktop.py
echo.
pause
exit /b 1
