@echo off
setlocal
cd /d "%~dp0"
if exist "dist\ClipKoru\ClipKoru.exe" (
    start "" "dist\ClipKoru\ClipKoru.exe" --web
    exit /b
)
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" main.py --web
    exit /b
)
echo See README.md for installation instructions.
pause
