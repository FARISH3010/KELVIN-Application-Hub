@echo off
setlocal
cd /d "%~dp0"

set "PYTHONNOUSERSITE=1"
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

if exist .venv\Scripts\python.exe (
  .venv\Scripts\python.exe test_backend.py
) else (
  py -3.13 test_backend.py
)

pause
