@echo off
setlocal

:: Work in the project root, so that all paths are right
cd /d "%~dp0.."

title KHAZAD VOICE TTS - INSTALLER
color 0E

echo ==========================================================
echo                 KHAZAD VOICE TTS
echo      "Baruk Khazad! The Voice of the Dwarves is upon you!"
echo ==========================================================
echo.

:: This file only looks for Python. The steps are in installer\steps.py, for Windows and Linux.
:: Python 3.12 goes first. steps.py refuses a version that does not work, and says which one is needed
set "PYTHON_CMD="
for %%v in (3.10 3.11 3.12) do (
    py -%%v --version >nul 2>&1 && set "PYTHON_CMD=py -%%v"
)
if defined PYTHON_CMD goto :install
python --version >nul 2>&1 && set "PYTHON_CMD=python"
if defined PYTHON_CMD goto :install
py --version >nul 2>&1 && set "PYTHON_CMD=py"
if defined PYTHON_CMD goto :install

echo [ERROR] Python is not installed, or not in PATH.
echo Install Python 3.12 and tick "Add to PATH":
echo https://www.python.org/downloads/release/python-31210/
pause
exit /b 1

:install
echo [INFO] Using Python: %PYTHON_CMD%
%PYTHON_CMD% installer\steps.py %*
set "RESULT=%errorlevel%"
echo.
pause
exit /b %RESULT%
