@echo off
setlocal
cd /d "%~dp0"
if exist "dist\ClipKoru\ClipKoru.exe" (
    start "" "dist\ClipKoru\ClipKoru.exe"
    exit /b
)
if exist ".venv\Scripts\pythonw.exe" (
    start "" ".venv\Scripts\pythonw.exe" "main.py"
    exit /b
)
echo See README.md for installation instructions.
pause
